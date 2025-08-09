from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib import messages
from django.http import JsonResponse
import datetime
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

# Create your views here.
def register_view(request):
    if request.user.is_authenticated:
        return redirect("/")
    if(request.method == "POST"):
        form = UserCreationForm(request.POST)
        if (form.is_valid()):
            login (request, form.save())
            return redirect("/")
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
@login_required
def update_activity(request):
    now = datetime.datetime.now().timestamp()
    request.session['last_activity'] = now
    print('received update to activity')
    return JsonResponse({'status': 'ok', 'last_activity': now})
