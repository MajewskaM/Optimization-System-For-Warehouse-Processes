import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from packages.models import Package
from django.db import transaction

class Order(models.Model):
    ORDER_STATUS_CHOICES = [
        ('pending', 'Pending'), # can be processed by emplyee
        ('processing', 'Processing'), # employee is currently completing this order
        ('collected', 'Collected'), # all packages are on the pallets AND are placed in the right place, waiting for the delivery

        # those two means that order is indeed 'closed'
        ('completed', 'Completed'), # pallete taken by delivery track
        ('cancelled', 'Cancelled'), # not valid any more
    ]

    order_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.CharField(max_length=255, null=False, blank=False)
    due_date = models.DateField(null=False, blank=False, default=timezone.now)
    status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, default=None, null=True, related_name='created_orders')

    notes = models.TextField(blank=True, null=True)
    packages = models.ManyToManyField(Package, through='OrderPackage')

    # data used for statistics
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='closed_orders')

    collected_at = models.DateTimeField(null=True, blank=True)
    collected_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='collected_orders')

    def __str__(self):
        return f"Order #{self.order_id} for {self.company}"
    
    def items_stock_info(self):
        packages = self.orderpackage_set.select_related('package')
        total_items = packages.count()

        #TODO works only if order is not empty -> package included (but added info below that  null=True for package)
        
        sufficient_items = sum(
            1 for item in packages if (item.package.quantity - item.package.reserved_quantity) >= item.quantity
        )
        return {
            'total_items': total_items,
            'sufficient_items': sufficient_items,
            'can_be_completed': sufficient_items == total_items,
        }

    def cancel_collection(self):
        with transaction.atomic():
            for item in self.orderpackage_set.select_related('package'):
                if not item.is_collected:
                    package = item.package
                    package.reserved_quantity -= item.quantity
                    # TODO: double check if it can be reserved
                    # if package.reserved_quantity < 0:
                    #     package.reserved_quantity = 0
                    package.save()
                item.is_collected = False
                item.save()
            self.status = 'pending'
            self.save()

class OrderPackage(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    package = models.ForeignKey(Package, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    is_collected = models.BooleanField(default=False)
    
    def __str__(self):
        return f"{self.package.name} x {self.quantity} in Order #{self.order.order_id}"


from django.db import models
import uuid
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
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
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, default=None, null=True)
    reserved_quantity = models.PositiveIntegerField(default=0)
    
    def __str__(self):
        return f"{self.name} (In Stock: {self.quantity})"
    
    def reserved_orders(self):
        return (
            self.orderpackage_set
                .select_related('order')
                .filter(
                    order__status='processing'
                )
        )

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
    
    
