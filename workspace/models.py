from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from documents.models import Document, DocumentReference
from libraries.models import Library


class CanvasItem(models.Model):
    class ObjectType(models.TextChoices):
        DOCUMENT = 'document', 'Document'
        NOTE = 'note', 'Note'
        COLLECTION = 'collection', 'Collection'
        PAGE_REFERENCE = 'page_reference', 'Page reference'
        IMAGE_REFERENCE = 'image_reference', 'Image reference'

    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='canvas_items')
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='canvas_items',
        null=True,
        blank=True,
    )
    reference = models.ForeignKey(
        DocumentReference,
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
            models.UniqueConstraint(fields=['library', 'reference'], name='unique_reference_canvas_item'),
            models.CheckConstraint(
                condition=(
                    Q(
                        object_type='document',
                        document__isnull=False,
                        reference__isnull=True,
                    )
                    | Q(
                        object_type='page_reference',
                        document__isnull=True,
                        reference__isnull=False,
                    )
                    | Q(
                        object_type='image_reference',
                        document__isnull=True,
                        reference__isnull=False,
                    )
                    | Q(
                        object_type__in=['note', 'collection'],
                        document__isnull=True,
                        reference__isnull=True,
                    )
                ),
                name='canvas_item_target_matches_type',
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.object_type == self.ObjectType.DOCUMENT:
            if not self.document_id or self.reference_id:
                errors['document'] = 'Document canvas items require a document only.'
            elif self.document.library_id != self.library_id:
                errors['library'] = 'The document must belong to this library.'
        elif self.object_type == self.ObjectType.PAGE_REFERENCE:
            if not self.reference_id or self.document_id:
                errors['reference'] = 'Page-reference canvas items require a reference only.'
            elif self.reference.kind != DocumentReference.Kind.PAGE:
                errors['reference'] = 'Only page references can be added as canvas items.'
            elif self.reference.document.library_id != self.library_id:
                errors['library'] = 'The reference must belong to this library.'
        elif self.object_type == self.ObjectType.IMAGE_REFERENCE:
            if not self.reference_id or self.document_id:
                errors['reference'] = 'Image-reference canvas items require a reference only.'
            elif self.reference.kind != DocumentReference.Kind.IMAGE:
                errors['reference'] = 'Only image references can be added as image cards.'
            elif self.reference.document.library_id != self.library_id:
                errors['library'] = 'The reference must belong to this library.'
        elif self.document_id or self.reference_id:
            errors['object_type'] = 'This canvas item type cannot target a document or reference.'
        if errors:
            raise ValidationError(errors)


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
    class RelationshipType(models.TextChoices):
        RELATED_TO = 'related_to', 'Related to'
        EXPLAINS = 'explains', 'Explains'
        CONTRADICTS = 'contradicts', 'Contradicts'
        DEPENDS_ON = 'depends_on', 'Depends on'
        EXAMPLE_OF = 'example_of', 'Example of'
        EXTENDS = 'extends', 'Extends'
        CAUSES = 'causes', 'Causes'

    SYMMETRIC_TYPES = {
        RelationshipType.RELATED_TO,
        RelationshipType.CONTRADICTS,
    }

    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='canvas_connections')
    source_item = models.ForeignKey(
        CanvasItem,
        on_delete=models.CASCADE,
        related_name='outgoing_connections',
        null=True,
        blank=True,
    )
    target_item = models.ForeignKey(
        CanvasItem,
        on_delete=models.CASCADE,
        related_name='incoming_connections',
        null=True,
        blank=True,
    )
    source_reference = models.ForeignKey(
        DocumentReference,
        on_delete=models.CASCADE,
        related_name='outgoing_connections',
        null=True,
        blank=True,
    )
    target_reference = models.ForeignKey(
        DocumentReference,
        on_delete=models.CASCADE,
        related_name='incoming_connections',
        null=True,
        blank=True,
    )
    label = models.CharField(max_length=255, blank=True)
    relationship_type = models.CharField(
        max_length=32,
        choices=RelationshipType.choices,
        blank=True,
    )
    explanation = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canvas_connections',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        source_item__isnull=False,
                        target_item__isnull=False,
                        source_reference__isnull=True,
                        target_reference__isnull=True,
                        relationship_type='',
                    )
                    | Q(
                        source_item__isnull=True,
                        target_item__isnull=True,
                        source_reference__isnull=False,
                        target_reference__isnull=False,
                        relationship_type__in=[
                            'related_to',
                            'explains',
                            'contradicts',
                            'depends_on',
                            'example_of',
                            'extends',
                            'causes',
                        ],
                    )
                ),
                name='canvas_connection_has_matching_endpoints',
            ),
            models.CheckConstraint(
                condition=(
                    Q(source_item__isnull=True)
                    | ~Q(source_item=models.F('target_item'))
                ),
                name='prevent_self_canvas_connection',
            ),
            models.CheckConstraint(
                condition=(
                    Q(source_reference__isnull=True)
                    | ~Q(source_reference=models.F('target_reference'))
                ),
                name='prevent_self_reference_connection',
            ),
            models.UniqueConstraint(
                fields=['source_reference', 'target_reference', 'relationship_type'],
                name='unique_reference_connection',
            ),
        ]

    def normalize_reference_order(self):
        if (
            self.relationship_type in self.SYMMETRIC_TYPES
            and self.source_reference_id
            and self.target_reference_id
            and self.source_reference_id > self.target_reference_id
        ):
            self.source_reference_id, self.target_reference_id = (
                self.target_reference_id,
                self.source_reference_id,
            )

    @property
    def is_directional(self):
        return self.relationship_type not in self.SYMMETRIC_TYPES

    def clean(self):
        super().clean()
        errors = {}
        self.normalize_reference_order()

        reference_mode = self.source_reference_id or self.target_reference_id
        if reference_mode:
            if (
                not self.source_reference_id
                or not self.target_reference_id
                or self.source_item_id
                or self.target_item_id
            ):
                errors['source_reference'] = 'A reference connection requires two references only.'
            if self.relationship_type not in self.RelationshipType.values:
                errors['relationship_type'] = 'Choose a valid relationship type.'
            if self.source_reference_id and self.target_reference_id:
                reference_library_ids = list(
                    DocumentReference.objects.filter(
                        pk__in=[self.source_reference_id, self.target_reference_id]
                    ).values_list('document__library_id', flat=True)
                )
                if (
                    len(reference_library_ids) != 2
                    or any(library_id != self.library_id for library_id in reference_library_ids)
                ):
                    errors['library'] = 'Both references must belong to this project.'
        else:
            if (
                not self.source_item_id
                or not self.target_item_id
                or self.source_reference_id
                or self.target_reference_id
                or self.relationship_type
            ):
                errors['source_item'] = 'A canvas connection requires two canvas items only.'
            if self.source_item_id and self.target_item_id:
                item_library_ids = list(
                    CanvasItem.objects.filter(
                        pk__in=[self.source_item_id, self.target_item_id]
                    ).values_list('library_id', flat=True)
                )
                if len(item_library_ids) != 2 or any(
                    library_id != self.library_id for library_id in item_library_ids
                ):
                    errors['library'] = 'Both canvas items must belong to this project.'

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.normalize_reference_order()
        super().save(*args, **kwargs)
