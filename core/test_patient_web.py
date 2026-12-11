from datetime import time,timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase,override_settings
from django.urls import reverse
from django.utils import timezone
from django.core.cache import cache
from .models import Clinic,Specialty,Doctor,Service,WorkSchedule,Patient,Appointment,WebPatientProfile,Feedback
from .services import get_free_slots,create_appointment,transition

class PatientWebTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='webdemo',password='Demo-test-152!')
        self.patient=Patient.objects.create(full_name='Demo A',phone='+998000000011',consent_given_at=timezone.now())
        WebPatientProfile.objects.create(user=self.user,patient=self.patient)
        self.clinic=Clinic.objects.create(name='Demo',address='Demo',phone='+998000000010')
        specialty=Specialty.objects.create(name_uz='Test',name_ru='Тест')
        self.doctor=Doctor.objects.create(clinic=self.clinic,specialty=specialty,full_name='Demo Doctor',room='1')
        self.service=Service.objects.create(clinic=self.clinic,name_uz='Test',name_ru='Тест',duration_min=30)
        self.doctor.services.add(self.service)
        self.day=timezone.localdate()+timedelta(days=2)
        WorkSchedule.objects.create(doctor=self.doctor,weekday=self.day.weekday(),start_time=time(9),end_time=time(14))
        self.client.force_login(self.user)
    def booking(self):
        return create_appointment(doctor=self.doctor,service=self.service,patient=self.patient,start_at=get_free_slots(self.doctor,self.day,self.service)[0],source='web')
    def test_booking_and_cancel(self):
        start=get_free_slots(self.doctor,self.day,self.service)[0]
        response=self.client.post(reverse('patient_book'),{'doctor':self.doctor.pk,'service':self.service.pk,'start_at':start.isoformat()})
        self.assertRedirects(response,reverse('patient_home'))
        a=Appointment.objects.get(patient=self.patient)
        self.assertEqual(a.source,'web')
        self.assertEqual(self.client.get(reverse('patient_qr',args=[a.pk]))['Content-Type'],'image/png')
        self.client.post(reverse('patient_action',args=[a.pk]),{'to':'cancelled'})
        a.refresh_from_db(); self.assertEqual(a.status,'cancelled')
    def test_other_patient_access_denied(self):
        p=Patient.objects.create(full_name='Other',phone='+998000000012')
        a=create_appointment(doctor=self.doctor,service=self.service,patient=p,start_at=get_free_slots(self.doctor,self.day,self.service)[0])
        for name in ('patient_qr','patient_move'):
            self.assertEqual(self.client.get(reverse(name,args=[a.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('patient_action',args=[a.pk]),{'to':'cancelled'}).status_code,404)
    def test_move(self):
        a=self.booking(); start=get_free_slots(self.doctor,self.day,self.service)[0]
        self.client.post(reverse('patient_move',args=[a.pk]),{'start_at':start.isoformat()})
        a.refresh_from_db(); self.assertEqual(a.status,'cancelled')
        self.assertTrue(Appointment.objects.filter(rescheduled_from=a,source='web').exists())
    def test_feedback(self):
        a=self.booking(); a=transition(a,'arrived');a=transition(a,'in_progress');a=transition(a,'completed')
        self.client.post(reverse('patient_feedback',args=[a.pk]),{'rating':5})
        self.assertEqual(Feedback.objects.get(appointment=a).rating,5)
    def test_link_required_when_bot_registers(self):
        self.patient.telegram_id=123456;self.patient.save()
        self.assertRedirects(self.client.get(reverse('patient_home')),reverse('patient_link'))
    @override_settings(TELEGRAM_BOT_TOKEN='test-token')
    @patch('core.patient_views.secrets.randbelow',return_value=123456)
    @patch('core.patient_views.httpx.post')
    def test_verified_link(self,send,random_code):
        cache.clear();send.return_value.is_success=True;send.return_value.json.return_value={'ok':True}
        self.patient.telegram_id=123456;self.patient.save()
        self.client.post(reverse('patient_link'),{'action':'send','phone':self.patient.phone})
        self.assertRedirects(self.client.post(reverse('patient_link'),{'action':'verify','code':'123456'}),reverse('patient_home'))
        self.assertEqual(WebPatientProfile.objects.get(user=self.user).verified_telegram_id,123456)
