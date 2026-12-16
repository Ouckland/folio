from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'library', 'processing_status', 'created_at')
    list_filter = ('processing_status',)
