from django.urls import path
from . import views
from uuid import UUID

app_name = 'orders'

urlpatterns = [
    path('new-order/', views.order_new, name="order_new"),
    path("bin/", views.deleted_orders_bin, name="deleted_orders_bin"),
    path('<uuid:order_id>', views.order_detail, name="order_detail"),
    path('<uuid:order_id>/edit/', views.order_edit, name='order_edit'),
    path('<uuid:order_id>/collect/', views.collect_package, name='collect_package'),
]