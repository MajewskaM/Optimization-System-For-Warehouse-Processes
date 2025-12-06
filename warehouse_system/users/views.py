from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib import messages
from django.http import JsonResponse
import datetime
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from .models import UserProfile
from .forms import ProfilePictureForm
from django.conf import settings
import os
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from orders.models import Order
from orders.models import OrderPackage
from functools import wraps

def permission_required_message(perm, redirect_url="main_dashboard"):
    # Create custom decorator to check permission and show message instead of raising exception
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.has_perm(perm):
                messages.error(request, f"You do not have permission to this action ({perm}).")
                return redirect(redirect_url)
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator

def register_view(request):
    if request.user.is_authenticated:
        return redirect("/")
    if(request.method == "POST"):
        form = UserCreationForm(request.POST)
        if (form.is_valid()):
            user = form.save()
            UserProfile.objects.create(user=user)
            login (request, form.save())
            return redirect("/")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{error}")
    else:
        form = UserCreationForm()
    return render(request, "users/register.html", {"form" : form })

def login_view(request):
    if request.user.is_authenticated:
        return redirect("/")
    
    next_url = request.GET.get('next') or request.POST.get('next') or "/"

    if request.method == "POST":
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            messages.success(request, "You have been logged in!")
            return redirect(next_url)
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    return render(request, "users/login.html", {
        "form": form,
        "next": next_url
    })

def logout_view(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "You have been logged out!")
        return redirect("users:login")

# function to update 'last_activity' session attribiute 
# react only on post request when sent by JavaScript
@require_POST
@login_required(login_url="/users/login/")
def update_activity(request):
    now = datetime.datetime.now().timestamp()
    request.session['last_activity'] = now
    return JsonResponse({'status': 'ok', 'last_activity': now})


@login_required(login_url="/users/login/")
def user_profile(request):
    tab = request.GET.get('tab', 'collecting')

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if profile.profile_picture:
        full_path = os.path.join(settings.MEDIA_ROOT, str(profile.profile_picture))
        if not os.path.exists(full_path):
            profile.profile_picture = None

    picture_form = ProfilePictureForm(request.POST or None, request.FILES or None, instance=profile)
    password_form = PasswordChangeForm(user=request.user, data=request.POST if request.method == 'POST' else None)


    current_orders = Order.objects.filter(
        assigned_to=request.user,
        status__in=['pending', 'processing', 'collected'],
        closed_at__isnull=True,
        is_deleted=False
    ).order_by('-status')

    completed_orders = Order.objects.filter(
        assigned_to=request.user,
        status='completed', # only if completed because to complete you have to press the button "order completed", collected not eq to completed
        is_deleted=False
    ).order_by('-closed_at')

    if request.method == 'POST':
        if 'profile_picture' in request.FILES:
            if picture_form.is_valid():
                picture_form.save()
                messages.success(request, "Profile picture updated!")
                return redirect('users:user_profile')

        elif 'old_password' in request.POST:
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully!")
                return redirect('users:user_profile')
            else:
                messages.error(request, "Please correct the errors in the password form.")

    return render(request, 'users/user_profile.html', {
        'user_name': request.user.username,
        # 'user_type': user_type,
        'form': picture_form,
        'password_form': password_form,
        'profile': profile,
        'current_orders': current_orders,
        'completed_orders': completed_orders,
        'tab': tab,
    })