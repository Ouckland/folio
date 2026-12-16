from django.db import models
from django.db.models import Q
from libraries.models import Library
from documents.models import Document


class CanvasItem(models.Model):
    class ObjectType(models.TextChoices):
        DOCUMENT = 'document', 'Document'
        NOTE = 'note', 'Note'
        COLLECTION = 'collection', 'Collection'
        PAGE_REFERENCE = 'page_reference', 'Page reference'

    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='canvas_items')
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='canvas_items',
        null=True,
        blank=True,
    )
    object_type = models.CharField(
        max_length=20,
        choices=ObjectType.choices,
        default=ObjectType.DOCUMENT,
    )
    object_data = models.JSONField(default=dict, blank=True)
    position_x = models.FloatField(default=0)
    position_y = models.FloatField(default=0)
    width = models.PositiveIntegerField(default=270)
    height = models.PositiveIntegerField(default=336)
    rotation = models.FloatField(default=0)
    z_index = models.IntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['library', 'document'], name='unique_document_canvas_item'),
            models.CheckConstraint(
                condition=(
                    Q(object_type='document', document__isnull=False)
                    | (~Q(object_type='document') & Q(document__isnull=True))
                ),
                name='canvas_item_document_matches_type',
            ),
        ]


class WorkspaceState(models.Model):
    library = models.OneToOneField(
        Library,
        on_delete=models.CASCADE,
        related_name='workspace_state',
    )
    camera_x = models.FloatField(default=0)
    camera_y = models.FloatField(default=0)
    zoom = models.FloatField(default=1)
    layout_settings = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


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
