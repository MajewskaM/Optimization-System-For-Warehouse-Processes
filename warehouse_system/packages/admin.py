from django.contrib import admin
from .models import Package

@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):

    # special handle for delete situations
    # this ensure there won't be violations regarding orders without any packages
    def delete_model(self, request, obj):
        # perform a hard delete from admin
        obj.delete(hard_delete=True)

    def delete_queryset(self, request, queryset):
        # perform a hard delete for bulk deletes in admin
        for obj in queryset:
            obj.delete(hard_delete=True)
