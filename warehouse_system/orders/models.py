import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from packages.models import Package
from django.db import transaction
from django.core.exceptions import ValidationError

class Order(models.Model):
    
    ORDER_STATUS_CHOICES = [
        ('pending', 'Pending'), # can be processed by emplyee
        ('processing', 'Processing'), # employee is currently completing this order
        ('collected', 'Collected'), # all packages are on the pallets AND are placed in the right place, waiting for the delivery

        # those two means that order is indeed 'closed'
        ('completed', 'Completed'), # pallete taken by delivery track
        ('cancelled', 'Cancelled'), # not valid any more
    ]

    OPEN_ORDER_STATUSES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('collected', 'Collected'),
    ]

    CLOSED_ORDER_STATUSES = [
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    order_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.CharField(max_length=255, null=False, blank=False)
    due_date = models.DateField(null=False, blank=False, default=timezone.now)
    status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, default=None, null=True, related_name='created_orders')

    assigned_to = models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL,related_name='assigned_orders')
    assigned_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True, null=True)
    packages = models.ManyToManyField(Package, through='OrderPackage')

    # data used for statistics
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='closed_orders')

    collected_at = models.DateTimeField(null=True, blank=True)
    collected_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='collected_orders')

    last_updated_at = models.DateTimeField(null=True, blank=True)
    last_updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='updated_orders')
    
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='deleted_orders')
    is_deleted = models.BooleanField(default=False)

    # stores tsp_order as list of package IDs
    # TODO: this could be able to store multiple paths used to collect this specific order (cases when one order needs to be stored on multiple pallets)
    collection_path = models.JSONField(default=list, blank=True)
    graph_path = models.JSONField(default=list, blank=True)
    # keep index of currently collecting package in current collection order 
    current_collecting_index = models.PositiveIntegerField(default=0) 

    
    def __str__(self):
        return f"Order #{self.order_id} for {self.company}"
    
    # Ensure we call clean function each time we save order
    def save(self, *args, **kwargs):
        self.full_clean()
        user = kwargs.pop('user', None)
        if user:
            self.last_updated_by = user
            self.last_updated_at = timezone.now()
        super().save(*args, **kwargs)

    def items_stock_info(self):
        packages = self.orderpackage_set.select_related('package')
        total_items = packages.count()

        sufficient_items = sum(
            1 for item in packages if (item.package.quantity - item.package.reserved_quantity) >= item.quantity
        )
        return {
            'total_items': total_items,
            'sufficient_items': sufficient_items,
            'can_be_completed': sufficient_items == total_items,
        }

    def cancel_collection(self, request_user):

        with transaction.atomic():
            for item in self.orderpackage_set.select_related('package'):
                package = item.package
                if item.is_collected:
                    package.quantity += item.quantity
                else:
                    package.reserved_quantity -= item.quantity
                    if package.reserved_quantity < 0:
                        package.reserved_quantity = 0
                package.save(user=request_user)

                # reset colection flag
                item.is_collected = False
                item.save(user=request_user)
            self.status = 'pending'
            self.current_collecting_index = 0
            self.collection_path = []
            self.save(user=request_user)

    def delete(self, request_user=None,  hard_delete=False, using=None, keep_parents=False):

        if hard_delete:
            super().delete()
        else:   
            self.is_deleted = True
            self.deleted_at = timezone.now()
            self.deleted_by = request_user
            self.cancel_collection(request_user)

    def restore(self, request_user):
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.save(user=request_user)
    
    def start_collecting(self, request_user):
        print('start collet')
        if self.status != 'pending':
            raise ValidationError("Only pending orders can be collected.")

        if self.assigned_to != request_user:
            raise ValidationError("This order is assigned to another user.")

        self.collected_by = request_user
        self.collected_at = timezone.now()
        self.status = 'processing'
        # ensure to reset all collection related fields
        self.current_collecting_index = 0
        self.collection_path = []
        self.save(user=request_user)

    def assign_to_user(self, user, request_user=None):
        if self.status != 'pending':
            raise ValidationError("Only pending orders can be assigned.")
        self.assigned_to = user
        self.assigned_at = timezone.now()
        self.last_updated_by = request_user
        self.last_updated_at = timezone.now()
        self.save(user=request_user)
    
    def is_assigned(self):
        return self.assigned_to is not None

    @classmethod
    def deleted(cls):
        return cls.objects.filter(is_deleted=True)

    def clean(self):
        super().clean()

        # If the order exists in DB, check if it has at least one package
        if self.pk and self.__class__.objects.filter(pk=self.pk).exists():
            if not self.orderpackage_set.exists():
                raise ValidationError("Order must contain at least one package.")
    
        
class OrderPackage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    package = models.ForeignKey(Package, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    is_collected = models.BooleanField(default=False)
    
    # to ensure that this combination is unique
    class Meta:
        unique_together = ('order', 'package')

    def __str__(self):
        return f"{self.package.name} x {self.quantity} in Order #{self.order.order_id}"
    
    def save(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        self.full_clean()
        user = kwargs.pop('user', None)
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.quantity <= 0:
            raise ValidationError({'quantity': "You must order at least 1 unit of this package."})
        if not self.order_id or not self.package_id:
            return
        existing = OrderPackage.objects.filter(order=self.order, package=self.package)
        if self.pk:
            existing = existing.exclude(pk=self.pk)

        if existing.exists():
            raise ValidationError({'package': "This package is already added to this order."})