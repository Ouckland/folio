import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from documents.models import Document
from libraries.models import Library

from .models import CanvasItem, WorkspaceState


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

    def test_library_detail_opens_spatial_workspace_and_initializes_objects(self):
        response = self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'workspace/library.html')
        self.assertContains(response, 'data-workspace')
        self.assertContains(response, 'Research paper')
        self.assertTrue(CanvasItem.objects.filter(
            library=self.library,
            document=self.document,
        ).exists())
        self.assertTrue(WorkspaceState.objects.filter(library=self.library).exists())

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
