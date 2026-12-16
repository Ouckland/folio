import math

from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models
from django.conf import settings
from libraries.models import Library


def validate_pdf(value):
    if not value.name.lower().endswith('.pdf'):
        raise ValidationError('Only PDF files are supported.')


def document_upload_path(instance, filename):
    return f'documents/{instance.library_id}/{instance.pk or "new"}/original/{filename}'


def document_preview_path(instance, filename):
    return (
        f'documents/{instance.library_id}/{instance.pk}/'
        f'revision-{instance.file_revision}/previews/{filename}'
    )


class Document(models.Model):
    class Type(models.TextChoices):
        PDF = 'pdf', 'PDF'
        IMAGE = 'image', 'Image'
        DOCX = 'docx', 'Word document'
        PPTX = 'pptx', 'PowerPoint presentation'

    class ProcessingStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PROCESSING = 'processing', 'Processing'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=255)
    document_type = models.CharField(
        max_length=10,
        choices=Type.choices,
        default=Type.PDF,
    )
    file = models.FileField(upload_to=document_upload_path)
    thumbnail_file = models.ImageField(
        upload_to=document_preview_path,
        blank=True,
    )
    preview_file = models.FileField(
        upload_to=document_preview_path,
        blank=True,
    )
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100, default='application/pdf')
    file_size = models.PositiveBigIntegerField(default=0)
    page_count = models.PositiveIntegerField(blank=True, null=True)
    file_revision = models.PositiveIntegerField(default=1)
    preview_revision = models.PositiveIntegerField(blank=True, null=True)
    processing_error = models.CharField(max_length=500, blank=True)
    processing_status = models.CharField(max_length=20, choices=ProcessingStatus.choices, default=ProcessingStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['library', '-created_at'])]

    def __str__(self):
        return self.title

    @property
    def content_unit_label(self):
        return 'slide' if self.document_type == self.Type.PPTX else 'page'

    @property
    def preview_ready(self):
        return (
            self.document_type == self.Type.PDF
            or (
                self.document_type in {self.Type.DOCX, self.Type.PPTX}
                and bool(self.preview_file)
                and self.preview_revision == self.file_revision
                and self.processing_status == self.ProcessingStatus.COMPLETED
            )
            or (
                self.document_type == self.Type.IMAGE
                and bool(self.thumbnail_file)
                and self.processing_status == self.ProcessingStatus.COMPLETED
            )
        )


class DocumentReference(models.Model):
    class Kind(models.TextChoices):
        PAGE = 'page', 'Page'
        PASSAGE = 'passage', 'Passage'
        IMAGE = 'image', 'Image'

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='references',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='document_references',
    )
    kind = models.CharField(max_length=10, choices=Kind.choices)
    page_number = models.PositiveIntegerField(blank=True, null=True)
    label = models.CharField(max_length=255, blank=True)
    selected_text = models.TextField(
        blank=True,
        validators=[MaxLengthValidator(5000)],
    )
    position = models.JSONField(default=dict, blank=True)
    document_revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['document', '-created_at'])]

    def clean(self):
        super().clean()
        errors = {}
        if self.kind == self.Kind.IMAGE:
            if self.document_id and self.document.document_type != Document.Type.IMAGE:
                errors['kind'] = 'Image references require an image document.'
            if self.page_number is not None:
                errors['page_number'] = 'Image references do not use page numbers.'
            if self.selected_text:
                errors['selected_text'] = 'Image references cannot contain selected text.'
            if not self._valid_image_region():
                errors['position'] = 'The image region is invalid.'
        else:
            if self.document_id and self.document.document_type == Document.Type.IMAGE:
                errors['kind'] = 'Image documents require image references.'
            if self.page_number is None or self.page_number < 1:
                errors['page_number'] = 'Page number must be at least 1.'
            elif (
                self.document_id
                and self.document.page_count
                and self.page_number > self.document.page_count
            ):
                errors['page_number'] = 'Page number exceeds the document page count.'
            if self.kind == self.Kind.PASSAGE and not (self.selected_text or '').strip():
                errors['selected_text'] = 'A passage reference requires selected text.'
            if self.kind == self.Kind.PAGE and self.selected_text:
                errors['selected_text'] = 'A page reference cannot contain selected text.'
        if errors:
            raise ValidationError(errors)

    def _valid_image_region(self):
        if not isinstance(self.position, dict) or set(self.position) - {'region'}:
            return False
        region = self.position.get('region')
        if region is None:
            return not self.position
        if not isinstance(region, dict) or set(region) != {'x', 'y', 'width', 'height'}:
            return False
        values = [region[key] for key in ('x', 'y', 'width', 'height')]
        if any(
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            for value in values
        ):
            return False
        x, y, width, height = values
        return (
            all(math.isfinite(value) for value in values)
            and 0 <= x < 1
            and 0 <= y < 1
            and 0 < width <= 1
            and 0 < height <= 1
            and x + width <= 1.000001
            and y + height <= 1.000001
        )

    def save(self, *args, **kwargs):
        if self._state.adding and self.document_id:
            self.document_revision = self.document.file_revision
        super().save(*args, **kwargs)

    @property
    def is_stale(self):
        return self.document_revision != self.document.file_revision

    @property
    def display_title(self):
        if self.label:
            return self.label
        if self.kind == self.Kind.IMAGE:
            return 'Image region' if self.position.get('region') else 'Image'
        unit = self.document.content_unit_label
        if self.kind == self.Kind.PASSAGE:
            return f'{unit.title()} passage · {unit} {self.page_number}'
        return f'{unit.title()} · {unit} {self.page_number}'

    @property
    def location_label(self):
        if self.kind == self.Kind.IMAGE:
            return 'Image region' if self.position.get('region') else 'Image'
        unit = self.document.content_unit_label
        return f'{unit.title()} passage' if self.kind == self.Kind.PASSAGE else unit.title()

    def __str__(self):
        return self.display_title
