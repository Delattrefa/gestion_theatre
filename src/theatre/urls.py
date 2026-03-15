from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('plan/<int:rep_id>/', views.plan_salle, name='plan_salle'),
    path('liste-reservations/', views.liste_reservations_view, name='liste_reservations'),
    path('export-pdf/<int:rep_id>/', views.export_pdf_reservation, name='export_pdf'),
    path('pointage/<int:rep_id>/', views.pointage_salle, name='pointage_salle'),
    path('ticket/<str:siege_ids>/', views.ticket_thermique, name='ticket_thermique'),
]