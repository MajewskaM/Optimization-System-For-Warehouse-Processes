from django import forms
from . import models

class CreateOrder(forms.ModelForm):
    due_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}), required=True)
    # packages = forms.ModelMultipleChoiceField(
    #     queryset=models.Package.objects.all(),
    #     widget=forms.CheckboxSelectMultiple,
    #     required=False
    # )

    class Meta:
        model = models.Order
        fields = ['company', 'due_date', 'status', 'notes']

OrderPackageFormSet = forms.inlineformset_factory(
    models.Order, models.OrderPackage,
    fields=['package', 'quantity'],
    extra=5, # TODO: change as many as possible
    can_delete=True
)