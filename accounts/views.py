from allauth.account.views import LoginView, SignupView
from allauth.socialaccount.adapter import get_adapter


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
        return context


class UnifiedLoginView(UnifiedAuthContextMixin, LoginView):
    auth_mode = 'login'


class UnifiedSignupView(UnifiedAuthContextMixin, SignupView):
    auth_mode = 'signup'


login_view = UnifiedLoginView.as_view()
signup_view = UnifiedSignupView.as_view()
