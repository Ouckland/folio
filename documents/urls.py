from django.urls import path

from . import views

app_name = 'documents'

urlpatterns = [
    path('', views.library_documents, name='library'),
    path('upload/', views.upload_document, name='upload'),
    path('<int:document_id>/rename/', views.rename_document, name='rename'),
    path('<int:document_id>/replace/', views.replace_document, name='replace'),
    path('<int:document_id>/delete/', views.delete_document_view, name='delete'),
    path('<int:document_id>/read/', views.document_reader, name='reader'),
    path(
        '<int:document_id>/references/',
        views.create_reference,
        name='reference-create',
    ),
    path(
        '<int:document_id>/references/<int:reference_id>/',
        views.reference_reader,
        name='reference-reader',
    ),
    path('<int:document_id>/file/', views.serve_document, name='file'),
    path('<int:document_id>/thumbnail/', views.serve_thumbnail, name='thumbnail'),
    path('<int:document_id>/download/', views.download_document, name='download'),
    path(
        '<int:document_id>/processing/',
        views.document_processing_status,
        name='processing-status',
    ),
    path(
        '<int:document_id>/processing/retry/',
        views.retry_document_processing,
        name='processing-retry',
    ),
]
