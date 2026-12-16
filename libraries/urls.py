from django.urls import path
from . import views
from workspace.views import knowledge_explorer

app_name = 'libraries'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('create/', views.library_create, name='create'),
    path('<int:pk>/favorite/', views.library_toggle_favorite, name='favorite'),
    path('<int:pk>/knowledge/', knowledge_explorer, name='knowledge'),
    path('<int:pk>/', views.library_detail, name='detail'),
    path('<int:pk>/edit/', views.library_edit, name='edit'),
    path('<int:pk>/delete/', views.library_delete, name='delete'),
]
