import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from packages.models import Package
from django.db import transaction

class Order(models.Model):
    ORDER_STATUS_CHOICES = [
        ('pending', 'Pending'), # can be processed by emplyee
        # ('waitingForCollection', ''), # completed but waiting for delivery track
        #  ('shipped', 'Shipped'), # completed but waiting for delivery track
        ('processing', 'Processing'), # employee is currently completing this order
        ('collected', 'Collected'), # all packages are on the pallets

        # those two means that order is indeed 'closed'
        ('completed', 'Completed'), # pallete taken by delivery track
        ('cancelled', 'Cancelled'), # not valid any more
    ]

    # order_number = models.CharField(max_length=50, unique=True)
    order_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # TODO: create model for a company, let the user choose new company or choose from existing
    # company = models.ForeignKey(Company, on_delete=models.CASCADE), proper name: customer, requester, placed_by, buyer...
    # SET_NULL, OR PROTECT on_delete
    company = models.CharField(max_length=255, null=False, blank=False)
    # delivery address
    due_date = models.DateField(null=False, blank=False, default=timezone.now) # >= todays date
    
    status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, default=None, null=True)
    notes = models.TextField(blank=True, null=True)

    # TODO: other specifications..., 
    # list with packages fk, what can be null etc
    # total cost, priority
    packages = models.ManyToManyField(Package, through='OrderPackage')

    # data used for statistics
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='closed_orders')

    # collected_at = models.DateTimeField(null=True, blank=True)
    # collected_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='collected_orders')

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

