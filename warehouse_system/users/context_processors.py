from django.conf import settings
import datetime

# to make data from request available for templates, and later in .js (used in inactivity detection in system)
def idle_timeout(request):
    now = datetime.datetime.now().timestamp()
    
    return {
        'logout_delay': getattr(settings, 'LOGOUT_DELAY', 5) * 60,
        'logout_warning': getattr(settings, 'LOGOUT_WARNING', 1) * 60,
        'last_activity': request.session.get('last_activity', now),
    }
