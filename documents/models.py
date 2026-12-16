from django.core.exceptions import ValidationError
from django.db import models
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
    processing_status = models.CharField(max_length=20, choices=ProcessingStatus.choices, default=ProcessingStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['library', '-created_at'])]

    def __str__(self):
        return self.title
