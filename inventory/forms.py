from django import forms

from .models import Item


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["station", "name", "category", "unit", "quantity", "min_threshold", "storage_location"]


class ItemEditForm(forms.ModelForm):
    """Editing an item: the station can't change, so its stock can't silently move elsewhere."""

    class Meta:
        model = Item
        fields = ["name", "category", "unit", "quantity", "min_threshold", "storage_location"]
