from django.shortcuts import render

# Create your views here.
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import LibraryForm
from .models import Library


@login_required
def dashboard(request):
    libraries = Library.objects.filter(owner=request.user)
    return render(request, 'libraries/dashboard.html', {'libraries': libraries})


@login_required
def library_create(request):
    if request.method == 'POST':
        form = LibraryForm(request.POST)
        if form.is_valid():
            library = form.save(commit=False)
            library.owner = request.user
            library.save()
            return redirect('libraries:detail', pk=library.pk)
    else:
        form = LibraryForm()
    return render(request, 'libraries/library_form.html', {'form': form, 'mode': 'Create'})


@login_required
def library_detail(request, pk):
    library = get_object_or_404(Library, pk=pk, owner=request.user)
    documents = library.documents.all()
    return render(
        request,
        'libraries/library_detail.html',
        {'library': library, 'documents': documents},
    )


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
