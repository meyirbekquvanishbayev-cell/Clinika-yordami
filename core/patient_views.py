import re, secrets
from datetime import date, timedelta
from functools import wraps
from io import BytesIO
import httpx, qrcode
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import transaction, IntegrityError
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.crypto import salted_hmac, constant_time_compare
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST
from .models import Clinic, Doctor, Service, Patient, Appointment, Feedback, WebPatientProfile
from .services import create_appointment, get_free_slots, transition, reschedule, wait_estimate, qr_token, Conflict
from .access import role

User=get_user_model()
ACTIVE=['booked','confirmed','arrived','in_progress']
PHONE=re.compile(r'\+[1-9]\d{7,14}\Z')

def lang(request): return 'ru' if request.session.get('patient_lang')=='ru' else 'uz'
def tr(request,uz,ru): return ru if lang(request)=='ru' else uz

def patient_page(request,template,**context):
    response=render(request,'patient/'+template+'.html',{'plang':lang(request),**context})
    response['Cache-Control']='no-store'; return response

def patient_required(view):
    @login_required
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        if role(request.user) or request.user.is_staff: return HttpResponseForbidden()
        profile=WebPatientProfile.objects.select_related('patient').filter(user=request.user).first()
        if not profile or not profile.patient.consent_given_at or profile.patient.telegram_id!=profile.verified_telegram_id:
            return redirect('patient_link')
        request.patient=profile.patient
        if 'patient_lang' not in request.session: request.session['patient_lang']=profile.patient.language
        return view(request,*args,**kwargs)
    return wrapped

class SignupForm(UserCreationForm):
    full_name=forms.CharField(max_length=150,label='Ism / Имя')
    phone=forms.RegexField(regex=PHONE,max_length=20,label='Telefon / Телефон (+998...)')
    consent=forms.BooleanField(label='Ma’lumotlarni qayta ishlashga roziman / Согласен на обработку данных')
    class Meta(UserCreationForm.Meta):
        model=User; fields=('username','full_name','phone','consent')
    def clean_phone(self):
        phone=self.cleaned_data['phone']
        if Patient.objects.filter(phone=phone).exists(): raise forms.ValidationError('Bu raqam mavjud. Telegram orqali bog‘lash sahifasidan foydalaning. / Используйте привязку Telegram.')
        return phone

def signup(request):
    if request.user.is_authenticated: return redirect('dashboard')
    form=SignupForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        try:
            with transaction.atomic():
                user=form.save(); p=Patient.objects.create(full_name=form.cleaned_data['full_name'],phone=form.cleaned_data['phone'],language=lang(request),consent_given_at=timezone.now(),consent_version='1')
                WebPatientProfile.objects.create(user=user,patient=p)
            login(request,user); return redirect('patient_home')
        except IntegrityError: form.add_error(None,'Raqam yoki login band / Номер или логин занят')
    return patient_page(request,'signup',form=form)

def code_digest(session_key,phone,code):
    return salted_hmac('clinicqueue-web-link',f'{session_key}:{phone}:{code}').hexdigest()

def link(request):
    if request.user.is_authenticated and (role(request.user) or request.user.is_staff): return HttpResponseForbidden()
    if request.method=='POST':
        action=request.POST.get('action'); phone=request.POST.get('phone','').strip()
        if action=='send':
            if not PHONE.fullmatch(phone):
                messages.error(request,'Telefon formatini tekshiring / Проверьте номер'); return redirect('patient_link')
            if not request.session.session_key: request.session.create()
            key='web-link-'+salted_hmac('clinicqueue-throttle',phone).hexdigest()
            ipkey='web-link-ip-'+salted_hmac('clinicqueue-throttle',request.META.get('REMOTE_ADDR','')).hexdigest()
            if not cache.add(key,1,60) or not cache.add(ipkey,1,10):
                messages.error(request,'Keyinroq urinib ko‘ring / Повторите позже'); return redirect('patient_link')
            p=Patient.objects.filter(phone=phone,telegram_id__isnull=False,consent_given_at__isnull=False).first()
            request.session.pop('web_link',None)
            if p and settings.TELEGRAM_BOT_TOKEN:
                code=f'{secrets.randbelow(1000000):06d}'
                try:
                    result=httpx.post(f'https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage',json={'chat_id':p.telegram_id,'text':f'ClinicQueue web tasdiqlash kodi / Код подтверждения: {code}. 5 min. Hech kimga bermang / Не передавайте.'},timeout=8)
                    if result.is_success and result.json().get('ok'):
                        request.session['web_link']={'phone':phone,'patient':p.pk,'tid':p.telegram_id,'digest':code_digest(request.session.session_key,phone,code),'expires':int(timezone.now().timestamp())+300,'attempts':0}
                except (httpx.HTTPError,ValueError): pass
            messages.info(request,'Agar raqam botda ro‘yxatdan o‘tgan bo‘lsa, kod Telegramga yuboriladi. / Если номер зарегистрирован в боте, код придёт в Telegram.')
            return redirect('patient_link')
        if action=='verify':
            challenge=request.session.get('web_link',{}); code=request.POST.get('code','').strip()
            if not challenge or challenge['expires']<timezone.now().timestamp() or challenge['attempts']>=5:
                request.session.pop('web_link',None); messages.error(request,'Yangi kod so‘rang / Запросите новый код'); return redirect('patient_link')
            challenge['attempts']+=1;request.session['web_link']=challenge
            if not constant_time_compare(challenge['digest'],code_digest(request.session.session_key,challenge['phone'],code)):
                messages.error(request,'Kod noto‘g‘ri / Неверный код'); return redirect('patient_link')
            form=UserCreationForm(request.POST) if not request.user.is_authenticated else None
            if form is not None and not form.is_valid(): return patient_page(request,'link',form=form)
            try:
                with transaction.atomic():
                    p=Patient.objects.select_for_update().get(pk=challenge['patient'],telegram_id=challenge['tid'],phone=challenge['phone'])
                    old=WebPatientProfile.objects.filter(patient=p).first()
                    if old and old.verified_telegram_id==p.telegram_id and (not request.user.is_authenticated or old.user_id!=request.user.pk):
                        raise Conflict('Bu akkaunt allaqachon bog‘langan. Avval sayt login/parolingiz bilan kiring. / Аккаунт уже привязан.')
                    user=request.user if request.user.is_authenticated else form.save()
                    current=WebPatientProfile.objects.filter(user=user).first()
                    if current and current.patient_id!=p.pk: raise Conflict('Boshqa bemor akkaunti bog‘langan / Уже привязан другой пациент')
                    if old and old.user_id!=user.pk: old.delete()
                    WebPatientProfile.objects.update_or_create(user=user,defaults={'patient':p,'verified_telegram_id':p.telegram_id})
                request.session.pop('web_link',None); login(request,user); return redirect('patient_home')
            except (Conflict,IntegrityError,Patient.DoesNotExist) as e:
                messages.error(request,str(e) if isinstance(e,Conflict) else 'Bog‘lash bajarilmadi / Не удалось привязать')
    return patient_page(request,'link',form=UserCreationForm() if not request.user.is_authenticated else None)

@require_POST
def language(request):
    value=request.POST.get('lang')
    if value in ('uz','ru'): request.session['patient_lang']=value
    return redirect('patient_home' if request.user.is_authenticated else 'patient_signup')

@patient_required
def home(request):
    qs=Appointment.objects.filter(patient=request.patient).select_related('doctor','clinic','service').order_by('-start_at')
    upcoming=list(qs.filter(status__in=ACTIVE).order_by('start_at'))
    for a in upcoming: a.wait=wait_estimate(a) if a.status=='arrived' else None
    return patient_page(request,'home',upcoming=upcoming,history=qs.exclude(status__in=ACTIVE)[:50],now=timezone.now(),patient=request.patient)

@patient_required
def book(request):
    clinics=Clinic.objects.filter(is_active=True).order_by('name')
    clinic=clinics.filter(pk=request.GET.get('clinic') if str(request.GET.get('clinic','')).isdigit() else None).first() or clinics.first()
    services=Service.objects.filter(clinic=clinic,is_active=True) if clinic else Service.objects.none()
    service=services.filter(pk=request.GET.get('service') if str(request.GET.get('service','')).isdigit() else None).first()
    doctors=Doctor.objects.filter(clinic=clinic,is_active=True,services=service) if service else Doctor.objects.none()
    doctor=doctors.filter(pk=request.GET.get('doctor') if str(request.GET.get('doctor','')).isdigit() else None).first()
    try: day=date.fromisoformat(request.GET.get('date',''))
    except ValueError: day=timezone.localdate()
    slots=get_free_slots(doctor,day,service) if doctor and service else []
    if request.method=='POST':
        if not request.POST.get('doctor','').isdigit() or not request.POST.get('service','').isdigit(): return HttpResponse('Invalid selection',status=400)
        doctor=get_object_or_404(Doctor,pk=request.POST.get('doctor'),is_active=True,clinic__is_active=True)
        service=get_object_or_404(Service,pk=request.POST.get('service'),clinic=doctor.clinic,is_active=True)
        try:
            start=parse_datetime(request.POST.get('start_at',''))
            if not start: raise Conflict('Vaqtni tanlang / Выберите время')
            create_appointment(doctor=doctor,service=service,patient=request.patient,start_at=start,source='web')
            messages.success(request,'Navbat yaratildi / Запись создана'); return redirect('patient_home')
        except (Conflict,ValueError) as e: messages.error(request,str(e))
        return redirect('patient_book')
    return patient_page(request,'book',clinics=clinics,clinic=clinic,services=services,service=service,doctors=doctors,doctor=doctor,day=day,slots=slots,today=timezone.localdate(),maxday=timezone.localdate()+timedelta(days=clinic.booking_horizon_days if clinic else 14))

@patient_required
def move(request,pk):
    a=get_object_or_404(Appointment,pk=pk,patient=request.patient,status__in=['booked','confirmed'])
    try: day=date.fromisoformat(request.GET.get('date',''))
    except ValueError: day=timezone.localdate()
    if request.method=='POST':
        try:
            start=parse_datetime(request.POST.get('start_at',''))
            if not start: raise Conflict('Vaqtni tanlang / Выберите время')
            reschedule(a,start,actor_type='patient',source='web'); messages.success(request,'Navbat ko‘chirildi / Запись перенесена'); return redirect('patient_home')
        except (Conflict,ValueError) as e: messages.error(request,str(e))
    return patient_page(request,'move',a=a,day=day,slots=get_free_slots(a.doctor,day,a.service),today=timezone.localdate(),maxday=timezone.localdate()+timedelta(days=a.clinic.booking_horizon_days))

@patient_required
@require_POST
def action(request,pk):
    a=get_object_or_404(Appointment,pk=pk,patient=request.patient)
    target=request.POST.get('to')
    if target not in ('confirmed','cancelled'): return HttpResponseForbidden()
    try: transition(a,target,actor_type='patient'); messages.success(request,'Navbat yangilandi / Запись обновлена')
    except Conflict as e: messages.error(request,str(e))
    return redirect('patient_home')

@patient_required
def qr(request,pk):
    a=get_object_or_404(Appointment,pk=pk,patient=request.patient,status__in=ACTIVE)
    image=BytesIO();qrcode.make(qr_token(a)).save(image,format='PNG')
    response=HttpResponse(image.getvalue(),content_type='image/png');response['Cache-Control']='no-store';return response

@patient_required
@require_POST
def feedback(request,pk):
    a=get_object_or_404(Appointment,pk=pk,patient=request.patient,status='completed')
    try: rating=int(request.POST.get('rating',''))
    except ValueError: rating=0
    if not 1<=rating<=5: return HttpResponse('1–5',status=400)
    Feedback.objects.get_or_create(appointment=a,defaults={'rating':rating,'comment':request.POST.get('comment','').strip()[:500]})
    messages.success(request,'Rahmat / Спасибо');return redirect('patient_home')

@patient_required
def addresses(request):
    return patient_page(request,'addresses',clinics=Clinic.objects.filter(is_active=True))
