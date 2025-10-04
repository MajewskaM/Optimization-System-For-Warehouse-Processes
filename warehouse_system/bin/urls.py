from django.urls import path
from . import views

app_name = 'bin'

urlpatterns = [
    path('', views.bin, name='deleted_items'),
    path("no-permission/", views.no_permission, name="no_permission"),
]
