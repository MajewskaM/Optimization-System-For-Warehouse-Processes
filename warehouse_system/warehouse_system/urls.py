from django.contrib import admin
from django.urls import path, include
from . import views
from django.conf.urls.static import static
from django.conf import settings

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.main_dashboard, name='main_dashboard'),
    path('upload/', views.upload_csv_data, name='upload_csv_data'),
    path('bin/', include('bin.urls')),
    path('users/', include('users.urls')),
    path('orders/', include('orders.urls')),
    path('packages/', include('packages.urls')),
    path('graph_mapper/', include('graph_mapper.urls')),
    path("export_orders_csv/", views.export_orders_csv, name="export_orders_csv"),
    path("export_packages_csv/", views.export_packages_csv, name="export_packages_csv"),

]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)