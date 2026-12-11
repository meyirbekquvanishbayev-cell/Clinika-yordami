from datetime import datetime,timedelta
from statistics import median
from django.db import transaction,IntegrityError
from django.db.models import F,Max
from django.utils import timezone
from django.core import signing
from .models import *
class Conflict(Exception): pass
TERMINAL={'completed','cancelled','no_show'}
TRANSITIONS={'booked':{'confirmed','arrived','cancelled','no_show'},'confirmed':{'arrived','cancelled','no_show'},'arrived':{'in_progress'},'in_progress':{'completed'}}
def active(qs): return qs.exclude(status__in=['cancelled','no_show'])
def local_datetime(day,clock): return timezone.make_aware(datetime.combine(day,clock),timezone.get_current_timezone())
def get_free_slots(doctor,date,service,walk_in=False):
    now=timezone.now(); today=timezone.localdate(); clinic=doctor.clinic
    if date<today or date>today+timedelta(days=clinic.booking_horizon_days) or not (doctor.is_active and clinic.is_active and service.is_active and service.clinic_id==clinic.id and doctor.services.filter(pk=service.pk).exists()): return []
    schedule=WorkSchedule.objects.filter(doctor=doctor,weekday=date.weekday()).first(); exc=ScheduleException.objects.filter(doctor=doctor,date=date).first()
    if (exc and exc.is_day_off) or (not schedule and not (exc and exc.start_time and exc.end_time)): return []
    start=exc.start_time if exc and exc.start_time else schedule.start_time; end=exc.end_time if exc and exc.end_time else schedule.end_time
    t=local_datetime(date,start); stop=local_datetime(date,end); duration=timedelta(minutes=service.duration_min)
    if duration<=timedelta(0): return []
    intervals=list(active(Appointment.objects.filter(doctor=doctor,start_at__lt=stop,end_at__gt=t)).values_list('start_at','end_at'))
    if schedule and schedule.break_start and schedule.break_end: intervals.append((local_datetime(date,schedule.break_start),local_datetime(date,schedule.break_end)))
    threshold=now if walk_in else now+timedelta(minutes=clinic.min_booking_notice_min)
    result=[]
    while t+duration<=stop:
        if t>=threshold and not any(t<b and t+duration>a for a,b in intervals): result.append(t)
        t+=duration
    return result
@transaction.atomic
def create_appointment(*,doctor,service,patient,start_at,source='registrar',actor=None,rescheduled_from=None):
    doctor=Doctor.objects.select_for_update().select_related('clinic').get(pk=doctor.pk)
    patient=Patient.objects.select_for_update().get(pk=patient.pk)
    if timezone.is_naive(start_at): raise Conflict('Vaqt zonasi kerak')
    if source in {'bot','web'} and not patient.consent_given_at: raise Conflict('Rozilik kerak')
    if start_at not in get_free_slots(doctor,timezone.localdate(start_at),service,walk_in=source=='walk_in'): raise Conflict('Bu vaqt mavjud emas yoki band')
    end=start_at+timedelta(minutes=service.duration_min)
    qs=active(Appointment.objects.filter(patient=patient))
    if rescheduled_from: qs=qs.exclude(pk=rescheduled_from.pk)
    if qs.filter(start_at__lt=end,end_at__gt=start_at).exists(): raise Conflict('Bemorning boshqa qabuli bilan kesishadi')
    if qs.filter(clinic=doctor.clinic,start_at__gte=timezone.now()).exclude(status='completed').count()>=3: raise Conflict('Maksimal 3 faol navbat')
    Clinic.objects.select_for_update().get(pk=doctor.clinic_id)
    number=(Appointment.objects.filter(clinic=doctor.clinic,start_at__date=timezone.localdate(start_at)).aggregate(n=Max('queue_number'))['n'] or 0)+1
    now=timezone.now(); walk=source=='walk_in'
    try:
        with transaction.atomic():
            a=Appointment.objects.create(clinic=doctor.clinic,doctor=doctor,service=service,patient=patient,start_at=start_at,end_at=end,source=source,queue_number=number,status='arrived' if walk else 'booked',confirmed_at=now if walk else None,arrived_at=now if walk else None,rescheduled_from=rescheduled_from)
    except IntegrityError as e: raise Conflict('Vaqt hozirgina band bo‘ldi') from e
    AppointmentStatusLog.objects.create(appointment=a,to_status=a.status,changed_by=actor,actor_type='staff' if actor else 'patient')
    if patient.telegram_id and start_at-now>=timedelta(hours=24): Reminder.objects.create(appointment=a,scheduled_for=start_at-timedelta(hours=24))
    return a
@transaction.atomic
def transition(a,to,actor=None,actor_type='staff',reason=''):
    a=Appointment.objects.select_for_update().select_related('clinic').get(pk=a.pk); old=a.status; now=timezone.now()
    if to not in TRANSITIONS.get(old,set()): raise Conflict('Bu holatga o‘tish mumkin emas')
    if to=='cancelled' and actor_type=='patient' and now>a.start_at-timedelta(minutes=a.clinic.cancel_deadline_min): raise Conflict('Bekor qilish muddati o‘tgan; klinikaga murojaat qiling')
    if to=='no_show' and now<a.start_at+timedelta(minutes=a.clinic.no_show_grace_min): raise Conflict('Kutish muddati tugamagan')
    if to=='in_progress' and Appointment.objects.filter(doctor=a.doctor,status='in_progress').exclude(pk=a.pk).exists(): raise Conflict('Shifokor hozir band')
    field={'confirmed':'confirmed_at','arrived':'arrived_at','in_progress':'started_at','completed':'completed_at','cancelled':'cancelled_at','no_show':'no_show_at'}[to]
    a.status=to; setattr(a,field,now)
    if to=='cancelled': a.cancelled_by=actor_type; a.cancel_reason=reason
    try:
        with transaction.atomic(): a.save()
    except IntegrityError as e: raise Conflict('Navbat holati to‘qnashuvi') from e
    AppointmentStatusLog.objects.create(appointment=a,from_status=old,to_status=to,changed_by=actor,actor_type=actor_type)
    if to in TERMINAL: Reminder.objects.filter(appointment=a,status='pending').update(status='cancelled')
    if to=='no_show': Patient.objects.filter(pk=a.patient_id).update(no_show_count=F('no_show_count')+1)
    if to=='completed' and a.patient.telegram_id: Reminder.objects.get_or_create(appointment=a,kind='feedback',defaults={'scheduled_for':now+timedelta(minutes=30)})
    return a
@transaction.atomic
def reschedule(a,start_at,actor=None,actor_type='staff',source=None):
    a=Appointment.objects.select_for_update().get(pk=a.pk)
    transition(a,'cancelled',actor,actor_type,'rescheduled')
    return create_appointment(doctor=a.doctor,service=a.service,patient=a.patient,start_at=start_at,source=source or ('bot' if actor_type=='patient' else 'registrar'),actor=actor,rescheduled_from=a)
def wait_estimate(a):
    now=timezone.now(); durations=[(e-s).total_seconds()/60 for s,e in Appointment.objects.filter(doctor=a.doctor,service=a.service,status='completed',completed_at__gte=now-timedelta(days=30),started_at__isnull=False).values_list('started_at','completed_at')]
    avg=median(durations) if len(durations)>=10 else a.service.duration_min
    current=Appointment.objects.filter(doctor=a.doctor,status='in_progress').first()
    remainder=max(0,avg-(now-current.started_at).total_seconds()/60) if current and current.started_at and current.pk!=a.pk else 0
    ahead=Appointment.objects.filter(doctor=a.doctor,start_at__date=timezone.localdate(a.start_at),status='arrived',start_at__lt=a.start_at).count()
    return {'ahead':ahead,'minutes':round(remainder+ahead*avg) if a.status not in TERMINAL|{'in_progress'} else 0}
def qr_token(a): return signing.dumps({'id':a.pk,'date':str(timezone.localdate(a.start_at))},salt='clinicqueue-checkin')
def decode_qr(token):
    try: payload=signing.loads(token,salt='clinicqueue-checkin',max_age=60*60*24*30)
    except signing.BadSignature as e: raise Conflict('QR noto‘g‘ri yoki eskirgan') from e
    if payload.get('date')!=str(timezone.localdate()): raise Conflict('QR faqat qabul kuni ishlaydi')
    return payload['id']
