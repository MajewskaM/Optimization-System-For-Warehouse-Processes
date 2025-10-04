from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from orders.models import Order, Package
from packages.models import Package
from django.contrib import messages
from datetime import timedelta, datetime
from operator import itemgetter
from django.db import transaction
from django.contrib.auth.models import User

def staff_or_manager(user):
    return user.is_staff or user.groups.filter(name="Managers").exists()

def no_permission(request):
    messages.error(request, "You do not have permission to objects bin.")
    return redirect('main_dashboard')

@login_required(login_url="/users/login/")
@user_passes_test(staff_or_manager, login_url="bin:no_permission")
def bin(request):
    orders_filter = Order.deleted().order_by("-deleted_at")
    package_filter = Package.deleted().order_by("-deleted_at")
    
    name = request.GET.get('name', '').strip()
    search_id = request.GET.get('search_id', '').strip()
    object_type = request.GET.get('type', '').strip().lower()

    author = request.GET.get('author', '').strip()
    collected_by = request.GET.get('collected_by', '').strip()
    deleted_by = request.GET.get('deleted_by', '').strip() 

    users = User.objects.all()

    if search_id:
        orders_filter = orders_filter.filter(order_id__icontains=search_id)
        package_filter = package_filter.filter(package_id__icontains=search_id)

    if author:
        orders_filter = orders_filter.filter(author__username__icontains=author)
        package_filter = package_filter.filter(author__username__icontains=author)
    
    if collected_by:
        orders_filter = orders_filter.filter(collected_by__username__icontains=collected_by)
        package_filter = package_filter.filter(collected_by__username__icontains=collected_by)
    
    if deleted_by:
        orders_filter = orders_filter.filter(deleted_by__username__icontains=deleted_by)
        package_filter = package_filter.filter(deleted_by__username__icontains=deleted_by)

    if name:
        orders_filter = orders_filter.filter(company__icontains=name)
        package_filter = package_filter.filter(name__icontains=name)
    
    
    deleted_date_from = request.GET.get('deleted_date_from')
    deleted_date_to = request.GET.get('deleted_date_to')

    if deleted_date_from:
        try:
            orders_filter = orders_filter.filter(deleted_at__gte=datetime.strptime(deleted_date_from, "%Y-%m-%d").date())
            package_filter = package_filter.filter(deleted_at__gte=datetime.strptime(deleted_date_from, "%Y-%m-%d").date())
        except ValueError:
            pass
    if deleted_date_to:
        try:
            orders_filter = orders_filter.filter(deleted_at__lte=datetime.strptime(deleted_date_to, "%Y-%m-%d").date())
            package_filter = package_filter.filter(deleted_at__lte=datetime.strptime(deleted_date_to, "%Y-%m-%d").date())
        except ValueError:
            pass
    

    bin_filter = request.GET.get('bin_filter', 'all')   
    now = timezone.now()
    threshold_date = now - timedelta(days=30)

    old_orders = Order.deleted().filter(deleted_at__lt=threshold_date)
    deleted_orders = orders_filter
    old_packages = Package.deleted().filter(deleted_at__lt=threshold_date)
    deleted_packages = package_filter
    combined_deleted = []

    if bin_filter in ('all', 'orders') and (not object_type or object_type == 'order'):
        for order in deleted_orders:
            combined_deleted.append({
                'type': 'order',
                'id': order.order_id,
                'name': order.company,
                'deleted_by': order.deleted_by,
                'deleted_at': order.deleted_at,
                'object': order,
            })

    if bin_filter in ('all', 'packages') and (not object_type or object_type == 'package'):
        for package in deleted_packages:
            combined_deleted.append({
                'type': 'package',
                'id': package.package_id,
                'name': package.name,
                'deleted_by': package.deleted_by,
                'deleted_at': package.deleted_at,
                'object': package,
            })

    combined_deleted.sort(key=itemgetter('deleted_at'), reverse=True)

    if request.method == "POST":
        if 'restore_object' in request.POST:
            obj_type, obj_id = request.POST.get("restore_object").split(':', 1)

            if obj_type == "order" and obj_id:
                obj = get_object_or_404(Order, order_id=obj_id, is_deleted=True)

            elif obj_type == "package" and obj_id:
                obj = get_object_or_404(Package, package_id=obj_id, is_deleted=True)

            with transaction.atomic():
                obj.restore(request.user)
            messages.success(request, f"Object {obj_id} has been restored.")
            return redirect("bin:deleted_items")
            
        if 'object_details' in request.POST:
            obj_type, obj_id = request.POST.get("object_details").split(':', 1)

            if obj_type == "order" and obj_id:
                return redirect("orders:order_detail", order_id=obj_id)

            elif obj_type == "package" and obj_id:
                return redirect("packages:package_detail", package_id=obj_id)
            
        if 'delete_object_permanently' in request.POST:
            obj_type, obj_id = request.POST.get("delete_object_permanently").split(':', 1)

            if obj_type == "order" and obj_id:
                obj = get_object_or_404(Order, order_id=obj_id, is_deleted=True)

            elif obj_type == "package" and obj_id:
                obj = get_object_or_404(Package, package_id=obj_id, is_deleted=True)

            with transaction.atomic():
                obj.delete(hard_delete=True)
            messages.success(request, f"Object {obj_id} has been permanently deleted.")
            return redirect("bin:deleted_items")
        
        if 'delete_object_permanently_selected' in request.POST:
            # check if user have adequate permissions
            if not request.user.groups.filter(name="Managers").exists():
                messages.error(request, "You do not have permission to delete objects permanently.")
                return redirect("bin:deleted_items")

            selected = request.POST.getlist("selected_objects")
            deleted_count = 0
            for object in selected:
                try:
                    obj_type, obj_id = object.split(":", 1)
                    if obj_type == "order" and obj_id:
                        obj = get_object_or_404(Order, order_id=obj_id, is_deleted=True)

                    elif obj_type == "package" and obj_id:
                        obj = get_object_or_404(Package, package_id=obj_id, is_deleted=True)

                    with transaction.atomic():
                        obj.delete(hard_delete=True)
                    deleted_count += 1
                except Order.DoesNotExist or Package.DoesNotExist:
                    continue
                
            if deleted_count:
                messages.success(request, f"Permanently deleted {deleted_count} object(s).")
            else:
                messages.info(request, "No objects selected or found for deletion.")
            return redirect("bin:deleted_items")

        if 'restore_object_selected' in request.POST:
            selected = request.POST.getlist("selected_objects")
            restored_count = 0
            for object in selected:
                try:
                    obj_type, obj_id = object.split(":", 1)
                    if obj_type == "order" and obj_id:
                        order = Order.objects.get(pk=obj_id)
                        with transaction.atomic():
                            order.restore(request_user=request.user)

                    elif obj_type == "package" and obj_id:
                        package = Package.objects.get(pk=obj_id)
                        with transaction.atomic():
                            package.restore(request_user=request.user)

                    restored_count += 1
                except Order.DoesNotExist or Package.DoesNotExist:
                    continue
            if restored_count:
                messages.success(request, f"Restored {restored_count} selected object(s).")
            else:
                messages.info(request, "No objects selected or found to restore.")
            return redirect('bin:deleted_items')
    
        if 'confirm_bulk_delete' in request.POST:
            # check if user have adequate permissions
            if not request.user.groups.filter(name="Managers").exists():
                messages.error(request, "You do not have permission to delete objects permanently.")
                return redirect("bin:deleted_items")
            
            if request.POST.get("confirm_bulk_delete") == "yes":
                count_orders = old_orders.count()
                count_packages = old_packages.count()
                for order in old_orders:
                    with transaction.atomic():
                        order.delete(hard_delete=True)
                for package in old_packages:
                    with transaction.atomic():
                        package.delete(hard_delete=True)
                messages.success(request, f"{count_orders} old orders and {count_packages} old packages permanently deleted.")
                return redirect("bin:deleted_items")

    context = {
        "bin_filter" : bin_filter,
        "deleted_objects": combined_deleted,
        "old_orders_count": old_orders.count(),
        "old_packages_count": old_packages.count(),

        "name":name,
        "search_id":search_id,
        "deleted_by":deleted_by,
        "object_type": object_type,
        "author": author,
        "users": users
    }
    return render(request, 'bin/deleted_items.html', context)