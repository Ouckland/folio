import json

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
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

    @override_settings(
        DEMO_LOGIN_ENABLED=True,
        DEMO_LOGIN_EMAIL='demo@example.com',
        DEMO_LOGIN_PASSCODE='temporary-demo-code-with-more-than-24-characters',
    )
    def test_demo_login_replaces_regular_auth_choices_when_enabled(self):
        response = self.client.get(reverse('account_login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="demo_passcode"')
        self.assertContains(response, 'Open demo workspace')
        self.assertNotContains(response, 'Continue with Google')
        self.assertNotContains(response, 'Create Account')

    @override_settings(
        DEMO_LOGIN_ENABLED=True,
        DEMO_LOGIN_EMAIL='demo@example.com',
        DEMO_LOGIN_PASSCODE='temporary-demo-code-with-more-than-24-characters',
    )
    def test_demo_login_authenticates_the_configured_user_and_checks_next_url(self):
        user = get_user_model().objects.create_user('demo@example.com')

        response = self.client.post(
            reverse('account_demo_login'),
            {
                'demo_passcode': 'temporary-demo-code-with-more-than-24-characters',
                'next': 'https://attacker.example/',
            },
        )

        self.assertRedirects(response, reverse('libraries:dashboard'))
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    @override_settings(
        DEMO_LOGIN_ENABLED=True,
        DEMO_LOGIN_EMAIL='demo@example.com',
        DEMO_LOGIN_PASSCODE='temporary-demo-code-with-more-than-24-characters',
    )
    def test_demo_login_rejects_invalid_passcodes(self):
        get_user_model().objects.create_user('demo@example.com')

        response = self.client.post(
            reverse('account_demo_login'),
            {'demo_passcode': 'wrong-demo-code'},
            follow=True,
        )

        self.assertEqual(
            response.redirect_chain,
            [(reverse('account_login'), 302)],
        )
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertContains(response, 'not valid')

    @override_settings(DEMO_LOGIN_ENABLED=False)
    def test_demo_login_route_is_hidden_when_disabled(self):
        response = self.client.post(reverse('account_demo_login'))

        self.assertEqual(response.status_code, 404)


class ThemePreferenceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user('theme@example.com', 'password')
        self.other_user = User.objects.create_user('other-theme@example.com', 'password')
        self.theme_url = reverse('account_theme_preference')

    def test_new_users_default_to_dark_theme(self):
        self.assertEqual(self.user.theme_preference, 'dark')

    def test_authenticated_account_settings_use_the_shared_product_shell(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('account_email'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'account/email.html')
        self.assertContains(response, 'data-product-shell')
        self.assertContains(response, 'data-product-sidebar-collapse')
        self.assertContains(response, 'Add an email address')
        self.assertContains(response, 'name="action_add"')
        self.assertContains(response, 'css/product-shell.css', html=False)

    def test_account_email_page_lists_verified_addresses_with_all_actions(self):
        EmailAddress.objects.create(
            user=self.user,
            email=self.user.email,
            primary=True,
            verified=True,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse('account_email'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.user.email)
        self.assertContains(response, 'account-email-badge is-verified')
        self.assertContains(response, 'account-email-badge is-primary')
        self.assertContains(response, 'name="action_primary"')
        self.assertContains(response, 'name="action_send"')
        self.assertContains(response, 'name="action_remove"')

    def test_authenticated_user_can_save_theme_to_their_account(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.theme_url,
            data=json.dumps({'theme': 'light'}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'theme': 'light'})
        self.user.refresh_from_db()
        self.other_user.refresh_from_db()
        self.assertEqual(self.user.theme_preference, 'light')
        self.assertEqual(self.other_user.theme_preference, 'dark')

    def test_invalid_theme_and_malformed_payload_are_rejected(self):
        self.client.force_login(self.user)
        invalid_theme = self.client.post(
            self.theme_url,
            data=json.dumps({'theme': 'system'}),
            content_type='application/json',
        )
        malformed = self.client.post(
            self.theme_url,
            data='{',
            content_type='application/json',
        )

        self.assertEqual(invalid_theme.status_code, 400)
        self.assertEqual(malformed.status_code, 400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.theme_preference, 'dark')

    def test_theme_update_requires_authentication_and_csrf(self):
        unauthenticated = self.client.post(
            self.theme_url,
            data=json.dumps({'theme': 'light'}),
            content_type='application/json',
        )
        self.assertEqual(unauthenticated.status_code, 302)

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        csrf_client.get(reverse('libraries:dashboard'))
        rejected = csrf_client.post(
            self.theme_url,
            data=json.dumps({'theme': 'light'}),
            content_type='application/json',
        )
        self.assertEqual(rejected.status_code, 403)

        token = csrf_client.cookies['csrftoken'].value
        accepted = csrf_client.post(
            self.theme_url,
            data=json.dumps({'theme': 'light'}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 200)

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
