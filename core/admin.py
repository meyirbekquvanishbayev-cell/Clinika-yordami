from django.contrib import admin
from .models import *
# Django admin is restricted to superusers; appointment writes use the service layer.
class SuperOnlyAdmin(admin.ModelAdmin):
    def has_module_permission(self,request): return request.user.is_superuser
    def has_view_permission(self,request,obj=None): return request.user.is_superuser
    def has_add_permission(self,request): return request.user.is_superuser
    def has_change_permission(self,request,obj=None): return request.user.is_superuser
    def has_delete_permission(self,request,obj=None): return False
class ReadOnlyAdmin(SuperOnlyAdmin):
    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False
class AppointmentAdmin(ReadOnlyAdmin):
    list_display=('doctor','start_at','status','clinic'); list_filter=('clinic','status'); search_fields=('doctor__full_name','patient__full_name')
for model in [Clinic,StaffProfile,Specialty,Service,Doctor,WorkSchedule,ScheduleException]: admin.site.register(model,SuperOnlyAdmin)
for model in [Patient,AppointmentStatusLog,Reminder,Feedback]: admin.site.register(model,ReadOnlyAdmin)
admin.site.register(Appointment,AppointmentAdmin)

@admin.register(Pharmacy)
class PharmacyAdmin(SuperOnlyAdmin):
    list_display=('name','address','is_active','is_demo')
    list_filter=('is_active','is_demo')
    search_fields=('name','address')

@admin.register(Medicine)
class MedicineAdmin(SuperOnlyAdmin):
    list_display=('name','public_catalog','is_demo')
    list_filter=('public_catalog','is_demo')
    search_fields=('name',)

@admin.register(PharmacyStock)
class PharmacyStockAdmin(SuperOnlyAdmin):
    list_display=('pharmacy','medicine','quantity','checked_at')
    list_filter=('pharmacy','medicine')
    search_fields=('pharmacy__name','medicine__name')
    readonly_fields=('checked_at',)
    def save_model(self,request,obj,form,change):
        from django.utils import timezone
        obj.checked_at=timezone.now()
        super().save_model(request,obj,form,change)

# Prescription contents are not editable through the generic admin.
