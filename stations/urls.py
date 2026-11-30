from django.urls import path

from . import views

app_name = "stations"

urlpatterns = [
    path("", views.station_list, name="station_list"),
    path("new/", views.station_create, name="station_create"),
    path("<int:pk>/", views.station_detail, name="station_detail"),
    path("<int:pk>/edit/", views.station_edit, name="station_edit"),
    path("sitreps/", views.sitrep_list, name="sitrep_list"),
    path("sitreps/new/", views.sitrep_create, name="sitrep_create"),
    path("sitreps/<int:pk>/", views.sitrep_detail, name="sitrep_detail"),
    path("sitreps/<int:pk>/edit/", views.sitrep_edit, name="sitrep_edit"),
]
