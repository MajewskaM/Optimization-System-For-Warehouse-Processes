from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'users'

    def ready(self):
        # register user signals.py file (used to assign user roles/groups) only when app is ready
        import users.signals
