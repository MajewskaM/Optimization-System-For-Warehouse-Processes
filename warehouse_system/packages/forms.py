# packages/forms.py
from django import forms
from .models import Package
import re
from django.conf import settings

class CreatePackage(forms.ModelForm):
    
    class Meta:
        model = Package
        fields = ['name', 'description', 'quantity', 'stock_limit', 'location_shelf_number', 'location_position_number', 'location_level', 'weight', 'length', 'width', 'height']
        labels = {
            'quantity': 'In Stock Quantity', 
            'stock_limit': 'Minimum inventory',
            'weight' : 'Weight of single item [kg]', 
            'location_shelf_number' : f"Shelf number in warehouse [01-{settings.WAREHOUSE_MAX_SHELVES:02}]",
            'location_position_number' : f"Position on shelf number in warehouse [01-{settings.WAREHOUSE_MAX_POSITIONS:02}]",
            'location_level' : f"Level on shelf in warehouse [100-{settings.WAREHOUSE_MAX_LEVELS}]",
            'length': 'Length [cm]',
            'width': 'Width [cm]',
            'height': 'Height [cm]'
        }