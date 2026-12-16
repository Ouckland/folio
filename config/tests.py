from django.test import TestCase
from django.urls import reverse


class MarketingPageTests(TestCase):
    def test_home_is_public(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Documents unfold into knowledge.')

    def test_how_it_works_is_public(self):
        response = self.client.get(reverse('how_it_works'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'One library.')

    def test_about_is_public(self):
        response = self.client.get(reverse('about'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Knowledge shouldn')
