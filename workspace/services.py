import math

from .models import CanvasItem


def _initial_position(index):
    if index == 0:
        return 0.0, 0.0
    angle = index * 2.399963229728653
    radius = 430 * math.sqrt(index)
    return radius * math.cos(angle), radius * math.sin(angle)


def ensure_document_canvas_items(library, documents):
    items = list(
        CanvasItem.objects.filter(
            library=library,
            object_type=CanvasItem.ObjectType.DOCUMENT,
            document__library=library,
        )
    )
    existing_document_ids = {item.document_id for item in items}
    missing = [
        document
        for document in documents
        if document.pk not in existing_document_ids
    ]
    for index, document in enumerate(missing, start=len(items)):
        position_x, position_y = _initial_position(index)
        items.append(CanvasItem(
            library=library,
            document=document,
            object_type=CanvasItem.ObjectType.DOCUMENT,
            position_x=position_x,
            position_y=position_y,
            z_index=index,
        ))
    if missing:
        CanvasItem.objects.bulk_create(items[-len(missing):], ignore_conflicts=True)
        items = list(
            CanvasItem.objects.filter(
                library=library,
                object_type=CanvasItem.ObjectType.DOCUMENT,
                document__library=library,
            )
        )
    return items
