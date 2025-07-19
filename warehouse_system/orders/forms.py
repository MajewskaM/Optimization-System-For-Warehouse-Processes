from django import forms
from . import models
import datetime
from django.core.exceptions import ValidationError
from time import timezone

class CreateOrder(forms.ModelForm):
    due_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'min': datetime.date.today().isoformat()}), required=True)

    class Meta:
        model = models.Order
        fields = ['company', 'due_date', 'notes']
    
    def clean_order_date(self):
        date = self.cleaned_data['due_date']
        # TODO: where to rise Validation Errors
        if date < datetime.date.today():
            raise ValidationError("Due date cannot be in the past.")
        return date

class OrderPackageForm(forms.ModelForm):
    quantity = forms.IntegerField(
        min_value=1,
        required=True,
        widget=forms.NumberInput(attrs={'min': '1', 'required': 'required'})
    )

    class Meta:
        model = models.OrderPackage
        fields = ['package', 'quantity']
        widgets = {
            'package': forms.Select(attrs={'class': 'select-package'}),
        }
    
    def clean_quantity(self):
        val = self.cleaned_data.get('quantity')
        if val is None or val <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        return val

OrderPackageFormSet = forms.inlineformset_factory(
    models.Order,
    models.OrderPackage,
    form=OrderPackageForm,
    fields=['package', 'quantity'],
    extra=1,
    can_delete=True,
)

class OrderStatusForm(forms.ModelForm):
    class Meta:
        model = models.Order
        fields = ['status']
