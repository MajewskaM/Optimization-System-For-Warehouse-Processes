from django.db import models
import uuid
from django.contrib.auth.models import User

class Package(models.Model):
    package_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    quantity = models.PositiveIntegerField(default=0)
    location = models.CharField(max_length=255)  # location in warehouse, 
    weight = models.FloatField(help_text="Weight in kg", default=0)
    # TODO: format of data (kg, location, dimensions) to be definied later, adding help text for users
    # TODO: dimensions = models.CharField(max_length=100, help_text="e.g., 30x20x15 cm (x,y,z)", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, default=None, null=True)

    def __str__(self):
        return f"#{self.package_id} - {self.name} (In Stock: {self.quantity})"