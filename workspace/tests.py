import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from documents.models import Document, DocumentReference
from libraries.models import Library

from .models import CanvasConnection, CanvasItem, WorkspaceState


class WorkspaceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user('owner@example.com', 'password')
        self.other_user = User.objects.create_user('other@example.com', 'password')
        self.library = Library.objects.create(
            owner=self.owner,
            name='Research space',
            description='',
        )
        self.document = Document.objects.create(
            library=self.library,
            title='Research paper',
            original_filename='research.pdf',
            file_size=512,
            page_count=4,
        )
        self.client.force_login(self.owner)
        self.state_url = reverse('workspace:state', kwargs={'pk': self.library.pk})

    def create_reference(self, document=None, kind=DocumentReference.Kind.PAGE):
        document = document or self.document
        return DocumentReference.objects.create(
            document=document,
            created_by=self.owner,
            kind=kind,
            page_number=1,
            selected_text='A useful passage' if kind == DocumentReference.Kind.PASSAGE else '',
        )

    def post_connection(self, source, target, relationship_type='related_to', **values):
        payload = {
            'source_reference_id': source.pk,
            'target_reference_id': target.pk,
            'relationship_type': relationship_type,
            'label': '',
            'explanation': '',
        }
        payload.update(values)
        return self.client.post(
            reverse('workspace:connection-create', kwargs={'pk': self.library.pk}),
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_library_detail_opens_spatial_workspace_and_initializes_objects(self):
        response = self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'workspace/library.html')
        self.assertContains(response, 'data-workspace')
        self.assertContains(response, 'data-connect-selection')
        self.assertContains(response, 'data-canvas-connection-form')
        self.assertContains(response, 'Research paper')
        self.assertTrue(CanvasItem.objects.filter(
            library=self.library,
            document=self.document,
        ).exists())
        self.assertTrue(WorkspaceState.objects.filter(library=self.library).exists())

    def test_page_cards_create_and_reuse_current_revision_page_references(self):
        create_url = reverse(
            'workspace:page-card-create',
            kwargs={'pk': self.library.pk},
        )
        existing_reference = self.create_reference()
        first = self.client.post(
            create_url,
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [1, 3],
            }),
            content_type='application/json',
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()['created_count'], 2)
        self.assertEqual(len(first.json()['items']), 2)
        page_one = next(
            item for item in first.json()['items'] if item['page_number'] == 1
        )
        self.assertEqual(page_one['reference_id'], existing_reference.pk)
        self.assertEqual(page_one['object_type'], CanvasItem.ObjectType.PAGE_REFERENCE)
        self.assertEqual(page_one['document_id'], self.document.pk)
        self.assertIn('/references/', page_one['reader_url'])

        repeated = self.client.post(
            create_url,
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [1, 3],
            }),
            content_type='application/json',
        )

        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(repeated.json()['created_count'], 0)
        self.assertEqual(
            [item['id'] for item in repeated.json()['items']],
            [item['id'] for item in first.json()['items']],
        )
        self.assertEqual(
            DocumentReference.objects.filter(document=self.document).count(),
            2,
        )
        self.assertEqual(
            CanvasItem.objects.filter(
                library=self.library,
                object_type=CanvasItem.ObjectType.PAGE_REFERENCE,
            ).count(),
            2,
        )

    def test_page_card_creation_validates_pages_and_library_ownership(self):
        create_url = reverse(
            'workspace:page-card-create',
            kwargs={'pk': self.library.pk},
        )
        opened_revision = self.document.file_revision
        self.document.file_revision += 1
        self.document.save(update_fields=['file_revision'])
        stale_revision = self.client.post(
            create_url,
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': opened_revision,
                'page_numbers': [1],
            }),
            content_type='application/json',
        )
        invalid_page = self.client.post(
            create_url,
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [5],
            }),
            content_type='application/json',
        )
        duplicate_pages = self.client.post(
            create_url,
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [2, 2],
            }),
            content_type='application/json',
        )

        self.client.force_login(self.other_user)
        forbidden = self.client.post(
            create_url,
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [1],
            }),
            content_type='application/json',
        )

        self.assertEqual(invalid_page.status_code, 400)
        self.assertEqual(duplicate_pages.status_code, 400)
        self.assertEqual(stale_revision.status_code, 409)
        self.assertEqual(forbidden.status_code, 404)
        self.assertFalse(DocumentReference.objects.filter(document=self.document).exists())
        self.assertFalse(CanvasItem.objects.filter(
            library=self.library,
            object_type=CanvasItem.ObjectType.PAGE_REFERENCE,
        ).exists())

    def test_page_card_positions_are_saved_and_removing_a_card_preserves_its_reference(self):
        create_response = self.client.post(
            reverse('workspace:page-card-create', kwargs={'pk': self.library.pk}),
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [2],
            }),
            content_type='application/json',
        )
        item_payload = create_response.json()['items'][0]
        item = CanvasItem.objects.get(pk=item_payload['id'])
        reference = item.reference
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            page_count=2,
        )
        target = self.create_reference(second_document)
        self.assertEqual(self.post_connection(reference, target).status_code, 201)
        save_response = self.client.post(
            self.state_url,
            data=json.dumps({
                'camera': {'x': 2, 'y': -3, 'zoom': 1.25},
                'items': [{
                    'id': item.pk,
                    'x': 520,
                    'y': -180,
                    'z_index': 8,
                }],
            }),
            content_type='application/json',
        )
        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(save_response.status_code, 200)
        item.refresh_from_db()
        self.assertEqual((item.position_x, item.position_y, item.z_index), (520, -180, 8))

        delete_response = self.client.delete(
            reverse(
                'workspace:page-card-detail',
                kwargs={'pk': self.library.pk, 'item_id': item.pk},
            ),
        )

        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(CanvasItem.objects.filter(pk=item.pk).exists())
        self.assertTrue(DocumentReference.objects.filter(pk=reference.pk).exists())
        self.assertEqual(CanvasConnection.objects.count(), 1)

    def test_workspace_uses_page_cards_for_connections_and_document_cards_as_fallback(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        source = self.create_reference()
        target = self.create_reference(second_document)
        self.assertEqual(self.post_connection(source, target).status_code, 201)
        self.client.post(
            reverse('workspace:page-card-create', kwargs={'pk': self.library.pk}),
            data=json.dumps({
                'document_id': self.document.pk,
                'document_revision': self.document.file_revision,
                'page_numbers': [source.page_number],
            }),
            content_type='application/json',
        )

        response = self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )
        connection = response.context['canvas_connections'][0]
        source_card = CanvasItem.objects.get(reference=source)
        target_document_card = CanvasItem.objects.get(document=second_document)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(connection['source_item_id'], source_card.pk)
        self.assertEqual(connection['target_item_id'], target_document_card.pk)
        knowledge_map = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk})
        )
        self.assertEqual(knowledge_map.context['reference_count'], 2)
        self.assertEqual(knowledge_map.context['connection_count'], 1)

    def test_workspace_serializes_project_connections_with_canvas_endpoints(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        source = self.create_reference(kind=DocumentReference.Kind.PASSAGE)
        target = self.create_reference(
            second_document,
            kind=DocumentReference.Kind.PAGE,
        )
        created = self.post_connection(
            source,
            target,
            relationship_type=CanvasConnection.RelationshipType.EXPLAINS,
        )
        self.assertEqual(created.status_code, 201)
        second_created = self.post_connection(
            source,
            target,
            relationship_type=CanvasConnection.RelationshipType.CAUSES,
        )
        self.assertEqual(second_created.status_code, 201)

        response = self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['canvas_connections']), 2)
        connection = next(
            item for item in response.context['canvas_connections']
            if item['relationship_type'] == 'explains'
        )
        self.assertEqual(connection['relationship_type'], 'explains')
        self.assertEqual(connection['source']['id'], source.pk)
        self.assertEqual(connection['target']['id'], target.pk)
        self.assertEqual(
            connection['source_item_id'],
            CanvasItem.objects.get(document=self.document).pk,
        )
        self.assertEqual(
            connection['target_item_id'],
            CanvasItem.objects.get(document=second_document).pk,
        )

    def test_knowledge_explorer_lists_connections_references_and_project_statistics(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        source = self.create_reference(kind=DocumentReference.Kind.PASSAGE)
        target = self.create_reference(second_document)
        created = self.post_connection(
            source,
            target,
            relationship_type=CanvasConnection.RelationshipType.EXPLAINS,
            label='Evidence connection',
            explanation='A searchable connection explanation.',
        )
        self.assertEqual(created.status_code, 201)

        response = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'workspace/knowledge.html')
        self.assertEqual(response.context['connection_count'], 1)
        self.assertEqual(response.context['reference_count'], 2)
        self.assertEqual(response.context['connected_document_count'], 2)
        self.assertEqual(len(response.context['network_connections']), 1)
        self.assertEqual(len(response.context['reference_payloads']), 2)
        self.assertEqual(
            response.context['most_connected_documents'][0]['connection_count'],
            1,
        )
        self.assertContains(response, 'Evidence connection')
        self.assertContains(response, 'A searchable connection explanation.')

    def test_knowledge_explorer_filters_connections_and_searches_references(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            page_count=2,
        )
        source = self.create_reference(kind=DocumentReference.Kind.PASSAGE)
        target = self.create_reference(second_document)
        self.assertEqual(
            self.post_connection(
                source,
                target,
                relationship_type=CanvasConnection.RelationshipType.EXPLAINS,
                label='Evidence label',
                explanation='Distinctive comparison text.',
            ).status_code,
            201,
        )
        self.assertEqual(
            self.post_connection(
                source,
                target,
                relationship_type=CanvasConnection.RelationshipType.CAUSES,
                label='Cause label',
            ).status_code,
            201,
        )

        filtered = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk}),
            {
                'relationship_type': CanvasConnection.RelationshipType.EXPLAINS,
                'source_document': self.document.pk,
                'target_document': second_document.pk,
            },
        )
        searched_connection = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk}),
            {'q': 'Distinctive comparison text'},
        )
        searched_reference = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk}),
            {'q': 'A useful passage'},
        )

        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.context['filtered_count'], 1)
        self.assertEqual(
            filtered.context['connections'][0].relationship_type,
            CanvasConnection.RelationshipType.EXPLAINS,
        )
        self.assertEqual(searched_connection.context['filtered_count'], 1)
        self.assertEqual(searched_reference.context['reference_search_count'], 1)

    def test_knowledge_explorer_rejects_invalid_filters_and_enforces_ownership(self):
        invalid = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk}),
            {'relationship_type': 'unknown'},
        )
        self.client.force_login(self.other_user)
        forbidden = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk})
        )

        self.assertEqual(invalid.status_code, 400)
        self.assertContains(invalid, 'Choose a valid relationship type.', status_code=400)
        self.assertEqual(forbidden.status_code, 404)

    def test_knowledge_explorer_handles_a_larger_project_network(self):
        documents = [
            Document(
                library=self.library,
                title=f'Network document {index:02d}',
                original_filename=f'network-{index:02d}.pdf',
                page_count=2,
            )
            for index in range(48)
        ]
        Document.objects.bulk_create(documents)
        documents = list(
            Document.objects.filter(
                library=self.library,
                original_filename__startswith='network-',
            ).order_by('original_filename')
        )
        references = DocumentReference.objects.bulk_create([
            DocumentReference(
                document=document,
                created_by=self.owner,
                kind=DocumentReference.Kind.PAGE,
                page_number=1,
            )
            for document in documents
        ])
        CanvasConnection.objects.bulk_create([
            CanvasConnection(
                library=self.library,
                source_reference=references[index],
                target_reference=references[index + 1],
                relationship_type=(
                    CanvasConnection.RelationshipType.CAUSES
                    if index % 2 else CanvasConnection.RelationshipType.RELATED_TO
                ),
                created_by=self.owner,
            )
            for index in range(len(references) - 1)
        ])

        response = self.client.get(
            reverse('libraries:knowledge', kwargs={'pk': self.library.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['connection_count'], 47)
        self.assertEqual(len(response.context['network_connections']), 47)
        self.assertEqual(response.context['connected_document_count'], 48)
        self.assertEqual(response.context['connection_page'].paginator.count, 47)

    def test_new_canvas_documents_receive_spread_out_positions(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )
        first_item = CanvasItem.objects.get(document=self.document)
        second_item = CanvasItem.objects.get(document=second_document)

        self.assertTrue(
            abs(first_item.position_x - second_item.position_x) > 270
            or abs(first_item.position_y - second_item.position_y) > 336
        )

    def test_workspace_state_saves_camera_and_owned_document_positions(self):
        item = CanvasItem.objects.create(
            library=self.library,
            document=self.document,
        )
        payload = {
            'camera': {'x': 120.5, 'y': -75, 'zoom': 1.4},
            'items': [{'id': item.pk, 'x': 400, 'y': -200, 'z_index': 8}],
        }
        response = self.client.post(
            self.state_url,
            data=json.dumps(payload),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'saved': True, 'updated_items': 1})
        item.refresh_from_db()
        saved_state = WorkspaceState.objects.get(library=self.library)
        self.assertEqual((item.position_x, item.position_y, item.z_index), (400, -200, 8))
        self.assertEqual(
            (saved_state.camera_x, saved_state.camera_y, saved_state.zoom),
            (120.5, -75, 1.4),
        )

    def test_workspace_rejects_invalid_or_foreign_canvas_item_updates(self):
        item = CanvasItem.objects.create(library=self.library, document=self.document)
        invalid_zoom = self.client.post(
            self.state_url,
            data=json.dumps({
                'camera': {'x': 0, 'y': 0, 'zoom': 9},
                'items': [],
            }),
            content_type='application/json',
        )
        foreign_item = self.client.post(
            self.state_url,
            data=json.dumps({
                'camera': {'x': 0, 'y': 0, 'zoom': 1},
                'items': [{'id': item.pk + 100, 'x': 0, 'y': 0, 'z_index': 1}],
            }),
            content_type='application/json',
        )

        self.assertEqual(invalid_zoom.status_code, 400)
        self.assertEqual(foreign_item.status_code, 400)
        item.refresh_from_db()
        self.assertEqual((item.position_x, item.position_y, item.z_index), (0, 0, 0))

    def test_workspace_rejects_oversized_state_updates(self):
        response = self.client.post(
            self.state_url,
            data=json.dumps({'padding': 'x' * (256 * 1024)}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 413)

    def test_other_users_cannot_read_or_write_workspace_state(self):
        other_library = Library.objects.create(
            owner=self.other_user,
            name='Private space',
            description='',
        )
        self.client.force_login(self.other_user)
        workspace = self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )
        save = self.client.post(
            self.state_url,
            data=json.dumps({'camera': {'x': 0, 'y': 0, 'zoom': 1}, 'items': []}),
            content_type='application/json',
        )

        self.assertEqual(workspace.status_code, 404)
        self.assertEqual(save.status_code, 404)
        self.assertFalse(WorkspaceState.objects.filter(library=other_library).exists())

    def test_workspace_state_requires_authentication(self):
        self.client.logout()
        response = self.client.post(
            self.state_url,
            data=json.dumps({'camera': {'x': 0, 'y': 0, 'zoom': 1}, 'items': []}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 302)

    def test_reference_connection_creation_detail_update_and_delete(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        source = self.create_reference(kind=DocumentReference.Kind.PASSAGE)
        target = self.create_reference(
            second_document,
            kind=DocumentReference.Kind.PAGE,
        )

        created = self.post_connection(
            source,
            target,
            relationship_type=CanvasConnection.RelationshipType.EXPLAINS,
            label='Key evidence',
            explanation='The passage explains the page reference.',
        )

        self.assertEqual(created.status_code, 201)
        result = created.json()['connection']
        self.assertEqual(result['relationship_type'], 'explains')
        self.assertEqual(result['label'], 'Key evidence')
        self.assertEqual(result['explanation'], 'The passage explains the page reference.')
        self.assertTrue(result['is_directional'])
        self.assertEqual(result['source']['id'], source.pk)
        self.assertEqual(result['target']['id'], target.pk)
        self.assertEqual(result['source']['document_title'], self.document.title)

        connection = CanvasConnection.objects.get(pk=result['id'])
        detail_url = reverse(
            'workspace:connection-detail',
            kwargs={'pk': self.library.pk, 'connection_id': connection.pk},
        )
        detail = self.client.get(detail_url)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()['connection']['source']['url'], result['source']['url'])

        updated = self.client.patch(
            detail_url,
            data=json.dumps({
                'relationship_type': 'depends_on',
                'label': 'Updated label',
                'explanation': 'Updated explanation',
            }),
            content_type='application/json',
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()['connection']['relationship_type'], 'depends_on')
        self.assertEqual(updated.json()['connection']['label'], 'Updated label')
        self.assertEqual(updated.json()['connection']['explanation'], 'Updated explanation')

        deleted = self.client.delete(detail_url)
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()['deleted'])
        self.assertFalse(CanvasConnection.objects.filter(pk=connection.pk).exists())
        self.assertTrue(DocumentReference.objects.filter(pk=source.pk).exists())
        self.assertTrue(DocumentReference.objects.filter(pk=target.pk).exists())
        self.assertTrue(Document.objects.filter(pk=second_document.pk).exists())

    def test_connections_support_page_passage_and_mixed_reference_pairs(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        page_one = self.create_reference()
        page_two = self.create_reference(second_document)
        passage_one = self.create_reference(kind=DocumentReference.Kind.PASSAGE)
        passage_two = self.create_reference(
            second_document,
            kind=DocumentReference.Kind.PASSAGE,
        )

        page_pair = self.post_connection(page_one, page_two)
        passage_pair = self.post_connection(
            passage_one,
            passage_two,
            relationship_type='explains',
        )
        mixed_pair = self.post_connection(
            page_one,
            passage_two,
            relationship_type='example_of',
        )

        self.assertEqual(page_pair.status_code, 201)
        self.assertEqual(passage_pair.status_code, 201)
        self.assertEqual(mixed_pair.status_code, 201)

    def test_rejects_unknown_relationship_types(self):
        source = self.create_reference()
        target = self.create_reference()

        response = self.post_connection(
            source,
            target,
            relationship_type='invented_type',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(CanvasConnection.objects.exists())

    def test_rejects_unexpected_connection_payload_fields(self):
        source = self.create_reference()
        target = self.create_reference()

        response = self.post_connection(source, target, library_id=self.library.pk)

        self.assertEqual(response.status_code, 400)
        self.assertFalse(CanvasConnection.objects.exists())

    def test_reader_lists_project_connections_and_edit_actions(self):
        second_document = Document.objects.create(
            library=self.library,
            title='Second paper',
            original_filename='second.pdf',
            file_size=128,
            page_count=2,
        )
        source = self.create_reference()
        target = self.create_reference(second_document)
        created = self.post_connection(
            source,
            target,
            relationship_type='explains',
            label='Evidence',
            explanation='The source provides context.',
        )
        self.assertEqual(created.status_code, 201)

        response = self.client.get(reverse(
            'documents:reader',
            kwargs={'library_id': self.library.pk, 'document_id': self.document.pk},
        ))

        self.assertContains(response, 'Project connections')
        self.assertContains(response, 'Second paper')
        self.assertContains(response, 'The source provides context.')
        self.assertContains(response, 'data-edit-connection')
        self.assertContains(response, 'data-delete-connection')
        self.assertContains(response, 'Reference excerpts')
        self.assertContains(response, 'Created')
        self.assertContains(response, 'data-connection-create-url')

        embedded_response = self.client.get(
            reverse(
                'documents:reader',
                kwargs={
                    'library_id': self.library.pk,
                    'document_id': self.document.pk,
                },
            ),
            {'embed': '1', 'workspace': '1'},
        )
        self.assertEqual(embedded_response['X-Frame-Options'], 'SAMEORIGIN')
        self.assertContains(embedded_response, '?embed=1&amp;workspace=1')
        connection_id = created.json()['connection']['id']
        expected_detail_url = (
            f'data-detail-url="/libraries/{self.library.pk}/connections/'
            f'{connection_id}/?embed=1&amp;workspace=1"'
        )
        self.assertContains(
            embedded_response,
            expected_detail_url,
        )

    def test_symmetric_connections_normalize_endpoints_and_allow_distinct_types(self):
        source = self.create_reference()
        target = self.create_reference()
        created = self.post_connection(
            source,
            target,
            relationship_type=CanvasConnection.RelationshipType.RELATED_TO,
        )
        self.assertEqual(created.status_code, 201)
        connection = CanvasConnection.objects.get(pk=created.json()['connection']['id'])
        self.assertFalse(connection.is_directional)
        self.assertLess(connection.source_reference_id, connection.target_reference_id)

        reversed_duplicate = self.post_connection(
            target,
            source,
            relationship_type=CanvasConnection.RelationshipType.RELATED_TO,
        )
        self.assertEqual(reversed_duplicate.status_code, 409)

        distinct_type = self.post_connection(
            target,
            source,
            relationship_type=CanvasConnection.RelationshipType.CONTRADICTS,
        )
        self.assertEqual(distinct_type.status_code, 201)
        self.assertEqual(CanvasConnection.objects.filter(
            source_reference__isnull=False,
        ).count(), 2)

    def test_rejects_self_and_cross_project_reference_connections(self):
        source = self.create_reference()
        self_reference = self.post_connection(source, source)
        self.assertEqual(self_reference.status_code, 400)

        other_library = Library.objects.create(
            owner=self.owner,
            name='Another project',
            description='',
        )
        other_document = Document.objects.create(
            library=other_library,
            title='Private paper',
            original_filename='private.pdf',
            file_size=128,
            page_count=1,
        )
        foreign_reference = self.create_reference(other_document)
        cross_project = self.post_connection(source, foreign_reference)
        self.assertEqual(cross_project.status_code, 400)
        self.assertEqual(CanvasConnection.objects.count(), 0)

    def test_other_users_cannot_access_or_create_project_connections(self):
        source = self.create_reference()
        target = self.create_reference()
        created = self.post_connection(source, target)
        connection_id = created.json()['connection']['id']
        detail_url = reverse(
            'workspace:connection-detail',
            kwargs={'pk': self.library.pk, 'connection_id': connection_id},
        )

        other_library = Library.objects.create(
            owner=self.other_user,
            name='Other user project',
            description='',
        )
        other_document = Document.objects.create(
            library=other_library,
            title='Other user paper',
            original_filename='other.pdf',
            file_size=128,
            page_count=1,
        )
        other_reference = DocumentReference.objects.create(
            document=other_document,
            created_by=self.other_user,
            kind=DocumentReference.Kind.PAGE,
            page_number=1,
        )
        self.client.force_login(self.other_user)

        read = self.client.get(detail_url)
        update = self.client.patch(
            detail_url,
            data=json.dumps({
                'relationship_type': 'explains',
                'label': '',
                'explanation': '',
            }),
            content_type='application/json',
        )
        delete = self.client.delete(detail_url)
        create = self.client.post(
            reverse('workspace:connection-create', kwargs={'pk': self.library.pk}),
            data=json.dumps({
                'source_reference_id': other_reference.pk,
                'target_reference_id': other_reference.pk + 1,
                'relationship_type': 'related_to',
                'label': '',
                'explanation': '',
            }),
            content_type='application/json',
        )

        self.assertEqual(read.status_code, 404)
        self.assertEqual(update.status_code, 404)
        self.assertEqual(delete.status_code, 404)
        self.assertEqual(create.status_code, 404)
        self.assertTrue(CanvasConnection.objects.filter(pk=connection_id).exists())

    def test_deleting_a_reference_cascades_its_connection_only(self):
        source = self.create_reference()
        target = self.create_reference()
        response = self.post_connection(source, target)
        connection_id = response.json()['connection']['id']

        source.delete()

        self.assertFalse(CanvasConnection.objects.filter(pk=connection_id).exists())
        self.assertTrue(DocumentReference.objects.filter(pk=target.pk).exists())
        self.assertTrue(Document.objects.filter(pk=self.document.pk).exists())

    def test_existing_canvas_item_connections_remain_supported(self):
        source = CanvasItem.objects.create(library=self.library, document=self.document)
        target = CanvasItem.objects.create(library=self.library, object_type=CanvasItem.ObjectType.NOTE)

        connection = CanvasConnection.objects.create(
            library=self.library,
            source_item=source,
            target_item=target,
            label='Visual relation',
        )

        self.assertIsNone(connection.source_reference_id)
        self.assertEqual(connection.relationship_type, '')
        self.assertEqual(connection.label, 'Visual relation')

    def test_connection_creation_requires_csrf_token(self):
        source = self.create_reference()
        target = self.create_reference()
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        csrf_client.get(reverse(
            'documents:reader',
            kwargs={'library_id': self.library.pk, 'document_id': self.document.pk},
        ))
        csrf_token = csrf_client.cookies['csrftoken'].value
        url = reverse('workspace:connection-create', kwargs={'pk': self.library.pk})
        payload = json.dumps({
            'source_reference_id': source.pk,
            'target_reference_id': target.pk,
            'relationship_type': 'related_to',
            'label': '',
            'explanation': '',
        })

        rejected = csrf_client.post(url, data=payload, content_type='application/json')
        accepted = csrf_client.post(
            url,
            data=payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(accepted.status_code, 201)
