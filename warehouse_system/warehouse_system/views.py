#from django.http import HttpResponse
from orders.models import Order, OrderPackage
from django.utils import timezone
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import F, Value, IntegerField, Sum, Case, When, Q, ExpressionWrapper
from django.db.models.functions import Coalesce


@login_required(login_url="/users/login/")
def main_dashboard(request):
    order_status = request.GET.get('order_status', 'open')
    open_orders = (
        Order.objects.filter(closed_at__isnull=True)
        .annotate(
            available_diff=ExpressionWrapper(
                F('orderpackage__package__quantity') -
                Coalesce(F('orderpackage__package__reserved_quantity'), Value(0)) -
                F('orderpackage__quantity'),
                output_field=IntegerField()
            )
        )
        .annotate(
            status_priority=Case(
                When(status='collected', then=Value(1)),
                When(status='processing', then=Value(2)),
                When(status='pending', then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            ),
            num_packages_can_be_completed=Sum(
                Case(
                    When(
                        Q(available_diff__gte=0),
                        then=Value(1)
                    ),
                    default=Value(0),
                    output_field=IntegerField()
                )
            ),
            total_items_missing=Sum(
                Case(
                    When(
                        Q(available_diff__lt=0),
                        then=ExpressionWrapper(
                            F('orderpackage__quantity') -
                            (F('orderpackage__package__quantity') -
                             Coalesce(F('orderpackage__package__reserved_quantity'), Value(0))),
                            output_field=IntegerField()
                        )
                    ),
                    default=Value(0),
                    output_field=IntegerField()
                )
            )
        )
        .order_by(
            'due_date',
            'status_priority',
            '-num_packages_can_be_completed',
            'total_items_missing'
        )
    )


    # for order in open_orders:
    #     print(f"Order ID: {order.company}")
    #     print(f"  Due date: {order.due_date}")
    #     print(f"  Status: {order.status}")
    #     print(f"  Status Priority: {order.status_priority}")
    #     print(f"  Num packages can be completed: {order.num_packages_can_be_completed}")
    #     print(f"  Total total_items_missing: {order.total_items_missing}")
    #     print("---")

    closed_orders = Order.objects.filter(closed_at__isnull=False).order_by('-closed_at')
    today = timezone.now().date()

    open_orders_with_progress = []
    for order in open_orders:
        if order.due_date and order.due_date < today and order.status not in ('completed', 'cancelled'):
            order.is_overdue = True
            order.overdue_days = (today - order.due_date).days
        else:
            order.is_overdue = False
        
        packages = OrderPackage.objects.filter(order=order).select_related('package')
        order.reserved = False
        for item in packages:
            available = item.package.quantity - item.package.reserved_quantity
            item.available_quantity = available
            item.can_be_completed = available >= item.quantity
            item.reserved_for_this_order = item.quantity if order.status == 'processing' else 0
            if item.package.reserved_orders():
                order.reserved = True
                break
        open_orders_with_progress.append({
            'order': order,
            'stock_info': order.items_stock_info()
        })
    
    context = {
        'order_status': order_status,
        'open_orders': open_orders_with_progress,
        'closed_orders': closed_orders,
    }
    return render(request, 'main_dashboard.html', context)