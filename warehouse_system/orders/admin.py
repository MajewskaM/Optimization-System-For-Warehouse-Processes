from django.contrib import admin
from .models import Order, OrderPackage

class OrderPackageInline(admin.TabularInline):  # or StackedInline
    model = OrderPackage
    extra = 1

class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_id', 'company', 'due_date', 'status', 'author')
    inlines = [OrderPackageInline]

admin.site.register(Order, OrderAdmin)
admin.site.register(OrderPackage)
