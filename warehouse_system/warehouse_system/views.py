from orders.models import Order, OrderPackage, User, Package
from django.utils import timezone
from django.shortcuts import render, redirect
from django.db import transaction
from django.contrib.auth.decorators import login_required
from datetime import datetime
import csv, io, uuid
from django.contrib import messages
from .forms import CsvUploadForm
from django.http import HttpResponse
from users.views import permission_required_message


@login_required(login_url="/users/login/")
def main_dashboard(request):
    """Generate view for the main dashboard page with all orders from the database, apply default sorting based on priority (due date/order status)."""
    open_orders_with_progress = []
    order_status = request.GET.get('order_status', 'open')
    company = request.GET.get('company', '').strip()
    author = request.GET.get('author', '').strip()
    collected_by = request.GET.get('collected_by', '').strip()
    assigned_to = request.GET.get('assigned_to', '').strip()
    closed_by = request.GET.get('closed_by', '').strip()
    deleted_by = request.GET.get('deleted_by', '').strip()
    order_id = request.GET.get('order_id','').strip()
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

    assigned_orders = []
    if order_status == 'my_assigned':
        assigned_orders_list = Order.objects.filter(assigned_to=request.user, status__in=['pending', 'processing'], closed_at__isnull=True, is_deleted=False).order_by('status')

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

@login_required(login_url="/users/login/")
@permission_required_message("orders.can_upload_orders_csv", redirect_url="main_dashboard")
@permission_required_message("orders.can_upload_packages_csv", redirect_url="main_dashboard")
def upload_csv_data(request):
    """Allow users to populate the warehouse with data from PROPERLY FORMATTED .csv file."""
    if request.method == "POST":
        form = CsvUploadForm(request.POST, request.FILES)
        if form.is_valid():
            file = request.FILES["file"]
            model_type = form.cleaned_data["model_type"]
            data = io.StringIO(file.read().decode("utf-8"))
            reader = csv.DictReader(data)
            
            with transaction.atomic():
                try:
                    if model_type == "package":
                        for row in reader:
                            try:
                                package = Package(
                                    package_id=uuid.UUID(row["package_id"]),
                                    name=row["name"],
                                    quantity=row["quantity"],
                                    stock_limit=row["stock_limit"],
                                    location_shelf_number=row["location_shelf_number"],
                                    location_position_package_number=row["location_position_package_number"],
                                    location_level=row["location_level"],
                                    weight=row["weight"],
                                    length=row["length"],
                                    width=row["width"],
                                    height=row["height"],
                                    author=request.user
                                )
                                package.save(user=request.user)
                            except Exception as e:
                                messages.error(request, f"Error uploading package #{row["package_id"]}): {e}")

                    elif model_type == "order":
                        for row in reader:
                            try:
                                order, _ = Order.objects.get_or_create(
                                    order_id=uuid.UUID(row["order_id"]),
                                    company=row["company"],
                                    due_date=datetime.fromisoformat(row["due_date"]).date(),
                                    author = request.user
                                )
                                
                                package = Package.objects.get(package_id=uuid.UUID(row["package_id"]))
                                OrderPackage.objects.create(
                                    order=order,
                                    package=package,
                                    quantity=int(row["quantity"]),
                                )
                                order.save(user=request.user)
                            except Exception as e:
                                messages.error(request, f"Error uploading order #{row["order_id"]}: {e}")
                except Exception as e:
                    messages.error(request, f"Error uploading file: {e}", extra_tags='csv')
                else:
                    messages.success(request, f"{model_type} CSV data imported", extra_tags='csv')
                    return redirect("upload_csv_data")

    else:
        form = CsvUploadForm()
    return render(request, "upload_csv_data.html", {"form": form})


@login_required(login_url="/users/login/")
@permission_required_message("orders.can_upload_orders_csv", redirect_url="main_dashboard")
def export_orders_csv(request):
    """Export all orders and their packages to a CSV file."""
    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    filename = f"orders_export_{timestamp}.csv"

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow(["order_id", "company", "due_date", "package_id", "quantity"])

    orders = Order.objects.filter(is_deleted=False).prefetch_related("orderpackage_set__package")

    for order in orders:
        order_packages = order.orderpackage_set.all()
        for op in order_packages:
            writer.writerow([
                str(order.order_id),
                order.company,
                order.due_date.isoformat(),
                str(op.package.package_id),
                op.quantity,
            ])

    return response


@login_required(login_url="/users/login/")
@permission_required_message("orders.can_upload_packages_csv", redirect_url="main_dashboard")
def export_packages_csv(request):
    """Export all packages to a CSV file."""
    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    filename = f"packages_export_{timestamp}.csv"

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        "package_id", "name", "quantity", "stock_limit",
        "location_shelf_number", "location_position_package_number",
        "location_level", "weight", "length", "width", "height"
    ])

    packages = Package.objects.filter(is_deleted=False)

    for p in packages:
        writer.writerow([
            str(p.package_id),
            p.name,
            p.quantity,
            p.stock_limit,
            p.location_shelf_number,
            p.location_position_package_number,
            p.location_level,
            p.weight,
            p.length,
            p.width,
            p.height,
        ])

    return response