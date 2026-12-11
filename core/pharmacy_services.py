from datetime import timedelta
from django.utils import timezone
from django.db.models import Q
from .models import Pharmacy, PharmacyStock, Prescription, Medicine

FRESH_HOURS = 2


def directory():
    return Pharmacy.objects.filter(is_active=True).order_by('name')


def stock_search(query):
    if not query.strip(): return PharmacyStock.objects.none()
    return (PharmacyStock.objects.filter(pharmacy__is_active=True, medicine__public_catalog=True,
        medicine__name__icontains=query.strip()[:100]).filter(
        Q(pharmacy__is_demo=True, medicine__is_demo=True) | Q(pharmacy__is_demo=False, medicine__is_demo=False))
        .select_related('pharmacy', 'medicine').order_by('medicine__name','pharmacy__name'))


def stock_status(stock, now=None):
    now = now or timezone.now()
    if stock.checked_at > now or now-stock.checked_at >= timedelta(hours=FRESH_HOURS): return 'stale'
    return 'available' if stock.quantity > 0 else 'out'


def pharmacy_data(p):
    return {'id':p.pk,'name':p.name,'address':p.address,'phone':p.phone,'latitude':float(p.latitude),'longitude':float(p.longitude),'demo':p.is_demo}


def stock_data(s):
    status=stock_status(s)
    return {'pharmacy':pharmacy_data(s.pharmacy),'medicine':s.medicine.name,'status':status,
            'quantity':s.quantity if status!='stale' else None,'checked_at':timezone.localtime(s.checked_at).isoformat()}


def prescriptions_for(patient):
    return Prescription.objects.filter(appointment__patient=patient).select_related('appointment__doctor','appointment__clinic','medicine').order_by('-created_at')


def prescription_data(p):
    return {'id':p.pk,'medicine':p.medicine.name,'doctor':p.appointment.doctor.full_name,
            'clinic':p.appointment.clinic.name,'issued_at':timezone.localtime(p.created_at).isoformat(),
            'instructions':p.instructions if not p.revoked_at else '', 'revoked':bool(p.revoked_at),'demo':p.medicine.is_demo}
