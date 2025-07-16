# packages/forms.py
from django import forms
from .models import Package

class CreatePackage(forms.ModelForm):
    
    class Meta:
        model = Package
        fields = ['name', 'description', 'quantity', 'stock_limit', 'location', 'weight']
        labels = {
            'quantity': 'In Stock Quantity','stock_limit': 'Minimum inventory', 'weight' : 'Weight of single item', 'location' : 'Warehouse Location'
        }