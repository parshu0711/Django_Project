from django.urls import path

from . import views

app_name = "personnel"

urlpatterns = [
    path("members/", views.member_list, name="member_list"),
    path("members/new/", views.member_create, name="member_create"),
    path("members/<int:pk>/", views.member_detail, name="member_detail"),
    path("members/<int:pk>/edit/", views.member_edit, name="member_edit"),
    path("expeditions/", views.expedition_list, name="expedition_list"),
    path("expeditions/new/", views.expedition_create, name="expedition_create"),
    path("expeditions/<int:pk>/", views.expedition_detail, name="expedition_detail"),
    path("expeditions/<int:pk>/edit/", views.expedition_edit, name="expedition_edit"),
    path("medical/", views.medical_list, name="medical_list"),
    path("medical/new/", views.medical_create, name="medical_create"),
    path("medical/<int:pk>/", views.medical_detail, name="medical_detail"),
    path("medical/<int:pk>/edit/", views.medical_edit, name="medical_edit"),
]
