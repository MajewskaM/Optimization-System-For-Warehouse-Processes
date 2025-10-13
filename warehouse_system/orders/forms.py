from . import models
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.timezone import is_naive
from django.contrib.auth.models import User
from django.forms import inlineformset_factory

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
        
        due_date = self.initial.get('due_date') or getattr(self.instance, 'due_date', None)

        if due_date and isinstance(due_date, timezone.datetime):
            due_date = due_date.date()

        self.hide_confirm = False
        self.fields['confirm_past_due'].required = True
        if due_date and due_date >= timezone.now().date():
            self.hide_confirm = True
            self.fields['confirm_past_due'].required = False

    # add validation for form, check the confirmation to save order with due_date in past
    def clean(self):
        cleaned_data = super().clean()
        due_date = cleaned_data.get('due_date')
        confirm = cleaned_data.get('confirm_past_due')

        if due_date and isinstance(due_date, timezone.datetime):
            due_date = due_date.date()

        if not confirm and due_date and due_date < timezone.now().date():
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
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Show only packages that are not soft-deleted
        self.fields['package'].queryset = models.Package.objects.filter(is_deleted=False)
        
    def clean_quantity(self):
        val = self.cleaned_data.get('quantity')
        if val is None or val <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        return val
    
# Shows 1 extra blank form only when creating a new order
def get_order_package_formset(instance=None, extra=1):
    if instance != None:
        extra = 1 if instance.orderpackage_set.count() == 0 else 0

    return forms.inlineformset_factory(
        models.Order,
        models.OrderPackage,
        form=OrderPackageForm,
        fields=['package', 'quantity'],
        extra=extra,
        can_delete=True
    )

class OrderStatusForm(forms.ModelForm):
    class Meta:
        model = models.Order
        fields = ['status']

class AssignUserForm(forms.Form):
    user = forms.ModelChoiceField(
        queryset=User.objects.all(),
        required=True,
        label="Assign to user",
        widget=forms.Select(attrs={'class': 'form-control'})
    )