from django.urls import path

from . import views

app_name = 'workspace'

urlpatterns = [
    path('state/', views.save_workspace_state, name='state'),
    path('connections/', views.create_connection, name='connection-create'),
    path(
        'connections/<int:connection_id>/',
        views.connection_detail,
        name='connection-detail',
    ),
]
