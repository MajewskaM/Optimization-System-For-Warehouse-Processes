# packages/forms.py
from django import forms
from .models import Package
import re
from django.conf import settings

class CreatePackage(forms.ModelForm):
    
    class Meta:
        model = Package
        fields = ['name', 'description', 'quantity', 'stock_limit', 'location_shelf_number', 'location_position_package_number', 'location_level', 'weight', 'length', 'width', 'height']
        labels = {
            'quantity': 'In Stock Quantity', 
            'stock_limit': 'Minimum inventory',
            'weight' : 'Weight of single item [kg]', 
            'location_shelf_number' : f"Shelf number in warehouse [01-{settings.WAREHOUSE_MAX_SHELVES:02}]",
            'location_position_package_number' : f"Position of package on shelf in warehouse [01-{(settings.WAREHOUSE_MAX_POSITIONS*settings.WAREHOUSE_PACKAGES_PER_POSITION):02}]",
            'location_level' : f"Level on shelf in warehouse [100-{settings.WAREHOUSE_MAX_LEVELS}]",
            'length': 'Length [cm]',
            'width': 'Width [cm]',
            'height': 'Height [cm]'
        }