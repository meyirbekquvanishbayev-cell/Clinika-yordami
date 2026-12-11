from datetime import time,timedelta
from django.test import TestCase
from django.utils import timezone
from .models import Clinic,Specialty,Doctor,Service,WorkSchedule,Patient,Appointment
from .services import get_free_slots,create_appointment,transition,reschedule,Conflict
class QueueTests(TestCase):
    def setUp(self):
        c=Clinic.objects.create(name='Test',address='Test',phone='+998000000000')
        s=Specialty.objects.create(name_uz='Test',name_ru='Test')
        self.service=Service.objects.create(clinic=c,name_uz='Test',name_ru='Test',duration_min=30)
        self.doctor=Doctor.objects.create(clinic=c,specialty=s,full_name='Demo',room='1');self.doctor.services.add(self.service)
        self.day=timezone.localdate()+timedelta(days=1)
        self.schedule=WorkSchedule.objects.create(doctor=self.doctor,weekday=self.day.weekday(),start_time=time(9),end_time=time(14))
        self.patient=Patient.objects.create(full_name='Demo A',phone='+998000000001')
        self.other=Patient.objects.create(full_name='Demo B',phone='+998000000002')
    def slots(self): return get_free_slots(self.doctor,self.day,self.service)
    def make(self,start=None): return create_appointment(doctor=self.doctor,service=self.service,patient=self.patient,start_at=start or self.slots()[0])
    def test_empty_day(self): self.assertEqual(len(self.slots()),10)
    def test_break(self):
        self.schedule.break_start=time(12);self.schedule.break_end=time(13);self.schedule.save();self.assertEqual(len(self.slots()),8)
    def test_double_booking(self):
        start=self.slots()[0];self.make(start)
        self.assertNotIn(start,self.slots())
        with self.assertRaises(Conflict): create_appointment(doctor=self.doctor,service=self.service,patient=self.other,start_at=start)
    def test_state_machine(self):
        a=self.make();a=transition(a,'arrived');a=transition(a,'in_progress');a=transition(a,'completed');self.assertEqual(a.history.count(),4)
        with self.assertRaises(Conflict): transition(a,'cancelled')
    def test_cancel_releases_slot(self):
        start=self.slots()[0];a=self.make(start);transition(a,'cancelled');self.assertIn(start,self.slots())
    def test_atomic_reschedule(self):
        a=self.make();b=create_appointment(doctor=self.doctor,service=self.service,patient=self.other,start_at=self.slots()[0]);
        with self.assertRaises(Conflict): reschedule(a,b.start_at)
        a.refresh_from_db();self.assertEqual(a.status,Appointment.Status.BOOKED)
