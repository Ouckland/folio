import json
import math
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from libraries.models import Library

from workspace.models import CanvasConnection

from .forms import DocumentRenameForm, DocumentReplaceForm, DocumentUploadForm
from .models import Document, DocumentReference
from .services import create_document, delete_document, replace_document_file

MAX_REFERENCE_PAYLOAD_SIZE = 16 * 1024
MAX_REFERENCE_TEXT_LENGTH = 5000


def _owned_library(request, library_id):
    return get_object_or_404(Library, pk=library_id, owner=request.user)


def _owned_document(library, document_id):
    return get_object_or_404(Document, pk=document_id, library=library)


def _library_documents_context(library, upload_form=None):
    return {
        'library': library,
        'documents': library.documents.annotate(reference_count=Count('references')),
        'upload_form': upload_form if upload_form is not None else DocumentUploadForm(),
        'max_upload_mb': max(
            settings.MAX_PDF_UPLOAD_SIZE_MB,
            settings.MAX_IMAGE_UPLOAD_SIZE_MB,
            settings.MAX_OFFICE_UPLOAD_SIZE_MB,
        ),
    }


def _reference_reader_url(reference, embedded):
    reader_url = reverse(
        'documents:reference-reader',
        kwargs={
            'library_id': reference.document.library_id,
            'document_id': reference.document_id,
            'reference_id': reference.pk,
        },
    )
    return f'{reader_url}?embed=1&workspace=1' if embedded else reader_url


def _reader_context(library, document, initial_reference=None, embedded=False):
    connections = list(
        CanvasConnection.objects.filter(
            library=library,
            source_reference__isnull=False,
            target_reference__isnull=False,
        ).select_related(
            'source_reference__document',
            'target_reference__document',
        ).order_by('-updated_at')
    )
    for connection in connections:
        connection.detail_url = reverse(
            'workspace:connection-detail',
            kwargs={'pk': library.pk, 'connection_id': connection.pk},
        )
        if embedded:
            connection.detail_url += '?embed=1&workspace=1'
        connection.source_url = _reference_reader_url(
            connection.source_reference,
            embedded,
        )
        connection.target_url = _reference_reader_url(
            connection.target_reference,
            embedded,
        )
    return {
        'library': library,
        'document': document,
        'embedded': embedded,
        'references': document.references.select_related('document'),
        'project_references': DocumentReference.objects.filter(
            document__library=library,
        ).select_related('document').order_by('document__title', 'page_number', 'pk'),
        'connections': connections,
        'connection_types': CanvasConnection.RelationshipType.choices,
        'initial_reference': initial_reference,
        'reference_save_url': reverse(
            'documents:reference-create',
            kwargs={'library_id': library.pk, 'document_id': document.pk},
        ),
        'connection_create_url': reverse(
            'workspace:connection-create',
            kwargs={'pk': library.pk},
        ),
        'page_cards_url': reverse(
            'workspace:page-card-create',
            kwargs={'pk': library.pk},
        ),
        'image_cards_url': reverse(
            'workspace:image-card-create',
            kwargs={'pk': library.pk},
        ),
        'document_type': document.document_type,
        'processing_status': document.processing_status,
        'thumbnail_url': reverse(
            'documents:thumbnail',
            kwargs={'library_id': library.pk, 'document_id': document.pk},
        ),
    }


def _is_finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _valid_reference_position(position):
    if not isinstance(position, dict) or set(position) - {'start', 'end', 'rects'}:
        return False
    if not position:
        return True

    start = position.get('start')
    end = position.get('end')
    if (start is None) != (end is None):
        return False
    if start is not None:
        for endpoint in (start, end):
            if (
                not isinstance(endpoint, dict)
                or set(endpoint) != {'item_index', 'offset'}
                or not all(
                    isinstance(endpoint.get(key), int)
                    and not isinstance(endpoint.get(key), bool)
                    and endpoint[key] >= 0
                    and endpoint[key] <= 1_000_000
                    for key in ('item_index', 'offset')
                )
            ):
                return False
        if (
            start['item_index'] > end['item_index']
            or (
                start['item_index'] == end['item_index']
                and start['offset'] > end['offset']
            )
        ):
            return False

    rects = position.get('rects', [])
    if not isinstance(rects, list) or len(rects) > 100:
        return False
    for rect in rects:
        if not isinstance(rect, dict) or set(rect) != {'x', 'y', 'width', 'height'}:
            return False
        if not all(_is_finite_number(rect.get(key)) for key in rect):
            return False
        if (
            rect['x'] < 0
            or rect['y'] < 0
            or rect['width'] <= 0
            or rect['height'] <= 0
            or rect['x'] + rect['width'] > 1.01
            or rect['y'] + rect['height'] > 1.01
        ):
            return False
    return True


def _valid_image_position(position):
    if not isinstance(position, dict) or set(position) - {'region'}:
        return False
    region = position.get('region')
    if region is None:
        return not position
    if not isinstance(region, dict) or set(region) != {'x', 'y', 'width', 'height'}:
        return False
    values = [region[key] for key in ('x', 'y', 'width', 'height')]
    if not all(_is_finite_number(value) for value in values):
        return False
    x, y, width, height = values
    return (
        0 <= x < 1
        and 0 <= y < 1
        and 0 < width <= 1
        and 0 < height <= 1
        and x + width <= 1.000001
        and y + height <= 1.000001
    )


def _reference_payload(reference, embedded=False):
    reference_location = reference.location_label
    return {
        'id': reference.pk,
        'kind': reference.kind,
        'document_type': reference.document.document_type,
        'content_unit_label': reference.document.content_unit_label,
        'page_number': reference.page_number,
        'location_label': reference_location,
        'label': reference.label,
        'selected_text': reference.selected_text,
        'position': reference.position,
        'is_stale': reference.is_stale,
        'url': _reference_reader_url(reference, embedded),
    }


@login_required
@require_GET
def library_documents(request, library_id):
    library = _owned_library(request, library_id)
    return render(
        request,
        'documents/library.html',
        _library_documents_context(library),
    )


@login_required
@require_POST
def upload_document(request, library_id):
    library = _owned_library(request, library_id)
    form = DocumentUploadForm(request.POST, request.FILES)
    if form.is_valid():
        create_document(
            library=library,
            uploaded_file=form.cleaned_data['file'],
            inspection=form.inspection,
            title=form.cleaned_data['title'],
        )
        messages.success(request, 'Document uploaded successfully.')
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'redirect_url': reverse(
                    'documents:library',
                    kwargs={'library_id': library.pk},
                ),
            }, status=201)
        return redirect('documents:library', library_id=library.pk)

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse(
            {'success': False, 'errors': form.errors.get_json_data()},
            status=400,
        )
    return render(
        request,
        'documents/library.html',
        _library_documents_context(library, upload_form=form),
        status=400,
    )


@login_required
@require_http_methods(['GET', 'POST'])
def rename_document(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    if request.method == 'POST':
        form = DocumentRenameForm(request.POST, instance=document)
        if form.is_valid():
            form.save()
            messages.success(request, 'Document renamed.')
            return redirect('documents:library', library_id=library.pk)
    else:
        form = DocumentRenameForm(instance=document)
    return render(
        request,
        'documents/document_form.html',
        {
            'library': library,
            'document': document,
            'form': form,
            'mode': 'rename',
            'max_upload_mb': settings.MAX_PDF_UPLOAD_SIZE_MB,
        },
        status=400 if request.method == 'POST' else 200,
    )


@login_required
@require_http_methods(['GET', 'POST'])
def replace_document(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    if request.method == 'POST':
        form = DocumentReplaceForm(request.POST, request.FILES)
        if form.is_valid():
            replace_document_file(
                document=document,
                uploaded_file=form.cleaned_data['file'],
                inspection=form.inspection,
            )
            messages.success(request, 'Document file replaced.')
            return redirect('documents:library', library_id=library.pk)
    else:
        form = DocumentReplaceForm()
    return render(
        request,
        'documents/document_form.html',
        {
            'library': library,
            'document': document,
            'form': form,
            'mode': 'replace',
            'max_upload_mb': max(
                settings.MAX_PDF_UPLOAD_SIZE_MB,
                settings.MAX_IMAGE_UPLOAD_SIZE_MB,
                settings.MAX_OFFICE_UPLOAD_SIZE_MB,
            ),
        },
        status=400 if request.method == 'POST' else 200,
    )


@login_required
@require_POST
def delete_document_view(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    delete_document(document)
    messages.success(request, 'Document deleted.')
    return redirect('documents:library', library_id=library.pk)


@login_required
@require_GET
def document_reader(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    embedded = request.GET.get('embed') == '1'
    context = _reader_context(library, document, embedded=embedded)
    response = render(request, 'documents/reader.html', context)
    if request.GET.get('embed') == '1' and request.GET.get('workspace') == '1':
        response['X-Frame-Options'] = 'SAMEORIGIN'
    return response


@login_required
@require_GET
def reference_reader(request, library_id, document_id, reference_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    reference = get_object_or_404(
        DocumentReference,
        pk=reference_id,
        document=document,
    )
    embedded = request.GET.get('embed') == '1' and request.GET.get('workspace') == '1'
    response = render(
        request,
        'documents/reader.html',
        _reader_context(
            library,
            document,
            _reference_payload(reference, embedded),
            embedded=embedded,
        ),
    )
    if embedded:
        response['X-Frame-Options'] = 'SAMEORIGIN'
    return response


@login_required
@require_POST
def create_reference(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    if request.content_type != 'application/json':
        return JsonResponse({'error': 'Expected an application/json request.'}, status=415)
    if len(request.body) > MAX_REFERENCE_PAYLOAD_SIZE:
        return JsonResponse({'error': 'Reference details are too large.'}, status=413)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({'error': 'Invalid reference details.'}, status=400)

    kind = payload.get('kind')
    page_number = payload.get('page_number')
    label = payload.get('label', '')
    selected_text = payload.get('selected_text', '')
    position = payload.get('position', {})
    if kind not in DocumentReference.Kind.values:
        return JsonResponse({'error': 'Choose a valid reference type.'}, status=400)
    if not isinstance(label, str) or len(label) > 255:
        return JsonResponse({'error': 'Reference labels must be 255 characters or fewer.'}, status=400)
    if not isinstance(selected_text, str) or len(selected_text) > MAX_REFERENCE_TEXT_LENGTH:
        return JsonResponse({'error': 'Selected passages must be 5,000 characters or fewer.'}, status=400)
    selected_text = selected_text.strip()
    if kind == DocumentReference.Kind.IMAGE:
        if document.document_type != Document.Type.IMAGE:
            return JsonResponse({'error': 'Image references require an image document.'}, status=400)
        if page_number is not None or selected_text or not _valid_image_position(position):
            return JsonResponse({'error': 'The image region is invalid.'}, status=400)
    else:
        if document.document_type == Document.Type.IMAGE:
            return JsonResponse({'error': 'Use an image reference for image documents.'}, status=400)
        if (
            not isinstance(page_number, int)
            or isinstance(page_number, bool)
            or page_number < 1
            or not document.page_count
            or page_number > document.page_count
        ):
            return JsonResponse({'error': 'Choose a valid page or slide in this document.'}, status=400)
        if kind == DocumentReference.Kind.PASSAGE and not selected_text:
            return JsonResponse({'error': 'Select text to save a passage reference.'}, status=400)
        if kind == DocumentReference.Kind.PAGE and selected_text:
            return JsonResponse({'error': 'Page references cannot include selected text.'}, status=400)
        if not _valid_reference_position(position):
            return JsonResponse({'error': 'The passage location is invalid.'}, status=400)

    reference = DocumentReference(
        document=document,
        created_by=request.user,
        kind=kind,
        page_number=page_number,
        label=label.strip(),
        selected_text=selected_text,
        position=position,
    )
    reference.full_clean()
    reference.save()
    embedded = request.GET.get('embed') == '1' and request.GET.get('workspace') == '1'
    return JsonResponse(
        {'reference': _reference_payload(reference, embedded)},
        status=201,
    )


def _file_response(field_file, filename, content_type, as_attachment):
    if not field_file:
        raise Http404
    try:
        stored_file = field_file.open('rb')
    except OSError as error:
        raise Http404('The stored file is unavailable.') from error

    response = FileResponse(
        stored_file,
        as_attachment=as_attachment,
        filename=filename,
        content_type=content_type,
    )
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@login_required
@require_GET
def serve_document(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    if document.document_type == Document.Type.IMAGE:
        return _file_response(
            document.file,
            document.original_filename,
            document.mime_type,
            as_attachment=False,
        )
    if document.document_type in {Document.Type.DOCX, Document.Type.PPTX}:
        if not document.preview_ready:
            raise Http404('The Office preview is not ready.')
        return _file_response(
            document.preview_file,
            f'{Path(document.original_filename).stem}.pdf',
            'application/pdf',
            as_attachment=False,
        )
    return _file_response(
        document.file,
        document.original_filename,
        'application/pdf',
        as_attachment=False,
    )


@login_required
@require_GET
def serve_thumbnail(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    if document.document_type != Document.Type.IMAGE or not document.thumbnail_file:
        raise Http404('The image preview is unavailable.')
    return _file_response(
        document.thumbnail_file,
        f'{Path(document.original_filename).stem}-thumbnail.webp',
        'image/webp',
        as_attachment=False,
    )


@login_required
@require_GET
def download_document(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    return _file_response(
        document.file,
        document.original_filename,
        document.mime_type,
        as_attachment=True,
    )


@login_required
@require_GET
def document_processing_status(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    return JsonResponse({
        'status': document.processing_status,
        'error': document.processing_error,
        'preview_ready': document.preview_ready,
        'page_count': document.page_count,
        'revision': document.file_revision,
    })


@login_required
@require_POST
def retry_document_processing(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    if document.document_type not in {Document.Type.DOCX, Document.Type.PPTX}:
        return JsonResponse({'error': 'Only Office previews can be retried.'}, status=400)
    if document.processing_status != Document.ProcessingStatus.FAILED:
        return JsonResponse(
            {'error': 'Only failed Office previews can be retried.'},
            status=409,
        )
    document.processing_status = Document.ProcessingStatus.PENDING
    document.processing_error = ''
    document.save(update_fields=['processing_status', 'processing_error', 'updated_at'])
    return JsonResponse({'queued': True, 'status': document.processing_status})
