import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import DatabaseError, transaction
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .models import Document


logger = logging.getLogger(__name__)


class OfficeConversionError(Exception):
    pass


def _convert_to_pdf(document):
    executable = shutil.which(settings.LIBREOFFICE_PATH)
    if executable is None:
        raise OfficeConversionError(
            'LibreOffice is not installed or LIBREOFFICE_PATH is unavailable.'
        )

    with tempfile.TemporaryDirectory(prefix='folio-office-') as temporary:
        root = Path(temporary)
        input_directory = root / 'input'
        output_directory = root / 'output'
        profile_directory = root / 'profile'
        input_directory.mkdir()
        output_directory.mkdir()
        profile_directory.mkdir()
        extension = '.docx' if document.document_type == Document.Type.DOCX else '.pptx'
        input_path = input_directory / f'source{extension}'
        with document.file.open('rb') as source, input_path.open('wb') as target:
            shutil.copyfileobj(source, target, length=1024 * 1024)

        command = [
            executable,
            '--headless',
            '--nologo',
            '--nodefault',
            '--nolockcheck',
            '--norestore',
            f'-env:UserInstallation={profile_directory.as_uri()}',
            '--convert-to',
            'pdf',
            '--outdir',
            str(output_directory),
            str(input_path),
        ]
        try:
            result = subprocess.run(
                command,
                cwd=root,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=settings.OFFICE_CONVERSION_TIMEOUT_SECONDS,
                check=False,
                shell=False,
            )
        except subprocess.TimeoutExpired as error:
            raise OfficeConversionError(
                'Office preview generation timed out. Try again or use a smaller file.'
            ) from error
        except OSError as error:
            raise OfficeConversionError('LibreOffice could not be started.') from error
        if result.returncode != 0:
            raise OfficeConversionError('LibreOffice could not convert this Office document.')

        output_path = output_directory / 'source.pdf'
        if not output_path.is_file():
            raise OfficeConversionError('LibreOffice did not produce a PDF preview.')
        maximum_bytes = settings.OFFICE_MAX_OUTPUT_SIZE_MB * 1024 * 1024
        if output_path.stat().st_size > maximum_bytes:
            raise OfficeConversionError('The generated preview exceeds the supported size.')
        try:
            with output_path.open('rb') as output:
                if b'%PDF-' not in output.read(1024):
                    raise OfficeConversionError('LibreOffice produced an invalid PDF preview.')
                output.seek(0)
                reader = PdfReader(output, strict=True)
                if reader.is_encrypted or not reader.pages:
                    raise OfficeConversionError('The generated PDF preview is not readable.')
                page_count = len(reader.pages)
        except OfficeConversionError:
            raise
        except (PdfReadError, OSError, ValueError, EOFError) as error:
            raise OfficeConversionError('The generated PDF preview is damaged.') from error
        return output_path.read_bytes(), page_count


def _record_processing_failure(document_id, revision, message):
    with transaction.atomic():
        current = Document.objects.select_for_update().filter(pk=document_id).first()
        if current is None or current.file_revision != revision:
            return False
        current.processing_status = Document.ProcessingStatus.FAILED
        current.processing_error = message[:500]
        current.save(update_fields=[
            'processing_status',
            'processing_error',
            'updated_at',
        ])
    return False


def process_office_document(document_id, expected_revision=None):
    with transaction.atomic():
        document = Document.objects.select_for_update().filter(pk=document_id).first()
        if document is None or document.document_type not in {
            Document.Type.DOCX,
            Document.Type.PPTX,
        }:
            return False
        if expected_revision is not None and document.file_revision != expected_revision:
            return False
        if document.processing_status == Document.ProcessingStatus.PROCESSING:
            return False
        revision = document.file_revision
        document.processing_status = Document.ProcessingStatus.PROCESSING
        document.processing_error = ''
        document.save(update_fields=['processing_status', 'processing_error', 'updated_at'])

    try:
        pdf_bytes, page_count = _convert_to_pdf(document)
    except (OfficeConversionError, ValidationError) as error:
        return _record_processing_failure(
            document_id,
            revision,
            str(error) or 'Office preview conversion failed.',
        )
    except OSError:
        logger.exception('Could not read or write Office preview for document %s.', document_id)
        return _record_processing_failure(
            document_id,
            revision,
            'The stored Office document could not be read or converted.',
        )

    new_preview = None
    old_preview = None
    try:
        with transaction.atomic():
            current = Document.objects.select_for_update().filter(pk=document_id).first()
            if current is None or current.file_revision != revision:
                return False
            old_preview = (
                (current.preview_file.storage, current.preview_file.name)
                if current.preview_file
                else None
            )
            current.preview_file.save(
                f'revision-{revision}.pdf',
                ContentFile(pdf_bytes),
                save=False,
            )
            new_preview = (current.preview_file.storage, current.preview_file.name)
            current.page_count = page_count
            current.preview_revision = revision
            current.processing_status = Document.ProcessingStatus.COMPLETED
            current.processing_error = ''
            current.save(update_fields=[
                'preview_file',
                'page_count',
                'preview_revision',
                'processing_status',
                'processing_error',
                'updated_at',
            ])
    except (DatabaseError, OSError, ValidationError):
        if new_preview and new_preview[1]:
            new_preview[0].delete(new_preview[1])
        raise
    if old_preview and old_preview[1] != new_preview[1]:
        old_preview[0].delete(old_preview[1])
    return True
