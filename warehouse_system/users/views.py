from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib import messages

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
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST)
        if (form.is_valid()):
            # LOGIN HERE
            login(request, form.get_user())
            messages.success(request, "You have been logged in!")
            if "next" in request.POST:
                return redirect(request.POST.get('next'))
            else:
                return redirect("/")
    else:
        form = AuthenticationForm()
    return render(request, "users/login.html", {"form" : form })

def logout_view(request):
    if request.method == "POST":
        logout(request)
        # TODO: give notifucation about logout
        messages.success(request, "You have been logged out!")
        return redirect("users:login")
    