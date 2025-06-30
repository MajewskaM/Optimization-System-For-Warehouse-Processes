#from django.http import HttpResponse
from orders.models import Order
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

@login_required(login_url="/users/login/")
def homepage(request):
    open_orders = Order.objects.filter(status__in=['pending', 'processing']).order_by('due_date')
    closed_orders = Order.objects.filter(status__in=['completed', 'cancelled']).order_by('-completed_at')
    return render(request, 'home.html', {
        'open_orders': open_orders,
        'closed_orders': closed_orders
    })