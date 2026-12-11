from django.conf import settings
from django.db import models
from django.db.models import Q,F,Func
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField,RangeOperators
from django.utils import timezone
class Base(models.Model):
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta: abstract=True
class Clinic(Base):
    name=models.CharField(max_length=200); address=models.CharField(max_length=300); phone=models.CharField(max_length=20)
    booking_horizon_days=models.PositiveIntegerField(default=14); min_booking_notice_min=models.PositiveIntegerField(default=30)
    cancel_deadline_min=models.PositiveIntegerField(default=60); no_show_grace_min=models.PositiveIntegerField(default=15)
    is_active=models.BooleanField(default=True)
    def __str__(self): return self.name
class StaffProfile(Base):
    class Role(models.TextChoices):
        OWNER='owner','Klinika egasi'; REGISTRAR='registrar','Registrator'; DOCTOR='doctor','Shifokor'
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='staff')
    clinic=models.ForeignKey(Clinic,on_delete=models.PROTECT); role=models.CharField(max_length=20,choices=Role.choices)
    def __str__(self): return f'{self.user} / {self.role}'
class Specialty(Base):
    name_uz=models.CharField(max_length=150); name_ru=models.CharField(max_length=150)
    def __str__(self): return self.name_uz
class Service(Base):
    clinic=models.ForeignKey(Clinic,on_delete=models.PROTECT); name_uz=models.CharField(max_length=200); name_ru=models.CharField(max_length=200)
    price=models.DecimalField(max_digits=12,decimal_places=2,default=0); duration_min=models.PositiveSmallIntegerField(default=30); is_active=models.BooleanField(default=True)
    class Meta: constraints=[models.CheckConstraint(condition=Q(duration_min__gt=0),name='duration_positive')]
    def __str__(self): return self.name_uz
class Doctor(Base):
    clinic=models.ForeignKey(Clinic,on_delete=models.PROTECT); user=models.OneToOneField(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL)
    full_name=models.CharField(max_length=150); specialty=models.ForeignKey(Specialty,on_delete=models.PROTECT); room=models.CharField(max_length=20)
    services=models.ManyToManyField(Service); is_active=models.BooleanField(default=True)
    def __str__(self): return self.full_name
class WorkSchedule(Base):
    doctor=models.ForeignKey(Doctor,on_delete=models.CASCADE); weekday=models.PositiveSmallIntegerField(); start_time=models.TimeField(); end_time=models.TimeField()
    break_start=models.TimeField(null=True,blank=True); break_end=models.TimeField(null=True,blank=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['doctor','weekday'],name='unique_weekday'),models.CheckConstraint(condition=Q(weekday__lte=6)&Q(start_time__lt=F('end_time')),name='valid_schedule'),models.CheckConstraint(condition=(Q(break_start__isnull=True,break_end__isnull=True)|Q(break_start__isnull=False,break_end__isnull=False,break_start__lt=F('break_end'),break_start__gte=F('start_time'),break_end__lte=F('end_time'))),name='valid_break')]
    def __str__(self): return f'{self.doctor} / {self.weekday}'
class ScheduleException(Base):
    doctor=models.ForeignKey(Doctor,on_delete=models.CASCADE); date=models.DateField(); is_day_off=models.BooleanField(default=True)
    start_time=models.TimeField(null=True,blank=True); end_time=models.TimeField(null=True,blank=True); reason=models.CharField(max_length=200,blank=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['doctor','date'],name='unique_exception')]
class Patient(Base):
    full_name=models.CharField(max_length=150); phone=models.CharField(max_length=20,unique=True)
    telegram_id=models.BigIntegerField(null=True,blank=True,unique=True); language=models.CharField(max_length=2,default='uz'); consent_given_at=models.DateTimeField(null=True,blank=True); consent_version=models.CharField(max_length=20,blank=True)
    no_show_count=models.PositiveIntegerField(default=0)
    def __str__(self): return self.full_name
class Appointment(Base):
    class Status(models.TextChoices):
        BOOKED='booked','Band'; CONFIRMED='confirmed','Tasdiqlandi'; ARRIVED='arrived','Keldi'; IN_PROGRESS='in_progress','Qabulda'; COMPLETED='completed','Yakunlandi'; CANCELLED='cancelled','Bekor'; NO_SHOW='no_show','Kelmadi'
    clinic=models.ForeignKey(Clinic,on_delete=models.PROTECT); patient=models.ForeignKey(Patient,on_delete=models.PROTECT); doctor=models.ForeignKey(Doctor,on_delete=models.PROTECT); service=models.ForeignKey(Service,on_delete=models.PROTECT)
    start_at=models.DateTimeField(); end_at=models.DateTimeField(); status=models.CharField(max_length=20,choices=Status.choices,default=Status.BOOKED)
    source=models.CharField(max_length=20,default='registrar'); queue_number=models.PositiveIntegerField(null=True,blank=True)
    booked_at=models.DateTimeField(default=timezone.now); confirmed_at=models.DateTimeField(null=True,blank=True); arrived_at=models.DateTimeField(null=True,blank=True); started_at=models.DateTimeField(null=True,blank=True); completed_at=models.DateTimeField(null=True,blank=True); cancelled_at=models.DateTimeField(null=True,blank=True); no_show_at=models.DateTimeField(null=True,blank=True)
    cancelled_by=models.CharField(max_length=20,blank=True); cancel_reason=models.CharField(max_length=200,blank=True); reminder_response=models.CharField(max_length=20,default='none'); predicted_wait_min=models.PositiveSmallIntegerField(null=True,blank=True)
    rescheduled_from=models.ForeignKey('self',null=True,blank=True,on_delete=models.PROTECT); note=models.CharField(max_length=300,blank=True)
    class Meta:
        indexes=[models.Index(fields=['doctor','start_at'],name='cq_doctor_start_idx'),models.Index(fields=['clinic','status','start_at'],name='cq_clinic_status_idx'),models.Index(fields=['patient','start_at'],name='cq_patient_start_idx')]
        constraints=[models.CheckConstraint(condition=Q(end_at__gt=F('start_at')),name='appointment_positive_range'),ExclusionConstraint(name='no_overlapping_active_appointments',expressions=[('doctor',RangeOperators.EQUAL),(Func(F('start_at'),F('end_at'),function='TSTZRANGE',output_field=DateTimeRangeField()),RangeOperators.OVERLAPS)],condition=~Q(status__in=['cancelled','no_show'])),models.UniqueConstraint(fields=['doctor'],condition=Q(status='in_progress'),name='one_active_consultation')]
    def __str__(self): return f'{self.doctor} / {self.start_at:%Y-%m-%d %H:%M}'
class AppointmentStatusLog(Base):
    appointment=models.ForeignKey(Appointment,on_delete=models.CASCADE,related_name='history'); from_status=models.CharField(max_length=20,blank=True); to_status=models.CharField(max_length=20); changed_at=models.DateTimeField(default=timezone.now); changed_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL); actor_type=models.CharField(max_length=20)
class Reminder(Base):
    appointment=models.ForeignKey(Appointment,on_delete=models.CASCADE); kind=models.CharField(max_length=20,default='24h'); scheduled_for=models.DateTimeField(); sent_at=models.DateTimeField(null=True,blank=True); status=models.CharField(max_length=20,default='pending'); attempts=models.PositiveSmallIntegerField(default=0); telegram_message_id=models.BigIntegerField(null=True,blank=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['appointment','kind'],name='unique_reminder_kind')]
class Feedback(Base):
    appointment=models.OneToOneField(Appointment,on_delete=models.CASCADE); rating=models.PositiveSmallIntegerField(); comment=models.CharField(max_length=500,blank=True)
    class Meta: constraints=[models.CheckConstraint(condition=Q(rating__gte=1,rating__lte=5),name='rating_1_to_5')]

class WebPatientProfile(Base):
    """Website credentials are separate from staff and linked to one patient."""
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='web_patient')
    patient=models.OneToOneField(Patient,on_delete=models.PROTECT,related_name='web_profile')
    verified_telegram_id=models.BigIntegerField(null=True,blank=True)


class Pharmacy(Base):
    name = models.CharField(max_length=180)
    address = models.CharField(max_length=300)
    phone = models.CharField(max_length=30, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    is_active = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(latitude__gte=-90, latitude__lte=90, longitude__gte=-180, longitude__lte=180), name='pharmacy_valid_coordinates')]

    def __str__(self): return self.name


class Medicine(Base):
    name = models.CharField(max_length=180)
    # Default private. Public stock requires a reviewed, low-risk nonprescription product.
    public_catalog = models.BooleanField(default=False, help_text='Only reviewed low-risk nonprescription products; never controlled or prescription medicines.')
    is_demo = models.BooleanField(default=True)

    def __str__(self): return self.name


class PharmacyStock(Base):
    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.PROTECT, related_name='stocks')
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT, related_name='stocks')
    quantity = models.PositiveIntegerField(default=0)
    checked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['pharmacy', 'medicine'], name='unique_pharmacy_medicine')]

    def __str__(self): return f'{self.pharmacy} / {self.medicine}'


class Prescription(Base):
    appointment = models.ForeignKey(Appointment, on_delete=models.PROTECT, related_name='prescriptions')
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    instructions = models.TextField(max_length=1000, blank=True, help_text='Only instructions entered by the treating clinician; no automated prescribing.')
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self): return f'Record #{self.pk}'
