import math

from django.db.models import Max

from documents.models import DocumentReference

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
        ).select_related('document')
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
            ).select_related('document')
        )
    return items


def ensure_page_reference_canvas_item(library, document, page_number, created_by):
    reference = DocumentReference.objects.filter(
        document=document,
        kind=DocumentReference.Kind.PAGE,
        page_number=page_number,
        document_revision=document.file_revision,
    ).order_by('pk').first()
    if reference is None:
        reference = DocumentReference.objects.create(
            document=document,
            created_by=created_by,
            kind=DocumentReference.Kind.PAGE,
            page_number=page_number,
        )

    existing_item = CanvasItem.objects.filter(
        library=library,
        reference=reference,
    ).first()
    if existing_item:
        return reference, existing_item, False

    document_item = CanvasItem.objects.get(
        library=library,
        document=document,
        object_type=CanvasItem.ObjectType.DOCUMENT,
    )
    existing_reference_cards = CanvasItem.objects.filter(
        library=library,
        object_type=CanvasItem.ObjectType.PAGE_REFERENCE,
        reference__document=document,
    ).count()
    angle = existing_reference_cards * 2.399963229728653
    radius = 420 + 80 * math.sqrt(existing_reference_cards)
    width = 240
    height = 320
    center_x = document_item.position_x + document_item.width / 2
    center_y = document_item.position_y + document_item.height / 2
    position_x = center_x + radius * math.cos(angle) - width / 2
    position_y = center_y + radius * math.sin(angle) - height / 2
    highest_z_index = CanvasItem.objects.filter(library=library).aggregate(
        highest=Max('z_index'),
    )['highest']
    item = CanvasItem.objects.create(
        library=library,
        reference=reference,
        object_type=CanvasItem.ObjectType.PAGE_REFERENCE,
        position_x=position_x,
        position_y=position_y,
        width=width,
        height=height,
        z_index=(highest_z_index if highest_z_index is not None else -1) + 1,
    )
    return reference, item, True


def ensure_image_reference_canvas_item(library, document, created_by):
    reference = DocumentReference.objects.filter(
        document=document,
        kind=DocumentReference.Kind.IMAGE,
        document_revision=document.file_revision,
        position={},
    ).order_by('pk').first()
    if reference is None:
        reference = DocumentReference.objects.create(
            document=document,
            created_by=created_by,
            kind=DocumentReference.Kind.IMAGE,
        )

    existing_item = CanvasItem.objects.filter(
        library=library,
        reference=reference,
        object_type=CanvasItem.ObjectType.IMAGE_REFERENCE,
    ).first()
    if existing_item:
        return reference, existing_item, False

    document_item = CanvasItem.objects.get(
        library=library,
        document=document,
        object_type=CanvasItem.ObjectType.DOCUMENT,
    )
    existing_reference_cards = CanvasItem.objects.filter(
        library=library,
        object_type=CanvasItem.ObjectType.IMAGE_REFERENCE,
        reference__document=document,
    ).count()
    angle = existing_reference_cards * 2.399963229728653
    radius = 420 + 80 * math.sqrt(existing_reference_cards)
    width = 300
    height = 320
    center_x = document_item.position_x + document_item.width / 2
    center_y = document_item.position_y + document_item.height / 2
    highest_z_index = CanvasItem.objects.filter(library=library).aggregate(
        highest=Max('z_index'),
    )['highest']
    item = CanvasItem.objects.create(
        library=library,
        reference=reference,
        object_type=CanvasItem.ObjectType.IMAGE_REFERENCE,
        position_x=center_x + radius * math.cos(angle) - width / 2,
        position_y=center_y + radius * math.sin(angle) - height / 2,
        width=width,
        height=height,
        z_index=(highest_z_index if highest_z_index is not None else -1) + 1,
    )
    return reference, item, True
