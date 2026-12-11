from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


def base():
    return [('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)), ('updated_at', models.DateTimeField(auto_now=True))]


class Migration(migrations.Migration):
    dependencies = [('core', '0003_web_patient_profile'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='Pharmacy', fields=base()+[
            ('name', models.CharField(max_length=180)), ('address', models.CharField(max_length=300)), ('phone', models.CharField(blank=True, max_length=30)),
            ('latitude', models.DecimalField(decimal_places=6, max_digits=9)), ('longitude', models.DecimalField(decimal_places=6, max_digits=9)),
            ('is_active', models.BooleanField(default=True)), ('is_demo', models.BooleanField(default=True))]),
        migrations.AddConstraint(model_name='pharmacy', constraint=models.CheckConstraint(condition=models.Q(latitude__gte=-90, latitude__lte=90, longitude__gte=-180, longitude__lte=180), name='pharmacy_valid_coordinates')),
        migrations.CreateModel(name='Medicine', fields=base()+[
            ('name', models.CharField(max_length=180)), ('public_catalog', models.BooleanField(default=False, help_text='Only reviewed low-risk nonprescription products; never controlled or prescription medicines.')), ('is_demo', models.BooleanField(default=True))]),
        migrations.CreateModel(name='PharmacyStock', fields=base()+[
            ('quantity', models.PositiveIntegerField(default=0)), ('checked_at', models.DateTimeField(default=django.utils.timezone.now)),
            ('medicine', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='stocks', to='core.medicine')),
            ('pharmacy', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='stocks', to='core.pharmacy'))]),
        migrations.AddConstraint(model_name='pharmacystock', constraint=models.UniqueConstraint(fields=['pharmacy','medicine'], name='unique_pharmacy_medicine')),
        migrations.CreateModel(name='Prescription', fields=base()+[
            ('instructions', models.TextField(blank=True, max_length=1000, help_text='Only instructions entered by the treating clinician; no automated prescribing.')),
            ('revoked_at', models.DateTimeField(blank=True, null=True)),
            ('appointment', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='prescriptions', to='core.appointment')),
            ('medicine', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.medicine')),
            ('issued_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL))]),
    ]
