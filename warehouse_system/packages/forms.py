# packages/forms.py
from django import forms
from .models import Package
import re

class CreatePackage(forms.ModelForm):
    
    class Meta:
        model = Package
        fields = ['name', 'description', 'quantity', 'stock_limit', 'location', 'weight', 'length', 'width', 'height']
        labels = {
            'quantity': 'In Stock Quantity', 
            'stock_limit': 'Minimum inventory',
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