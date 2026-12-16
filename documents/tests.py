import json
import zipfile
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.template.defaultfilters import filesizeformat
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from pypdf import PdfWriter

from libraries.models import Library
from workspace.models import CanvasConnection

from .models import Document, DocumentReference
from .processing import OfficeConversionError, process_office_document


def make_pdf(page_count=1, password=None):
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=612, height=792)
    if password:
        writer.encrypt(password)
    content = BytesIO()
    writer.write(content)
    return content.getvalue()


def make_image(image_format='PNG', size=(24, 16)):
    content = BytesIO()
    Image.new('RGB', size, color=(20, 80, 120)).save(content, format=image_format)
    return content.getvalue()


def make_office_document(document_type=Document.Type.DOCX):
    content = BytesIO()
    required_part, main_content_type = (
        ('word/document.xml', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml')
        if document_type == Document.Type.DOCX
        else ('ppt/presentation.xml', 'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml')
    )
    with zipfile.ZipFile(content, 'w') as archive:
        archive.writestr(
            '[Content_Types].xml',
            f'<Types><Override PartName="/{required_part}" ContentType="{main_content_type}"/></Types>',
        )
        archive.writestr(required_part, '<document/>')
    return content.getvalue()


class DocumentManagementTests(TestCase):
    def setUp(self):
        super().setUp()
        self.media_directory = TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)

        User = get_user_model()
        self.owner = User.objects.create_user('owner@example.com', 'password')
        self.other_user = User.objects.create_user('other@example.com', 'password')
        self.library = Library.objects.create(
            owner=self.owner,
            name='Research',
            description='Research papers',
        )
        self.client.force_login(self.owner)

    def uploaded_pdf(self, name='paper.pdf', page_count=1):
        return SimpleUploadedFile(name, make_pdf(page_count), content_type='application/pdf')

    def create_document(self, title='Paper', filename='paper.pdf', page_count=1):
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'title': title, 'file': self.uploaded_pdf(filename, page_count)},
        )
        self.assertEqual(response.status_code, 302)
        return Document.objects.get(library=self.library, title=title)

    def create_reference(self, document, **values):
        payload = {
            'kind': 'page',
            'page_number': 1,
            'label': '',
            'selected_text': '',
            'position': {},
        }
        payload.update(values)
        return self.client.post(
            reverse('documents:reference-create', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            }),
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_upload_saves_pdf_metadata_and_default_title(self):
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'file': self.uploaded_pdf('brain-notes.pdf', page_count=2)},
        )

        self.assertRedirects(
            response,
            reverse('documents:library', kwargs={'library_id': self.library.pk}),
        )
        document = Document.objects.get(library=self.library)
        self.assertEqual(document.title, 'brain-notes')
        self.assertEqual(document.original_filename, 'brain-notes.pdf')
        self.assertEqual(document.page_count, 2)
        self.assertEqual(document.file_size, len(make_pdf(2)))
        self.assertEqual(document.processing_status, Document.ProcessingStatus.COMPLETED)
        self.assertTrue(Path(document.file.path).is_file())

    def test_rejects_non_pdf_extension_and_invalid_pdf_content(self):
        upload_url = reverse('documents:upload', kwargs={'library_id': self.library.pk})
        wrong_extension = self.client.post(
            upload_url,
            {'file': SimpleUploadedFile('notes.txt', make_pdf(), content_type='text/plain')},
        )
        invalid_content = self.client.post(
            upload_url,
            {'file': SimpleUploadedFile('broken.pdf', b'not a PDF', content_type='application/pdf')},
        )

        self.assertEqual(wrong_extension.status_code, 400)
        self.assertEqual(invalid_content.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_rejects_corrupted_and_password_protected_pdfs(self):
        upload_url = reverse('documents:upload', kwargs={'library_id': self.library.pk})
        corrupted = self.client.post(
            upload_url,
            {'file': SimpleUploadedFile('broken.pdf', b'%PDF-1.7\nnot a valid document', content_type='application/pdf')},
        )
        encrypted = self.client.post(
            upload_url,
            {'file': SimpleUploadedFile('locked.pdf', make_pdf(password='secret'), content_type='application/pdf')},
        )

        self.assertEqual(corrupted.status_code, 400)
        self.assertEqual(encrypted.status_code, 400)
        self.assertContains(encrypted, 'Password-protected PDFs are not supported', status_code=400)
        self.assertEqual(Document.objects.count(), 0)

    @override_settings(MAX_PDF_UPLOAD_SIZE_MB=1)
    def test_rejects_pdf_over_configured_upload_limit(self):
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'file': SimpleUploadedFile('large.pdf', b'%PDF-' + b'x' * (1024 * 1024), content_type='application/pdf')},
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'no larger than 1 MB', status_code=400)
        self.assertEqual(Document.objects.count(), 0)

    def test_document_listing_shows_metadata_and_empty_state(self):
        empty_response = self.client.get(
            reverse('documents:library', kwargs={'library_id': self.library.pk})
        )
        self.assertContains(empty_response, 'first document')

        document = self.create_document(title='Study guide')
        response = self.client.get(
            reverse('documents:library', kwargs={'library_id': self.library.pk})
        )

        self.assertContains(response, 'Study guide')
        self.assertContains(response, 'paper.pdf')
        self.assertContains(response, '1 page')
        self.assertContains(response, filesizeformat(document.file_size))

    def test_upload_form_has_accessible_drag_and_drop_picker(self):
        response = self.client.get(
            reverse('documents:library', kwargs={'library_id': self.library.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-upload-dropzone')
        self.assertContains(response, 'data-upload-file-name')
        self.assertContains(response, 'data-upload-file-status')
        self.assertContains(response, 'class="upload-file-input visually-hidden"')
        self.assertContains(response, 'documents/js/upload.js')

    def test_rename_replace_and_delete_manage_stored_files(self):
        document = self.create_document()
        old_file_name = document.file.name
        old_file_path = Path(document.file.path)

        rename_response = self.client.post(
            reverse('documents:rename', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            }),
            {'title': 'Updated title'},
        )
        self.assertRedirects(
            rename_response,
            reverse('documents:library', kwargs={'library_id': self.library.pk}),
        )
        document.refresh_from_db()
        self.assertEqual(document.title, 'Updated title')

        replace_response = self.client.post(
            reverse('documents:replace', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            }),
            {'file': self.uploaded_pdf('replacement.pdf', page_count=3)},
        )
        self.assertRedirects(
            replace_response,
            reverse('documents:library', kwargs={'library_id': self.library.pk}),
        )
        document.refresh_from_db()
        self.assertEqual(document.original_filename, 'replacement.pdf')
        self.assertEqual(document.page_count, 3)
        self.assertFalse(old_file_path.exists())
        self.assertNotEqual(document.file.name, old_file_name)

        current_file_path = Path(document.file.path)
        delete_response = self.client.post(
            reverse('documents:delete', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            })
        )
        self.assertRedirects(
            delete_response,
            reverse('documents:library', kwargs={'library_id': self.library.pk}),
        )
        self.assertFalse(Document.objects.filter(pk=document.pk).exists())
        self.assertFalse(current_file_path.exists())

    def test_reader_inline_file_and_download_routes(self):
        document = self.create_document()
        route_kwargs = {'library_id': self.library.pk, 'document_id': document.pk}
        reader_response = self.client.get(reverse('documents:reader', kwargs=route_kwargs))
        embedded_response = self.client.get(
            reverse('documents:reader', kwargs=route_kwargs),
            {'embed': '1', 'workspace': '1'},
        )
        inline_response = self.client.get(reverse('documents:file', kwargs=route_kwargs))
        download_response = self.client.get(reverse('documents:download', kwargs=route_kwargs))

        try:
            self.assertContains(reader_response, 'data-pdf-reader')
            self.assertContains(reader_response, 'pdf-reader.js')
            self.assertContains(reader_response, 'data-product-sidebar-collapse')
            self.assertContains(reader_response, 'aria-label="Page navigation"')
            self.assertContains(reader_response, 'aria-label="Zoom controls"')
            self.assertContains(reader_response, 'aria-label="Fit page to width"')
            self.assertContains(reader_response, 'aria-label="Save a page reference"')
            self.assertContains(reader_response, 'data-toggle-page-selection')
            self.assertContains(reader_response, 'data-add-selected-pages')
            self.assertContains(reader_response, 'data-page-cards-url')
            self.assertContains(reader_response, 'data-document-revision=')
            self.assertEqual(reader_response['X-Frame-Options'], 'DENY')
            self.assertContains(embedded_response, 'data-embedded-reader="true"')
            self.assertNotContains(embedded_response, 'data-product-sidebar')
            self.assertEqual(embedded_response['X-Frame-Options'], 'SAMEORIGIN')
            self.assertEqual(inline_response['Content-Type'], 'application/pdf')
            self.assertTrue(inline_response['Content-Disposition'].startswith('inline;'))
            self.assertTrue(download_response['Content-Disposition'].startswith('attachment;'))
            self.assertEqual(inline_response['Cache-Control'], 'private, no-store')
        finally:
            embedded_response.close()
            inline_response.close()
            download_response.close()

    def test_page_reference_is_saved_and_opens_the_document_at_its_page(self):
        document = self.create_document(page_count=2)
        response = self.create_reference(
            document,
            page_number=2,
            label='Important diagram',
        )

        self.assertEqual(response.status_code, 201)
        reference = DocumentReference.objects.get(document=document)
        self.assertEqual(reference.kind, DocumentReference.Kind.PAGE)
        self.assertEqual(reference.page_number, 2)
        self.assertEqual(reference.label, 'Important diagram')
        self.assertEqual(reference.created_by, self.owner)
        self.assertEqual(reference.document_revision, document.file_revision)
        self.assertEqual(reference.position, {})

        reader_response = self.client.get(reverse(
            'documents:reference-reader',
            kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
                'reference_id': reference.pk,
            },
        ))
        self.assertEqual(reader_response.status_code, 200)
        self.assertContains(reader_response, 'reader-initial-reference')
        self.assertContains(reader_response, '"page_number": 2')
        self.assertContains(reader_response, 'Important diagram')

    def test_passage_reference_preserves_excerpt_offsets_and_highlight_geometry(self):
        document = self.create_document(page_count=2)
        position = {
            'start': {'item_index': 3, 'offset': 4},
            'end': {'item_index': 5, 'offset': 12},
            'rects': [{'x': 0.1, 'y': 0.2, 'width': 0.4, 'height': 0.03}],
        }
        response = self.create_reference(
            document,
            kind='passage',
            page_number=2,
            label='Key finding',
            selected_text='A carefully selected excerpt.',
            position=position,
        )

        self.assertEqual(response.status_code, 201)
        reference = DocumentReference.objects.get(document=document)
        self.assertEqual(reference.kind, DocumentReference.Kind.PASSAGE)
        self.assertEqual(reference.page_number, 2)
        self.assertEqual(reference.selected_text, 'A carefully selected excerpt.')
        self.assertEqual(reference.position, position)

        reader_response = self.client.get(reverse(
            'documents:reference-reader',
            kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
                'reference_id': reference.pk,
            },
        ))
        self.assertContains(reader_response, 'A carefully selected excerpt.')
        self.assertContains(reader_response, 'data-pdf-reference-layer')
        self.assertContains(reader_response, 'data-reference-save-url')

    def test_reference_creation_rejects_invalid_pages_text_and_positions(self):
        document = self.create_document()
        invalid_payloads = [
            {'page_number': 0},
            {'page_number': 2},
            {'kind': 'passage'},
            {'kind': 'passage', 'selected_text': 'x' * 5001},
            {
                'kind': 'passage',
                'selected_text': 'Excerpt',
                'position': {'rects': [{'x': 1.5, 'y': 0, 'width': 0.2, 'height': 0.2}]},
            },
        ]

        for values in invalid_payloads:
            with self.subTest(values=values):
                response = self.create_reference(document, **values)
                self.assertEqual(response.status_code, 400)
        self.assertFalse(DocumentReference.objects.exists())

    def test_reference_endpoints_require_login_and_reject_other_users(self):
        document = self.create_document()
        created = self.create_reference(document)
        reference = DocumentReference.objects.get(document=document)
        library_kwargs = {'library_id': self.library.pk, 'document_id': document.pk}
        self.client.logout()
        self.assertEqual(created.status_code, 201)
        self.assertEqual(
            self.client.post(
                reverse('documents:reference-create', kwargs=library_kwargs),
                data=json.dumps({'kind': 'page', 'page_number': 1}),
                content_type='application/json',
            ).status_code,
            302,
        )
        reference_url = reverse(
            'documents:reference-reader',
            kwargs={**library_kwargs, 'reference_id': reference.pk},
        )
        self.assertEqual(self.client.get(reference_url).status_code, 302)

        other_library = Library.objects.create(owner=self.other_user, name='Other')
        self.client.force_login(self.other_user)
        self.assertEqual(
            self.client.post(
                reverse('documents:reference-create', kwargs=library_kwargs),
                data=json.dumps({'kind': 'page', 'page_number': 1}),
                content_type='application/json',
            ).status_code,
            404,
        )
        self.assertEqual(self.client.get(reference_url).status_code, 404)
        self.assertEqual(
            self.client.get(reverse(
                'documents:reference-reader',
                kwargs={
                    'library_id': other_library.pk,
                    'document_id': document.pk,
                    'reference_id': reference.pk,
                },
            )).status_code,
            404,
        )

    def test_replacement_marks_references_stale_and_deletion_cascades_them(self):
        document = self.create_document()
        self.create_reference(
            document,
            kind='passage',
            selected_text='The original passage.',
        )
        reference = DocumentReference.objects.get(document=document)
        old_revision = document.file_revision
        replace_response = self.client.post(
            reverse('documents:replace', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            }),
            {'file': self.uploaded_pdf('replacement.pdf', page_count=1)},
        )
        self.assertEqual(replace_response.status_code, 302)
        document.refresh_from_db()
        reference.refresh_from_db()
        self.assertEqual(document.file_revision, old_revision + 1)
        self.assertTrue(reference.is_stale)

        reader_response = self.client.get(reverse(
            'documents:reference-reader',
            kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
                'reference_id': reference.pk,
            },
        ))
        self.assertContains(reader_response, 'Source replaced · check reference')
        self.assertContains(reader_response, 'The original passage.')
        self.assertContains(reader_response, '"is_stale": true')

        self.client.post(reverse('documents:delete', kwargs={
            'library_id': self.library.pk,
            'document_id': document.pk,
        }))
        self.assertFalse(DocumentReference.objects.filter(pk=reference.pk).exists())

    def test_private_pdf_is_not_served_from_the_public_media_url(self):
        document = self.create_document()
        response = self.client.get(f'/media/{document.file.name}')

        self.assertEqual(response.status_code, 404)

    def test_deleting_a_library_also_removes_its_stored_pdfs(self):
        document = self.create_document()
        stored_path = Path(document.file.path)

        response = self.client.post(reverse('libraries:delete', args=[self.library.pk]))

        self.assertRedirects(response, reverse('libraries:dashboard'))
        self.assertFalse(Library.objects.filter(pk=self.library.pk).exists())
        self.assertFalse(Document.objects.filter(pk=document.pk).exists())
        self.assertFalse(stored_path.exists())

    def test_authentication_is_required_for_document_operations(self):
        document = self.create_document()
        self.client.logout()
        route_kwargs = {'library_id': self.library.pk, 'document_id': document.pk}
        urls_and_methods = [
            (reverse('documents:library', kwargs={'library_id': self.library.pk}), 'get'),
            (reverse('documents:upload', kwargs={'library_id': self.library.pk}), 'post'),
            (reverse('documents:rename', kwargs=route_kwargs), 'get'),
            (reverse('documents:replace', kwargs=route_kwargs), 'get'),
            (reverse('documents:delete', kwargs=route_kwargs), 'post'),
            (reverse('documents:reader', kwargs=route_kwargs), 'get'),
            (reverse('documents:file', kwargs=route_kwargs), 'get'),
            (reverse('documents:download', kwargs=route_kwargs), 'get'),
        ]

        for url, method in urls_and_methods:
            with self.subTest(url=url, method=method):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 302)

    def test_other_user_cannot_access_or_mutate_documents(self):
        document = self.create_document()
        other_library = Library.objects.create(
            owner=self.other_user,
            name='Other library',
            description='',
        )
        self.client.force_login(self.other_user)
        document_kwargs = {'library_id': self.library.pk, 'document_id': document.pk}
        foreign_library_urls = [
            (reverse('documents:library', kwargs={'library_id': self.library.pk}), 'get'),
            (reverse('documents:upload', kwargs={'library_id': self.library.pk}), 'post'),
        ]
        document_urls = [
            (reverse('documents:rename', kwargs=document_kwargs), 'get'),
            (reverse('documents:replace', kwargs=document_kwargs), 'get'),
            (reverse('documents:delete', kwargs=document_kwargs), 'post'),
            (reverse('documents:reader', kwargs=document_kwargs), 'get'),
            (reverse('documents:file', kwargs=document_kwargs), 'get'),
            (reverse('documents:download', kwargs=document_kwargs), 'get'),
        ]

        for url, method in foreign_library_urls:
            with self.subTest(url=url, method=method):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 404)
        for url, method in document_urls:
            with self.subTest(url=url, method=method):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 404)

        document.refresh_from_db()
        self.assertEqual(document.title, 'Paper')
        self.assertTrue(Path(document.file.path).is_file())
        self.assertFalse(Document.objects.filter(library=other_library).exists())

    def test_document_id_cannot_be_used_with_an_unowned_library(self):
        document = self.create_document()
        other_library = Library.objects.create(
            owner=self.other_user,
            name='Other library',
            description='',
        )
        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse('documents:reader', kwargs={
                'library_id': other_library.pk,
                'document_id': document.pk,
            })
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_replacement_keeps_the_existing_pdf(self):
        document = self.create_document()
        old_file_path = Path(document.file.path)
        response = self.client.post(
            reverse('documents:replace', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            }),
            {'file': SimpleUploadedFile('invalid.pdf', b'%PDF- corrupt', content_type='application/pdf')},
        )

        self.assertEqual(response.status_code, 400)
        document.refresh_from_db()
        self.assertTrue(old_file_path.exists())
        self.assertEqual(document.original_filename, 'paper.pdf')

    def test_image_upload_creates_thumbnail_and_serves_assets_only_to_owner(self):
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'file': SimpleUploadedFile('diagram.png', make_image(), content_type='image/png')},
        )

        self.assertEqual(response.status_code, 302)
        document = Document.objects.get(library=self.library)
        self.assertEqual(document.document_type, Document.Type.IMAGE)
        self.assertEqual(document.mime_type, 'image/png')
        self.assertTrue(document.preview_ready)
        self.assertTrue(Path(document.thumbnail_file.path).is_file())
        route_kwargs = {'library_id': self.library.pk, 'document_id': document.pk}
        reader = self.client.get(reverse('documents:reader', kwargs=route_kwargs))
        original = self.client.get(reverse('documents:file', kwargs=route_kwargs))
        thumbnail = self.client.get(reverse('documents:thumbnail', kwargs=route_kwargs))
        self.assertContains(reader, 'data-image-reader')
        self.assertContains(reader, 'image-reader.js')
        self.assertEqual(original['Content-Type'], 'image/png')
        self.assertEqual(thumbnail['Content-Type'], 'image/webp')
        original.close()
        thumbnail.close()

        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(reverse('documents:file', kwargs=route_kwargs)).status_code, 404)
        self.assertEqual(self.client.get(reverse('documents:thumbnail', kwargs=route_kwargs)).status_code, 404)

    def test_image_upload_rejects_mismatched_and_oversized_content(self):
        upload_url = reverse('documents:upload', kwargs={'library_id': self.library.pk})
        mismatched = self.client.post(
            upload_url,
            {'file': SimpleUploadedFile('diagram.jpg', make_image(), content_type='image/jpeg')},
        )
        with override_settings(MAX_IMAGE_DIMENSION=10, MAX_IMAGE_PIXELS=100):
            oversized = self.client.post(
                upload_url,
                {'file': SimpleUploadedFile('large.png', make_image(size=(11, 10)), content_type='image/png')},
            )

        self.assertEqual(mismatched.status_code, 400)
        self.assertEqual(oversized.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_replacing_an_image_removes_its_thumbnail_and_updates_document_type(self):
        document = self.create_image_document(
            SimpleUploadedFile('diagram.png', make_image(), content_type='image/png'),
        )
        old_image_path = Path(document.file.path)
        old_thumbnail_path = Path(document.thumbnail_file.path)
        response = self.client.post(
            reverse('documents:replace', kwargs={
                'library_id': self.library.pk,
                'document_id': document.pk,
            }),
            {'file': self.uploaded_pdf('replacement.pdf')},
        )

        self.assertEqual(response.status_code, 302)
        document.refresh_from_db()
        self.assertEqual(document.document_type, Document.Type.PDF)
        self.assertFalse(document.thumbnail_file)
        self.assertFalse(old_image_path.exists())
        self.assertFalse(old_thumbnail_path.exists())

    def test_image_references_validate_regions_and_canvas_cards_are_idempotent(self):
        uploaded = SimpleUploadedFile('diagram.webp', make_image('WEBP'), content_type='image/webp')
        document = self.create_image_document(uploaded)
        region = {'x': 0.1, 'y': 0.2, 'width': 0.3, 'height': 0.4}
        saved = self.create_reference(
            document,
            kind='image',
            page_number=None,
            position={'region': region},
        )
        invalid = self.create_reference(
            document,
            kind='image',
            page_number=None,
            position={'region': {'x': 0.8, 'y': 0.2, 'width': 0.3, 'height': 0.4}},
        )
        self.assertEqual(saved.status_code, 201)
        self.assertEqual(invalid.status_code, 400)
        reference = DocumentReference.objects.get(document=document)
        self.assertEqual(reference.position, {'region': region})
        related_document = self.create_document(title='Related source')
        target = DocumentReference.objects.create(
            document=related_document,
            created_by=self.owner,
            kind=DocumentReference.Kind.PAGE,
            page_number=1,
        )
        connection = self.client.post(
            reverse('workspace:connection-create', kwargs={'pk': self.library.pk}),
            data=json.dumps({
                'source_reference_id': reference.pk,
                'target_reference_id': target.pk,
                'relationship_type': 'explains',
                'label': '',
                'explanation': '',
            }),
            content_type='application/json',
        )
        self.assertEqual(connection.status_code, 201)
        knowledge_map = self.client.get(reverse('libraries:knowledge', kwargs={'pk': self.library.pk}))
        self.assertContains(knowledge_map, 'Image region')

        create_url = reverse('workspace:image-card-create', kwargs={'pk': self.library.pk})
        payload = {
            'document_id': document.pk,
            'document_revision': document.file_revision,
        }
        first = self.client.post(create_url, data=json.dumps(payload), content_type='application/json')
        second = self.client.post(create_url, data=json.dumps(payload), content_type='application/json')
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()['created_count'], 1)
        self.assertEqual(second.json()['created_count'], 0)
        card = first.json()['items'][0]
        self.assertEqual(card['object_type'], 'image_reference')
        self.assertIn('/references/', card['reader_url'])
        whole_image_reference = DocumentReference.objects.get(pk=card['reference_id'])
        relationship = CanvasConnection.objects.get(
            source_reference=reference,
            target_reference=target,
        )

        removed = self.client.delete(reverse(
            'workspace:page-card-detail',
            kwargs={'pk': self.library.pk, 'item_id': card['id']},
        ))
        self.assertEqual(removed.status_code, 200)
        self.assertTrue(DocumentReference.objects.filter(pk=reference.pk).exists())
        self.assertTrue(DocumentReference.objects.filter(pk=whole_image_reference.pk).exists())
        self.assertTrue(CanvasConnection.objects.filter(pk=relationship.pk).exists())

    def create_image_document(self, uploaded_file):
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'file': uploaded_file},
        )
        self.assertEqual(response.status_code, 302)
        return Document.objects.get(library=self.library)

    def test_pptx_upload_is_queued_and_conversion_generates_protected_slide_previews(self):
        uploaded = SimpleUploadedFile(
            'slides.pptx',
            make_office_document(Document.Type.PPTX),
            content_type='application/vnd.openxmlformats-officedocument.presentationml.presentation',
        )
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'file': uploaded},
        )
        self.assertEqual(response.status_code, 302)
        document = Document.objects.get(library=self.library)
        self.assertEqual(document.document_type, Document.Type.PPTX)
        self.assertEqual(document.processing_status, Document.ProcessingStatus.PENDING)
        self.assertFalse(document.preview_ready)
        pending_reader = self.client.get(reverse('documents:reader', kwargs={
            'library_id': self.library.pk,
            'document_id': document.pk,
        }))
        self.assertContains(pending_reader, 'data-office-processing')
        self.assertNotContains(pending_reader, 'documents/js/pdf-reader.js')

        with patch('documents.processing._convert_to_pdf', return_value=(make_pdf(2), 2)):
            self.assertTrue(process_office_document(document.pk, document.file_revision))

        document.refresh_from_db()
        self.assertTrue(document.preview_ready)
        self.assertEqual(document.page_count, 2)
        ready_reader = self.client.get(reverse('documents:reader', kwargs={
            'library_id': self.library.pk,
            'document_id': document.pk,
        }))
        self.assertNotContains(ready_reader, 'data-office-processing')
        self.assertContains(ready_reader, 'documents/js/pdf-reader.js')
        cards = self.client.post(
            reverse('workspace:page-card-create', kwargs={'pk': self.library.pk}),
            data=json.dumps({
                'document_id': document.pk,
                'document_revision': document.file_revision,
                'page_numbers': [2],
            }),
            content_type='application/json',
        )
        self.assertEqual(cards.status_code, 201)
        self.assertEqual(cards.json()['items'][0]['location_label'], 'Slide')
        self.assertEqual(cards.json()['items'][0]['document_type'], 'pptx')
        route_kwargs = {'library_id': self.library.pk, 'document_id': document.pk}
        preview = self.client.get(reverse('documents:file', kwargs=route_kwargs))
        download = self.client.get(reverse('documents:download', kwargs=route_kwargs))
        self.assertEqual(preview['Content-Type'], 'application/pdf')
        self.assertEqual(download['Content-Type'], document.mime_type)
        self.assertIn('.pptx', download['Content-Disposition'])
        preview.close()
        download.close()

    def test_office_conversion_failure_is_reported_and_stale_results_are_discarded(self):
        uploaded = SimpleUploadedFile('notes.docx', make_office_document())
        self.assertEqual(
            self.client.post(
                reverse('documents:upload', kwargs={'library_id': self.library.pk}),
                {'file': uploaded},
            ).status_code,
            302,
        )
        document = Document.objects.get(library=self.library)
        with patch(
            'documents.processing._convert_to_pdf',
            side_effect=OfficeConversionError('LibreOffice is unavailable.'),
        ):
            self.assertFalse(process_office_document(document.pk, document.file_revision))
        document.refresh_from_db()
        self.assertEqual(document.processing_status, Document.ProcessingStatus.FAILED)
        self.assertEqual(document.processing_error, 'LibreOffice is unavailable.')

        document.processing_status = Document.ProcessingStatus.PENDING
        document.save(update_fields=['processing_status'])

        def replace_during_conversion(current):
            Document.objects.filter(pk=current.pk).update(
                file_revision=current.file_revision + 1,
                processing_status=Document.ProcessingStatus.PENDING,
            )
            return make_pdf(), 1

        with patch('documents.processing._convert_to_pdf', side_effect=replace_during_conversion):
            self.assertFalse(process_office_document(document.pk, document.file_revision))
        document.refresh_from_db()
        self.assertEqual(document.file_revision, 2)
        self.assertEqual(document.processing_status, Document.ProcessingStatus.PENDING)
        self.assertFalse(document.preview_file)

    def test_invalid_office_archive_is_rejected(self):
        response = self.client.post(
            reverse('documents:upload', kwargs={'library_id': self.library.pk}),
            {'file': SimpleUploadedFile('broken.docx', b'not a zip archive')},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_office_processor_recovers_interrupted_jobs(self):
        document = Document.objects.create(
            library=self.library,
            title='Interrupted conversion',
            document_type=Document.Type.DOCX,
            original_filename='interrupted.docx',
            mime_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            processing_status=Document.ProcessingStatus.PROCESSING,
        )
        Document.objects.filter(pk=document.pk).update(
            updated_at=timezone.now() - timedelta(hours=1),
        )
        output = StringIO()
        with patch(
            'documents.processing._convert_to_pdf',
            side_effect=OfficeConversionError('LibreOffice is unavailable.'),
        ):
            call_command('process_office_documents', limit=1, stdout=output)

        document.refresh_from_db()
        self.assertEqual(document.processing_status, Document.ProcessingStatus.FAILED)
        self.assertIn('1 interrupted jobs recovered', output.getvalue())
