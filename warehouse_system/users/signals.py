from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate
from django.dispatch import receiver

# Model-based permissions
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from orders.models import Order
from packages.models import Package
from bin.models import Bin

@receiver(post_migrate)
def create_roles(sender, app_config, **kwargs):
    if app_config.label != "auth":
        return
    ### Creating permission groups:
    # Admin / Developers are identified as django admins / superusers ("staff")

    # Manager
    manager_group, _ = Group.objects.get_or_create(name="manager")

    # Employee
    employee_group, _ = Group.objects.get_or_create(name="employee")

    package_ct = ContentType.objects.get_for_model(Package)
    order_ct = ContentType.objects.get_for_model(Order)
    bin_ct = ContentType.objects.get_for_model(Bin)

    # Permission groups: add/edit any item in a warehouse
    # Packages
    add_package_perm = Permission.objects.get(codename="add_package", content_type=package_ct)
    change_package_perm = Permission.objects.get(codename="change_package", content_type=package_ct)
    view_package_perm = Permission.objects.get(codename="view_package", content_type=package_ct)

    package_permissions = [
        "delete_package_soft", "delete_package_permanently", "restore_package", "can_upload_packages_csv"
    ]

    package_custom_permissions = []
    for codename in package_permissions:
        try:
            package_custom_permissions.append(Permission.objects.get(codename=codename, content_type=package_ct))
        except Permission.DoesNotExist:
            # Problem during system migration, inform in case permissions not created yet
            print(f"Permission {codename} not found in DB.")

    # Orders
    add_order_perm = Permission.objects.get(codename="add_order", content_type=order_ct)
    change_order_perm = Permission.objects.get(codename="change_order", content_type=order_ct)
    view_order_perm = Permission.objects.get(codename="view_order", content_type=order_ct)

    # custom user permissions
    order_permissions = [
        "cancel_order", "delete_order_soft", "delete_order_permanently", "assign_order", "restore_order","clone_order", "can_upload_orders_csv"
    ]

    order_custom_permissions = []
    for codename in order_permissions:
        try:
            order_custom_permissions.append(Permission.objects.get(codename=codename, content_type=order_ct))
        except Permission.DoesNotExist:
            # Problem during system migration, inform in case permissions not created yet
            print(f"Permission {codename} not found in DB.")

    # Bin
    use_bin_perm = Permission.objects.get(codename="can_use_bin", content_type=bin_ct)

    # add created permissions to permission groups
    manager_group.permissions.add(
        add_order_perm, change_order_perm, view_order_perm,
        add_package_perm, change_package_perm, view_package_perm,
        use_bin_perm,
        *order_custom_permissions,
        *package_custom_permissions
    )
    
    employee_group.permissions.add(view_order_perm, view_package_perm)

