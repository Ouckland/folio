from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .models import Document


def inspect_pdf(uploaded_file):
    filename = uploaded_file.name.replace('\\', '/').rsplit('/', 1)[-1]
    if not filename.lower().endswith('.pdf'):
        raise ValidationError('Choose a file with a .pdf extension.')

    max_size = settings.MAX_PDF_UPLOAD_SIZE_MB * 1024 * 1024
    if uploaded_file.size > max_size:
        raise ValidationError(
            f'The PDF must be no larger than {settings.MAX_PDF_UPLOAD_SIZE_MB} MB.'
        )

    try:
        uploaded_file.seek(0)
        header = uploaded_file.read(1024)
        if b'%PDF-' not in header:
            raise ValidationError('The selected file is not a PDF.')
        uploaded_file.seek(0)
        reader = PdfReader(uploaded_file, strict=True)
        if reader.is_encrypted:
            raise ValidationError(
                'Password-protected PDFs are not supported. Remove the password and try again.'
            )
        page_count = len(reader.pages)
    except ValidationError:
        raise
    except (PdfReadError, OSError, ValueError, EOFError) as error:
        raise ValidationError('The PDF is damaged or could not be read.') from error
    finally:
        uploaded_file.seek(0)

    if page_count == 0:
        raise ValidationError('The PDF must contain at least one page.')
    return page_count


def default_document_title(filename):
    safe_filename = filename.replace('\\', '/').rsplit('/', 1)[-1]
    return Path(safe_filename).stem[:255] or 'Untitled PDF'


def create_document(*, library, uploaded_file, page_count, title=''):
    filename = uploaded_file.name.replace('\\', '/').rsplit('/', 1)[-1][:255]
    document = Document(
        library=library,
        title=title.strip() or default_document_title(filename),
        original_filename=filename,
        file_size=uploaded_file.size,
        page_count=page_count,
        processing_status=Document.ProcessingStatus.COMPLETED,
    )

    try:
        with transaction.atomic():
            document.file.save(filename, uploaded_file, save=False)
            document.save()
    except Exception:
        if document.file.name:
            document.file.delete(save=False)
        raise
    return document


def replace_document_file(*, document, uploaded_file, page_count):
    storage = document.file.storage
    old_name = document.file.name
    filename = uploaded_file.name.replace('\\', '/').rsplit('/', 1)[-1][:255]
    new_name = None

    try:
        with transaction.atomic():
            document.file.save(filename, uploaded_file, save=False)
            new_name = document.file.name
            document.original_filename = filename
            document.file_size = uploaded_file.size
            document.page_count = page_count
            document.processing_status = Document.ProcessingStatus.COMPLETED
            document.file_revision += 1
            document.save(update_fields=[
                'file',
                'original_filename',
                'file_size',
                'page_count',
                'processing_status',
                'file_revision',
                'updated_at',
            ])
    except Exception:
        if new_name:
            storage.delete(new_name)
        raise

    if old_name and old_name != new_name:
        storage.delete(old_name)
    return document


def delete_document(document):
    storage = document.file.storage
    stored_name = document.file.name
    with transaction.atomic():
        document.delete()
    if stored_name:
        storage.delete(stored_name)
