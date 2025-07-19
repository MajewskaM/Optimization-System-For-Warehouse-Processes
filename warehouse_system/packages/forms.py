# packages/forms.py
from django import forms
from .models import Package
import re

class CreatePackage(forms.ModelForm):
    
    class Meta:
        model = Package
<<<<<<< HEAD
        fields = ['name', 'description', 'quantity', 'location', 'weight', 'length', 'width', 'height']
        labels = {
            'quantity': 'In Stock Quantity', 
            'weight' : 'Weight of single item [kg]', 
            'location' : 'Warehouse Location:', # TODO: to be establshed
            'length': 'Length [cm]',
            'width': 'Width [cm]',
            'height': 'Height [cm]'
        }
        help_texts = {
            'location': 'Use warehouse format like A1, B2-4, etc.',
            # 'weight': 'Weight in kilograms.',
            # 'length': 'In cm.',
            # 'width': 'In cm.',
            # 'height': 'In cm.',
        }

    # clean funcitons used to validate the form
    # def clean(self):
    #     cleaned_data = super().clean()
    #     length = cleaned_data.get('length')
    #     width = cleaned_data.get('width')
    #     height = cleaned_data.get('height')

    #     for dim_name, dim_value in [('length', length), ('width', width), ('height', height)]:
    #         if dim_value is not None and dim_value <= 0:
    #             self.add_error(dim_name, "Dimension must be positive integer.")

    #     return cleaned_data
    
    # def clean_quantity(self):
    #     quantity = self.cleaned_data.get('quantity')
    #     if quantity < 0:
    #         raise forms.ValidationError("Quantity value must be greater/equal 0.")
    #     return quantity

    # def clean_weight(self):
    #     weight = self.cleaned_data.get('weight')
    #     if weight <= 0:
    #         raise forms.ValidationError("Weight must be greater than 0.")
    #     return weight

    # def clean_name(self):
    #     name = self.cleaned_data.get('name')
    #     if Package.objects.filter(name__iexact=name).exists():
    #         raise forms.ValidationError("Package with this name already exist. Provide unique name.")
    #     return name

    # def clean_location(self):
    #     location = self.cleaned_data.get('location')
    #     if location:
    #         if not re.match(r'^[A-Z]+\d+(-\d+)?$', location):
    #             raise forms.ValidationError("Location format is invalid. Use formats like A1, B5-12.")
    #     return location
=======
        fields = ['name', 'description', 'quantity', 'stock_limit', 'location', 'weight']
        labels = {
            'quantity': 'In Stock Quantity','stock_limit': 'Minimum inventory', 'weight' : 'Weight of single item', 'location' : 'Warehouse Location'
        }
>>>>>>> origin/devel
