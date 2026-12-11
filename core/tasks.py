from datetime import timedelta
from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone
import httpx
from .models import Appointment,Reminder
from .services import transition,Conflict
@shared_task
def mark_no_shows():
    for a in Appointment.objects.filter(status__in=['booked','confirmed'],start_at__lt=timezone.now()).select_related('clinic'):
        if timezone.now()>=a.start_at+timedelta(minutes=a.clinic.no_show_grace_min):
            try: transition(a,'no_show',actor_type='system')
            except Conflict: continue
@shared_task
def send_due_reminders():
    if not settings.TELEGRAM_BOT_TOKEN: return
    if not 8<=timezone.localtime().hour<22: return
    for pk in Reminder.objects.filter(status='pending',scheduled_for__lte=timezone.now()).values_list('pk',flat=True)[:100]:
        with transaction.atomic():
            r=Reminder.objects.select_for_update().select_related('appointment__patient','appointment__doctor').get(pk=pk)
            if r.status!='pending': continue
            a=r.appointment; p=a.patient
            if not p.telegram_id or (r.kind=='feedback' and a.status!='completed') or (r.kind!='feedback' and a.status not in ['booked','confirmed']):
                r.status='cancelled';r.save();continue
            ru=p.language=='ru'; when=timezone.localtime(a.start_at).strftime('%d.%m %H:%M')
            if r.kind=='feedback':
                text='Оцените приём от 1 до 5' if ru else 'Qabulni 1 dan 5 gacha baholang'; buttons=[[{'text':str(i),'callback_data':f'rate:{a.pk}:{i}'} for i in range(1,6)]]
            else:
                if a.start_at<=timezone.now(): r.status='cancelled';r.save();continue
                text=('Напоминание: ' if ru else 'Qabul eslatmasi: ')+f'{when} — {a.doctor.full_name}'
                buttons=[[{'text':'Приду' if ru else 'Kelaman','callback_data':f'action:{a.pk}:confirmed'},{'text':'Перенос' if ru else 'Ko‘chirish','callback_data':f'move:{a.pk}:{a.doctor_id}:{a.service_id}'},{'text':'Отмена' if ru else 'Bekor','callback_data':f'askcancel:{a.pk}'}]]
            r.attempts+=1
            try:
                response=httpx.post(f'https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage',json={'chat_id':p.telegram_id,'text':text,'reply_markup':{'inline_keyboard':buttons}},timeout=10)
                result=response.json()
                if result.get('ok'): r.status='sent';r.sent_at=timezone.now();r.telegram_message_id=result['result']['message_id']
                elif r.attempts>=3:r.status='failed'
            except (httpx.HTTPError,ValueError):
                if r.attempts>=3:r.status='failed'
            r.save()
