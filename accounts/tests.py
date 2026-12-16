from django.test import TestCase

# Create your tests here.
from django.contrib.auth import get_user_model
from django.test import TestCase


class CustomUserTests(TestCase):
    def test_create_user_normalizes_email(self):
        User = get_user_model()
        user = User.objects.create_user('Person@Example.COM', 'password')
        self.assertEqual(user.email, 'Person@example.com')
        self.assertTrue(user.check_password('password'))
        self.assertFalse(user.is_staff)

    def test_create_user_requires_email(self):
        User = get_user_model()
        with self.assertRaises(ValueError):
            User.objects.create_user('', 'password')
