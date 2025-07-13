from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Package
from . import forms

@login_required(login_url="/users/login/")
def package_list(request):
    packages = Package.objects.all().order_by('name')
    return render(request, "packages/package_list.html", {"packages": packages})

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
    return render(request, "packages/package_detail.html", {"package": package})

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
