from django.urls import path

from . import views

app_name = "research"

urlpatterns = [
    path("logs/", views.LogList.as_view(), name="log_list"),
    path("logs/new/", views.LogCreate.as_view(), name="log_create"),
    path("logs/<int:pk>/", views.LogDetail.as_view(), name="log_detail"),
    path("logs/<int:pk>/edit/", views.LogUpdate.as_view(), name="log_edit"),
]
