from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path,include
from core import views
from drf_spectacular.views import SpectacularAPIView,SpectacularSwaggerView
urlpatterns=[path('admin/',admin.site.urls),path('login/',auth.LoginView.as_view(template_name='core/login.html'),name='login'),path('logout/',auth.LogoutView.as_view(),name='logout'),path('',views.dashboard,name='dashboard'),path('booking/',views.booking,name='booking'),path('booking/slots/',views.slots,name='slots'),path('appointment/<int:pk>/change/',views.change,name='change'),path('checkin/',views.qr_checkin,name='checkin'),path('api/v1/',include('core.api')),path('api/schema/',SpectacularAPIView.as_view(),name='schema'),path('api/docs/',SpectacularSwaggerView.as_view(url_name='schema'))]
urlpatterns += [path('patient/',include('core.patient_urls'))]
from core import pharmacy_views
urlpatterns += [path('api/v1/',include('core.pharmacy_api')),
    path('patient/prescriptions/',pharmacy_views.patient_prescriptions,name='patient_prescriptions'),
    path('patient/pharmacies/',pharmacy_views.patient_pharmacies,name='patient_pharmacies'),
    path('appointment/<int:pk>/prescriptions/',pharmacy_views.doctor_prescriptions,name='doctor_prescriptions'),
    path('prescription/<int:pk>/revoke/',pharmacy_views.revoke_prescription,name='revoke_prescription')]
