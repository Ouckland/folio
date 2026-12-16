from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import CanvasItem, CanvasConnection


@admin.register(CanvasItem)
class CanvasItemAdmin(admin.ModelAdmin):
    list_display = ('document', 'library', 'position_x', 'position_y', 'z_index')


@admin.register(CanvasConnection)
class CanvasConnectionAdmin(admin.ModelAdmin):
    list_display = ('library', 'source_item', 'target_item', 'label', 'created_at')
