from django.urls import path

from . import views

app_name = "operations"

urlpatterns = [
    path("equipment/", views.EquipmentList.as_view(), name="equipment_list"),
    path("equipment/new/", views.EquipmentCreate.as_view(), name="equipment_create"),
    path("equipment/<int:pk>/", views.EquipmentDetail.as_view(), name="equipment_detail"),
    path("equipment/<int:pk>/edit/", views.EquipmentUpdate.as_view(), name="equipment_edit"),
    path("incidents/", views.IncidentList.as_view(), name="incident_list"),
    path("incidents/new/", views.IncidentCreate.as_view(), name="incident_create"),
    path("incidents/<int:pk>/", views.IncidentDetail.as_view(), name="incident_detail"),
    path("incidents/<int:pk>/edit/", views.IncidentUpdate.as_view(), name="incident_edit"),
]
