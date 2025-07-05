#from django.http import HttpResponse
from orders.models import Order
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

@login_required(login_url="/users/login/")
def main_dashboard(request):
    order_status = request.GET.get('order_status', 'open')
    
    open_orders = Order.objects.filter(closed_at__isnull=True).order_by('due_date')
    closed_orders = Order.objects.filter(closed_at__isnull=False).order_by('-closed_at')

    # open_orders = Order.objects.filter(status__in=['pending', 'processing', 'collected']).order_by('due_date')
    # closed_orders = Order.objects.filter(status__in=['completed', 'cancelled']).order_by('-closed_at')

    context = {
        'order_status': order_status,
        'open_orders': open_orders,
        'closed_orders': closed_orders,
    }
    return render(request, 'main_dashboard.html', context)