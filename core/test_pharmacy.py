from datetime import timedelta
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from .models import Clinic, Specialty, Service, Doctor, StaffProfile, Patient, Appointment, Prescription, Medicine, Pharmacy, PharmacyStock, WebPatientProfile
from .pharmacy_services import stock_search,stock_data


@override_settings(BOT_SERVICE_TOKEN='test-bot-secret',SECURE_SSL_REDIRECT=False)
class PharmacyTests(TestCase):
    def setUp(self):
        U=get_user_model()
        c=Clinic.objects.create(name='Demo',address='Demo',phone='+10000000000')
        self.doctor=U.objects.create_user('doctor',password='test-password')
        StaffProfile.objects.create(user=self.doctor,clinic=c,role='doctor')
        sp=Specialty.objects.create(name_uz='Demo',name_ru='Демо')
        d=Doctor.objects.create(clinic=c,user=self.doctor,full_name='Demo Doctor',specialty=sp,room='1')
        s=Service.objects.create(clinic=c,name_uz='Demo',name_ru='Демо',duration_min=30)
        self.p=Patient.objects.create(full_name='Demo Patient',phone='+10000000001',telegram_id=101,consent_given_at=timezone.now())
        self.other=Patient.objects.create(full_name='Other',phone='+10000000002',telegram_id=102,consent_given_at=timezone.now())
        self.u=U.objects.create_user('patient',password='test-password')
        WebPatientProfile.objects.create(user=self.u,patient=self.p,verified_telegram_id=101)
        now=timezone.now()
        self.a=Appointment.objects.create(clinic=c,patient=self.p,doctor=d,service=s,start_at=now,end_at=now+timedelta(minutes=30),status='completed')
        self.public=Medicine.objects.create(name='Demo item public',public_catalog=True)
        self.private=Medicine.objects.create(name='Demo item private',public_catalog=False)
        self.ph=Pharmacy.objects.create(name='Demo',address='Demo',latitude=41,longitude=69)
        self.stock=PharmacyStock.objects.create(pharmacy=self.ph,medicine=self.public,quantity=7)
        PharmacyStock.objects.create(pharmacy=self.ph,medicine=self.private,quantity=15)
        self.rx=Prescription.objects.create(appointment=self.a,medicine=self.private,issued_by=self.doctor,instructions='Demo record')

    def bot_get(self,url,tid=101):
        return self.client.get(url,HTTP_X_BOT_TOKEN='test-bot-secret',HTTP_X_TELEGRAM_USER_ID=str(tid))

    def test_stock_scope_and_freshness(self):
        self.assertEqual(list(stock_search('Demo item')),[self.stock])
        self.assertEqual(stock_data(self.stock)['quantity'],7)
        self.stock.checked_at=timezone.now()-timedelta(hours=3)
        self.assertIsNone(stock_data(self.stock)['quantity'])
        self.assertEqual(stock_data(self.stock)['status'],'stale')

    def test_bot_prescription_ownership(self):
        url=reverse('api-prescriptions')
        self.assertEqual(self.bot_get(url).json()[0]['id'],self.rx.id)
        self.assertEqual(self.bot_get(url,102).json(),[])
        self.assertIn(self.client.get(url).status_code,(401,403))

    def test_patient_cannot_write(self):
        self.client.force_login(self.u)
        self.assertEqual(self.client.post(reverse('doctor_prescriptions',args=[self.a.pk]),{'medicine':self.public.pk}).status_code,403)
        self.assertContains(self.client.get(reverse('patient_prescriptions')),'Demo record')

    def test_doctor_write_and_revoke(self):
        self.client.force_login(self.doctor)
        response=self.client.post(reverse('doctor_prescriptions',args=[self.a.pk]),{'medicine':self.public.pk,'instructions':'Demo only'})
        self.assertEqual(response.status_code,302)
        self.assertTrue(Prescription.objects.filter(appointment=self.a,medicine=self.public).exists())
        self.client.post(reverse('revoke_prescription',args=[self.rx.pk]))
        self.rx.refresh_from_db()
        self.assertIsNotNone(self.rx.revoked_at)

    def test_api_hides_private_stock(self):
        data=self.bot_get(reverse('api-pharmacy-stock')+'?q=Demo%20item').json()
        self.assertEqual(len(data),1)
        self.assertEqual(data[0]['medicine'],self.public.name)
