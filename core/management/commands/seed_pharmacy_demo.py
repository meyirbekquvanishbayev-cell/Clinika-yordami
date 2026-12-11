from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from core.models import Pharmacy, Medicine, PharmacyStock


class Command(BaseCommand):
    help='Create fictional pharmacies and nonmedical product inventory for local demonstration.'

    @transaction.atomic
    def handle(self,*args,**options):
        item,_=Medicine.objects.get_or_create(name='Demo mahsulot A',is_demo=True,defaults={'public_catalog':True})
        Medicine.objects.get_or_create(name='Demo retsept yozuvi',is_demo=True,defaults={'public_catalog':False})
        for n,lat,lon,qty in [('A','41.310000','69.270000',12),('B','41.320000','69.290000',0),('C','41.330000','69.260000',5)]:
            p,_=Pharmacy.objects.get_or_create(name=f'DEMO dorixona {n}',is_demo=True,defaults={'address':f'Shartli demo nuqta {n}; haqiqiy dorixona emas','latitude':lat,'longitude':lon})
            PharmacyStock.objects.update_or_create(pharmacy=p,medicine=item,defaults={'quantity':qty,'checked_at':timezone.now()})
        self.stdout.write(self.style.SUCCESS('3 ta shartli dorixona va demo qoldiqlari yaratildi.'))
