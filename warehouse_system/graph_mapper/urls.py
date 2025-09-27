from django.urls import path
from . import views

app_name = 'graph_mapper'

urlpatterns = [
    path('', views.warehouse_mapper, name='warehouse_mapper'),
    path('save_mapping/', views.save_mapping, name='save_mapping'),
    path('reset_mapping/', views.reset_mapping, name='reset_mapping'),
    path("regenerate_weights/", views.regenerate_weights, name="regenerate_weights"),
    path("place_remaining_slots/", views.place_remaining_slots, name="place_remaining_slots"),
    path("remove-additional-slots/", views.remove_additional_slots, name="remove_additional_slots"),
]