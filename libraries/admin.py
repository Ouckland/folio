from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import Library


@admin.register(Library)
class LibraryAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'updated_at')
    search_fields = ('name', 'owner__email')
