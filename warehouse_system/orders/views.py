from django.shortcuts import render, redirect
from .models import Order
from .models import OrderPackage
from django.contrib.auth.decorators import login_required
from . import forms
from django.db import transaction
from django.contrib import messages
from django.utils import timezone

# from django.http import HttpResponse

# Create your views here.
@login_required(login_url="/users/login/")
def order_list(request):
    orders = Order.objects.all().order_by('due_date')
    return render(request, 'orders/orders_list.html', {'orders':orders})

@login_required(login_url="/users/login/")
def order_detail(request, order_id):
    # return HttpResponse(slug)
    # order = get_object_or_404(Order, order_id=order_id)
    order = Order.objects.get(order_id=order_id)
    packages = OrderPackage.objects.filter(order=order).select_related('package')

    if request.method == "POST":
        form = forms.OrderStatusForm(request.POST)

        if form.is_valid():
            # Check stock
            new_status = form.cleaned_data['status']
            if new_status == 'completed':
                insufficient_stock = []
                for item in packages:
                    if item.package.quantity < item.quantity:
                        insufficient_stock.append(
                            f"{item.package.name} (needed: {item.quantity}, in stock: {item.package.quantity})"
                        )

                if insufficient_stock:
                    messages.error(
                        request,
                        f"Cannot complete order, insufficient stock for: {', '.join(insufficient_stock)}"
                    )
                else:
                    with transaction.atomic():
                        # Reduce warehouse stock
                        # TODO: block/move to closed orders
                        print(f"Updating status to {new_status}")
                        for item in packages:
                            print(f"Reducing {item.package.name} by {item.quantity}")
                            package = item.package
                            package.quantity -= item.quantity
                            package.save()
                        order.status = new_status
                        order.completed_by = request.user
                        order.completed_at = timezone.now()
                        order.save()
                    messages.success(request, "Order marked as completed and stock updated.")
                    return redirect('orders:order_detail', order_id=order.order_id)
            else:
                order.status = new_status
                order.save()
                messages.success(request, f"Order status updated to {new_status}.")
                return redirect('orders:order_detail', order_id=order.order_id)
    else:
        form = forms.OrderStatusForm(instance=order)

    return render(request, 'orders/order_detail.html', {'order': order, 'packages': packages, 'status_form': form})

@login_required(login_url="/users/login/")
def order_new(request):
    if request.method == "POST":
        form = forms.CreateOrder(request.POST, request.FILES)
        order = Order()
        formset = forms.OrderPackageFormSet(request.POST, instance=order)

        if form.is_valid() and formset.is_valid():
            # save with user
            new_order = form.save(commit=False)
            new_order.author = request.user
            new_order.save()
            formset.instance = new_order
            formset.save()
            return redirect('home')
    else:
        form = forms.CreateOrder()
        formset = forms.OrderPackageFormSet()
    return render(request, 'orders/order_new.html', { 'form' : form, 'formset' : formset})

# TODO: save edit history
@login_required(login_url="/users/login/")
def order_edit(request, order_id):
    order = Order.objects.get(order_id=order_id)

    if request.method == "POST":
        print("POST")
        form = forms.CreateOrder(request.POST, instance=order)
        formset = forms.OrderPackageFormSet(request.POST, instance=order)
        if form.is_valid() and formset.is_valid():
            print("SAVE")
            form.save()
            formset.save()
            return redirect('orders:order_detail', order_id=order.order_id)
        else:
            print("ERROR")
            print(form.errors)
            print(formset.errors)
    else:
        form = forms.CreateOrder(instance=order)
        formset = forms.OrderPackageFormSet(instance=order)

    return render(request, 'orders/order_edit.html', { 'form': form, 'formset':formset, 'order': order})


@login_required(login_url="/users/login/")
def order_delete(request, order_id):
    order = Order.objects.get(order_id=order_id)

    if request.method == "POST":
        order.delete()
        return redirect('home')

    return render(request, 'orders/order_confirm_delete.html', { 'order': order })


@login_required(login_url="/users/login/")
def closed_orders(request):
    closed_orders = Order.objects.filter(status__in=['completed', 'cancelled']).order_by('-completed_at')
    return render(request, 'orders/closed_orders.html', {
        'closed_orders': closed_orders
    })
