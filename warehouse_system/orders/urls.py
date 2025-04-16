from django.urls import path
from . import views
from uuid import UUID

app_name = 'orders'

urlpatterns = [
    path('', views.order_list, name="list"),
    path('new-order/', views.order_new, name="new-order"),
    path('<uuid:order_id>', views.order_page, name="order"),
    path('<uuid:order_id>/edit/', views.order_edit, name='order_edit'),
    path('<uuid:order_id>/delete/', views.order_delete, name='order_delete'),
]