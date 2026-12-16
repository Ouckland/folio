"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from accounts.views import (
    demo_login_view,
    login_view,
    signup_view,
    update_theme_preference,
)
from libraries.views import dashboard
from config.views import about, home, how_it_works

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/login/', login_view, name='account_login'),
    path('accounts/signup/', signup_view, name='account_signup'),
    path('accounts/demo-login/', demo_login_view, name='account_demo_login'),
    path('accounts/theme/', update_theme_preference, name='account_theme_preference'),
    path('accounts/', include('allauth.urls')),
    path('', home, name='home'),
    path('how-it-works/', how_it_works, name='how_it_works'),
    path('about/', about, name='about'),
    path('libraries/<int:library_id>/documents/', include('documents.urls')),
    path('libraries/<int:pk>/', include('workspace.urls')),
    path('libraries/', include('libraries.urls')),
]
