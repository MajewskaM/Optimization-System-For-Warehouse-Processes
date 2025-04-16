from django.shortcuts import render, redirect
from .models import Order
from django.contrib.auth.decorators import login_required
from . import forms
# from django.http import HttpResponse

# Create your views here.
@login_required(login_url="/users/login/")
def order_list(request):
    orders = Order.objects.all().order_by('due_date')
    return render(request, 'orders/orders_list.html', {'orders':orders})

@login_required(login_url="/users/login/")
def order_page(request, order_id):
    # return HttpResponse(slug)
    order = Order.objects.get(order_id=order_id)
    return render(request, 'orders/order_page.html', {'order':order})

@login_required(login_url="/users/login/")
def order_new(request):
    if request.method == "POST":
        form = forms.CreateOrder(request.POST, request.FILES)
        if form.is_valid():
            # save with user
            neworder = form.save(commit=False)
            neworder.author = request.user
            neworder.save()
            return redirect('orders:list')
    else:
        form = forms.CreateOrder()
    return render(request, 'orders/order_new.html', { 'form' : form })


@login_required(login_url="/users/login/")
def order_edit(request, order_id):
    order = Order.objects.get(order_id=order_id)

    if request.method == "POST":
        form = forms.CreateOrder(request.POST, instance=order)
        if form.is_valid():
            form.save()
            return redirect('orders:order', order_id=order.order_id)
    else:
        form = forms.CreateOrder(instance=order)

    return render(request, 'orders/order_edit.html', { 'form': form, 'order': order })


@login_required(login_url="/users/login/")
def order_delete(request, order_id):
    order = Order.objects.get(order_id=order_id)

    if request.method == "POST":
        order.delete()
        return redirect('orders:list')

    return render(request, 'orders/order_confirm_delete.html', { 'order': order })
