from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Case, When, Value, CharField, F, IntegerField, Q
from .models import Package
from . import forms

@login_required(login_url="/users/login/")
def package_list(request):
    query = request.GET.get("q","")
    tab = request.GET.get("tab","inventory")

    inventory_ = Package.objects.annotate(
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
def package_detail(request, package_id):
    package = Package.objects.get(package_id=package_id)
    package.available_quantity = package.quantity - package.reserved_quantity
    package.reserved_elsewhere = [
        {
            'order_id': order.order.order_id,
            'company': order.order.company,
            'due_date': order.order.due_date,
            'quantity': order.quantity,
        }
        for order in package.reserved_orders()
    ]

    status_key, status_message = package.stock_status()

    return render(request, "packages/package_detail.html", {
        "package": package,
        "stock_status": status_key
    })

#TODO: change status - quantity, add given package type to order

# TODO: additional security from deletion, addition of new packages types
@login_required(login_url="/users/login/")
def package_new(request):
    if request.method == "POST":
        form = forms.CreatePackage(request.POST, request.FILES)
        if form.is_valid():
            # save with user
            new_package = form.save(commit=False)
            new_package.author = request.user
            new_package.save()
            return redirect("packages:package_list")
    else:
        form = forms.CreatePackage()
    return render(request, "packages/package_new.html", { 'form' : form })

# TODO: additional security from deletion, addition of new packages types
@login_required(login_url="/users/login/")
def package_edit(request, package_id):
    package = Package.objects.get(package_id=package_id)

    if request.method == "POST":
        form = forms.CreatePackage(request.POST, instance=package)
        if form.is_valid():
            form.save()
            return redirect("packages:package_detail", package_id=package.package_id)
    else:
        form = forms.CreatePackage(instance=package)

    return render(request, 'packages/package_edit.html', { 'form': form, 'package': package })

# TODO: additional security from deletion, addition of new packages types
@login_required(login_url="/users/login/")
def package_delete(request, package_id):
    package = Package.objects.get(package_id=package_id)

    if request.method == "POST":
        package.delete()
        return redirect("packages:package_list")

    return render(request, 'packages/package_confirm_delete.html', { 'package': package })
