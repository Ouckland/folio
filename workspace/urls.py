from django.urls import path

from . import views

app_name = 'workspace'

urlpatterns = [
    path('', views.save_workspace_state, name='state'),
]
