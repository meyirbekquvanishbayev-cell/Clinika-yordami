from datetime import date
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render,redirect,get_object_or_404
from django.http import HttpResponseForbidden, JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.db.models import Q
from .models import Appointment,Doctor,Service,Patient
from .access import role,scoped,allowed_transition,staff_required
from .services import create_appointment,transition,Conflict,get_free_slots,reschedule,decode_qr

@login_required
def dashboard(request):
    if not role(request.user) and not request.user.is_staff: return redirect('patient_home')
    staff_required(request.user,{'super','owner','registrar','doctor'})
    try: day=date.fromisoformat(request.GET.get('date',str(timezone.localdate())))
    except ValueError: day=timezone.localdate()
    qs=scoped(request.user,Appointment).filter(start_at__date=day).select_related('doctor','patient','service').order_by('start_at')
    doctors=scoped(request.user,Doctor)
    if request.GET.get('doctor','').isdigit(): qs=qs.filter(doctor_id=request.GET['doctor'])
    r=role(request.user)
    if request.GET.get('q'):
        query=Q(patient__full_name__icontains=request.GET['q'])
        if r!='doctor': query|=Q(patient__phone__icontains=request.GET['q'])
        qs=qs.filter(query)
    appointments=list(qs)
    for a in appointments:
        from .services import TRANSITIONS
        a.actions=[(s,dict(Appointment.Status.choices)[s]) for s in TRANSITIONS.get(a.status,set()) if allowed_transition(r,s)]
    return render(request,'core/dashboard.html',{'appointments':appointments,'doctors':doctors,'day':day,'r':r,'total':len(appointments),'completed':sum(a.status=='completed' for a in appointments),'waiting':sum(a.status=='arrived' for a in appointments),'missed':sum(a.status=='no_show' for a in appointments)})

@login_required
def booking(request):
    staff_required(request.user,{'super','owner','registrar'})
    doctors=scoped(request.user,Doctor).filter(is_active=True); services=scoped(request.user,Service).filter(is_active=True)
    if request.method=='POST':
        doctor=get_object_or_404(doctors,pk=request.POST.get('doctor')); service=get_object_or_404(services,pk=request.POST.get('service'),clinic=doctor.clinic)
        try:
            from django.db import transaction
            import re
            name=request.POST.get('name','').strip(); phone=request.POST.get('phone','').strip()
            if not name or len(name)>150 or not re.fullmatch(r'\+[1-9]\d{7,14}',phone): raise Conflict('Ism va telefonni xalqaro formatda kiriting')
            walk=request.POST.get('walk')=='1'
            start=parse_datetime(request.POST.get('start_at',''))
            if walk:
                slots=get_free_slots(doctor,timezone.localdate(),service,walk_in=True)
                if not slots: raise Conflict('Bugun bo‘sh vaqt yo‘q')
                start=slots[0]
            if not start: raise Conflict('Bo‘sh vaqtni tanlang')
            with transaction.atomic():
                patient,_=Patient.objects.get_or_create(phone=phone,defaults={'full_name':name})
                create_appointment(doctor=doctor,service=service,patient=patient,start_at=start,source='walk_in' if walk else 'registrar',actor=request.user)
            messages.success(request,'Navbat yaratildi'); return redirect('dashboard')
        except (Conflict,ValueError) as e: messages.error(request,str(e))
    return render(request,'core/booking.html',{'doctors':doctors,'services':services,'today':timezone.localdate(),'r':role(request.user)})

@login_required
def slots(request):
    staff_required(request.user,{'super','owner','registrar'})
    d=get_object_or_404(scoped(request.user,Doctor),pk=request.GET.get('doctor')); s=get_object_or_404(scoped(request.user,Service),pk=request.GET.get('service'),clinic=d.clinic)
    try: day=date.fromisoformat(request.GET.get('date',''))
    except ValueError: return JsonResponse({'slots':[]},status=400)
    return JsonResponse({'slots':[{'value':x.isoformat(),'label':timezone.localtime(x).strftime('%H:%M')} for x in get_free_slots(d,day,s)]})

@login_required
@require_POST
def change(request,pk):
    a=get_object_or_404(scoped(request.user,Appointment),pk=pk); target=request.POST.get('to'); r=role(request.user)
    if not allowed_transition(r,target): return HttpResponseForbidden()
    try: transition(a,target,request.user); messages.success(request,'Holat yangilandi')
    except Conflict as e: messages.error(request,str(e))
    return redirect('dashboard')

@login_required
@require_POST
def qr_checkin(request):
    staff_required(request.user,{'super','owner','registrar'})
    try:
        a=get_object_or_404(scoped(request.user,Appointment),pk=decode_qr(request.POST.get('token','')))
        transition(a,'arrived',request.user); messages.success(request,'Bemor keldi')
    except Conflict as e: messages.error(request,str(e))
    return redirect('dashboard')
