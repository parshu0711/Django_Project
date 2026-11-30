from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("signup/", views.signup, name="signup"),
    path("switch/", views.switch_account, name="switch"),
    path("roles/", views.roles_page, name="roles"),
    path("requests/", views.account_requests, name="requests"),
    path("requests/<int:pk>/approve/", views.approve_request, name="approve"),
    path("requests/<int:pk>/reject/", views.reject_request, name="reject"),
]
