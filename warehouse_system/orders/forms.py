from django import forms
from . import models

class CreateOrder(forms.ModelForm):
    due_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}), required=True)
    class Meta:
        model = models.Order
        fields = ['company', 'due_date', 'status', 'notes']