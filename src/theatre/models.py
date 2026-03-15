from django.db import models

class Representation(models.Model):
    """Modèle pour une date de spectacle."""
    nom = models.CharField(max_length=200, verbose_name="Nom du spectacle")
    date = models.DateTimeField(verbose_name="Date et Heure")
    # Ajout du prix par place
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, null=True, verbose_name="Prix par place (€)")
    def __str__(self):
        return f"{self.nom} ({self.date.strftime('%d/%m/%Y %H:%M')})"

class Siege(models.Model):
    """Modèle pour chaque place (12x14) par représentation."""
    representation = models.ForeignKey(Representation, on_delete=models.CASCADE, related_name="sieges")
    ligne = models.IntegerField()
    colonne = models.IntegerField()

    # État de la place
    est_actif = models.BooleanField(default=False)
    numero_place = models.IntegerField(null=True, blank=True) # Incrémenté lors de la config

    # Réservation
    nom_client = models.CharField(max_length=100, blank=True, null=True)
    prenom_client = models.CharField(max_length=100, blank=True, null=True)

    # Gestion des présence
    est_paye = models.BooleanField(default=False)
    est_present = models.BooleanField(default=False)

    class Meta:
        unique_together = ('representation', 'ligne', 'colonne')
        ordering = ['ligne', 'colonne']

