from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import CanvasItem, CanvasConnection


@admin.register(CanvasItem)
class CanvasItemAdmin(admin.ModelAdmin):
    list_display = ('document', 'library', 'position_x', 'position_y', 'z_index')


@admin.register(CanvasConnection)
class CanvasConnectionAdmin(admin.ModelAdmin):
    list_display = (
        'library',
        'source_item',
        'target_item',
        'source_reference',
        'target_reference',
        'relationship_type',
        'label',
        'created_by',
        'created_at',
        'updated_at',
    )
    list_filter = ('relationship_type', 'created_at')
    search_fields = (
        'label',
        'explanation',
        'source_reference__document__title',
        'target_reference__document__title',
    )
