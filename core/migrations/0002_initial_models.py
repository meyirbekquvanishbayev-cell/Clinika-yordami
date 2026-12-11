from django.conf import settings
from django.db import migrations, models
from django.db.models import Q,F,Func
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField,RangeOperators
from django.utils import timezone
class Migration(migrations.Migration):
    dependencies=[('core','0001_enable_btree_gist'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name='Clinic', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('name', models.CharField(max_length=200)),
            ('address', models.CharField(max_length=300)),
            ('phone', models.CharField(max_length=20)),
            ('booking_horizon_days', models.PositiveIntegerField(default=14)),
            ('min_booking_notice_min', models.PositiveIntegerField(default=30)),
            ('cancel_deadline_min', models.PositiveIntegerField(default=60)),
            ('no_show_grace_min', models.PositiveIntegerField(default=15)),
            ('is_active', models.BooleanField(default=True))
        ], options={}),
        migrations.CreateModel(name='StaffProfile', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('user', models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='staff')),
            ('clinic', models.ForeignKey('core.clinic', on_delete=models.PROTECT)),
            ('role', models.CharField(max_length=20, choices=[('owner', 'Klinika egasi'), ('registrar', 'Registrator'), ('doctor', 'Shifokor')]))
        ], options={}),
        migrations.CreateModel(name='Specialty', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('name_uz', models.CharField(max_length=150)),
            ('name_ru', models.CharField(max_length=150))
        ], options={}),
        migrations.CreateModel(name='Service', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('clinic', models.ForeignKey('core.clinic', on_delete=models.PROTECT)),
            ('name_uz', models.CharField(max_length=200)),
            ('name_ru', models.CharField(max_length=200)),
            ('price', models.DecimalField(max_digits=12, decimal_places=2, default=0)),
            ('duration_min', models.PositiveSmallIntegerField(default=30)),
            ('is_active', models.BooleanField(default=True))
        ], options={'constraints': [models.CheckConstraint(condition=Q(duration_min__gt=0), name='duration_positive')]}),
        migrations.CreateModel(name='Doctor', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('clinic', models.ForeignKey('core.clinic', on_delete=models.PROTECT)),
            ('user', models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)),
            ('full_name', models.CharField(max_length=150)),
            ('specialty', models.ForeignKey('core.specialty', on_delete=models.PROTECT)),
            ('room', models.CharField(max_length=20)),
            ('services', models.ManyToManyField('core.service')),
            ('is_active', models.BooleanField(default=True))
        ], options={}),
        migrations.CreateModel(name='WorkSchedule', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('doctor', models.ForeignKey('core.doctor', on_delete=models.CASCADE)),
            ('weekday', models.PositiveSmallIntegerField()),
            ('start_time', models.TimeField()),
            ('end_time', models.TimeField()),
            ('break_start', models.TimeField(null=True, blank=True)),
            ('break_end', models.TimeField(null=True, blank=True))
        ], options={'constraints': [models.UniqueConstraint(fields=['doctor', 'weekday'], name='unique_weekday'), models.CheckConstraint(condition=Q(weekday__lte=6) & Q(start_time__lt=F('end_time')), name='valid_schedule'), models.CheckConstraint(condition=Q(break_start__isnull=True, break_end__isnull=True) | Q(break_start__isnull=False, break_end__isnull=False, break_start__lt=F('break_end'), break_start__gte=F('start_time'), break_end__lte=F('end_time')), name='valid_break')]}),
        migrations.CreateModel(name='ScheduleException', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('doctor', models.ForeignKey('core.doctor', on_delete=models.CASCADE)),
            ('date', models.DateField()),
            ('is_day_off', models.BooleanField(default=True)),
            ('start_time', models.TimeField(null=True, blank=True)),
            ('end_time', models.TimeField(null=True, blank=True)),
            ('reason', models.CharField(max_length=200, blank=True))
        ], options={'constraints': [models.UniqueConstraint(fields=['doctor', 'date'], name='unique_exception')]}),
        migrations.CreateModel(name='Patient', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('full_name', models.CharField(max_length=150)),
            ('phone', models.CharField(max_length=20, unique=True)),
            ('telegram_id', models.BigIntegerField(null=True, blank=True, unique=True)),
            ('language', models.CharField(max_length=2, default='uz')),
            ('consent_given_at', models.DateTimeField(null=True, blank=True)),
            ('consent_version', models.CharField(max_length=20, blank=True)),
            ('no_show_count', models.PositiveIntegerField(default=0))
        ], options={}),
        migrations.CreateModel(name='Appointment', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('clinic', models.ForeignKey('core.clinic', on_delete=models.PROTECT)),
            ('patient', models.ForeignKey('core.patient', on_delete=models.PROTECT)),
            ('doctor', models.ForeignKey('core.doctor', on_delete=models.PROTECT)),
            ('service', models.ForeignKey('core.service', on_delete=models.PROTECT)),
            ('start_at', models.DateTimeField()),
            ('end_at', models.DateTimeField()),
            ('status', models.CharField(max_length=20, choices=[('booked', 'Band'), ('confirmed', 'Tasdiqlandi'), ('arrived', 'Keldi'), ('in_progress', 'Qabulda'), ('completed', 'Yakunlandi'), ('cancelled', 'Bekor'), ('no_show', 'Kelmadi')], default='booked')),
            ('source', models.CharField(max_length=20, default='registrar')),
            ('queue_number', models.PositiveIntegerField(null=True, blank=True)),
            ('booked_at', models.DateTimeField(default=timezone.now)),
            ('confirmed_at', models.DateTimeField(null=True, blank=True)),
            ('arrived_at', models.DateTimeField(null=True, blank=True)),
            ('started_at', models.DateTimeField(null=True, blank=True)),
            ('completed_at', models.DateTimeField(null=True, blank=True)),
            ('cancelled_at', models.DateTimeField(null=True, blank=True)),
            ('no_show_at', models.DateTimeField(null=True, blank=True)),
            ('cancelled_by', models.CharField(max_length=20, blank=True)),
            ('cancel_reason', models.CharField(max_length=200, blank=True)),
            ('reminder_response', models.CharField(max_length=20, default='none')),
            ('predicted_wait_min', models.PositiveSmallIntegerField(null=True, blank=True)),
            ('rescheduled_from', models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT)),
            ('note', models.CharField(max_length=300, blank=True))
        ], options={'indexes': [models.Index(fields=['doctor', 'start_at'], name='cq_doctor_start_idx'), models.Index(fields=['clinic', 'status', 'start_at'], name='cq_clinic_status_idx'), models.Index(fields=['patient', 'start_at'], name='cq_patient_start_idx')], 'constraints': [models.CheckConstraint(condition=Q(end_at__gt=F('start_at')), name='appointment_positive_range'), ExclusionConstraint(name='no_overlapping_active_appointments', expressions=[('doctor', RangeOperators.EQUAL), (Func(F('start_at'), F('end_at'), function='TSTZRANGE', output_field=DateTimeRangeField()), RangeOperators.OVERLAPS)], condition=~Q(status__in=['cancelled', 'no_show'])), models.UniqueConstraint(fields=['doctor'], condition=Q(status='in_progress'), name='one_active_consultation')]}),
        migrations.CreateModel(name='AppointmentStatusLog', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('appointment', models.ForeignKey('core.appointment', on_delete=models.CASCADE, related_name='history')),
            ('from_status', models.CharField(max_length=20, blank=True)),
            ('to_status', models.CharField(max_length=20)),
            ('changed_at', models.DateTimeField(default=timezone.now)),
            ('changed_by', models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)),
            ('actor_type', models.CharField(max_length=20))
        ], options={}),
        migrations.CreateModel(name='Reminder', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('appointment', models.ForeignKey('core.appointment', on_delete=models.CASCADE)),
            ('kind', models.CharField(max_length=20, default='24h')),
            ('scheduled_for', models.DateTimeField()),
            ('sent_at', models.DateTimeField(null=True, blank=True)),
            ('status', models.CharField(max_length=20, default='pending')),
            ('attempts', models.PositiveSmallIntegerField(default=0)),
            ('telegram_message_id', models.BigIntegerField(null=True, blank=True))
        ], options={'constraints': [models.UniqueConstraint(fields=['appointment', 'kind'], name='unique_reminder_kind')]}),
        migrations.CreateModel(name='Feedback', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('appointment', models.OneToOneField('core.appointment', on_delete=models.CASCADE)),
            ('rating', models.PositiveSmallIntegerField()),
            ('comment', models.CharField(max_length=500, blank=True))
        ], options={'constraints': [models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name='rating_1_to_5')]}),
    ]
