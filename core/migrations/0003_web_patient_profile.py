from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[('core','0002_initial_models'),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name='WebPatientProfile',fields=[
        ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
        ('created_at',models.DateTimeField(auto_now_add=True)),('updated_at',models.DateTimeField(auto_now=True)),
        ('verified_telegram_id',models.BigIntegerField(blank=True,null=True)),
        ('patient',models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name='web_profile',to='core.patient')),
        ('user',models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name='web_patient',to=settings.AUTH_USER_MODEL)),
    ])]
