from django.contrib import admin
from .models import Representation, Siege

@admin.register(Representation)
class RepresentationAdmin(admin.ModelAdmin):
    list_display = ('nom', 'date')

@admin.register(Siege)
class Siege(admin.ModelAdmin):
    list_display = ('representation', 'ligne', 'colonne', 'est_actif', 'numero_place', 'nom_client', 'prenom_client')
    list_filter = ('representation', 'est_actif')
