from django.urls import path
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .api import API
from .pharmacy_services import directory, stock_search, pharmacy_data, stock_data, prescriptions_for, prescription_data


class PharmacyAPI(API):
    def get(self,request,**kwargs):
        kind,tid,patient=self.identity(request)
        if kind!='patient' or not patient or not patient.consent_given_at: raise PermissionDenied('Register and consent first')
        if self.operation=='prescriptions':
            payload=[prescription_data(p) for p in prescriptions_for(patient)[:100]]
        elif self.operation=='directory':
            payload=[pharmacy_data(p) for p in directory()[:100]]
        elif self.operation=='location':
            payload=pharmacy_data(get_object_or_404(directory(),pk=kwargs['pk']))
        else:
            payload=[stock_data(s) for s in stock_search(request.query_params.get('q',''))[:50]]
        response=Response(payload); response['Cache-Control']='no-store'; return response

    def post(self,request,**kwargs):
        return Response({'code':'method_not_allowed'},status=405)


urlpatterns=[path('patients/me/prescriptions/',PharmacyAPI.as_view(operation='prescriptions'),name='api-prescriptions'),
    path('pharmacies/',PharmacyAPI.as_view(operation='directory'),name='api-pharmacies'),
    path('pharmacies/<int:pk>/',PharmacyAPI.as_view(operation='location'),name='api-pharmacy-location'),
    path('pharmacy-stock/',PharmacyAPI.as_view(operation='stock'),name='api-pharmacy-stock')]
