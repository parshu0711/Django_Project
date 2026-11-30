from django.urls import path

from core import api_views

urlpatterns = [
    path("live/", api_views.live, name="api-live"),
    path("stations/", api_views.stations, name="api-stations"),
    path("weather/", api_views.weather, name="api-weather"),
    path("power/", api_views.power, name="api-power"),
    path("incidents/", api_views.incidents, name="api-incidents"),
    path("incidents/<int:pk>/", api_views.incident, name="api-incident"),
    path("inventory/", api_views.inventory, name="api-inventory"),
]
