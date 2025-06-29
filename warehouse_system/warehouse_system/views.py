#from django.http import HttpResponse
from orders.models import Order
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

@login_required(login_url="/users/login/")
def homepage(request):
    orders = Order.objects.all().order_by('due_date')
    return render(request, 'home.html', {'orders':orders})

