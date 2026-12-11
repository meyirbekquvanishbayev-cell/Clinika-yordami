from datetime import time
from django.core.management.base import BaseCommand
from core.models import Clinic,Specialty,Doctor,Service,WorkSchedule
class Command(BaseCommand):
    help='Create demo clinic, doctors and schedules (no real patient data)'
    def handle(self,*args,**kwargs):
        c,_=Clinic.objects.get_or_create(name='ClinicQueue Demo',defaults={'address':'Demo manzil','phone':'+998000000000'})
        spec,_=Specialty.objects.get_or_create(name_uz='Umumiy amaliyot',defaults={'name_ru':'Общая практика'})
        services=[]
        for uz,ru,duration in [('Konsultatsiya','Консультация',30),('Tekshiruv','Осмотр',20),('Stomatologiya','Стоматология',30),('UZI','УЗИ',30),('Profilaktika','Профилактика',20)]:
            s,_=Service.objects.get_or_create(clinic=c,name_uz=uz,defaults={'name_ru':ru,'duration_min':duration,'price':50000});services.append(s)
        for i in range(1,4):
            d,_=Doctor.objects.get_or_create(clinic=c,full_name=f'Demo shifokor {i}',defaults={'specialty':spec,'room':str(i)})
            d.services.set(services)
            for weekday in range(7): WorkSchedule.objects.get_or_create(doctor=d,weekday=weekday,defaults={'start_time':time(9),'end_time':time(18),'break_start':time(13),'break_end':time(14)})
        self.stdout.write(self.style.SUCCESS(f'Demo yaratildi. BOT_CLINIC_ID={c.pk}'))
