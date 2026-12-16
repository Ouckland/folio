import json
import math

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from documents.models import Document
from libraries.models import Library

from .models import CanvasItem, WorkspaceState
from .services import ensure_document_canvas_items


MAX_POSITION = 1_000_000
MAX_CANVAS_ITEMS = 1000
MAX_STATE_PAYLOAD_SIZE = 256 * 1024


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
    canvas_items = [
        _item_payload(item)
        for item in sorted(items, key=lambda canvas_item: canvas_item.z_index)
    ]
    return render(
        request,
        'workspace/library.html',
        {
            'library': library,
            'canvas_items': canvas_items,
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
