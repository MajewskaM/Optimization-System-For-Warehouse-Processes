# middleware.py
import datetime
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import urlencode

class AutoLogoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            now = datetime.datetime.now().timestamp()
            delay = getattr(settings, 'LOGOUT_DELAY', 5) * 60 # default time set to 5 min
            last_activity = request.session.get('last_activity', now)
            if last_activity is None:
                last_activity = now
                request.session['last_activity'] = now
            idle_time = now - last_activity
            if idle_time > delay:
                logout(request)
                messages.success(request, "You have been logged out due to inactivity.")
                # delete all session data from the server.
                request.session.flush()
                login_url = reverse('users:login')
                params = urlencode({'next': request.path})
                return redirect(f"{login_url}?{params}")
            
            request.session['last_activity'] = now
            print(f"user last activity {last_activity}")
        return self.get_response(request)
