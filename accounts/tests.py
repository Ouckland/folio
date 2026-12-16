from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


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


class UnifiedAuthenticationPageTests(TestCase):
    def test_login_and_signup_urls_render_the_unified_page_in_the_requested_mode(self):
        login_response = self.client.get(reverse('account_login'))
        signup_response = self.client.get(reverse('account_signup'))

        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(signup_response.status_code, 200)
        self.assertTemplateUsed(login_response, 'accounts/login.html')
        self.assertTemplateUsed(signup_response, 'accounts/login.html')
        self.assertEqual(login_response.context['auth_mode'], 'login')
        self.assertEqual(signup_response.context['auth_mode'], 'signup')

    def test_login_validation_errors_remain_on_the_sign_in_mode(self):
        response = self.client.post(reverse('account_login'), {'login': ''})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['auth_mode'], 'login')
        self.assertIn('login', response.context['login_form'].errors)

    def test_signup_validation_errors_remain_on_the_create_account_mode(self):
        response = self.client.post(reverse('account_signup'), {'email': 'not-an-email'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['auth_mode'], 'signup')
        self.assertIn('email', response.context['signup_form'].errors)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_valid_signup_uses_allauth_to_create_the_account(self):
        response = self.client.post(
            reverse('account_signup'),
            {'email': 'new-member@example.com'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            get_user_model().objects.filter(email='new-member@example.com').exists()
        )

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {'APP': {'client_id': '', 'secret': ''}}
    })
    def test_google_sign_in_is_hidden_when_not_configured(self):
        response = self.client.get(reverse('account_login'))

        self.assertNotContains(response, 'Continue with Google')

    def test_authenticated_visitors_keep_their_workspace_redirect(self):
        user = get_user_model().objects.create_user('member@example.com', 'password')
        self.client.force_login(user)

        for route_name in ('account_login', 'account_signup'):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))
                self.assertRedirects(response, reverse('libraries:dashboard'))

    def test_return_target_is_included_in_both_auth_forms(self):
        response = self.client.get(reverse('account_login'), {'next': '/libraries/'})

        self.assertEqual(response.context['redirect_field_value'], '/libraries/')
        self.assertContains(response, 'name="next" value="/libraries/"', count=2)

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {'APP': {'client_id': 'test-client-id', 'secret': 'test-secret'}}
    })
    def test_google_sign_in_is_available_in_both_auth_modes_when_configured(self):
        for route_name in ('account_login', 'account_signup'):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))
                self.assertContains(response, 'Continue with Google')

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {
            'APP': {
                'client_id': 'test-client-id',
                'secret': 'test-client-secret',
                'key': '',
            },
            'SCOPE': ['profile', 'email'],
        }
    })
    def test_google_login_confirmation_uses_folio_layout_and_keeps_post_flow(self):
        response = self.client.get('/accounts/google/login/?process=login')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'socialaccount/login.html')
        self.assertContains(response, 'Continue with Google')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'method="post"')
        self.assertContains(response, reverse('socialaccount_login_cancelled'))
        self.assertContains(response, '/static/css/auth.css')
        self.assertContains(response, 'class="folio-auth-body"')
        response = self.client.post('/accounts/google/login/?process=login')
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('https://accounts.google.com/'))

    def test_social_login_cancel_and_error_states_use_the_folio_layout(self):
        cancelled = self.client.get(reverse('socialaccount_login_cancelled'))
        failed = self.client.get(reverse('socialaccount_login_error'))

        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(failed.status_code, 401)
        self.assertContains(cancelled, 'class="folio-auth-body"')
        self.assertContains(cancelled, reverse('account_login'))
        self.assertContains(failed, 'class="folio-auth-body"', status_code=401)

    @override_settings(SOCIALACCOUNT_PROVIDERS={
        'google': {
            'APP': {
                'client_id': 'test-client-id',
                'secret': 'test-client-secret',
                'key': '',
            },
            'SCOPE': ['profile', 'email'],
        }
    })
    def test_google_callback_validation_errors_keep_allauth_security_and_folio_style(self):
        response = self.client.get(
            '/accounts/google/login/callback/?error=access_denied&state=invalid'
        )

        self.assertEqual(response.status_code, 401)
        self.assertTemplateUsed(response, 'socialaccount/authentication_error.html')
        self.assertContains(response, 'class="folio-auth-body"', status_code=401)

    def test_password_reset_states_use_the_folio_auth_layout(self):
        reset = self.client.get(reverse('account_reset_password'))
        sent = self.client.get(reverse('account_reset_password_done'))
        invalid_key = self.client.get(
            reverse(
                'account_reset_password_from_key',
                kwargs={'uidb36': 'invalid', 'key': 'invalid-token'},
            )
        )

        self.assertEqual(reset.status_code, 200)
        self.assertEqual(sent.status_code, 200)
        self.assertEqual(invalid_key.status_code, 200)
        for response in (reset, sent, invalid_key):
            with self.subTest(url=response.request['PATH_INFO']):
                self.assertContains(response, 'class="folio-auth-body"')
                self.assertContains(response, '/static/css/auth.css')
