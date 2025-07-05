from django import forms
from . import models
import datetime
from django.core.exceptions import ValidationError
from time import timezone

class CreateOrder(forms.ModelForm):
    due_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}), required=True)

    class Meta:
        model = models.Order
        fields = ['company', 'due_date', 'notes']
    
    def clean_order_date(self):
        date = self.cleaned_data['order_date']
        # TODO: where to rise Validation Errors
        if date < datetime.date.today():
            raise ValidationError("Order date cannot be in the past.")
        return date

OrderPackageFormSet = forms.inlineformset_factory(
    models.Order, models.OrderPackage,
    fields=['package', 'quantity'],
    # form=forms.OrderPackageForm,
    extra=1,
    can_delete=True,
)

class OrderStatusForm(forms.ModelForm):
    class Meta:
        model = models.Order
        fields = ['status']
