from django.urls import path

from . import views

app_name = 'workspace'

urlpatterns = [
    path('state/', views.save_workspace_state, name='state'),
    path('page-cards/', views.create_page_cards, name='page-card-create'),
    path('image-cards/', views.create_image_card, name='image-card-create'),
    path(
        'page-cards/<int:item_id>/',
        views.page_card_detail,
        name='page-card-detail',
    ),
    path('connections/', views.create_connection, name='connection-create'),
    path(
        'connections/<int:connection_id>/',
        views.connection_detail,
        name='connection-detail',
    ),
]
