from . import models
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

class CreateOrder(forms.ModelForm):
    due_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}), required=True)
    confirm_past_due = forms.BooleanField(
        required=False,
        label="I confirm I want to leave the due date in the past."
    )

    class Meta:
        model = models.Order
        fields = ['company', 'due_date', 'notes']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Add custom visibility flag instead of removing field
        due_date = self.initial.get('due_date') or self.instance.due_date
        self.hide_confirm = False
        if due_date and due_date >= timezone.now().date():
            self.hide_confirm = True

    # add validation for form, check the confirmation to save order with due_date in past
    def clean(self):
        cleaned_data = super().clean()
        due_date = cleaned_data.get('due_date')
        confirm = cleaned_data.get('confirm_past_due')

        if due_date and due_date < timezone.now().date() and not confirm:
            self.add_error('confirm_past_due', "You must confirm that the due date is in the past.")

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
    extra=0,
    can_delete=True,
)

class OrderStatusForm(forms.ModelForm):
    class Meta:
        model = models.Order
        fields = ['status']
