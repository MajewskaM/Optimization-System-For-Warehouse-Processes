#from django.http import HttpResponse
from orders.models import Order, OrderPackage
from django.utils import timezone
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import F, Value, IntegerField, Sum, Case, When, Q, ExpressionWrapper
from django.db.models.functions import Coalesce
from datetime import timedelta, datetime
from django.contrib.auth.models import User


@login_required(login_url="/users/login/")
def main_dashboard(request):
    open_orders_with_progress = []
    # assigned_orders = Order.objects.filter(assigned_to=request.user, status='pending')
    order_status = request.GET.get('order_status', 'open')
    company = request.GET.get('company', '').strip()
    author = request.GET.get('author', '').strip()
    collected_by = request.GET.get('collected_by', '').strip()
    assigned_to = request.GET.get('assigned_to', '').strip()
    closed_by = request.GET.get('closed_by', '').strip()
    deleted_by = request.GET.get('deleted_by', '').strip() 
    days = request.GET.get('days', '').strip()
    order_id = request.GET.get('order_id','').strip() #change into name of order later
    status = request.GET.get('status','').strip()
    sort_by = request.GET.get('sort_by', '').strip()

    orders_filter = Order.objects.all()
    users = User.objects.all()

    if order_status == 'open':
        orders_filter = orders_filter.filter(closed_at__isnull=True, is_deleted=False)
    else:
        orders_filter = orders_filter.filter(closed_at__isnull=False, is_deleted=False)


    if company:
        orders_filter = orders_filter.filter(company__icontains=company)
    if author:
        orders_filter = orders_filter.filter(author__username__icontains=author)
    if collected_by:
        orders_filter = orders_filter.filter(collected_by__username__icontains=collected_by)
    if closed_by:
        orders_filter = orders_filter.filter(closed_by__username__icontains=closed_by)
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
    
    #######################
    assigned_orders = []
    if order_status == 'my_assigned':
        assigned_orders_list = Order.objects.filter(assigned_to=request.user, status='pending', closed_at__isnull=True, is_deleted=False)

        for order in assigned_orders_list:
            order.is_overdue = bool(order.due_date and order.due_date < timezone.now().date())
            order.overdue_days = (timezone.now().date() - order.due_date).days if order.is_overdue else 0
            order.stock_info = order.items_stock_info()

            assigned_orders.append(order)
    
    today = timezone.now().date()
    if order_status == 'open':
        open_orders = list(orders_filter)

        for order in open_orders:
            order_packages = list(OrderPackage.objects.filter(order=order).select_related('package'))

            num_packages_can_be_completed = 0
            total_items_missing = 0

            for item in order_packages:
                reserved_qty = item.package.reserved_quantity or 0
                available_diff = item.package.quantity - reserved_qty - item.quantity

                if available_diff >= 0:
                    num_packages_can_be_completed += 1
                else:
                    total_items_missing += item.quantity - (item.package.quantity - reserved_qty)

            order.num_packages_can_be_completed = num_packages_can_be_completed
            order.total_items_missing = total_items_missing

            # status priority
            status_priority = {
                'collected': 1,
                'processing': 2,
                'pending': 3,
            }.get(order.status, 4)
            order.status_priority = status_priority

        ordering_key_map = {
            'created_at': lambda x: x.created_at,
            'company': lambda x: x.company.lower() if x.company else '',
            'status': lambda x: x.status_priority,
        }

        default_order = lambda x: (
            x.due_date,
            x.status_priority,
            -x.num_packages_can_be_completed,
            x.total_items_missing,
        )

        sort_key = ordering_key_map.get(sort_by, default_order)
        open_orders.sort(key=sort_key)

        for order in open_orders:
            order.is_overdue = bool(order.due_date and order.due_date < today and order.status not in ('completed', 'cancelled'))
            order.overdue_days = (today - order.due_date).days if order.is_overdue else 0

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

        closed_orders = Order.objects.filter(closed_at__isnull=False, is_deleted=False).order_by('-closed_at')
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
        'collected_by': collected_by,
        'assigned_to': assigned_to,
        'closed_by': closed_by,
        'deleted_by': deleted_by,    
        'start_date': start_date,
        'end_date': end_date,
        'due_start_date': due_start_date,
        'due_end_date': due_end_date,
        'open_order_status_choices': Order.OPEN_ORDER_STATUSES,
        'closed_order_status_choices': Order.CLOSED_ORDER_STATUSES,
        'sort_by': sort_by,
        'assigned_orders': assigned_orders,
        'users': users,
    }
    return render(request, 'main_dashboard.html', context)