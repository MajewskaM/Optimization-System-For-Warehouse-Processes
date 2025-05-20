# packages/urls.py
from django.urls import path
from . import views

app_name = 'packages'

urlpatterns = [
    path('', views.package_list, name='package_list'),
    path('new-package/', views.package_new, name='package_new'),
    path('<uuid:package_id>/', views.package_detail, name='package_detail'),
    path('<uuid:package_id>/edit/', views.package_edit, name='package_edit'),
    path('<uuid:package_id>/delete/', views.package_delete, name='package_delete'),
    # path('<uuid:order_id>/add/', views.package_create, name='package_add'),
]