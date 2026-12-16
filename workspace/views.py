import json
import math

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from documents.models import Document, DocumentReference
from libraries.models import Library

from .models import CanvasConnection, CanvasItem, WorkspaceState
from .services import (
    ensure_document_canvas_items,
    ensure_image_reference_canvas_item,
    ensure_page_reference_canvas_item,
)


MAX_POSITION = 1_000_000
MAX_CANVAS_ITEMS = 1000
MAX_STATE_PAYLOAD_SIZE = 256 * 1024
MAX_CONNECTION_PAYLOAD_SIZE = 16 * 1024
MAX_CONNECTION_EXPLANATION_LENGTH = 5000
MAX_PAGE_CARD_PAYLOAD_SIZE = 16 * 1024
MAX_PAGE_CARDS_PER_REQUEST = 100


def _item_payload(item):
    reference = (
        item.reference
        if item.object_type in {
            CanvasItem.ObjectType.PAGE_REFERENCE,
            CanvasItem.ObjectType.IMAGE_REFERENCE,
        }
        else None
    )
    document = reference.document if reference else item.document
    route_args = {'library_id': item.library_id, 'document_id': document.pk}
    reader_route = (
        reverse(
            'documents:reference-reader',
            kwargs={**route_args, 'reference_id': reference.pk},
        )
        if reference
        else reverse('documents:reader', kwargs=route_args)
    )
    delete_url = (
        reverse(
            'workspace:page-card-detail',
            kwargs={'pk': item.library_id, 'item_id': item.pk},
        )
        if reference
        else reverse('documents:delete', kwargs=route_args)
    )
    return {
        'id': item.pk,
        'object_type': item.object_type,
        'reference_id': reference.pk if reference else None,
        'page_number': reference.page_number if reference else None,
        'location_label': reference.location_label if reference else '',
        'is_stale': reference.is_stale if reference else False,
        'document_id': document.pk,
        'document_type': document.document_type,
        'document_title': document.title,
        'title': reference.display_title if reference else document.title,
        'filename': document.original_filename,
        'page_count': document.page_count,
        'processing_status': document.processing_status,
        'preview_ready': document.preview_ready,
        'file_size': document.file_size,
        'created_at': document.created_at.isoformat(),
        'position_x': item.position_x,
        'position_y': item.position_y,
        'width': item.width,
        'height': item.height,
        'z_index': item.z_index,
        'file_url': reverse('documents:file', kwargs=route_args),
        'thumbnail_url': reverse('documents:thumbnail', kwargs=route_args),
        'reader_url': reader_route,
        'manage_url': reverse(
            'documents:library',
            kwargs={'library_id': item.library_id},
        ),
        'rename_url': (
            reverse('documents:rename', kwargs=route_args) if not reference else ''
        ),
        'delete_url': delete_url,
        'delete_method': 'DELETE' if reference else 'POST',
    }


@login_required
@require_GET
def library_workspace(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    documents = list(library.documents.all())
    document_items = ensure_document_canvas_items(library, documents)
    reference_items = list(
        CanvasItem.objects.filter(
            library=library,
            object_type__in=[
                CanvasItem.ObjectType.PAGE_REFERENCE,
                CanvasItem.ObjectType.IMAGE_REFERENCE,
            ],
            reference__document__library=library,
        ).select_related('reference__document')
    )
    items = document_items + reference_items
    workspace_state, _ = WorkspaceState.objects.get_or_create(library=library)
    item_id_by_document_id = {
        item.document_id: item.pk for item in items if item.document_id
    }
    item_id_by_reference_id = {
        item.reference_id: item.pk for item in reference_items
    }
    canvas_items = [
        _item_payload(item)
        for item in sorted(items, key=lambda canvas_item: canvas_item.z_index)
    ]
    canvas_connections = []
    for connection in library.canvas_connections.filter(
        source_reference__isnull=False,
        target_reference__isnull=False,
        source_reference__document__library=library,
        target_reference__document__library=library,
    ).select_related(
        'source_reference__document',
        'target_reference__document',
    ).order_by('pk'):
        source_item_id = item_id_by_reference_id.get(
            connection.source_reference_id,
            item_id_by_document_id.get(connection.source_reference.document_id),
        )
        target_item_id = item_id_by_reference_id.get(
            connection.target_reference_id,
            item_id_by_document_id.get(connection.target_reference.document_id),
        )
        if source_item_id is None or target_item_id is None:
            continue
        connection_data = _connection_payload(connection, embedded=True)
        connection_data['source_item_id'] = source_item_id
        connection_data['target_item_id'] = target_item_id
        canvas_connections.append(connection_data)
    return render(
        request,
        'workspace/library.html',
        {
            'library': library,
            'canvas_items': canvas_items,
            'canvas_connections': canvas_connections,
            'workspace_state': workspace_state,
            'document_count': len(documents),
            'connection_types': CanvasConnection.RelationshipType.choices,
        },
    )


def _is_finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _validate_position(value):
    return _is_finite_number(value) and abs(value) <= MAX_POSITION


@login_required
@require_POST
def create_page_cards(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    if request.content_type != 'application/json':
        return JsonResponse(
            {'error': 'Expected an application/json request.'},
            status=415,
        )
    if len(request.body) > MAX_PAGE_CARD_PAYLOAD_SIZE:
        return JsonResponse({'error': 'Page selection is too large.'}, status=413)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
    if (
        not isinstance(payload, dict)
        or set(payload) != {'document_id', 'document_revision', 'page_numbers'}
        or not isinstance(payload.get('document_id'), int)
        or isinstance(payload.get('document_id'), bool)
        or not isinstance(payload.get('document_revision'), int)
        or isinstance(payload.get('document_revision'), bool)
        or payload['document_revision'] < 1
    ):
        return JsonResponse({'error': 'Invalid page selection.'}, status=400)

    page_numbers = payload.get('page_numbers')
    if (
        not isinstance(page_numbers, list)
        or not page_numbers
        or len(page_numbers) > MAX_PAGE_CARDS_PER_REQUEST
        or any(
            not isinstance(page_number, int)
            or isinstance(page_number, bool)
            or page_number < 1
            for page_number in page_numbers
        )
        or len(set(page_numbers)) != len(page_numbers)
    ):
        return JsonResponse(
            {'error': 'Choose up to 100 distinct valid PDF pages.'},
            status=400,
        )

    with transaction.atomic():
        library = Library.objects.select_for_update().get(pk=library.pk)
        document = get_object_or_404(
            Document.objects.select_for_update(),
            pk=payload['document_id'],
            library=library,
        )
        if document.file_revision != payload['document_revision']:
            return JsonResponse(
                {'error': 'This document changed while it was open. Reload it before adding pages or slides.'},
                status=409,
            )
        if document.document_type == Document.Type.IMAGE:
            return JsonResponse({'error': 'Images do not have pages or slides.'}, status=400)
        if not document.preview_ready:
            return JsonResponse(
                {'error': 'The document preview is not ready yet.'},
                status=409,
            )
        if not document.page_count or any(
            page_number > document.page_count for page_number in page_numbers
        ):
            return JsonResponse(
                {'error': 'Choose pages or slides that exist in this document.'},
                status=400,
            )

        document_item_exists = CanvasItem.objects.filter(
            library=library,
            document=document,
            object_type=CanvasItem.ObjectType.DOCUMENT,
        ).exists()
        existing_references = {}
        for reference in DocumentReference.objects.filter(
            document=document,
            kind=DocumentReference.Kind.PAGE,
            document_revision=document.file_revision,
            page_number__in=page_numbers,
        ).order_by('pk'):
            existing_references.setdefault(reference.page_number, reference)
        existing_card_reference_ids = set(
            CanvasItem.objects.filter(
                library=library,
                reference_id__in=[
                    reference.pk for reference in existing_references.values()
                ],
            ).values_list('reference_id', flat=True)
        )
        new_cards_needed = sum(
            1
            for page_number in page_numbers
            if (
                page_number not in existing_references
                or existing_references[page_number].pk
                not in existing_card_reference_ids
            )
        )
        current_item_count = CanvasItem.objects.filter(library=library).count()
        additional_document_item = 0 if document_item_exists else 1
        if current_item_count + additional_document_item + new_cards_needed > MAX_CANVAS_ITEMS:
            return JsonResponse(
                {'error': 'This workspace has reached its canvas item limit.'},
                status=409,
            )

        if not document_item_exists:
            ensure_document_canvas_items(library, [document])

        items = []
        created_count = 0
        for page_number in page_numbers:
            _, item, created = ensure_page_reference_canvas_item(
                library,
                document,
                page_number,
                request.user,
            )
            items.append(item)
            created_count += int(created)

    item_payloads = [
        _item_payload(item)
        for item in CanvasItem.objects.filter(
            pk__in=[item.pk for item in items],
        ).select_related('document', 'reference__document').order_by('z_index')
    ]
    return JsonResponse(
        {'items': item_payloads, 'created_count': created_count},
        status=201 if created_count else 200,
    )


@login_required
@require_POST
def create_image_card(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    if request.content_type != 'application/json':
        return JsonResponse({'error': 'Expected an application/json request.'}, status=415)
    if len(request.body) > MAX_PAGE_CARD_PAYLOAD_SIZE:
        return JsonResponse({'error': 'Image card details are too large.'}, status=413)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
    if (
        not isinstance(payload, dict)
        or set(payload) != {'document_id', 'document_revision'}
        or not isinstance(payload.get('document_id'), int)
        or isinstance(payload.get('document_id'), bool)
        or not isinstance(payload.get('document_revision'), int)
        or isinstance(payload.get('document_revision'), bool)
        or payload['document_revision'] < 1
    ):
        return JsonResponse({'error': 'Invalid image selection.'}, status=400)

    with transaction.atomic():
        library = Library.objects.select_for_update().get(pk=library.pk)
        document = get_object_or_404(
            Document.objects.select_for_update(),
            pk=payload['document_id'],
            library=library,
            document_type=Document.Type.IMAGE,
        )
        if document.file_revision != payload['document_revision']:
            return JsonResponse(
                {'error': 'This image changed while it was open. Reload it before adding it.'},
                status=409,
            )
        if not document.preview_ready:
            return JsonResponse({'error': 'The image preview is not ready yet.'}, status=409)
        existing_reference = DocumentReference.objects.filter(
            document=document,
            kind=DocumentReference.Kind.IMAGE,
            document_revision=document.file_revision,
            position={},
        ).first()
        existing_item = (
            existing_reference.canvas_items.filter(
                library=library,
                object_type=CanvasItem.ObjectType.IMAGE_REFERENCE,
            ).first()
            if existing_reference
            else None
        )
        document_item_exists = CanvasItem.objects.filter(
            library=library,
            document=document,
            object_type=CanvasItem.ObjectType.DOCUMENT,
        ).exists()
        current_item_count = CanvasItem.objects.filter(library=library).count()
        if current_item_count + int(not document_item_exists) + int(existing_item is None) > MAX_CANVAS_ITEMS:
            return JsonResponse(
                {'error': 'This workspace has reached its canvas item limit.'},
                status=409,
            )
        if existing_item:
            item = existing_item
            created = False
        else:
            ensure_document_canvas_items(library, [document])
            _, item, created = ensure_image_reference_canvas_item(
                library,
                document,
                request.user,
            )

    item = CanvasItem.objects.select_related(
        'document',
        'reference__document',
    ).get(pk=item.pk)
    return JsonResponse(
        {'items': [_item_payload(item)], 'created_count': int(created)},
        status=201 if created else 200,
    )


@login_required
@require_http_methods(['DELETE'])
def page_card_detail(request, pk, item_id):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    item = get_object_or_404(
        CanvasItem,
        pk=item_id,
        library=library,
        object_type__in=[
            CanvasItem.ObjectType.PAGE_REFERENCE,
            CanvasItem.ObjectType.IMAGE_REFERENCE,
        ],
    )
    item.delete()
    return JsonResponse({'deleted': True})


def _reference_payload(reference, embedded=False):
    reader_url = reverse(
        'documents:reference-reader',
        kwargs={
            'library_id': reference.document.library_id,
            'document_id': reference.document_id,
            'reference_id': reference.pk,
        },
    )
    if embedded:
        reader_url = f'{reader_url}?embed=1&workspace=1'
    return {
        'id': reference.pk,
        'kind': reference.kind,
        'display_title': reference.display_title,
        'document_id': reference.document_id,
        'document_title': reference.document.title,
        'document_type': reference.document.document_type,
        'content_unit_label': reference.document.content_unit_label,
        'page_number': reference.page_number,
        'location_label': reference.location_label,
        'selected_text': reference.selected_text,
        'is_stale': reference.is_stale,
        'url': reader_url,
    }


def _connection_payload(connection, embedded=False):
    created_by = str(connection.created_by) if connection.created_by else None
    return {
        'id': connection.pk,
        'label': connection.label,
        'relationship_type': connection.relationship_type,
        'relationship_type_display': connection.get_relationship_type_display(),
        'is_directional': connection.is_directional,
        'explanation': connection.explanation,
        'created_by': created_by,
        'created_at': connection.created_at.isoformat(),
        'updated_at': connection.updated_at.isoformat(),
        'source': _reference_payload(connection.source_reference, embedded),
        'target': _reference_payload(connection.target_reference, embedded),
        'detail_url': reverse(
            'workspace:connection-detail',
            kwargs={'pk': connection.library_id, 'connection_id': connection.pk},
        ) + ('?embed=1&workspace=1' if embedded else ''),
    }


@login_required
@require_GET
def knowledge_explorer(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    documents = list(
        Document.objects.filter(library=library)
        .annotate(reference_count=Count('references'))
        .order_by('title', 'pk')
    )
    document_ids = {document.pk for document in documents}
    filter_errors = []
    selected_filters = {}

    for parameter in ('source_document', 'target_document'):
        raw_value = request.GET.get(parameter, '')
        if not raw_value:
            selected_filters[parameter] = ''
            continue
        try:
            document_id = int(raw_value)
        except (TypeError, ValueError):
            filter_errors.append(f'Choose a valid {parameter.replace("_", " ")}.')
            selected_filters[parameter] = ''
            continue
        if document_id not in document_ids:
            filter_errors.append(f'The selected {parameter.replace("_", " ")} is unavailable.')
            selected_filters[parameter] = ''
            continue
        selected_filters[parameter] = str(document_id)

    relationship_type = request.GET.get('relationship_type', '')
    relationship_types = dict(CanvasConnection.RelationshipType.choices)
    if relationship_type and relationship_type not in relationship_types:
        filter_errors.append('Choose a valid relationship type.')
        relationship_type = ''

    query = request.GET.get('q', '').strip()
    if len(query) > 200:
        filter_errors.append('Search terms must be 200 characters or fewer.')
        query = query[:200]

    sort_order = request.GET.get('sort', 'updated')
    if sort_order not in {'updated', 'created'}:
        filter_errors.append('Choose a valid sort order.')
        sort_order = 'updated'

    project_connections = CanvasConnection.objects.filter(
        library=library,
        source_reference__isnull=False,
        target_reference__isnull=False,
        source_reference__document__library=library,
        target_reference__document__library=library,
    )
    connection_count = project_connections.count()
    relationship_distribution = [
        {
            'value': row['relationship_type'],
            'label': relationship_types[row['relationship_type']],
            'count': row['total'],
        }
        for row in project_connections.values('relationship_type')
        .annotate(total=Count('pk'))
        .order_by('relationship_type')
    ]

    connection_document_counts = {}
    for source_document_id, target_document_id in project_connections.values_list(
        'source_reference__document_id',
        'target_reference__document_id',
    ):
        for document_id in {source_document_id, target_document_id}:
            connection_document_counts[document_id] = (
                connection_document_counts.get(document_id, 0) + 1
            )

    document_payloads = []
    for document in documents:
        document_payloads.append({
            'id': document.pk,
            'title': document.title,
            'reference_count': document.reference_count,
            'connection_count': connection_document_counts.get(document.pk, 0),
            'reader_url': reverse(
                'documents:reader',
                kwargs={'library_id': library.pk, 'document_id': document.pk},
            ),
        })
    documents_by_id = {document['id']: document for document in document_payloads}
    most_connected_documents = sorted(
        (
            documents_by_id[document_id]
            for document_id in connection_document_counts
        ),
        key=lambda document: (-document['connection_count'], document['title'].casefold()),
    )[:5]

    filtered_connections = project_connections.select_related(
        'source_reference__document',
        'target_reference__document',
    )
    if relationship_type:
        filtered_connections = filtered_connections.filter(
            relationship_type=relationship_type,
        )
    if selected_filters['source_document']:
        filtered_connections = filtered_connections.filter(
            source_reference__document_id=int(selected_filters['source_document']),
        )
    if selected_filters['target_document']:
        filtered_connections = filtered_connections.filter(
            target_reference__document_id=int(selected_filters['target_document']),
        )
    if query:
        filtered_connections = filtered_connections.filter(
            Q(label__icontains=query)
            | Q(explanation__icontains=query)
            | Q(source_reference__label__icontains=query)
            | Q(source_reference__selected_text__icontains=query)
            | Q(source_reference__document__title__icontains=query)
            | Q(target_reference__label__icontains=query)
            | Q(target_reference__selected_text__icontains=query)
            | Q(target_reference__document__title__icontains=query)
        ).distinct()
    filtered_connections = filtered_connections.order_by(
        '-updated_at' if sort_order == 'updated' else '-created_at',
        '-pk',
    )
    filtered_count = filtered_connections.count()

    connection_page = Paginator(filtered_connections, 30).get_page(
        request.GET.get('page', 1)
    )
    reference_queryset = DocumentReference.objects.filter(
        document__library=library,
    ).select_related('document').order_by('-created_at', '-pk')
    if query:
        reference_queryset = reference_queryset.filter(
            Q(label__icontains=query)
            | Q(selected_text__icontains=query)
            | Q(document__title__icontains=query)
        )
    selected_document_ids = {
        int(value)
        for value in selected_filters.values()
        if value
    }
    if selected_document_ids:
        reference_queryset = reference_queryset.filter(
            document_id__in=selected_document_ids,
        )
    reference_count = DocumentReference.objects.filter(
        document__library=library,
    ).count()
    reference_search_count = reference_queryset.count()
    reference_page = Paginator(reference_queryset, 30).get_page(
        request.GET.get('reference_page', 1)
    )

    def page_url(parameter, page_number):
        parameters = request.GET.copy()
        parameters[parameter] = page_number
        return f'?{urlencode(parameters)}'

    context = {
        'library': library,
        'documents': documents,
        'document_payloads': document_payloads,
        'connections': connection_page.object_list,
        'network_connections': [
            _connection_payload(connection)
            for connection in filtered_connections
        ],
        'connection_page': connection_page,
        'reference_results': reference_page.object_list,
        'reference_payloads': [
            _reference_payload(reference)
            for reference in reference_page.object_list
        ],
        'reference_page': reference_page,
        'reference_count': reference_count,
        'connection_count': connection_count,
        'connected_document_count': len(connection_document_counts),
        'most_connected_documents': most_connected_documents,
        'relationship_distribution': relationship_distribution,
        'relationship_types': CanvasConnection.RelationshipType.choices,
        'selected_relationship_type': relationship_type,
        'selected_filters': selected_filters,
        'query': query,
        'sort_order': sort_order,
        'filtered_count': filtered_count,
        'reference_search_count': reference_search_count,
        'filter_errors': filter_errors,
        'filters_active': bool(
            query
            or relationship_type
            or selected_filters['source_document']
            or selected_filters['target_document']
        ),
        'connection_previous_url': (
            page_url('page', connection_page.previous_page_number())
            if connection_page.has_previous() else ''
        ),
        'connection_next_url': (
            page_url('page', connection_page.next_page_number())
            if connection_page.has_next() else ''
        ),
        'reference_previous_url': (
            page_url('reference_page', reference_page.previous_page_number())
            if reference_page.has_previous() else ''
        ),
        'reference_next_url': (
            page_url('reference_page', reference_page.next_page_number())
            if reference_page.has_next() else ''
        ),
    }
    return render(
        request,
        'workspace/knowledge.html',
        context,
        status=400 if filter_errors else 200,
    )


def _parse_connection_payload(request):
    if request.content_type != 'application/json':
        return None, JsonResponse(
            {'error': 'Expected an application/json request.'},
            status=415,
        )
    if len(request.body) > MAX_CONNECTION_PAYLOAD_SIZE:
        return None, JsonResponse(
            {'error': 'Connection details are too large.'},
            status=413,
        )
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
    if not isinstance(payload, dict):
        return None, JsonResponse({'error': 'Invalid connection details.'}, status=400)
    return payload, None


def _connection_error_response(error):
    if isinstance(error, ValidationError):
        if hasattr(error, 'message_dict'):
            messages = [
                message
                for field_messages in error.message_dict.values()
                for message in field_messages
            ]
        else:
            messages = error.messages
        message = messages[0] if messages else 'Invalid connection details.'
    else:
        message = 'Invalid connection details.'
    return JsonResponse({'error': message}, status=400)


def _connection_is_duplicate(connection):
    return CanvasConnection.objects.filter(
        source_reference_id=connection.source_reference_id,
        target_reference_id=connection.target_reference_id,
        relationship_type=connection.relationship_type,
    ).exclude(pk=connection.pk).exists()


def _save_reference_connection(connection):
    connection.normalize_reference_order()
    if _connection_is_duplicate(connection):
        return JsonResponse(
            {'error': 'That relationship already exists between these references.'},
            status=409,
        )
    try:
        with transaction.atomic():
            connection.full_clean()
            connection.save()
    except ValidationError as error:
        return _connection_error_response(error)
    except IntegrityError:
        return JsonResponse(
            {'error': 'That relationship already exists between these references.'},
            status=409,
        )
    return None


@login_required
@require_POST
def save_workspace_state(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    if request.content_type != 'application/json':
        return JsonResponse(
            {'error': 'Expected an application/json request.'},
            status=415,
        )
    content_length = request.META.get('CONTENT_LENGTH')
    if content_length:
        try:
            content_length = int(content_length)
        except ValueError:
            return JsonResponse({'error': 'Invalid content length.'}, status=400)
        if content_length < 0:
            return JsonResponse({'error': 'Invalid content length.'}, status=400)
        if content_length > MAX_STATE_PAYLOAD_SIZE:
            return JsonResponse({'error': 'Workspace update is too large.'}, status=413)

    body = request.body
    if len(body) > MAX_STATE_PAYLOAD_SIZE:
        return JsonResponse({'error': 'Workspace update is too large.'}, status=413)

    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
    if not isinstance(payload, dict) or set(payload) != {'camera', 'items'}:
        return JsonResponse(
            {'error': 'Workspace updates must include camera and items.'},
            status=400,
        )

    camera = payload['camera']
    if (
        not isinstance(camera, dict)
        or set(camera) != {'x', 'y', 'zoom'}
        or not _validate_position(camera.get('x'))
        or not _validate_position(camera.get('y'))
        or not _is_finite_number(camera.get('zoom'))
        or not 0.1 <= camera['zoom'] <= 3
    ):
        return JsonResponse({'error': 'Invalid camera state.'}, status=400)

    submitted_items = payload['items']
    if not isinstance(submitted_items, list) or len(submitted_items) > MAX_CANVAS_ITEMS:
        return JsonResponse({'error': 'Invalid canvas item list.'}, status=400)

    item_ids = []
    validated_updates = []
    for submitted in submitted_items:
        allowed_update_keys = {'id', 'x', 'y', 'z_index', 'width', 'height'}
        if (
            not isinstance(submitted, dict)
            or set(submitted) - allowed_update_keys
            or not {'id', 'x', 'y', 'z_index'}.issubset(submitted)
            or ('width' in submitted) != ('height' in submitted)
            or not isinstance(submitted.get('id'), int)
            or isinstance(submitted.get('id'), bool)
            or not _validate_position(submitted.get('x'))
            or not _validate_position(submitted.get('y'))
            or not isinstance(submitted.get('z_index'), int)
            or isinstance(submitted.get('z_index'), bool)
            or not 0 <= submitted['z_index'] <= MAX_CANVAS_ITEMS * 10
            or (
                'width' in submitted
                and (
                    not isinstance(submitted.get('width'), int)
                    or isinstance(submitted.get('width'), bool)
                    or not 120 <= submitted['width'] <= 1200
                    or not isinstance(submitted.get('height'), int)
                    or isinstance(submitted.get('height'), bool)
                    or not 120 <= submitted['height'] <= 1200
                )
            )
        ):
            return JsonResponse({'error': 'Invalid canvas item update.'}, status=400)
        item_ids.append(submitted['id'])
        validated_updates.append(submitted)

    if len(set(item_ids)) != len(item_ids):
        return JsonResponse({'error': 'Canvas item IDs must be unique.'}, status=400)

    items_by_id = {
        item.pk: item
        for item in CanvasItem.objects.filter(
            library=library,
            pk__in=item_ids,
        ).filter(
            Q(
                object_type=CanvasItem.ObjectType.DOCUMENT,
                document__library=library,
                reference__isnull=True,
            )
            | Q(
                object_type=CanvasItem.ObjectType.PAGE_REFERENCE,
                document__isnull=True,
                reference__document__library=library,
            )
            | Q(
                object_type=CanvasItem.ObjectType.IMAGE_REFERENCE,
                document__isnull=True,
                reference__document__library=library,
            )
        )
    }
    if len(items_by_id) != len(item_ids):
        return JsonResponse(
            {'error': 'One or more canvas items do not belong to this library.'},
            status=400,
        )

    with transaction.atomic():
        state, _ = WorkspaceState.objects.select_for_update().get_or_create(
            library=library
        )
        state.camera_x = camera['x']
        state.camera_y = camera['y']
        state.zoom = camera['zoom']
        state.save(update_fields=['camera_x', 'camera_y', 'zoom', 'updated_at'])

        updates = []
        for submitted in validated_updates:
            item = items_by_id[submitted['id']]
            item.position_x = submitted['x']
            item.position_y = submitted['y']
            item.z_index = submitted['z_index']
            if 'width' in submitted:
                item.width = submitted['width']
                item.height = submitted['height']
            updates.append(item)
        if updates:
            CanvasItem.objects.bulk_update(
                updates,
                ['position_x', 'position_y', 'width', 'height', 'z_index'],
            )

    return JsonResponse({'saved': True, 'updated_items': len(validated_updates)})


@login_required
@require_POST
def create_connection(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    payload, error_response = _parse_connection_payload(request)
    if error_response:
        return error_response
    allowed_fields = {
        'source_reference_id',
        'target_reference_id',
        'relationship_type',
        'label',
        'explanation',
    }
    if (
        not {
            'source_reference_id',
            'target_reference_id',
            'relationship_type',
        }.issubset(payload)
        or set(payload) - allowed_fields
    ):
        return JsonResponse({'error': 'Invalid connection details.'}, status=400)

    source_id = payload.get('source_reference_id')
    target_id = payload.get('target_reference_id')
    relationship_type = payload.get('relationship_type')
    label = payload.get('label', '')
    explanation = payload.get('explanation', '')
    if (
        not isinstance(source_id, int)
        or isinstance(source_id, bool)
        or not isinstance(target_id, int)
        or isinstance(target_id, bool)
    ):
        return JsonResponse({'error': 'Choose two valid references.'}, status=400)
    if source_id == target_id:
        return JsonResponse({'error': 'Choose two different references.'}, status=400)
    if relationship_type not in CanvasConnection.RelationshipType.values:
        return JsonResponse({'error': 'Choose a valid relationship type.'}, status=400)
    if not isinstance(label, str) or len(label) > 255:
        return JsonResponse(
            {'error': 'Connection labels must be 255 characters or fewer.'},
            status=400,
        )
    if (
        not isinstance(explanation, str)
        or len(explanation) > MAX_CONNECTION_EXPLANATION_LENGTH
    ):
        return JsonResponse(
            {'error': 'Explanations must be 5,000 characters or fewer.'},
            status=400,
        )

    references = {
        reference.pk: reference
        for reference in DocumentReference.objects.filter(
            document__library=library,
            pk__in=[source_id, target_id],
        ).select_related('document')
    }
    if len(references) != 2:
        return JsonResponse(
            {'error': 'Both references must belong to this project.'},
            status=400,
        )

    connection = CanvasConnection(
        library=library,
        source_reference=references[source_id],
        target_reference=references[target_id],
        relationship_type=relationship_type,
        label=label.strip(),
        explanation=explanation.strip(),
        created_by=request.user,
    )
    error_response = _save_reference_connection(connection)
    if error_response:
        return error_response
    connection = CanvasConnection.objects.select_related(
        'source_reference__document',
        'target_reference__document',
    ).get(pk=connection.pk)
    embedded = request.GET.get('embed') == '1' and request.GET.get('workspace') == '1'
    return JsonResponse(
        {'connection': _connection_payload(connection, embedded)},
        status=201,
    )


@login_required
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def connection_detail(request, pk, connection_id):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    connection = get_object_or_404(
        CanvasConnection.objects.select_related(
            'source_reference__document',
            'target_reference__document',
        ),
        pk=connection_id,
        library=library,
        source_reference__isnull=False,
        target_reference__isnull=False,
        source_reference__document__library=library,
        target_reference__document__library=library,
    )
    if request.method == 'GET':
        embedded = request.GET.get('embed') == '1' and request.GET.get('workspace') == '1'
        return JsonResponse({'connection': _connection_payload(connection, embedded)})
    if request.method == 'DELETE':
        connection.delete()
        return JsonResponse({'deleted': True})

    payload, error_response = _parse_connection_payload(request)
    if error_response:
        return error_response
    if set(payload) != {'relationship_type', 'label', 'explanation'}:
        return JsonResponse({'error': 'Invalid connection details.'}, status=400)
    relationship_type = payload['relationship_type']
    label = payload['label']
    explanation = payload['explanation']
    if relationship_type not in CanvasConnection.RelationshipType.values:
        return JsonResponse({'error': 'Choose a valid relationship type.'}, status=400)
    if not isinstance(label, str) or len(label) > 255:
        return JsonResponse(
            {'error': 'Connection labels must be 255 characters or fewer.'},
            status=400,
        )
    if (
        not isinstance(explanation, str)
        or len(explanation) > MAX_CONNECTION_EXPLANATION_LENGTH
    ):
        return JsonResponse(
            {'error': 'Explanations must be 5,000 characters or fewer.'},
            status=400,
        )

    connection.relationship_type = relationship_type
    connection.label = label.strip()
    connection.explanation = explanation.strip()
    error_response = _save_reference_connection(connection)
    if error_response:
        return error_response
    connection.refresh_from_db()
    embedded = request.GET.get('embed') == '1' and request.GET.get('workspace') == '1'
    return JsonResponse({'connection': _connection_payload(connection, embedded)})
