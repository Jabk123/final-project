from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("documents/<int:document_id>/", views.document_detail, name="document-detail"),
    path("search/", views.search, name="search"),
    path("notes/", views.notes, name="notes"),
]
