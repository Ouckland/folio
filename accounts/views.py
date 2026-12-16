import hmac
import json

from allauth.account.views import LoginView, SignupView
from allauth.socialaccount.adapter import get_adapter
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST


class UnifiedAuthContextMixin:
    template_name = 'accounts/login.html'
    auth_mode = 'login'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        active_form = context['form']
        context['auth_mode'] = self.auth_mode
        if self.auth_mode == 'login':
            context['login_form'] = active_form
            alternate_view = SignupView()
            alternate_form_key = 'signup_form'
        else:
            context['signup_form'] = active_form
            alternate_view = LoginView()
            alternate_form_key = 'login_form'
        alternate_view.setup(self.request, *self.args, **self.kwargs)
        alternate_form_kwargs = alternate_view.get_form_kwargs()
        alternate_form_kwargs['data'] = None
        alternate_form_kwargs['files'] = None
        context[alternate_form_key] = alternate_view.get_form_class()(
            **alternate_form_kwargs
        )
        context['google_login_enabled'] = any(
            app.client_id and app.secret
            for app in get_adapter(self.request).list_apps(self.request, provider='google')
        )
        context['demo_login_enabled'] = settings.DEMO_LOGIN_ENABLED
        return context


class UnifiedLoginView(UnifiedAuthContextMixin, LoginView):
    auth_mode = 'login'


class UnifiedSignupView(UnifiedAuthContextMixin, SignupView):
    auth_mode = 'signup'


login_view = UnifiedLoginView.as_view()
signup_view = UnifiedSignupView.as_view()


@require_POST
def demo_login_view(request):
    if not settings.DEMO_LOGIN_ENABLED:
        raise Http404

    passcode = request.POST.get('demo_passcode', '').encode('utf-8')
    expected_passcode = settings.DEMO_LOGIN_PASSCODE.encode('utf-8')
    user = get_user_model().objects.filter(
        email__iexact=settings.DEMO_LOGIN_EMAIL,
        is_active=True,
    ).first()
    if user and hmac.compare_digest(passcode, expected_passcode):
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        next_url = request.POST.get('next', '')
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect(settings.LOGIN_REDIRECT_URL)

    messages.error(request, 'That demo access code is not valid.')
    return redirect(reverse('account_login'))


@login_required
@require_POST
def update_theme_preference(request):
    if request.content_type != 'application/json':
        return JsonResponse(
            {'error': 'Expected an application/json request.'},
            status=415,
        )

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({'error': 'Expected a JSON object.'}, status=400)

    theme = payload.get('theme')
    if theme not in request.user.ThemePreference.values:
        return JsonResponse(
            {'error': 'Theme must be either "dark" or "light".'},
            status=400,
        )

    request.user.theme_preference = theme
    request.user.save(update_fields=['theme_preference', 'updated_at'])
    return JsonResponse({'theme': request.user.theme_preference})
