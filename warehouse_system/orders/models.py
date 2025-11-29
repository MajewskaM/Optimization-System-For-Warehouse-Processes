import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from packages.models import Package
from django.db import transaction
from django.core.exceptions import ValidationError
from django.conf import settings
import warehouse_utils.pallete_packing as pallet_packing
import json

class Order(models.Model):
    class Meta:
        permissions = [
            ("cancel_order", "Can cancel order"),
            ("delete_order_soft", "Can delete (move order to bin)"),
            ("delete_order_permanently", "Can delete order permanently"),
            ("assign_order", "Can assign/unassign users to order"),
            ("restore_order", "Can restore order"),
            ("clone_order", "Can clone order"),
            ("can_upload_orders_csv", "Can import/export orders data in csv"),
        ]
        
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
    collection_path = models.JSONField(default=list, blank=True)
    graph_path = models.JSONField(default=list, blank=True)

    # keep index of currently collecting package in current collection order 
    current_collecting_index = models.PositiveIntegerField(default=0)

    placements = models.JSONField(default=list, blank=True)

    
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
                item.collected_quantity = 0
                item.collected_qty_drop = 0
                item.save(user=request_user)
            self.status = 'pending'
            self.current_collecting_index = 0
            self.collection_path = []
            self.graph_path = []
            self.placements = []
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
        self.graph_path = []
        self.save(user=request_user)
    
    def set_pallets(self, request_user, given_collection_path):
        pallet_dims = settings.PALLET_DIMS
        voxel_size = settings.VOXELS_SIZE
        beam_width = settings.BEAM_WIDTH
        max_pos_per_orient = settings.MAX_POS_PER_ORIENT
        min_support = settings.MIN_SUPPORT
        min_base_ratio = settings.MIN_BASE_RATIO
        pallet_optimal_fill = settings.PALLET_OPTIMAL_FILL
        weight_tolerance_ratio = settings.WEIGHT_TOLERANCE_RATIO
        min_stack_weight = settings.MIN_STACK_WEIGHT
        balance_tolerance = settings.BALANCE_TOLERANCE
        performance_tracking = settings.PERFORMANCE_TRACKING
        boxes = []

        ordered_packages = []
        for op_id in given_collection_path:
            try:
                op = self.orderpackage_set.select_related("package").get(id=op_id)
                ordered_packages.append(op)
            except OrderPackage.DoesNotExist:
                continue

        for order_package in ordered_packages:
            for _ in range(order_package.quantity):
                boxes.append(
                    pallet_packing.Box(
                        # change cm to m
                        order_package.package.length / 100,
                        order_package.package.width / 100,
                        order_package.package.height / 100,
                        order_package.package.weight,
                        index=str(order_package.id),
                    )
                )

        pallets, performance_metrics = pallet_packing.pack_with_beam_max_fill(
            pallet_dims, boxes, voxel_size=voxel_size, fill_threshold=pallet_optimal_fill, 
            weight_tolerance_ratio=weight_tolerance_ratio, beam_width=beam_width, max_pos_per_orient=max_pos_per_orient,
            min_support=min_support, min_base_ratio=min_base_ratio, balance_tolerance=balance_tolerance, 
            min_stack_weight=min_stack_weight, performance_tracking=performance_tracking
        )
        if performance_tracking:
            print("Pallet packing performance metrics: ", performance_metrics)
            
        placements_dict = []
        pallet_collection = []
        box_counter = 0
        for pallet_id, pallet_placements in enumerate(pallets):
            pallet_dict = {'pallet_id': pallet_id, 'boxes': []}
            collection_per_pallet = []
            for placement in pallet_placements:
                box = placement.box
                pallet_dict['boxes'].append({
                    'unit_id': box_counter,
                    'package_index': box.index,
                    'x': float(placement.position[0]),
                    'y': float(placement.position[1]),
                    'z': float(placement.position[2]),
                    'length': float(placement.orientation[0]),
                    'width': float(placement.orientation[1]),
                    'height': float(placement.orientation[2]),
                })
                box_counter += 1

                collection_per_pallet.append(box.index)
            placements_dict.append(pallet_dict)
            pallet_collection.append(collection_per_pallet)

        with transaction.atomic():
            self.placements = placements_dict
            self.save(user=request_user)
        
        return pallet_collection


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
    collected_quantity = models.PositiveIntegerField(default=0)
    collected_qty_drop = models.PositiveIntegerField(default=0) # supporting value in a situation where a package is divided into multiple pallets
    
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