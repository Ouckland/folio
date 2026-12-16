from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import LibraryForm
from .models import Library
from workspace.models import WorkspaceState
from workspace.services import ensure_document_canvas_items
from workspace.views import library_workspace


def _project_preview(items, limit=5):
    preview_items = sorted(items, key=lambda item: item.z_index)[:limit]
    if not preview_items:
        return []

    left = min(item.position_x for item in preview_items)
    top = min(item.position_y for item in preview_items)
    width = max(item.position_x + item.width for item in preview_items) - left
    height = max(item.position_y + item.height for item in preview_items) - top
    width = max(width, 1)
    height = max(height, 1)

    return [
        {
            'title': item.document.title,
            'left': round(5 + (item.position_x - left) / width * 75, 2),
            'top': round(8 + (item.position_y - top) / height * 65, 2),
            'width': round(min(29, max(17, item.width / width * 100)), 2),
            'height': round(min(52, max(31, item.height / height * 100)), 2),
            'index': index + 1,
        }
        for index, item in enumerate(preview_items)
    ]


@login_required
def dashboard(request):
    libraries = list(
        Library.objects.filter(owner=request.user).prefetch_related('documents')
    )
    existing_states = set(
        WorkspaceState.objects.filter(library__in=libraries)
        .values_list('library_id', flat=True)
    )
    WorkspaceState.objects.bulk_create(
        [
            WorkspaceState(library=library)
            for library in libraries
            if library.pk not in existing_states
        ],
        ignore_conflicts=True,
    )
    states = {
        state.library_id: state
        for state in WorkspaceState.objects.filter(library__in=libraries)
    }

    projects = []
    for library in libraries:
        documents = list(library.documents.all())
        canvas_items = ensure_document_canvas_items(library, documents)
        state = states[library.pk]
        activity = max(
            [library.updated_at, state.updated_at]
            + [document.created_at for document in documents]
        )
        projects.append({
            'library': library,
            'document_count': len(documents),
            'last_activity': activity,
            'preview_items': _project_preview(canvas_items),
        })

    return render(
        request,
        'libraries/dashboard.html',
        {
            'projects': projects,
            'recent_projects': projects[:6],
            'favorite_projects': [
                project for project in projects if project['library'].is_favorite
            ][:6],
            'is_project_dashboard': True,
        },
    )


@login_required
def library_create(request):
    if request.method == 'POST':
        form = LibraryForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                library = form.save(commit=False)
                library.owner = request.user
                library.save()
                WorkspaceState.objects.create(library=library)
            return redirect('libraries:detail', pk=library.pk)
    else:
        form = LibraryForm()
    return render(request, 'libraries/library_form.html', {'form': form, 'mode': 'Create'})


@login_required
@require_POST
def library_toggle_favorite(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    library.is_favorite = not library.is_favorite
    library.save(update_fields=['is_favorite', 'updated_at'])
    return redirect('libraries:dashboard')


@login_required
def library_detail(request, pk):
    return library_workspace(request, pk)


@login_required
def library_edit(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    if request.method == 'POST':
        form = LibraryForm(request.POST, instance=library)
        if form.is_valid():
            form.save()
            return redirect('libraries:detail', pk=library.pk)
    else:
        form = LibraryForm(instance=library)
    return render(request, 'libraries/library_form.html', {'form': form, 'library': library, 'mode': 'Edit'})


@login_required
@require_POST
def library_delete(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    stored_files = [
        (document.file.storage, document.file.name)
        for document in library.documents.all()
        if document.file
    ]
    library.delete()
    for storage, stored_name in stored_files:
        storage.delete(stored_name)
    return redirect('libraries:dashboard')
