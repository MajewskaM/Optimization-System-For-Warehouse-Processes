from django.shortcuts import render, redirect, get_object_or_404, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.decorators import login_required
from django.db.models import Case, When, Value, CharField, F, Q
from .models import Package
from . import forms
from django.contrib import messages
from django.db import transaction
from users.views import permission_required_message

@login_required(login_url="/users/login/")
def package_list(request):
    query = request.GET.get("q","")
    tab = request.GET.get("tab","inventory")

    inventory_ = Package.objects.filter(is_deleted=False).annotate(
        stock_status_state = Case(
            When(quantity=0, then=Value("insufficient")),
            When(quantity__lt=F("stock_limit"), then=(Value("low-stock"))),
            default=Value("sufficient"),
            output_field=CharField()
        )
    ).order_by("name")

    if query:
        inventory_ = inventory_.filter(name__icontains=query)
    
    if tab == "shortages":
        shortages = inventory_.filter(
            Q(stock_status_state="insufficient") | Q(stock_status_state="low-stock")
        )
        package_items = []
        for pkg in shortages:
            status_key, status_message = pkg.stock_status()
            package_items.append({
                "package": pkg, 
                "status_message": status_message, 
                "status_key": status_key
            })
        
        package_items = sorted(package_items, key=lambda x: x['status_key'])

        return render(request, "packages/package_list.html", {
            "tab": tab,
            "query":query,
            "shortage_packages": package_items
        })

    all_items = []
    for pkg in inventory_:
        status_key, status_message = pkg.stock_status()
        all_items.append({
            "package": pkg,
            "status_message": status_message,
            "status_key": status_key,
        })

    return render(request, "packages/package_list.html", {
        "tab": tab,
        "query":query,
        "all_packages": all_items
    })

@login_required(login_url="/users/login/")
@permission_required_message("packages.view_package", redirect_url="packages:package_list")
def package_detail(request, package_id):
    package = get_object_or_404(Package, package_id=package_id)
    # Determine the next URL to redirect to after an action:
    # use'next' query parameter; use the HTTP referer (previous page); or fallback to the default package list page
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or reverse('packages:package_list')
    
    if request.method == "POST":
        
        if 'delete_package' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("packages.delete_package_soft"):
                messages.error(request, "You do not have permission to delete packages.")
                return redirect("packages:package_detail", package_id=package_id)
            
            with transaction.atomic():
                package.delete(request.user)
            messages.success(request, "Package moved to bin.")
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts=None):
                return redirect(next_url)
            return redirect("packages:package_list")
        
        if 'restore_package' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("packages.restore_package"):
                messages.error(request, "You do not have permission to restore packages.")
                return redirect("packages:package_detail", package_id=package_id)
            
            with transaction.atomic():
                package.restore(request.user)
            messages.success(request, "Package restored.")
        
        if 'delete_package_permanently' in request.POST:
            # check if user has adequate permissions
            if not request.user.has_perm("packages.delete_package_permanently"):
                messages.error(request, "You do not have permission to delete packages permanently.")
                return redirect("packages:package_detail", package_id=package_id)
            
            with transaction.atomic():
                package.delete(hard_delete=True)
            messages.success(request, f"Package {package_id} has been permanently deleted.")
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts=None):
                return redirect(next_url)
            return redirect("bin:deleted_items")
        
        if 'edit_package' in request.POST:
            # permissions are checked at view level
            return redirect("packages:package_edit", package_id=package_id)

    # Check if this package is part of any active order (in progress)
    active_orders = package.related_open_orders().filter(
        order__status__in=["processing"]
    ).distinct()

    package.available_quantity = package.quantity - package.reserved_quantity
    package.used_elsewhere = [
        {
            'order_id': order.order.order_id,
            'company': order.order.company,
            'due_date': order.order.due_date,
            'quantity': order.quantity,
            'status': order.order.status
        }
        for order in package.related_open_orders()
    ]

    status_key = package.stock_status()

    return render(request, "packages/package_detail.html", {
        "package": package,
        "stock_status": status_key,
        "active_orders": active_orders
    })

@login_required(login_url="/users/login/")
@permission_required_message("packages.add_package", redirect_url="packages:package_list")
def package_new(request):
    if request.method == "POST":
        form = forms.CreatePackage(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                # Save with current user
                new_package = form.save(commit=False)
                new_package.author = request.user
                new_package.save(user=request.user)
            messages.success(request, "Package added.")
            return redirect("packages:package_list")
        else:
            messages.error(request, "Invalid form.")
    else:
        form = forms.CreatePackage()
    return render(request, "packages/package_new.html", { 'form' : form })

@login_required(login_url="/users/login/")
@permission_required_message("packages.change_package", redirect_url="packages:package_list")
def package_edit(request, package_id):
    package = get_object_or_404(Package, package_id=package_id)
    
    if request.method == "POST":
        form = forms.CreatePackage(request.POST, instance=package)
        if form.is_valid():
            with transaction.atomic():
                package = form.save(commit=False)
                package.save(user=request.user)
            messages.success(request, "Package saved.")
            return redirect("packages:package_detail", package_id=package.package_id)
        else:
            messages.error(request, "Invalid form.")
    else:
        form = forms.CreatePackage(instance=package)

    return render(request, 'packages/package_edit.html', { 'form': form, 'package': package})