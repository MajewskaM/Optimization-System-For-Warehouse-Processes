#from django.http import HttpResponse
from orders.models import Order, OrderPackage
from django.utils import timezone
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import F, Value, IntegerField, Sum, Case, When, Q, ExpressionWrapper
from django.db.models.functions import Coalesce
from datetime import timedelta, datetime


@login_required(login_url="/users/login/")
def main_dashboard(request):
    open_orders_with_progress = []
    order_status = request.GET.get('order_status', 'open')
    company = request.GET.get('company', '').strip()
    author = request.GET.get('author', '').strip()
    days = request.GET.get('days', '').strip()
    order_id = request.GET.get('order_id','').strip() #change into name of order later
    status = request.GET.get('status','').strip()
    sort_by = request.GET.get('sort_by', '').strip()

    orders_filter = Order.objects.all()

    if order_status == 'open':
        orders_filter = orders_filter.filter(closed_at__isnull=True, is_deleted=False)
    else:
        orders_filter = orders_filter.filter(closed_at__isnull=False, is_deleted=False)


    if company:
        orders_filter = orders_filter.filter(company__icontains=company)
    if author:
        orders_filter = orders_filter.filter(author__username__icontains=author)
    if order_id:
        orders_filter = orders_filter.filter(order_id__icontains=order_id)
    if status:
        orders_filter = orders_filter.filter(status__icontains=status)

    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    due_start_date = request.GET.get('due_start_date')
    due_end_date = request.GET.get('due_end_date')

    if start_date:
        try:
            orders_filter = orders_filter.filter(created_at__gte=datetime.strptime(start_date, "%Y-%m-%d").date())
        except ValueError:
            pass
    if end_date:
        try:
            orders_filter = orders_filter.filter(created_at__lte=datetime.strptime(end_date, "%Y-%m-%d").date())
        except ValueError:
            pass

    if due_start_date:
        try:
            orders_filter = orders_filter.filter(due_date__gte=datetime.strptime(due_start_date, "%Y-%m-%d").date())
        except ValueError:
            pass
    if due_end_date:
        try:
            orders_filter = orders_filter.filter(due_date__lte=datetime.strptime(due_end_date, "%Y-%m-%d").date())
        except ValueError:
            pass
    
    
    if order_status == 'open':
        open_orders = (
            orders_filter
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
                        When(Q(available_diff__gte=0), then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField()
                    )
                ),
                total_items_missing=Sum(
                    Case(
                        When(
                            Q(available_diff__lt=0),
                            then=ExpressionWrapper(
                                F('orderpackage__quantity') - (
                                    F('orderpackage__package__quantity') -
                                    Coalesce(F('orderpackage__package__reserved_quantity'), Value(0))
                                ),
                                output_field=IntegerField()
                            )
                        ),
                        default=Value(0),
                        output_field=IntegerField()
                    )
                )
            )
        )

        ordering = {
            'created_at': ['created_at'],
            'company': ['company'],
            'status': ['status_priority'],
        }.get(sort_by, ['due_date', 'status_priority', '-num_packages_can_be_completed', 'total_items_missing'])
        open_orders = open_orders.order_by(*ordering)

        closed_orders = Order.objects.filter(closed_at__isnull=False, is_deleted=False).order_by('-closed_at')
        today = timezone.now().date()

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
                if item.package.related_open_orders():
                    order.reserved = True
                    break
            open_orders_with_progress.append({
                'order': order,
                'stock_info': order.items_stock_info()
            })
    else:
        ordering_closed = {
            'created_at': ['created_at'],
            'company': ['company'],
            'status': ['status'],
        }.get(sort_by, ['-closed_at'])
        closed_orders = orders_filter.order_by(*ordering_closed)
    
    context = {
        'order_status': order_status,
        'open_orders': open_orders_with_progress,
        'closed_orders': closed_orders,
        'company': company,
        'author': author,
        'start_date': start_date,
        'end_date': end_date,
        'due_start_date': due_start_date,
        'due_end_date': due_end_date,
        'order_status_choices': Order.ORDER_STATUS_CHOICES,
        'sort_by': sort_by,
    }
    return render(request, 'main_dashboard.html', context)