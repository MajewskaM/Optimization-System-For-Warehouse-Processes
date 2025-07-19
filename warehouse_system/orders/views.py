from django.shortcuts import render, redirect
from .models import Order
from .models import OrderPackage
from django.contrib.auth.decorators import login_required
from . import forms
from django.db import transaction
from django.contrib import messages
from django.utils import timezone

@login_required(login_url="/users/login/")
def order_detail(request, order_id):
    order = Order.objects.get(order_id=order_id)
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
                    if item.is_collected is False:
                        package = item.package
                        package.reserved_quantity -= item.quantity
                        if package.reserved_quantity < 0:
                            package.reserved_quantity = 0
                        package.save()

                    item.is_collected = False
                    item.save()

                order.status = 'cancelled'
                order.closed_by = request.user
                order.closed_at = timezone.now()
                order.save()

            messages.success(request, "Order has been cancelled and reservations cleared.")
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
                        order.save()
                        messages.success(request, "Started collecting. Packages reserved.")
                    elif order.status == 'processing':
                        messages.info(request, "Continuing collection. Packages were already reserved.")
                return redirect('orders:collect_package', order_id=order.order_id)

        if 'cancel_collection' in request.POST:
            order.cancel_collection()
            messages.info(request, "Collection cancelled. Reservations cleared.")
            return redirect('orders:order_detail', order_id=order.order_id)

        # form = forms.OrderStatusForm(request.POST)

        # if form.is_valid():
        #     # Check stock
        #     new_status = form.cleaned_data['status']
        #     if new_status == 'completed':
        #         insufficient_stock = []
        #         for item in packages:
        #             if item.package.quantity < item.quantity:
        #                 insufficient_stock.append(
        #                     f"{item.package.name} (needed: {item.quantity}, in stock: {item.package.quantity})"
        #                 )

        #         if insufficient_stock:
        #             messages.error(
        #                 request,
        #                 f"Cannot complete order, insufficient stock for: {', '.join(insufficient_stock)}"
        #             )
        #         else:
        #             with transaction.atomic():
        #                 # Reduce warehouse stock
        #                 for item in packages:
        #                     package = item.package
        #                     package.quantity -= item.quantity
        #                     package.save()
        #                 order.status = new_status
        #                 order.closed_by = request.user
        #                 order.closed_at = timezone.now()
        #                 order.save()
        #             messages.success(request, "Order marked as completed and stock updated.")
        #             return redirect('orders:order_detail', order_id=order.order_id)
        #     else:
        #         order.status = new_status
        #         order.save()
        #         messages.success(request, f"Order status updated to {new_status}.")
        #         return redirect('orders:order_detail', order_id=order.order_id)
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
            new_order.save()
            formset.instance = new_order
            formset.save()
            return redirect('main_dashboard')
    else:
        form = forms.CreateOrder()
        formset_class = forms.get_order_package_formset()
        formset = formset_class()
    return render(request, 'orders/order_new.html', { 'form' : form, 'formset' : formset})

# TODO: save edit history
@login_required(login_url="/users/login/")
def order_edit(request, order_id):
    order = Order.objects.get(order_id=order_id)

    if request.method == "POST":
        form = forms.CreateOrder(request.POST, instance=order)
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(request.POST, instance=order)
        if form.is_valid() and formset.is_valid():
            form.save()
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
    order = Order.objects.get(order_id=order_id)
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
            order.save()
        messages.success(request, "Order fully collected.")
        return redirect('orders:order_detail', order_id=order.order_id)

    if request.method == "POST":
        if 'package_collected' in request.POST:
            next_item.is_collected = True
            next_item.save()
            return redirect('orders:collect_package', order_id=order_id)
        elif 'cancel_collection' in request.POST:
            order.cancel_collection()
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

