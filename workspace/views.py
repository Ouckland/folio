import json
import math

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from documents.models import Document, DocumentReference
from libraries.models import Library

from .models import CanvasConnection, CanvasItem, WorkspaceState
from .services import ensure_document_canvas_items


MAX_POSITION = 1_000_000
MAX_CANVAS_ITEMS = 1000
MAX_STATE_PAYLOAD_SIZE = 256 * 1024
MAX_CONNECTION_PAYLOAD_SIZE = 16 * 1024
MAX_CONNECTION_EXPLANATION_LENGTH = 5000


def _item_payload(item):
    document = item.document
    route_args = {'library_id': item.library_id, 'document_id': document.pk}
    return {
        'id': item.pk,
        'object_type': item.object_type,
        'document_id': document.pk,
        'title': document.title,
        'filename': document.original_filename,
        'page_count': document.page_count,
        'file_size': document.file_size,
        'created_at': document.created_at.isoformat(),
        'position_x': item.position_x,
        'position_y': item.position_y,
        'width': item.width,
        'height': item.height,
        'z_index': item.z_index,
        'file_url': reverse('documents:file', kwargs=route_args),
        'reader_url': reverse('documents:reader', kwargs=route_args),
        'manage_url': reverse(
            'documents:library',
            kwargs={'library_id': item.library_id},
        ),
        'rename_url': reverse('documents:rename', kwargs=route_args),
        'delete_url': reverse('documents:delete', kwargs=route_args),
    }


@login_required
@require_GET
def library_workspace(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    documents = list(library.documents.all())
    items = ensure_document_canvas_items(library, documents)
    workspace_state, _ = WorkspaceState.objects.get_or_create(library=library)
    item_id_by_document_id = {
        item.document_id: item.pk for item in items if item.document_id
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
        source_item_id = item_id_by_document_id.get(
            connection.source_reference.document_id
        )
        target_item_id = item_id_by_document_id.get(
            connection.target_reference.document_id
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
        'page_number': reference.page_number,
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
        if (
            not isinstance(submitted, dict)
            or set(submitted) != {'id', 'x', 'y', 'z_index'}
            or not isinstance(submitted.get('id'), int)
            or isinstance(submitted.get('id'), bool)
            or not _validate_position(submitted.get('x'))
            or not _validate_position(submitted.get('y'))
            or not isinstance(submitted.get('z_index'), int)
            or isinstance(submitted.get('z_index'), bool)
            or not 0 <= submitted['z_index'] <= MAX_CANVAS_ITEMS * 10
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
            object_type=CanvasItem.ObjectType.DOCUMENT,
            document__library=library,
            pk__in=item_ids,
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
            updates.append(item)
        if updates:
            CanvasItem.objects.bulk_update(
                updates,
                ['position_x', 'position_y', 'z_index'],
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
