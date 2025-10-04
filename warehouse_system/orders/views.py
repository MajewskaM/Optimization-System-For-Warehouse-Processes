from django.shortcuts import render, redirect, get_object_or_404, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from .models import Order, OrderPackage, Package
from django.contrib.auth.decorators import login_required, permission_required
from . import forms
from django.db import transaction
from django.contrib import messages
from django.utils import timezone
from datetime import datetime
from uuid import UUID
from .forms import AssignUserForm
from warehouse_utils.warehouse_graph import warehouse_graph
from django.core.exceptions import ValidationError
import json
from django.conf import settings
from users.views import permission_required_message


@login_required(login_url="/users/login/")
@permission_required_message("orders.view_order", redirect_url="main_dashboard")
def order_detail(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    packages = OrderPackage.objects.filter(order=order).select_related('package').order_by('-quantity')
    assign_form = AssignUserForm()
    # Determine the next URL to 'redirect to' after an action:
    # use'next' query parameter; use the HTTP referer (previous page); or fallback to the default warehouse page.
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or reverse('main_dashboard')

    packages_with_stock = []
    for item in packages:
        available = item.package.quantity - item.package.reserved_quantity
        item.available_quantity = available
        item.can_be_completed = available >= item.quantity
        item.reserved_for_this_order = item.quantity if order.status == 'processing' else 0
        reserved_in_orders = (
            item.package.related_open_orders()
            .exclude(order=order) # exclude current order
            .filter(order__status='processing')
        )
        item.reserved_elsewhere = [
            {
                'order_id': order.order.order_id,
                'company': order.order.company,
                'due_date': order.order.due_date,
                'quantity': order.quantity
            }
            for order in reserved_in_orders
        ]
        packages_with_stock.append(item)
    if request.method == "POST":
        if 'cancel_order' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.cancel_order"):
                messages.error(request, "You do not have permission to cancel orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
            
            with transaction.atomic():
                for item in packages:
                    package = item.package
                    if item.is_collected:
                        package.quantity += item.quantity
                        messages.success(request, "Order has been cancelled and items returned to stock.")
                        package.save(user=request.user)
                        # reset collection flag
                        item.is_collected = False
                        item.save(user=request.user)
                    else:
                        if order.status == 'processing':
                            package.reserved_quantity -= item.quantity
                            if package.reserved_quantity < 0:
                                package.reserved_quantity = 0
                            messages.success(request, "Order has been cancelled and reservations cleared.")
                            package.save(user=request.user)

                order.status = 'cancelled'
                order.closed_by = request.user
                order.closed_at = timezone.now()
                order.save(user=request.user)
            
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'start_collecting' in request.POST:
            # proceed with collection only if all weights are set
            if warehouse_graph.all_edges_have_weights():
                if order.status == 'processing':
                    # to not re-reserve items
                    messages.info(request, "Continuing collection.")
                    return redirect('orders:collect_package', order_id=order.order_id)

                elif order.status == 'pending':
                    # reserve items only for the first time
                    insufficient_stock = []
                    for item in packages:
                        available = item.package.quantity - item.package.reserved_quantity
                        if available < item.quantity:
                            insufficient_stock.append(
                                f"{item.package.name} (needed: {item.quantity}, available: {available}, in stock: {item.package.quantity})"
                            )
                    if insufficient_stock:
                        messages.error(
                            request,
                            f"Cannot start collecting, insufficient stock for: {', '.join(insufficient_stock)}"
                        )
                        return redirect('orders:order_detail', order_id=order.order_id)

                    with transaction.atomic():
                        if order.status == 'pending':
                            for item in packages:
                                package = item.package
                                package.reserved_quantity += item.quantity
                                package.save(user=request.user)
                                item.is_collected = False
                                item.save(user=request.user)
                                
                            order.collected_by = request.user
                            order.collected_at = timezone.now()
                            order.save(user=request.user)
                            messages.success(request, "Started collecting. Packages reserved.")
                        elif order.status == 'processing':
                            messages.info(request, "Continuing collection. Packages were already reserved.")
                    return redirect('orders:collect_package', order_id=order.order_id)
            else:
                messages.error(request, f"Cannot start collection process: warehouse schema is invalid. Contact system administrator.")
                return redirect('orders:order_detail', order_id=order.order_id)

        if 'cancel_collection' in request.POST:
            with transaction.atomic():
                order.cancel_collection(request.user)
            messages.success(request, "Collection cancelled. Reservations cleared, items returned to stock.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'complete_order' in request.POST:
            with transaction.atomic():
                order.status = 'completed'
                order.closed_by = request.user
                order.closed_at = timezone.now()
                order.save(user=request.user)
            messages.success(request, "Moved to closed orders.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'edit_order' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("user.change_order"):
                messages.error(request, "You do not have permission to edit orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
            
            if order_id:
                return redirect("orders:order_edit", order_id=order_id)
            
        if 'reopen_order' in request.POST:
            with transaction.atomic():
                if order.status == 'completed':
                    order.status = 'collected'
                elif order.status == 'cancelled':
                    order.status = 'pending'
                order.closed_by = None
                order.closed_at = None
                order.save(user=request.user) 
            messages.success(request, "Moved to open orders.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        if 'delete_order' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.delete_order_soft"):
                messages.error(request, "You do not have permission to delete orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
            
            with transaction.atomic():
                order.delete(request.user)
            messages.success(request, "Order moved to bin.")
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts=None):
                return redirect(next_url)
            return redirect('main_dashboard')
        
        if 'restore_order' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.restore_order"):
                messages.error(request, "You do not have permission to restore orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
    
            with transaction.atomic():
                order.restore(request.user)
            messages.success(request, "Order restored.")
            form = forms.OrderStatusForm(instance=order)
        
        if 'delete_order_permanently' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.delete_order_permanently"):
                messages.error(request, "You do not have permission to permanently delete orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
    
            with transaction.atomic():
                order.delete(hard_delete=True)
            messages.success(request, f"Order {order_id} has been permanently deleted.")
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts=None):
                return redirect(next_url)
            return redirect("bin:deleted_items")
        
        if 'assign_user' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.assign_order"):
                messages.error(request, "You do not have permission to assign or unassign orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
            
            assign_form = AssignUserForm(request.POST)
            if assign_form.is_valid():
                user = assign_form.cleaned_data['user']
                try:
                    with transaction.atomic():
                        order.assign_to_user(user=user, request_user=request.user)
                        messages.success(request, f"User: {user} has been assigned to this order.")
                    return redirect('orders:order_detail', order_id=order.order_id)
                except ValidationError as e:
                    messages.error(request, str(e))

        if 'assign_me' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.assign_order"):
                messages.error(request, "You do not have permission to assign or unassign orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
            
            try:
                with transaction.atomic():
                    order.assign_to_user(user=request.user, request_user=request.user)
                    messages.success(request, "You have been assigned to this order.")
                    return redirect('orders:order_detail', order_id=order.order_id)
            except ValidationError as e:
                    messages.error(request, str(e))

        if 'unassign' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.assign_order"):
                messages.error(request, "You do not have permission to assign or unassign orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
            
            with transaction.atomic():
                user = order.assigned_to
                order.assigned_to = None
                order.save(user=request.user)
            messages.success(request, f"User: {user} has been unassigned from this order.")
            return redirect('orders:order_detail', order_id=order.order_id)

    else:
        form = forms.OrderStatusForm(instance=order)

    return render(request, 'orders/order_detail.html', {'order': order, 'packages': packages_with_stock, 'stock_info' : order.items_stock_info(), 'status_form': form, 'assign_form': assign_form})

@login_required(login_url="/users/login/")
@permission_required_message("orders.add_order", redirect_url="main_dashboard")
def order_new(request):
    cloned_data = request.session.pop('cloned_order_data', None)

    if request.method == "POST":
        form = forms.CreateOrder(request.POST, request.FILES)
        order = Order()
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(request.POST, instance=order)

        if form.is_valid() and formset.is_valid():
            # save with user
            with transaction.atomic():
                new_order = form.save(commit=False)
                new_order.author = request.user
                new_order.save(user=request.user)

                formset.instance = new_order
                formset.save()
            messages.success(request, "Order added.")
            return redirect('main_dashboard')
        else:
            messages.error(request, "Invalid form.")
    else:
        if cloned_data:
            due_date_str = cloned_data.get('due_date')
            due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date() if due_date_str else None

            form = forms.CreateOrder(initial={
                'company': cloned_data['company'],
                'due_date': due_date,
                'notes': cloned_data.get('notes', '')
            })
            formset_class = forms.get_order_package_formset()
            
            # add packages to form manually
            formset = formset_class(
                initial=[
                    {
                        'package': Package.objects.get(package_id=UUID(p['package'])),
                        'quantity': p['quantity']
                    }
                    for p in cloned_data.get('packages', [])
                ]
            )

        else:
            form = forms.CreateOrder()
            formset_class = forms.get_order_package_formset()
            formset = formset_class()

    return render(request, 'orders/order_new.html', { 'form' : form, 'formset' : formset})

@login_required(login_url="/users/login/")
@permission_required_message("orders.edit_order", redirect_url="orders:order_detail")
def order_edit(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)

    if request.method == "POST":
        form = forms.CreateOrder(request.POST, instance=order)
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(request.POST, instance=order)

        if form.is_valid() and formset.is_valid():
            if not any([form.cleaned_data and not form.cleaned_data.get('DELETE', False) for form in formset.forms]):
                form.add_error(None, "Order must contain at least one package.")
            else:
                updated_order = form.save(commit=False)
                updated_order.save(user=request.user)
                formset.instance = updated_order
                formset.save()
                return redirect('orders:order_detail', order_id=order.order_id)
    else:
        form = forms.CreateOrder(instance=order)
        formset_class = forms.get_order_package_formset(instance=order)
        formset = formset_class(instance=order)

    return render(request, 'orders/order_edit.html', {
        'form': form,
        'formset': formset,
        'order': order,
    })

@login_required(login_url="/users/login/")
def closed_orders(request):
    closed_orders = Order.objects.filter(status__in=['completed', 'cancelled']).order_by('-closed_at', 'status')
    return render(request, 'orders/closed_orders.html', {
        'closed_orders': closed_orders
    })

@login_required(login_url="/users/login/")
def collect_package(request, order_id):
    # helper funtion to fallback safely any errors that might appear during collection process 
    def _fallback_collection_error(error):
        messages.error(request, f"An unexpected error occurred: {error}, cancelling collection process...")
        with transaction.atomic():
            order.cancel_collection(request.user)
        return redirect('orders:order_detail', order_id=order.order_id)

    order = get_object_or_404(Order, order_id=order_id)
    order_packages = list(OrderPackage.objects.filter(order=order).select_related('package'))
    
    if order.status == 'pending':
        order.start_collecting(request.user)
    
    # Get the list of packages for this order
    node_order_package_dict = warehouse_graph.map_graph_nodes_to_orderpackage(order_packages)
        
    # Only compute TSP path if it hasn't been computed yet
    # TODO: this should be able to store multiple paths used to collect this order (this includes cases when one order needs to be stored on multiple pallets)
    if not order.collection_path:
        try:

            tsp_order = warehouse_graph.find_shortest_collection_path(list(node_order_package_dict.keys()))

            # Map graph nodes from tsp_order to OrderPackage ids
            temp_path_of_ids = [str(node_order_package_dict[node].id) for node in tsp_order if node in node_order_package_dict]
            
            order.set_pallets(request.user, temp_path_of_ids)

            order.collection_path = temp_path_of_ids
            # order.collection_path = order.set_pallets(request.user, order.collection_path) # list of lists with packages to be placed on each pallet [[first pallet], [secon pallet], [...]]

            order.graph_path = warehouse_graph.get_full_graph_path(tsp_order)

            # Reset current_collecting_index if the path has changed
            order.current_collecting_index = 0

            # Update fields in db
            order.save(update_fields=["collection_path", "graph_path", "current_collecting_index"])

        except Exception as e:
            return _fallback_collection_error(e)

    all_order_packages = OrderPackage.objects.filter(id__in=order.collection_path).select_related("package")
    
    # Get next item (OrderPackage object) to collect based on saved current_collecting_index
    try:
        next_op_id = order.collection_path[order.current_collecting_index]
        next_item = OrderPackage.objects.select_related("package").get(id=next_op_id)
    except (IndexError, OrderPackage.DoesNotExist):
        next_item = None
    # determine if we should show path segement or package pallet packing to the user for this package
    arrived_at_location = request.session.get(f"arrived_{order_id}", False)

    boxes_to_render = []
    current_graph_segment = []
    if not arrived_at_location:
        # extract graph path segment from full path stored in collection_path (last collected node to the next package, displayed for user)
        if order.graph_path and order.collection_path:
            try:
                # if we already collected all packages (index out of bounds) and arrived_at_location is True
                # show path to PALLET:DROP, not package
                if order.current_collecting_index >= len(order.collection_path):
                    next_graph_node = order.graph_path[-1]
                else:
                    # from order_package id get relative package’s graph node
                    next_graph_node = next(
                        node for node, order_package in node_order_package_dict.items()
                        if str(order_package.id) == order.collection_path[order.current_collecting_index]
                    )

                # display pallet take or previous node as start_node in highlighted segment
                if order.current_collecting_index == 0:
                    start_node = order.graph_path[0]
                else:
                    prev_graph_node = next(
                        node for node, order_package in node_order_package_dict.items()
                        if str(order_package.id) == order.collection_path[order.current_collecting_index - 1]
                    )
                    start_node = prev_graph_node

                # extract path segement from graph_path
                start_node_id = order.graph_path.index(start_node)
                end_node_id = order.graph_path.index(next_graph_node)
                current_graph_segment = order.graph_path[start_node_id : end_node_id + 1]
            except (IndexError, StopIteration, ValueError) as e:
                current_graph_segment = []
                _fallback_collection_error(e)
    else:
        # All items from a list has been collected and user arrived at pallet:drop
        if not next_item:
            # get all OrderPackages objects for all IDs stored current collection_path, this excludes pallet drop, take nodes
            with transaction.atomic():
                for item in all_order_packages:
                    package = item.package
                    package.quantity -= item.quantity
                    package.reserved_quantity -= item.quantity
                    package.save(user=request.user)
                order.status = 'collected'
                order.collected_by = request.user
                order.collected_at = timezone.now()
                order.save(user=request.user)
            messages.info(request, "Order fully collected.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        collected_map = {str(op.id): op.collected_quantity for op in all_order_packages}
        
        next_rendered = False

        for box in order.placements[0]["boxes"]:
            pkg_id = box.get("package_index")
            total_collected = collected_map.get(pkg_id, 0)

            if total_collected > 0:
                # already collected
                boxes_to_render.append({**box, "color": "#888888", "opacity": 0.5, "border": "1px solid #555555"})
                collected_map[pkg_id] -= 1
            elif not next_rendered:
                # to be collected in next 'move'
                boxes_to_render.append({**box, "color": "#ff0000", "opacity": 1, "border": "1px solid #ff0000"})
                next_rendered = True

    collected_count = sum(p.collected_quantity for p in all_order_packages)
    total_count = sum(p.quantity for p in all_order_packages)

    if request.method == "POST":
        if 'package_collected' in request.POST:
            with transaction.atomic():
                next_item.collected_quantity += 1
                if next_item.collected_quantity >= next_item.quantity:
                    next_item.is_collected = True
                    order.current_collecting_index += 1 # current_collecting_index needs to indicate next package in a list
                    request.session[f"arrived_{order_id}"] = False # indicate that user needs to go to new location
                    messages.success(request, "Package collected.")
                next_item.save(user=request.user)
                order.save(user=request.user)
            return redirect('orders:collect_package', order_id=order_id)
        
        elif 'cancel_collection' in request.POST:
            with transaction.atomic():
                order.cancel_collection(request.user)
            request.session[f"arrived_{order_id}"] = False # indicate that user needs to go to new location
            messages.success(request, "Collection cancelled. Reservations cleared.")
            return redirect('orders:order_detail', order_id=order_id)
        
        elif 'back_to_order' in request.POST:
            messages.info(request, "Returned to order details.")
            request.session[f"arrived_{order_id}"] = False # indicate that user needs to go to new location
            return redirect('orders:order_detail', order_id=order_id)
        
        # check if user confimed his location
        elif "confirm_location" in request.POST:
            request.session[f"arrived_{order_id}"] = True
            return redirect("orders:collect_package", order_id=order_id)

    try:
        with open(settings.MAPPING_PATH, "r") as f:
            saved_mapping = json.load(f)
    except FileNotFoundError as e:
        saved_mapping = "{}"
        messages.error(request, "There was an issue loading collection path. Contact system administrator.")
        _fallback_collection_error(e)

    return render(
        request,
        'orders/collect_package.html',
        {
            'order': order,
            'package': next_item,
            'collected_count': collected_count,
            'total_count': total_count,
            'mapping_json': json.dumps(saved_mapping.get("nodes", {})),
            'graph_path_json': json.dumps(order.graph_path or []),
            'saved_scale': saved_mapping.get("scale", 1.0),
            'segment_path_json': json.dumps(current_graph_segment),
            'boxes_json': json.dumps(boxes_to_render),
            'PALLET_DIMS': json.dumps(settings.PALLET_DIMS),
            "arrived_at_location": arrived_at_location,
        }
    )

@login_required(login_url="/users/login/")
@permission_required_message("orders.clone_order", redirect_url="main_dashboard")
def clone_order(request, order_id):
    original_order = get_object_or_404(Order, pk=order_id)

    if request.method == "POST":
        if 'clone_order' in request.POST:
            # store data in session
            request.session['cloned_order_data'] = {
                'company': original_order.company,
                'due_date': original_order.due_date.isoformat() if original_order.due_date else None,
                'notes': original_order.notes or '',
                'packages': [
                    {
                        'package': str(op.package.package_id),
                        'quantity': op.quantity,
                    } for op in original_order.orderpackage_set.all()
                ]
            }
            messages.success(request, f"Order {original_order.company}_{original_order.due_date} cloned.")
            return redirect('orders:order_new')
    return redirect('main_dashboard')
