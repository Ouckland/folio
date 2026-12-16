from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models
from django.conf import settings
from libraries.models import Library


def validate_pdf(value):
    if not value.name.lower().endswith('.pdf'):
        raise ValidationError('Only PDF files are supported.')


class Document(models.Model):
    class ProcessingStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PROCESSING = 'processing', 'Processing'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    library = models.ForeignKey(Library, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to='documents/%Y/%m/', validators=[validate_pdf])
    original_filename = models.CharField(max_length=255)
    file_size = models.PositiveBigIntegerField(default=0)
    page_count = models.PositiveIntegerField(blank=True, null=True)
    file_revision = models.PositiveIntegerField(default=1)
    processing_status = models.CharField(max_length=20, choices=ProcessingStatus.choices, default=ProcessingStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['library', '-created_at'])]

    def __str__(self):
        return self.title


class DocumentReference(models.Model):
    class Kind(models.TextChoices):
        PAGE = 'page', 'Page'
        PASSAGE = 'passage', 'Passage'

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
    page_number = models.PositiveIntegerField()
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
        if self.page_number is not None and self.page_number < 1:
            errors['page_number'] = 'Page number must be at least 1.'
        if (
            self.document_id
            and self.document.page_count
            and self.page_number is not None
            and self.page_number > self.document.page_count
        ):
            errors['page_number'] = 'Page number exceeds the document page count.'
        if self.kind == self.Kind.PASSAGE and not (self.selected_text or '').strip():
            errors['selected_text'] = 'A passage reference requires selected text.'
        if self.kind == self.Kind.PAGE and self.selected_text:
            errors['selected_text'] = 'A page reference cannot contain selected text.'
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self._state.adding and self.document_id:
            self.document_revision = self.document.file_revision
        super().save(*args, **kwargs)

    @property
    def is_stale(self):
        return self.document_revision != self.document.file_revision

    @property
    def display_title(self):
        return self.label or f'{self.get_kind_display()} · page {self.page_number}'

    def __str__(self):
        return self.display_title
