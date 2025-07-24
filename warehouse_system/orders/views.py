from django.shortcuts import render, redirect, get_object_or_404
from .models import Order
from .models import OrderPackage
from django.contrib.auth.decorators import login_required
from . import forms
from django.db import transaction
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta, datetime

@login_required(login_url="/users/login/")
def order_detail(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    packages = OrderPackage.objects.filter(order=order).select_related('package')

    packages_with_stock = []
    for item in packages:
        available = item.package.quantity - item.package.reserved_quantity
        item.available_quantity = available
        item.can_be_completed = available >= item.quantity
        item.reserved_for_this_order = item.quantity if order.status == 'processing' else 0
        reserved_in_orders = (
            item.package.reserved_orders()
            .exclude(order=order) # exclude current order
        )
        item.reserved_elsewhere = [
            {
                'order_id': order.order.order_id,
                'company': order.order.company,
                'due_date': order.order.due_date,
                'quantity': order.quantity,
            }
            for order in reserved_in_orders
        ]
        packages_with_stock.append(item)
    
    if request.method == "POST":
        if 'cancel_order' in request.POST:
            with transaction.atomic():
                for item in packages:
                    package = item.package
                    if item.is_collected:
                        package.quantity += item.quantity
                        messages.success(request, "Order has been cancelled and items returned to stock.")
                    else:
                        package.reserved_quantity -= item.quantity
                        if package.reserved_quantity < 0:
                            package.reserved_quantity = 0
                        messages.success(request, "Order has been cancelled and reservations cleared.")
                    package.save()

                    # reset colection flag
                    item.is_collected = False
                    item.save()

                order.status = 'cancelled'
                order.closed_by = request.user
                order.closed_at = timezone.now()
                order.save(user=request.user)

            
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'start_collecting' in request.POST:
            if order.status == 'processing':
                # to not re-reserve items
                messages.info(request, "Continuing collection.")
                return redirect('orders:collect_package', order_id=order.order_id)

            elif order.status == 'pending':
                # reserve items only for the first time
                insufficient_stock = []
                for item in packages:
                    available = item.package.quantity - item.package.reserved_quantity
                    if available < item.quantity:
                        insufficient_stock.append(
                            f"{item.package.name} (needed: {item.quantity}, available: {available}, in stock: {item.package.quantity})"
                        )
                if insufficient_stock:
                    messages.error(
                        request,
                        f"Cannot start collecting, insufficient stock for: {', '.join(insufficient_stock)}"
                    )
                    return redirect('orders:order_detail', order_id=order.order_id)

                with transaction.atomic():
                    if order.status == 'pending':
                        for item in packages:
                            package = item.package
                            package.reserved_quantity += item.quantity
                            package.save()
                            item.is_collected = False
                            item.save()
                        order.status = 'processing'
                        order.save(user=request.user)
                        messages.success(request, "Started collecting. Packages reserved.")
                    elif order.status == 'processing':
                        messages.info(request, "Continuing collection. Packages were already reserved.")
                return redirect('orders:collect_package', order_id=order.order_id)

        if 'cancel_collection' in request.POST:
            order.cancel_collection(request.user)
            messages.info(request, "Collection cancelled. Reservations cleared, items returned to stock.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'complete_order' in request.POST:
            order.status = 'completed'
            order.closed_by = request.user
            order.closed_at = timezone.now()
            order.save(user=request.user)
            messages.info(request, "Moved to closed orders.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'edit_order' in request.POST:
            if order_id:
                return redirect("orders:order_edit", order_id=order_id)
            
        if 'reopen_order' in request.POST:
            if order.status == 'completed':
                order.status = 'collected'
            elif order.status == 'cancelled':
                order.status = 'pending'
            order.closed_by = None
            order.closed_at = None
            order.save(user=request.user) 
            messages.info(request, "Moved to open orders.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'delete_order' in request.POST:
            order.delete(request.user)
            messages.info(request, "Order moved to bin.")
            return redirect('main_dashboard')
        
        if 'restore_order' in request.POST:
            order.restore(request.user)
            messages.info(request, "Order restored.")
            return redirect('main_dashboard')
        
        if 'delete_order_permanently' in request.POST:
            order.delete(hard_delete=True)
            messages.info(request, f"Order {order_id} has been permanently deleted.")
            return redirect("orders:deleted_orders_bin")
    else:
        form = forms.OrderStatusForm(instance=order)

    return render(request, 'orders/order_detail.html', {'order': order, 'packages': packages_with_stock, 'stock_info' : order.items_stock_info(), 'status_form': form})

@login_required(login_url="/users/login/")
def order_new(request):
    if request.method == "POST":
        form = forms.CreateOrder(request.POST, request.FILES)
        order = Order()
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(request.POST, instance=order)

        if form.is_valid() and formset.is_valid():
            # save with user
            new_order = form.save(commit=False)
            new_order.author = request.user
            new_order.save(user=request.user)
            formset.instance = new_order
            formset.save()
            return redirect('main_dashboard')
    else:
        form = forms.CreateOrder()
        formset_class = forms.get_order_package_formset()
        formset = formset_class()
    return render(request, 'orders/order_new.html', { 'form' : form, 'formset' : formset})

@login_required(login_url="/users/login/")
def order_edit(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)

    if request.method == "POST":
        form = forms.CreateOrder(request.POST, instance=order)
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(request.POST, instance=order)
        if form.is_valid() and formset.is_valid():
            updated_order = form.save(commit=False)
            updated_order.save(user=request.user)
            formset.save()
            return redirect('orders:order_detail', order_id=order.order_id)
    else:
        form = forms.CreateOrder(instance=order)
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(instance=order)

    return render(request, 'orders/order_edit.html', { 'form': form, 'formset':formset, 'order': order})

@login_required(login_url="/users/login/")
def closed_orders(request):
    closed_orders = Order.objects.filter(status__in=['completed', 'cancelled']).order_by('-closed_at', 'status')
    return render(request, 'orders/closed_orders.html', {
        'closed_orders': closed_orders
    })

@login_required(login_url="/users/login/")
def collect_package(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    packages = OrderPackage.objects.filter(order=order).order_by('id').select_related('package')

    # TODO: add logic to sort items based on graph
    next_item = next((p for p in packages if not p.is_collected), None)
    
    if not next_item:
        with transaction.atomic():
            for item in packages:
                package = item.package
                package.quantity -= item.quantity
                package.reserved_quantity -= item.quantity
                package.save()
            order.status = 'collected'
            order.collected_by = request.user
            order.collected_at = timezone.now()
            order.save(user=request.user)
        messages.success(request, "Order fully collected.")
        return redirect('orders:order_detail', order_id=order.order_id)

    if request.method == "POST":
        if 'package_collected' in request.POST:
            next_item.is_collected = True
            next_item.save()
            return redirect('orders:collect_package', order_id=order_id)
        elif 'cancel_collection' in request.POST:
            order.cancel_collection(request.user)
            messages.info(request, "Collection cancelled. Reservations cleared.")
            return redirect('orders:order_detail', order_id=order_id)

    collected_count = packages.filter(is_collected=True).count()
    total_count = packages.count()

    return render(
        request,
        'orders/collect_package.html',
        {
            'order': order,
            'package': next_item,
            'collected_count': collected_count,
            'total_count': total_count,
        }
    )

@login_required(login_url="/users/login/")
def deleted_orders_bin(request):

    company = request.GET.get('company', '').strip()
    deleted_by = request.GET.get('deleted_by', '').strip()
    order_id = request.GET.get('order_id','').strip()

    orders_filter = Order.deleted().order_by("-deleted_at")

    if company:
        orders_filter = orders_filter.filter(company__icontains=company)
    if deleted_by:
        orders_filter = orders_filter.filter(deleted_by__username__icontains=deleted_by)
    if order_id:
        orders_filter = orders_filter.filter(order_id__icontains=order_id)
    
    deleted_date_from = request.GET.get('deleted_date_from')
    deleted_date_to = request.GET.get('deleted_date_to')

    if deleted_date_from:
        try:
            orders_filter = orders_filter.filter(deleted_at__gte=datetime.strptime(deleted_date_from, "%Y-%m-%d").date())
        except ValueError:
            pass
    if deleted_date_to:
        try:
            orders_filter = orders_filter.filter(deleted_at__lte=datetime.strptime(deleted_date_to, "%Y-%m-%d").date())
        except ValueError:
            pass
    

    now = timezone.now()
    threshold_date = now - timedelta(days=30)

    old_orders = Order.deleted().filter(deleted_at__lt=threshold_date)
    deleted_orders = orders_filter

    if request.method == "POST":
        
        if 'restore_order' in request.POST:
            order_id = request.POST.get("restore_order")
            if order_id:
                order = get_object_or_404(Order, order_id=order_id, is_deleted=True)
                order.restore(request.user)
                messages.success(request, f"Order {order_id} has been restored.")
                return redirect("orders:deleted_orders_bin")
        if 'order_details' in request.POST:
            order_id = request.POST.get("order_details")
            if order_id:
                return redirect("orders:order_detail", order_id=order_id)
            
        if 'delete_order_permanently' in request.POST:
            order_id = request.POST.get("delete_order_permanently")
            order = get_object_or_404(Order, order_id=order_id, is_deleted=True)
            order.delete(hard_delete=True)
            messages.info(request, f"Order {order_id} has been permanently deleted.")
            return redirect("orders:deleted_orders_bin")
        
        if 'delete_order_permanently_selected' in request.POST:
            selected = request.POST.getlist("selected_orders")
            deleted_count = 0
            for order_id in selected:
                try:
                    order = get_object_or_404(Order, order_id=order_id, is_deleted=True)
                    order.delete(hard_delete=True)
                    deleted_count += 1
                except Order.DoesNotExist:
                    # if someone deleted this already
                    continue
            if deleted_count:
                messages.success(request, f"Permanently deleted {deleted_count} order(s).")
            else:
                messages.info(request, "No orders selected or found for deletion.")
            return redirect("orders:deleted_orders_bin")

        if 'confirm_bulk_delete' in request.POST:
            if request.POST.get("confirm_bulk_delete") == "yes":
                count = old_orders.count()
                for order in old_orders:
                    order.delete(hard_delete=True)
                messages.success(request, f"{count} old orders permanently deleted.")
                return redirect("orders:deleted_orders_bin")

    return render(request, "orders/deleted_orders_bin.html", {
        "deleted_orders": deleted_orders,
        "old_order_count": old_orders.count(),
        "show_cleanup_prompt": old_orders.exists(),
        "company":company,
        "deleted_by":deleted_by,
        "order_id":order_id,
        "deleted_date_from":deleted_date_from,
        "deleted_date_to": deleted_date_to,
    })
