from django.db import models
import uuid
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone

import re

class Package(models.Model):
    package_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    quantity = models.PositiveIntegerField(default=0)
    location = models.CharField(max_length=255)  # location in warehouse TODO: format to be validated!/ choose on a map?
    weight = models.FloatField(default=0)
    length = models.PositiveIntegerField()
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    stock_limit = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, default=None, null=True, related_name='created_packages')

    reserved_quantity = models.PositiveIntegerField(default=0)

    last_updated_at = models.DateTimeField(null=True, blank=True)
    last_updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='updated_packages')
    
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="deleted_packages")

    def __str__(self):
        return f"{self.name} (In Stock: {self.quantity})"
    
    def related_open_orders(self):
        return (
            self.orderpackage_set.select_related("order").filter(order__is_deleted=False, order__closed_at__isnull=True)
        )

    def stock_status(self):
        if self.quantity == 0:
            return "insufficient", "No item in stock"
        elif self.quantity < self.stock_limit:
            return "low", "Low stock"
        else:
            return "sufficient", "Stock available"

    # Funtion to display user-friendly validation messages of the package fields
    def clean(self):
        super().clean()
        for dim in [self.length, self.width, self.height]:
            if dim is not None and dim <= 0:
                if dim == self.length:
                    dim_name = 'length'
                if dim == self.width:
                    dim_name = 'width'
                if dim == self.height:
                    dim_name = 'height'
                raise ValidationError({dim_name: "Dimension must be positive integer."})
            
        if self.weight <= 0:
            raise ValidationError({'weight': "Weight must be greater than 0."})

        if self.quantity < 0:
            raise ValidationError({'quantity': "Quantity value must be greater/equal 0."})

        # TODO: to be established, validate location format (e.g., A1, B5-12, etc.) 
        if not re.match(r'^[A-Z]+\d+(-\d+)?$', self.location):
            raise ValidationError({'location': "Location format is invalid. Use formats like A1, B5-12."})

        # Ensure unique name
        if Package.objects.exclude(pk=self.pk).filter(name__iexact=self.name).exists():
            raise ValidationError({'name': "Package with this name already exist. Provide unique name."})
    
    # Ensure we call clean function each time we save package
    def save(self, *args, **kwargs):
        self.full_clean()
        user = kwargs.pop('user', None)
        if user:
            self.last_updated_by = user
            self.last_updated_at = timezone.now()
        super().save(*args, **kwargs)

    def delete(self, request_user=None,  hard_delete=False, using=None, keep_parents=False):

        if hard_delete:
            # Lazy import to avoid circular import
            from orders.models import Order
            
            # ensure that there all connected orders are also deleted from the db
            # this responds to external deletions (e.g. from admin panel or postgresql)
            # for system deletions: deletion ONLY happen if there are no linked orders
            orders = Order.objects.filter(packages=self)
            for order in orders:
                order.delete(hard_delete=True)
            super().delete(using=using, keep_parents=keep_parents)
        else:
            self.is_deleted = True
            self.deleted_at = timezone.now()
            self.deleted_by = request_user
            self.save(user=request_user)

    def restore(self, request_user):
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.save(user=request_user)

    @classmethod
    def deleted(cls):
        return cls.objects.filter(is_deleted=True)