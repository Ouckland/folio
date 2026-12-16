from django.db import models

# Create your models here.
from django.db import models
from django.db.models import Q
from libraries.models import Library
from documents.models import Document


class CanvasItem(models.Model):
    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='canvas_items')
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='canvas_items')
    position_x = models.FloatField(default=0)
    position_y = models.FloatField(default=0)
    width = models.PositiveIntegerField(default=320)
    height = models.PositiveIntegerField(default=220)
    rotation = models.FloatField(default=0)
    z_index = models.IntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['library', 'document'], name='unique_document_canvas_item'),
        ]


class CanvasConnection(models.Model):
    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='canvas_connections')
    source_item = models.ForeignKey(CanvasItem, on_delete=models.CASCADE, related_name='outgoing_connections')
    target_item = models.ForeignKey(CanvasItem, on_delete=models.CASCADE, related_name='incoming_connections')
    label = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(source_item=models.F('target_item')), name='prevent_self_canvas_connection'),
        ]
