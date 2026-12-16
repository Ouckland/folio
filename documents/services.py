from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import DatabaseError, transaction

from .handlers import ImageDocumentHandler, PDFDocumentHandler, UploadInspection
from .models import Document


inspect_pdf = PDFDocumentHandler.inspect


def default_document_title(filename):
    safe_filename = filename.replace('\\', '/').rsplit('/', 1)[-1]
    return Path(safe_filename).stem[:255] or 'Untitled document'


def _stored_asset(field_file):
    if not field_file:
        return None
    return field_file.storage, field_file.name


def _delete_assets(assets):
    for asset in assets:
        if asset:
            storage, name = asset
            if name:
                storage.delete(name)


def _inspection(inspection=None, page_count=None):
    if inspection is not None:
        return inspection
    if page_count is not None:
        return UploadInspection(
            document_type=Document.Type.PDF,
            mime_type='application/pdf',
            page_count=page_count,
        )
    raise ValidationError('The uploaded file has not been validated.')


def create_document(*, library, uploaded_file, page_count=None, inspection=None, title=''):
    inspection = _inspection(inspection, page_count)
    filename = uploaded_file.name.replace('\\', '/').rsplit('/', 1)[-1][:255]
    thumbnail = (
        ImageDocumentHandler.create_thumbnail(uploaded_file)
        if inspection.document_type == Document.Type.IMAGE
        else None
    )
    document = Document(
        library=library,
        title=title.strip() or default_document_title(filename),
        document_type=inspection.document_type,
        original_filename=filename,
        mime_type=inspection.mime_type,
        file_size=uploaded_file.size,
        page_count=inspection.page_count,
        processing_status=(
            Document.ProcessingStatus.PENDING
            if inspection.document_type in {Document.Type.DOCX, Document.Type.PPTX}
            else Document.ProcessingStatus.COMPLETED
        ),
    )
    try:
        with transaction.atomic():
            document.save()
            document.file.save(filename, uploaded_file, save=False)
            if thumbnail is not None:
                document.thumbnail_file.save(
                    'thumbnail.webp',
                    ContentFile(thumbnail),
                    save=False,
                )
            document.save()
    except (DatabaseError, OSError, ValidationError):
        _delete_assets([
            _stored_asset(document.file),
            _stored_asset(document.thumbnail_file),
        ])
        raise
    return document


def replace_document_file(*, document, uploaded_file, page_count=None, inspection=None):
    inspection = _inspection(inspection, page_count)
    filename = uploaded_file.name.replace('\\', '/').rsplit('/', 1)[-1][:255]
    thumbnail = (
        ImageDocumentHandler.create_thumbnail(uploaded_file)
        if inspection.document_type == Document.Type.IMAGE
        else None
    )
    old_assets = [
        _stored_asset(document.file),
        _stored_asset(document.thumbnail_file),
        _stored_asset(document.preview_file),
    ]
    document.file_revision += 1
    document.thumbnail_file.name = ''
    document.preview_file.name = ''
    document.preview_revision = None
    document.original_filename = filename
    document.mime_type = inspection.mime_type
    document.file_size = uploaded_file.size
    document.page_count = inspection.page_count
    document.document_type = inspection.document_type
    document.processing_status = (
        Document.ProcessingStatus.PENDING
        if inspection.document_type in {Document.Type.DOCX, Document.Type.PPTX}
        else Document.ProcessingStatus.COMPLETED
    )
    document.processing_error = ''
    try:
        with transaction.atomic():
            document.file.save(filename, uploaded_file, save=False)
            if thumbnail is not None:
                document.thumbnail_file.save(
                    'thumbnail.webp',
                    ContentFile(thumbnail),
                    save=False,
                )
            document.save(update_fields=[
                'file',
                'thumbnail_file',
                'preview_file',
                'preview_revision',
                'document_type',
                'original_filename',
                'mime_type',
                'file_size',
                'page_count',
                'file_revision',
                'processing_status',
                'processing_error',
                'updated_at',
            ])
    except (DatabaseError, OSError, ValidationError):
        _delete_assets([
            _stored_asset(document.file),
            _stored_asset(document.thumbnail_file),
        ])
        raise
    _delete_assets(old_assets)
    return document


def delete_document(document):
    assets = [
        _stored_asset(document.file),
        _stored_asset(document.thumbnail_file),
        _stored_asset(document.preview_file),
    ]
    with transaction.atomic():
        document.delete()
    _delete_assets(assets)
