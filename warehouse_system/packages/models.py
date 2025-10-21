from django.db import models
import uuid
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.conf import settings
from warehouse_utils.pallete_utils.pallete_packing import can_fit_on_pallet, Box

import re

class Package(models.Model):

    class Meta:
        unique_together = (
            "location_shelf_number",
            "location_position_package_number",
            "location_level",
        )
        permissions = [
            ("delete_package_soft", "Can delete (move package to bin)"),
            ("delete_package_permanently", "Can delete package permanently"),
            ("restore_package", "Can restore package"),
            ("can_upload_packages_csv", "Can upload orders in csv"),
        ]

    package_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    quantity = models.PositiveIntegerField(default=0)
    # these 3 location attributes when combined specify the exact location of the package within the warehouse 
    location_shelf_number = models.PositiveIntegerField()
    location_position_package_number = models.PositiveIntegerField()
    location_level = models.PositiveIntegerField()
    weight = models.FloatField(default=0)
    length = models.FloatField()
    width = models.FloatField()
    height = models.FloatField()
    stock_limit = models.PositiveIntegerField(default=0)
    fits_on_standard_pallet = models.BooleanField(default=True)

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
    
    # this will be used later when displaying the location in format
    @property
    def location(self):
        return f"{self.location_shelf_number:02}-{self.location_position_package_number:02}-{self.location_level:02}"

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

        # Validate warehouse location attributes
        if not (1 <= self.location_shelf_number <= settings.WAREHOUSE_MAX_SHELVES):
            raise ValidationError({'location_shelf_number': f"Shelf number must be between 1 and {settings.WAREHOUSE_MAX_SHELVES}"})
        if not (1 <= self.location_position_package_number <= settings.WAREHOUSE_MAX_POSITIONS*settings.WAREHOUSE_PACKAGES_PER_POSITION):
            raise ValidationError({'location_position_package_number': f"Position on shelf must be between 1 and {settings.WAREHOUSE_MAX_POSITIONS*settings.WAREHOUSE_PACKAGES_PER_POSITION}"})
        if not (settings.WAREHOUSE_LEVEL_HEIGHT <= self.location_level <= settings.WAREHOUSE_MAX_LEVELS) or self.location_level % settings.WAREHOUSE_LEVEL_HEIGHT != 0:
            raise ValidationError({'location_level': f"Level high must be multiplication of single level high in shelf {settings.WAREHOUSE_LEVEL_HEIGHT} and less than {settings.WAREHOUSE_MAX_LEVELS}"})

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
        pallet_dims = settings.PALLET_DIMS
        box = Box(self.length, self.width, self.height, self.weight)
        self.fits_on_standard_pallet = can_fit_on_pallet(pallet_dims, box)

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