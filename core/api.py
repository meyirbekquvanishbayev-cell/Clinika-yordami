from datetime import date
from secrets import compare_digest
import re
from django.conf import settings
from django.db import transaction,IntegrityError
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied,NotAuthenticated,ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.throttling import SimpleRateThrottle
from .models import Clinic,Doctor,Service,Patient,Appointment,Feedback
from .services import create_appointment,get_free_slots,transition,reschedule,wait_estimate,qr_token,decode_qr,Conflict
from .access import scoped,role,allowed_transition

class BotThrottle(SimpleRateThrottle):
    scope='bot'
    def get_cache_key(self,request,view):
        identity=request.headers.get('X-Telegram-User-Id')
        if not identity or not request.headers.get('X-Bot-Token'): return None
        return self.cache_format % {'scope':self.scope,'ident':identity}

class API(APIView):
    permission_classes=[AllowAny]
    throttle_classes=[BotThrottle]
    operation=''
    def identity(self,r):
        token=r.headers.get('X-Bot-Token','')
        if token and settings.BOT_SERVICE_TOKEN and compare_digest(token,settings.BOT_SERVICE_TOKEN):
            tid=r.headers.get('X-Telegram-User-Id','')
            if not tid.isdigit() or not 0<int(tid)<2**63: raise NotAuthenticated('Telegram identity required')
            return 'patient',int(tid),Patient.objects.filter(telegram_id=int(tid)).first()
        if r.user.is_authenticated and role(r.user): return role(r.user),None,None
        raise NotAuthenticated('Authentication required')
    def get(self,r,**kw): return self.handle_operation(r,kw)
    def post(self,r,**kw): return self.handle_operation(r,kw)
    def handle_operation(self,r,kw):
        kind,tid,patient=self.identity(r); bot=kind=='patient'; op=self.operation; data=r.data if r.method=='POST' else r.query_params
        if r.method=='POST' and op not in {'register','appointments','transition','reschedule','checkin','feedback'}: return Response({'code':'method_not_allowed'},status=405)
        if r.method=='GET' and op in {'register','transition','reschedule','checkin','feedback'}: return Response({'code':'method_not_allowed'},status=405)
        def staff():
            if kind not in {'super','owner','registrar'}: raise PermissionDenied()
        def query(model):
            return model.objects.all() if bot else scoped(r.user,model)
        def need_patient():
            if not patient or not patient.consent_given_at: raise PermissionDenied('Register and consent first')
            return patient
        def appointment():
            qs=Appointment.objects.filter(patient=need_patient()) if bot else scoped(r.user,Appointment)
            return get_object_or_404(qs,pk=kw.get('pk'))
        def ap(a):
            result={'id':a.pk,'doctor':a.doctor.full_name,'doctor_id':a.doctor_id,'service':a.service.name_ru if bot and patient and patient.language=='ru' else a.service.name_uz,'service_id':a.service_id,'room':a.doctor.room,'start_at':timezone.localtime(a.start_at).isoformat(),'status':a.status,'queue_number':a.queue_number}
            if bot: result['qr_token']=qr_token(a)
            else:
                result['patient']=a.patient.full_name
                if kind!='doctor': result['phone']=a.patient.phone
            return result
        try:
            if op=='register' and r.method=='POST':
                if not bot: raise PermissionDenied()
                phone=str(data.get('phone','')); name=str(data.get('name','')).strip(); lang=data.get('language','uz')
                if data.get('consent') is not True or not name or len(name)>150 or lang not in ('uz','ru') or not re.fullmatch(r'\+[1-9]\d{7,14}',phone): raise ValidationError('Invalid contact or consent')
                with transaction.atomic():
                    p,_=Patient.objects.select_for_update().get_or_create(phone=phone,defaults={'full_name':name})
                    if (p.telegram_id and p.telegram_id!=tid) or (patient and patient.pk!=p.pk): raise PermissionDenied('Contact already linked')
                    p.telegram_id=tid;p.language=lang;p.consent_given_at=timezone.now();p.consent_version='1';p.save()
                return Response({'id':p.pk,'language':p.language})
            if op=='clinics':
                c=get_object_or_404(query(Clinic).filter(is_active=True),pk=kw['pk']); return Response({'id':c.pk,'name':c.name,'address':c.address,'phone':c.phone})
            if op=='services':
                return Response(list(query(Service).filter(clinic_id=kw['pk'],clinic__is_active=True,is_active=True).values('id','name_uz','name_ru','price','duration_min')))
            if op=='doctors':
                qs=query(Doctor).filter(clinic_id=kw['pk'],clinic__is_active=True,is_active=True)
                if data.get('service'): qs=qs.filter(services__id=data['service'],services__clinic_id=kw['pk'])
                return Response(list(qs.distinct().values('id','full_name','room')))
            if op=='slots':
                s=get_object_or_404(query(Service),pk=data.get('service')); d=get_object_or_404(query(Doctor),pk=data.get('doctor'),clinic=s.clinic)
                day=date.fromisoformat(data.get('date','')); return Response([timezone.localtime(x).isoformat() for x in get_free_slots(d,day,s)])
            if op=='mine':
                if not bot: raise PermissionDenied()
                return Response([ap(a) for a in Appointment.objects.filter(patient=need_patient(),start_at__gte=timezone.now()).exclude(status__in=['cancelled','no_show','completed']).select_related('doctor','service').order_by('start_at')])
            if op in {'appointments','queue'}:
                if r.method=='GET':
                    if bot: raise PermissionDenied()
                    day=date.fromisoformat(data.get('date',str(timezone.localdate())))
                    return Response([ap(a) for a in query(Appointment).filter(start_at__date=day).select_related('doctor','patient','service').order_by('start_at')])
                if bot: p=need_patient()
                else:
                    staff(); p=get_object_or_404(Patient.objects.filter(appointment__clinic_id=r.user.staff.clinic_id).distinct(),pk=data.get('patient')) if kind!='super' else get_object_or_404(Patient,pk=data.get('patient'))
                d=get_object_or_404(query(Doctor),pk=data.get('doctor')); s=get_object_or_404(query(Service),pk=data.get('service'),clinic=d.clinic)
                start=parse_datetime(data.get('start_at',''))
                if not start: raise ValidationError('Invalid time')
                return Response(ap(create_appointment(doctor=d,service=s,patient=p,start_at=start,source='bot' if bot else 'registrar',actor=None if bot else r.user)),status=201)
            if op=='detail': return Response(ap(appointment()))
            if op=='transition' and r.method=='POST':
                a=appointment(); to=data.get('to')
                if not allowed_transition(kind,to): raise PermissionDenied()
                return Response(ap(transition(a,to,None if bot else r.user,'patient' if bot else 'staff')))
            if op=='reschedule' and r.method=='POST':
                if not bot: staff()
                a=appointment(); start=parse_datetime(data.get('start_at',''))
                if not start: raise ValidationError('Invalid time')
                return Response(ap(reschedule(a,start,None if bot else r.user,'patient' if bot else 'staff')))
            if op=='wait': return Response(wait_estimate(appointment()))
            if op=='checkin' and r.method=='POST':
                staff(); a=get_object_or_404(query(Appointment),pk=decode_qr(data.get('token',''))); return Response(ap(transition(a,'arrived',r.user)))
            if op=='feedback' and r.method=='POST':
                if not bot: raise PermissionDenied()
                a=get_object_or_404(Appointment,pk=data.get('appointment'),patient=need_patient(),status='completed'); rating=int(data.get('rating',0))
                if not 1<=rating<=5: raise ValidationError('Rating 1–5')
                Feedback.objects.get_or_create(appointment=a,defaults={'rating':rating}); return Response({'ok':True})
            if op=='stats':
                staff(); day=date.fromisoformat(data.get('date',str(timezone.localdate()))); qs=query(Appointment).filter(start_at__date=day)
                return Response({'total':qs.count(),**{s:qs.filter(status=s).count() for s,_ in Appointment.Status.choices},'walk_in':qs.filter(source='walk_in').count()})
            return Response({'code':'method_not_allowed'},status=405)
        except Conflict as e: return Response({'code':'conflict','detail':str(e)},status=409)
        except (ValueError,TypeError,IntegrityError): return Response({'code':'invalid','detail':'Invalid request'},status=400)
urlpatterns=[]
for route,op in [('patients/','register'),('clinics/<int:pk>/','clinics'),('clinics/<int:pk>/services/','services'),('clinics/<int:pk>/doctors/','doctors'),('slots/','slots'),('patients/me/appointments/','mine'),('appointments/','appointments'),('appointments/<int:pk>/','detail'),('appointments/<int:pk>/transition/','transition'),('appointments/<int:pk>/reschedule/','reschedule'),('appointments/<int:pk>/wait-estimate/','wait'),('appointments/checkin-qr/','checkin'),('feedback/','feedback'),('stats/daily/','stats'),('queue/today/','queue')]:
    urlpatterns.append(path(route,API.as_view(operation=op),name='api-'+op+route.replace('/','-')))
