from django.urls import path

from . import views

app_name = "telemetry"

urlpatterns = [
    path("weather/", views.weather_list, name="weather_list"),
    path("weather/new/", views.weather_create, name="weather_create"),
    path("power/", views.power_list, name="power_list"),
    path("power/new/", views.power_create, name="power_create"),
]
