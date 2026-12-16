from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Library


class LibraryOwnershipTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user('owner@example.com', 'password')
        self.other = User.objects.create_user('other@example.com', 'password')
        self.library = Library.objects.create(owner=self.owner, name='Neuroscience', description='Notes')

    def test_authentication_required(self):
        response = self.client.get(reverse('libraries:dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_owner_sees_only_owned_libraries(self):
        Library.objects.create(owner=self.other, name='Private', description='')
        self.client.force_login(self.owner)
        response = self.client.get(reverse('libraries:dashboard'))
        self.assertContains(response, 'Neuroscience')
        self.assertNotContains(response, 'Private')

    def test_dashboard_and_product_pages_use_collapsible_navigation_shell(self):
        self.client.force_login(self.owner)

        dashboard = self.client.get(reverse('libraries:dashboard'))
        workspace = self.client.get(
            reverse('libraries:detail', kwargs={'pk': self.library.pk})
        )
        documents = self.client.get(
            reverse('documents:library', kwargs={'library_id': self.library.pk})
        )

        self.assertEqual(dashboard.content.count(b'data-theme-toggle'), 1)
        self.assertContains(dashboard, 'data-sidebar-toggle')
        for response in (workspace, documents):
            with self.subTest(path=response.request['PATH_INFO']):
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'data-product-shell')
                self.assertContains(response, 'data-product-sidebar-collapse')
                self.assertContains(response, 'css/product-shell.css', html=False)

    def test_library_create(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('libraries:create'), {'name': 'Physics', 'description': 'Motion'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Library.objects.filter(owner=self.owner, name='Physics').exists())

    def test_project_form_renders_labeled_fields_hints_and_validation(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse('libraries:create'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="id_name"')
        self.assertContains(response, 'id="id_description"')
        self.assertContains(response, 'Choose a name you’ll recognize')
        self.assertContains(response, 'What is this project for?')

        invalid = self.client.post(
            reverse('libraries:create'),
            {'name': '', 'description': 'A test project'},
        )
        self.assertEqual(invalid.status_code, 200)
        self.assertContains(invalid, 'This field is required.')

    def test_owner_can_view_detail(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse('libraries:detail', args=[self.library.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Neuroscience')

    def test_other_user_cannot_view_edit_or_delete(self):
        self.client.force_login(self.other)
        detail = self.client.get(reverse('libraries:detail', args=[self.library.pk]))
        edit = self.client.get(reverse('libraries:edit', args=[self.library.pk]))
        delete = self.client.post(reverse('libraries:delete', args=[self.library.pk]))
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(edit.status_code, 404)
        self.assertEqual(delete.status_code, 404)
        self.assertTrue(Library.objects.filter(pk=self.library.pk).exists())

    def test_owner_can_edit_and_delete(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse('libraries:edit', args=[self.library.pk]),
            {'name': 'Updated', 'description': 'New details'},
        )
        self.assertEqual(response.status_code, 302)
        self.library.refresh_from_db()
        self.assertEqual(self.library.name, 'Updated')
        response = self.client.post(reverse('libraries:delete', args=[self.library.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Library.objects.filter(pk=self.library.pk).exists())
