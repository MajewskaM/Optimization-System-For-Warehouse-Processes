from django.urls import path
from . import views
from uuid import UUID

app_name = 'orders'

urlpatterns = [
    # path('', views.order_list, name="order_list"), CURRENTLY NOT IN USE
    path('new-order/', views.order_new, name="order_new"),
    path('<uuid:order_id>', views.order_detail, name="order_detail"),
    path('<uuid:order_id>/edit/', views.order_edit, name='order_edit'),
    path('<uuid:order_id>/delete/', views.order_delete, name='order_delete'),
    path('closed/', views.closed_orders, name='closed_orders'),
    path('<uuid:order_id>/collect/', views.collect_package, name='collect_package'),
]