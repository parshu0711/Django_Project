from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("items/", views.ItemList.as_view(), name="item_list"),
    path("items/new/", views.ItemCreate.as_view(), name="item_create"),
    path("items/<int:pk>/", views.ItemDetail.as_view(), name="item_detail"),
    path("items/<int:pk>/edit/", views.ItemUpdate.as_view(), name="item_edit"),
]
