import datetime
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect

class AutoLogoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        
        if request.user.is_authenticated:
            try:
                last_activity = request.session['last_activity']
                now = datetime.datetime.now().timestamp()
                delay = settings.LOGOUT_DELAY * 60

                if (int) (now - last_activity) > delay:
                    logout(request)
                    messages.success(request, "You have been logged out due to inactivity.")
                    del request.session['last_activity']
                    
                    # Redirect to login page TODO: with next parameter
                    return redirect('users:login')
                # TODO: remind user that in 5 min he will be logged out due to inactivity

            except KeyError:
                pass

            request.session['last_activity'] = datetime.datetime.now().timestamp()

        return self.get_response(request)
