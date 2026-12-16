from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from libraries.models import Library

from .forms import DocumentRenameForm, DocumentReplaceForm, DocumentUploadForm
from .models import Document
from .services import create_document, delete_document, replace_document_file


def _owned_library(request, library_id):
    return get_object_or_404(Library, pk=library_id, owner=request.user)


def _owned_document(library, document_id):
    return get_object_or_404(Document, pk=document_id, library=library)


def _library_documents_context(library, upload_form=None):
    return {
        'library': library,
        'documents': library.documents.all(),
        'upload_form': upload_form if upload_form is not None else DocumentUploadForm(),
        'max_upload_mb': settings.MAX_PDF_UPLOAD_SIZE_MB,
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
            page_count=form.page_count,
            title=form.cleaned_data['title'],
        )
        messages.success(request, 'PDF uploaded successfully.')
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
                page_count=form.page_count,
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
            'max_upload_mb': settings.MAX_PDF_UPLOAD_SIZE_MB,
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
    response = render(
        request,
        'documents/reader.html',
        {
            'library': library,
            'document': document,
            'embedded': request.GET.get('embed') == '1',
        },
    )
    if request.GET.get('embed') == '1' and request.GET.get('workspace') == '1':
        response['X-Frame-Options'] = 'SAMEORIGIN'
    return response


def _pdf_response(document, as_attachment):
    if not document.file:
        raise Http404
    try:
        pdf_file = document.file.open('rb')
    except OSError as error:
        raise Http404('The stored PDF is unavailable.') from error

    response = FileResponse(
        pdf_file,
        as_attachment=as_attachment,
        filename=document.original_filename,
        content_type='application/pdf',
    )
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@login_required
@require_GET
def serve_document(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    return _pdf_response(document, as_attachment=False)


@login_required
@require_GET
def download_document(request, library_id, document_id):
    library = _owned_library(request, library_id)
    document = _owned_document(library, document_id)
    return _pdf_response(document, as_attachment=True)
