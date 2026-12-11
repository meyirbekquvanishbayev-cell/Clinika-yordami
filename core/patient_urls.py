from django.urls import path
from . import patient_views as v
urlpatterns=[
    path('',v.home,name='patient_home'),path('signup/',v.signup,name='patient_signup'),path('link/',v.link,name='patient_link'),path('language/',v.language,name='patient_language'),path('book/',v.book,name='patient_book'),path('addresses/',v.addresses,name='patient_addresses'),path('appointments/<int:pk>/move/',v.move,name='patient_move'),path('appointments/<int:pk>/action/',v.action,name='patient_action'),path('appointments/<int:pk>/qr/',v.qr,name='patient_qr'),path('appointments/<int:pk>/feedback/',v.feedback,name='patient_feedback'),
]
