from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from orders.models import Order, Package
from packages.models import Package
from django.contrib import messages
from datetime import timedelta
from operator import itemgetter

@login_required(login_url="/users/login/")
def bin(request):
    bin_filter = request.GET.get('bin_filter', 'all')   
    now = timezone.now()
    threshold_date = now - timedelta(days=30)

    old_orders = Order.deleted().filter(deleted_at__lt=threshold_date)
    deleted_orders = Order.deleted().order_by("-deleted_at")
    old_packages = Package.deleted().filter(deleted_at__lt=threshold_date)
    deleted_packages = Package.deleted().order_by("-deleted_at")
    combined_deleted = []

    if bin_filter in ('all', 'orders'):
        for order in deleted_orders:
            combined_deleted.append({
                'type': 'order',
                'id': order.order_id,
                'name': order.company,
                'deleted_by': order.deleted_by,
                'deleted_at': order.deleted_at,
                'object': order,
            })

    if bin_filter in ('all', 'packages'):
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

            obj.delete(hard_delete=True)
            messages.info(request, f"Object {obj_id} has been permanently deleted.")
            return redirect("bin:deleted_items")
        
        if 'delete_object_permanently_selected' in request.POST:
            selected = request.POST.getlist("selected_objects")
            deleted_count = 0
            for object in selected:
                try:
                    obj_type, obj_id = object.split(":", 1)
                    if obj_type == "order" and obj_id:
                        obj = get_object_or_404(Order, order_id=obj_id, is_deleted=True)

                    elif obj_type == "package" and obj_id:
                        obj = get_object_or_404(Package, package_id=obj_id, is_deleted=True)

                    obj.delete(hard_delete=True)
                    deleted_count += 1
                except Order.DoesNotExist or Package.DoesNotExist:
                    continue
                
            if deleted_count:
                messages.success(request, f"Permanently deleted {deleted_count} object(s).")
            else:
                messages.info(request, "No objects selected or found for deletion.")
            return redirect("bin:deleted_items")

        if 'confirm_bulk_delete' in request.POST:
            if request.POST.get("confirm_bulk_delete") == "yes":
                count_orders = old_orders.count()
                count_packages = old_packages.count()
                for order in old_orders:
                    order.delete(hard_delete=True)
                for package in old_packages:
                    package.delete(hard_delete=True)
                messages.success(request, f"{count_orders} old orders and {count_packages} old packages permanently deleted.")
                return redirect("bin:deleted_items")

    context = {
        "bin_filter" : bin_filter,
        "deleted_objects": combined_deleted,
        "old_orders_count": old_orders.count(),
        "old_packages_count": old_packages.count(),
    }
    return render(request, 'bin/deleted_items.html', context)