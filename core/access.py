from django.core.exceptions import PermissionDenied
from .models import Appointment,Clinic,Doctor,Service
from rest_framework.exceptions import PermissionDenied as ApiDenied

def role(user):
    if user.is_superuser: return 'super'
    return getattr(getattr(user,'staff',None),'role',None)
def scoped(user,model):
    qs=model.objects.all(); r=role(user)
    if r=='super': return qs
    if not r: return qs.none()
    if model is Clinic: return qs.filter(pk=user.staff.clinic_id)
    qs=qs.filter(clinic_id=user.staff.clinic_id)
    if r=='doctor':
        if model is Appointment: qs=qs.filter(doctor__user=user)
        if model is Doctor: qs=qs.filter(user=user)
    return qs
def staff_required(user,allowed):
    if role(user) not in allowed: raise PermissionDenied

def allowed_transition(r,to):
    return to in ({'confirmed','arrived','cancelled','no_show'} if r in {'owner','registrar','super'} else {'in_progress','completed','no_show'} if r=='doctor' else {'confirmed','cancelled'} if r=='patient' else set())
