from django.shortcuts import render, redirect, get_object_or_404, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from .models import Order, OrderPackage, Package
from django.contrib.auth.decorators import login_required
from . import forms
from django.db import transaction
from django.contrib import messages
from django.utils import timezone
from datetime import datetime
from uuid import UUID
from .forms import AssignUserForm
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
        
        elif 'start_collecting' in request.POST:
            # proceed with collection only if all weights are set
            if settings.warehouse_graph.all_edges_have_weights():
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
                            # check if there are packages that needs special handling (not fitting standard pallete dimensions)
                            order_packages = list(OrderPackage.objects.filter(order=order, package__fits_on_standard_pallet=True).select_related('package'))
                            
                            if not order_packages: 
                                messages.error(request, f"All packages needs to handled separately (they don't fit the pallete standard dimensions)")
                                return redirect('orders:order_detail', order_id=order.order_id)
                            for item in packages:
                                package = item.package
                                package.reserved_quantity += item.quantity
                                package.save(user=request.user)
                                if item.package.fits_on_standard_pallet:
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

        elif 'cancel_collection' in request.POST:
            with transaction.atomic():
                order.cancel_collection(request.user)
            messages.success(request, "Collection cancelled. Reservations cleared, items returned to stock.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        elif 'complete_order' in request.POST:
            with transaction.atomic():
                order.status = 'completed'
                order.closed_by = request.user
                order.closed_at = timezone.now()
                order.save(user=request.user)
            messages.success(request, "Moved to closed orders.")
            return redirect('orders:order_detail', order_id=order.order_id)
        
        elif 'edit_order' in request.POST:
            # permissions are checked at view level
            return redirect("orders:order_edit", order_id=order_id)
            
        elif 'reopen_order' in request.POST:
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
        
        elif 'delete_order' in request.POST:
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
        
        elif 'restore_order' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("orders.restore_order"):
                messages.error(request, "You do not have permission to restore orders.")
                return redirect("orders:order_detail", order_id=order.order_id)
    
            with transaction.atomic():
                order.restore(request.user)
            messages.success(request, "Order restored.")
            form = forms.OrderStatusForm(instance=order)
        
        elif 'delete_order_permanently' in request.POST:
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
        
        elif 'assign_user' in request.POST:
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

        elif 'assign_me' in request.POST:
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

        elif 'unassign' in request.POST:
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

        if 'confirm_package_collection' in request.POST:
            package_id = request.POST.get('confirm_package_collection')
            package = get_object_or_404(OrderPackage, id=package_id, order=order)

            with transaction.atomic():
                package.is_collected = True
                package.save(user=request.user)

                # Check if all packages are collected for this order
                if all(order_package.is_collected for order_package in OrderPackage.objects.filter(order=order)):
                    order.status = 'collected'
                    order.collected_by = request.user
                    order.collected_at = timezone.now()
                    order.save(user=request.user)
                    messages.success(request, "All packages collected. Order marked as collected.")
                else:
                    messages.success(request, f"Package '{package.package.name}' marked as collected.")

            return redirect('orders:order_detail', order_id=order.order_id)



    else:
        form = forms.OrderStatusForm(instance=order)

    any_package_fits = packages.filter(package__fits_on_standard_pallet=True).exists()

    return render(request, 'orders/order_detail.html', {'order': order, 'packages': packages_with_stock, 'stock_info' : order.items_stock_info(), 'status_form': form, 'assign_form': assign_form, 'any_package_fits': any_package_fits})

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
            
            cloned_packages = cloned_data.get('packages', [])

            # creating formset with as many empty forms as packages we're cloning
            formset_class = forms.get_order_package_formset(extra=len(cloned_packages))

            formset = formset_class(
                queryset=OrderPackage.objects.none(),
                initial=[
                    {
                        'package': Package.objects.get(package_id=UUID(pkg['package'])),
                        'quantity': pkg['quantity']
                    }
                    for pkg in cloned_packages
                ]
            )

        else:
            form = forms.CreateOrder()
            formset_class = forms.get_order_package_formset()
            formset = formset_class()

    return render(request, 'orders/order_new.html', { 'form' : form, 'formset' : formset})

@login_required(login_url="/users/login/")
@permission_required_message("orders.change_order", redirect_url="orders:order_detail")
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
    # include only packages fitting into the pallete, every other needs to be handled separately
    order_packages = list(OrderPackage.objects.filter(order=order, package__fits_on_standard_pallet=True).select_related('package'))
    if not order_packages: 
        messages.error(request, f"All packages needs to handled separately (they don't fit the pallete standard dimensions)")
        return redirect('orders:order_detail', order_id=order.order_id)

    if order.status == 'pending':
        order.start_collecting(request.user)
    
    # Get the list of packages for this order
    node_order_package_list = settings.warehouse_graph.graph_nodes_to_orderpackages(order_packages)

    # Only compute TSP path if it hasn't been computed yet
    if not order.collection_path:
        try:
            tsp_node_order, tsp_package_order = settings.warehouse_graph.find_shortest_collection_path(
                node_to_packages=node_order_package_list, heuristic_cutoff=settings.HEURISTIC_CUTOFF, weight_factor=settings.WEIGHT_FACTOR, 
                volume_factor=settings.VOLUME_FACTOR, distance_factor=settings.DISTANCE_FACTOR)
            # Map graph nodes from tsp_order to OrderPackage ids
            temp_path_of_ids = tsp_package_order
            print(tsp_node_order)
            print(tsp_package_order)
            # establish how packages are split into separate pallets
            pallet_collection = order.set_pallets(request.user, temp_path_of_ids)
            
            # Build collection path including pallet steps
            path_with_drop_pallet= settings.warehouse_graph.build_collection_with_quantities_from_tsp(temp_path_of_ids, pallet_collection)
            order.collection_path = path_with_drop_pallet
            
            # Turn back to node id format (not package id)
            id_to_node = {str(op.id): node for node, op in node_order_package_list}
            full_graph_path_input = []
            for x in path_with_drop_pallet:
                if isinstance(x, str) and x.startswith("PALLET:"):
                    full_graph_path_input.append(x)
                elif isinstance(x, str) and x in id_to_node:
                    full_graph_path_input.append(id_to_node[x])


            order.graph_path = settings.warehouse_graph.get_full_graph_path(full_graph_path_input)

            # Delete first TAKE and last DROP
            path_with_drop_pallet.pop(0)
            path_with_drop_pallet.pop(-1)

            # Reset current_collecting_index if the path has changed
            order.current_collecting_index = 0

            # Update fields in db
            order.save(update_fields=["collection_path", "graph_path", "current_collecting_index"])

        except Exception as e:
            return _fallback_collection_error(e)

    package_ids = []
    for step in order.collection_path:
        if not step.startswith("PALLET:"): # Do not take account drop/take just packages
            package_ids.append(step)

    all_order_packages = OrderPackage.objects.filter(order=order, id__in=package_ids).select_related("package")
    
    # Get next item (OrderPackage object) to collect based on saved current_collecting_index
    drop_take_pallet = False # Flag to indicate pallet drop/take action
    try:
        next_step = order.collection_path[order.current_collecting_index]
        if  not next_step.startswith("PALLET:"):
            try:
                next_item = OrderPackage.objects.filter(order=order).select_related("package").get(id=next_step)
                drop_take_pallet = False
            except OrderPackage.DoesNotExist:
                next_item = None
        else:
            next_item = next_step
            drop_take_pallet = True
    except (IndexError, OrderPackage.DoesNotExist):
        next_item = None

    if not next_item:
        # get all OrderPackages objects for all IDs stored current collection_path, this excludes pallet drop, take nodes
        with transaction.atomic():
            for item in all_order_packages:
                package = item.package
                package.quantity -= item.quantity
                package.reserved_quantity -= item.quantity
                package.save(user=request.user)
                item.is_collected = item.package.fits_on_standard_pallet  # only auto-mark pallet-fit ones
                item.save(user=request.user)

            # Mark order as collected only if all packages confirmed
            if all(package.is_collected for package in OrderPackage.objects.filter(order=order)):
                order.status = 'collected'
                order.collected_by = request.user
                order.collected_at = timezone.now()
                order.save(user=request.user)
                messages.info(request, "Order collected.")
            else:
                messages.warning(request, "Some oversized packages require manual confirmation before marking this order as collected.")
        return redirect('orders:order_detail', order_id=order.order_id)
    
    # determine if we should show path segement or package pallet packing to the user for this package
    arrived_at_location = request.session.get(f"arrived_{order_id}", False)

    boxes_to_render = []
    current_graph_segment = []
    current_pallet_index = None

    pallet_summary = {}    
    if not arrived_at_location:
        # extract graph path segment from full path stored in collection_path (last collected node to the next package, displayed for user)
        if order.graph_path and order.collection_path:
            try:
                current_id = order.current_collecting_index
                # from order_package id get relative package's graph node
                node = order.collection_path[current_id]

                if not node.startswith("PALLET:"):
                    # regular package ID, look up the corresponding graph node
                    next_graph_node = next(
                        n for n, order_package in node_order_package_list
                        if str(order_package.id) == node
                    )
                else:
                    # its a pallet action
                    next_graph_node = node

                # display pallet take or previous node as start_node in highlighted segment
                if order.current_collecting_index == 0:
                    start_node = order.graph_path[0]
                else:
                    prev_node = order.collection_path[current_id - 1]
                    if not prev_node.startswith("PALLET:"):
                        # package node, look up the corresponding graph node
                        prev_graph_node = next(
                            n for n, order_package in node_order_package_list
                            if str(order_package.id) == prev_node
                        )
                    else:
                        # its a pallet action
                        prev_graph_node = prev_node
                    start_node = prev_graph_node


                # extract path segement from graph_path
                start_node_id = order.graph_path.index(start_node)
                end_node_id = order.graph_path.index(next_graph_node)
                if start_node == "PALLET:DROP" and next_graph_node == "PALLET:TAKE":
                    current_graph_segment = [start_node, next_graph_node]

                    #saving state of package collection before drop
                    for pkg in all_order_packages:
                        pkg.collected_qty_drop = pkg.collected_quantity
                        pkg.save(update_fields=["collected_qty_drop"])
                else:
                    current_graph_segment = order.graph_path[start_node_id : end_node_id + 1]

                if current_graph_segment:
                    order.graph_path = order.graph_path[len(current_graph_segment)-1:]
            
                
            except (IndexError, StopIteration, ValueError) as e:
                current_graph_segment = []
                _fallback_collection_error(e)
    else:
        
        collected_map = {str(op.id): (op.collected_quantity - op.collected_qty_drop) for op in all_order_packages}
        next_rendered = False
        current_pkg_id = str(next_item.id) if isinstance(next_item, OrderPackage) else None
        
        occurrence_target = next_item.collected_quantity # how many have been collected overall
        remaining_needed = occurrence_target + 1 # we want the next occurrence slot

        count_so_far = 0
        current_pallet_index = None

        for idx, placement in enumerate(order.placements):
            for box in placement["boxes"]:
                if box.get("package_index") == current_pkg_id:
                    box_qty = box.get("quantity", 1)
                    count_so_far += box_qty
                    if remaining_needed <= count_so_far:
                        current_pallet_index = idx
                        break
            if current_pallet_index is not None:
                break

        if current_pallet_index is not None:
            for box in order.placements[current_pallet_index]["boxes"]:
                pkg_id = box.get("package_index")
                box_qty = box.get("quantity", 1)
                total_collected = collected_map.get(pkg_id, 0)

                # calculate remaining quantity on pallet
                remaining_qty = max(0, box_qty - total_collected)
                pallet_summary[pkg_id] = pallet_summary.get(pkg_id, 0) + remaining_qty

                # render boxes for UI
                if total_collected > 0:
                    boxes_to_render.append({
                        **box,
                        "color": "#888888",
                        "opacity": 0.5,
                        "border": "1px solid #555555",
                    })
                    collected_map[pkg_id] -= min(collected_map[pkg_id], box_qty)

                elif not next_rendered and pkg_id == current_pkg_id:
                    boxes_to_render.append({
                        **box,
                        "color": "#ff0000",
                        "opacity": 1,
                        "border": "1px solid #ff0000",
                    })
                    next_rendered = True
        
        request.session[f"pallet_summary_{order_id}"] = pallet_summary
        # Reset per-pallet counters (counts collected from this pallet so far)
        request.session[f"pallet_collected_{order_id}"] = {}

    collected_count = sum(p.collected_quantity for p in all_order_packages)
    total_count = sum(p.quantity for p in all_order_packages)

    if request.method == "POST":
        if 'package_collected' in request.POST:
            with transaction.atomic():
                if not isinstance(next_item, OrderPackage):
                    # shouldn't happen, but handle
                    order.current_collecting_index += 1
                    request.session[f"arrived_{order_id}"] = False
                else:
                    # increment global collected count
                    next_item.collected_quantity += 1
                    next_item.save(user=request.user)

                    # load pallet data saved earlier when pallet UI was rendered
                    pallet_summary = request.session.get(f"pallet_summary_{order_id}", {})
                    pallet_collected = request.session.get(f"pallet_collected_{order_id}", {})

                    pkg_key = str(next_item.id)
                    pallet_collected[pkg_key] = pallet_collected.get(pkg_key, 0) + 1
                    request.session[f"pallet_collected_{order_id}"] = pallet_collected 
                    
                    # if location stays the same
                    if pallet_collected.get(pkg_key, 0) >= pallet_summary.get(pkg_key, 0):
                        # if whole-order is fully collected, mark is_collected too
                        if next_item.collected_quantity >= next_item.quantity:
                            next_item.is_collected = True
                            next_item.save(user=request.user)

                        # advance to next step
                        prev_node = order.collection_path[order.current_collecting_index]
                        order.current_collecting_index += 1
                        request.session[f"arrived_{order_id}"] = False
                        prev_graph_node = None
                        next_graph_node = None

                        # look what are/were previous and next nodes in a graph
                        if not prev_node.startswith("PALLET:") and order.current_collecting_index < len(order.collection_path):
                            # from order_package id get relative package's graph nodes (prev/next)
                            next_node = order.collection_path[order.current_collecting_index]
                            if not next_node.startswith("PALLET:"):
                                for n, order_package in node_order_package_list:
                                    if str(order_package.id) == prev_node:
                                        prev_graph_node = n
                                    elif str(order_package.id) == next_node:
                                        next_graph_node = n
                                # if packages locations are the same - mark it as 'already arrived'
                                if prev_graph_node == next_graph_node:
                                    request.session[f"arrived_{order_id}"] = True

                        # cleanup per-pallet - information aboubt packages on pallet
                        request.session.pop(f"pallet_summary_{order_id}", None)
                        request.session.pop(f"pallet_collected_{order_id}", None)

                        messages.success(request, "Package collected.")
                    else:
                        pass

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
            current_raw = order.collection_path[order.current_collecting_index]
            current_step_str = str(current_raw) if current_raw is not None else ""

            # if we are at DROP, move to the next element. Here DROP -> TAKE segment
            if current_step_str == "PALLET:DROP":
                order.current_collecting_index += 1
                request.session[f"arrived_{order_id}"] = False

            # If we are at TAKE, skip TAKE and move to the first non-pallet item (i.e. take -> next node)
            elif current_step_str == "PALLET:TAKE":
                while order.current_collecting_index < len(order.collection_path) and str(order.collection_path[order.current_collecting_index]).startswith("PALLET:"):
                    order.current_collecting_index += 1
                request.session[f"arrived_{order_id}"] = False

            else:
                # regular package location - show the pallet UI for packing
                request.session[f"arrived_{order_id}"] = True
                request.session.pop(f"pallet_summary_{order_id}", None)
                request.session.pop(f"pallet_collected_{order_id}", None)

            order.save(user=request.user)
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
            "is_pallet_take": drop_take_pallet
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
