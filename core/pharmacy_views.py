from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .access import role, scoped
from .models import Appointment, Medicine, Prescription, Pharmacy, PharmacyStock
from .patient_views import patient_page, patient_required
from .pharmacy_services import directory, stock_search, pharmacy_data, stock_data, prescriptions_for, prescription_data


@patient_required
def patient_prescriptions(request):
    return patient_page(request, 'prescriptions', records=[prescription_data(p) for p in prescriptions_for(request.patient)])


@patient_required
def patient_pharmacies(request):
    q=request.GET.get('q','').strip()[:100]
    stocks=[stock_data(s) for s in stock_search(q)[:100]]
    rows=[pharmacy_data(p) for p in directory()[:250]]
    by_id={p['id']:p for p in rows}
    by_id.update({s['pharmacy']['id']:s['pharmacy'] for s in stocks})
    rows=list(by_id.values())
    return patient_page(request, 'pharmacies', pharmacies=rows, stocks=stocks, q=q)


class PrescriptionForm(forms.Form):
    medicine=forms.ModelChoiceField(queryset=Medicine.objects.none(), label='Retseptdagi vosita')
    instructions=forms.CharField(required=False,max_length=1000,widget=forms.Textarea(attrs={'rows':4}),label='Shifokor ko‘rsatmasi')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['medicine'].queryset=Medicine.objects.order_by('name')


def doctor_appointment(request, pk):
    if role(request.user)!='doctor': return None
    return get_object_or_404(scoped(request.user,Appointment).select_related('patient','doctor'),pk=pk)


@login_required
def doctor_prescriptions(request,pk):
    a=doctor_appointment(request,pk)
    if a is None: return HttpResponseForbidden()
    form=PrescriptionForm(request.POST if request.method=='POST' else None)
    if request.method=='POST':
        if form.is_valid():
            with transaction.atomic():
                a=Appointment.objects.select_for_update().get(pk=a.pk)
                if a.status not in {'in_progress','completed'}:
                    form.add_error(None,'Retsept faqat boshlangan yoki yakunlangan qabulga yoziladi.')
                else:
                    Prescription.objects.create(appointment=a,issued_by=request.user,**form.cleaned_data)
                    messages.success(request,'Retsept saqlandi. Bemor uni kabinetida va botda ko‘ra oladi.')
                    return redirect('doctor_prescriptions',pk=pk)
    response=render(request,'core/prescriptions.html',{'r':'doctor','a':a,'form':form,'records':a.prescriptions.select_related('medicine').order_by('-created_at')})
    response['Cache-Control']='no-store'
    return response


@login_required
@require_POST
def revoke_prescription(request,pk):
    if role(request.user)!='doctor': return HttpResponseForbidden()
    with transaction.atomic():
        record=get_object_or_404(Prescription.objects.select_for_update(of=('self',)).filter(appointment__in=scoped(request.user,Appointment)),pk=pk)
        if record.revoked_at is None:
            record.revoked_at=timezone.now(); record.save(update_fields=['revoked_at','updated_at'])
    return redirect('doctor_prescriptions',pk=record.appointment_id)
