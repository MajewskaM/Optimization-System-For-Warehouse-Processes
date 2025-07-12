#from django.http import HttpResponse
from orders.models import Order, OrderPackage
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Case, When, Value, IntegerField, Sum, F, Q

@login_required(login_url="/users/login/")
def main_dashboard(request):
    order_status = request.GET.get('order_status', 'open')

    if order_status == 'open':
        open_orders = (
            Order.objects.filter(closed_at__isnull=True)
            .annotate(
                status_priority=Case(
                    When(status='collected', then=Value(1)),
                    When(status='processing', then=Value(2)),
                    When(status='pending', then=Value(3)),
                    default=Value(4),
                    output_field=IntegerField()
                ),
                total_required=Sum('orderpackage__quantity'),
                total_available=Sum(
                    Case(
                        When(
                            Q(orderpackage__package__quantity__gte=F('orderpackage__quantity') + F('orderpackage__package__reserved_quantity')),
                            then=F('orderpackage__quantity')
                        ),
                        When(
                            Q(orderpackage__package__quantity__lt=F('orderpackage__quantity') + F('orderpackage__package__reserved_quantity')),
                            then=F('orderpackage__package__quantity') - F('orderpackage__package__reserved_quantity')
                        ),
                        default=Value(0),
                        output_field=IntegerField()
                    )
                )
            )
            .order_by('due_date', 'status_priority', 'total_available')
        )

        open_orders_with_progress = []
        for order in open_orders:
            open_orders_with_progress.append({
                'order': order,
                'stock_info': order.items_stock_info()
            })

        closed_orders = []
    else:
        open_orders_with_progress = []
        closed_orders = Order.objects.filter(closed_at__isnull=False).order_by('-closed_at')

    context = {
        'order_status': order_status,
        'open_orders': open_orders_with_progress,
        'closed_orders': closed_orders,
    }
    return render(request, 'main_dashboard.html', context)
