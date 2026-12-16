import math
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from documents.models import Document
from documents.processing import process_office_document


class Command(BaseCommand):
    help = 'Generate PDF previews for queued DOCX and PPTX documents.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=10)

    def handle(self, *args, **options):
        limit = options['limit']
        if limit < 1:
            raise CommandError('--limit must be a positive integer.')
        recovery_minutes = max(
            5,
            math.ceil(settings.OFFICE_CONVERSION_TIMEOUT_SECONDS / 60) + 5,
        )
        stale_before = timezone.now() - timedelta(minutes=recovery_minutes)
        recovered_count = Document.objects.filter(
            document_type__in=[Document.Type.DOCX, Document.Type.PPTX],
            processing_status=Document.ProcessingStatus.PROCESSING,
            updated_at__lt=stale_before,
        ).update(
            processing_status=Document.ProcessingStatus.PENDING,
            processing_error='Recovered an interrupted preview process.',
        )
        document_ids = list(
            Document.objects.filter(
                document_type__in=[Document.Type.DOCX, Document.Type.PPTX],
                processing_status=Document.ProcessingStatus.PENDING,
            ).order_by('created_at').values_list('pk', flat=True)[:limit]
        )
        succeeded = 0
        for document_id in document_ids:
            succeeded += process_office_document(document_id)
        failed = len(document_ids) - succeeded
        self.stdout.write(
            self.style.SUCCESS(
                f'Processed {len(document_ids)} queued Office documents '
                f'({succeeded} ready, {failed} failed or skipped; '
                f'{recovered_count} interrupted jobs recovered).'
            )
        )
