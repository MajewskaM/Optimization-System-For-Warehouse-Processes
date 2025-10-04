from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate
from django.dispatch import receiver

# Model-based permissions
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from orders.models import Order
from packages.models import Package

@receiver(post_migrate)
def create_roles(sender, **kwargs):

    if sender.name == "users":
        ### Creating permission groups:
        # Admin / Developers are identified as django admins/ superusers ("staff")

        # Manager
        manager_group, _ = Group.objects.get_or_create(name="manager")
        # Employee
        employee_group, _ = Group.objects.get_or_create(name="employee")

        package_ct = ContentType.objects.get_for_model(Package)
        order_ct = ContentType.objects.get_for_model(Order)

        # Permission groups: add/edit any item in a warehouse
        # Packages
        add_package_perm = Permission.objects.get(codename="add_package", content_type=package_ct)
        change_package_perm = Permission.objects.get(codename="change_package", content_type=package_ct)
        view_package_perm = Permission.objects.get(codename="view_package", content_type=package_ct)

        # Orders
        add_order_perm = Permission.objects.get(codename="add_order", content_type=order_ct)
        change_order_perm = Permission.objects.get(codename="change_order", content_type=order_ct)
        view_order_perm = Permission.objects.get(codename="view_order", content_type=order_ct)

        manager_group.permissions.add(
            add_order_perm, change_order_perm, view_order_perm,
            add_package_perm, change_package_perm, view_package_perm,
        )
        employee_group.permissions.add(view_order_perm, view_package_perm)

