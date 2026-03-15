from django import forms
from .models import Representation

class RepresentationForm(forms.ModelForm):
    class Meta:
        model = Representation
        fields = ['nom', 'date']
        widgets = {
            'date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom du spectacle'}),
        }