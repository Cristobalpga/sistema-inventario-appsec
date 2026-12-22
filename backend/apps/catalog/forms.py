from django import forms
from django.db.models import Q

from .models import Category, Product


class SkuField(forms.CharField):
    def to_python(self, value):
        return super().to_python(value).upper()


class ProductForm(forms.ModelForm):
    """Sin precio ni estado: cada uno tiene su propia operación y su propio permiso."""

    sku = SkuField(label="SKU", max_length=40, help_text="Se guarda en mayúsculas.")

    class Meta:
        model = Product
        fields = ["sku", "name", "description", "category"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            Q(is_active=True) | Q(pk=self.instance.category_id)
        )


class CreateProductForm(ProductForm):
    class Meta(ProductForm.Meta):
        fields = [*ProductForm.Meta.fields, "price", "tax_rate"]


class PriceForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["price", "tax_rate"]


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]


class ProductFilterForm(forms.Form):
    # Lista cerrada: el valor recibido nunca llega a la consulta como nombre de columna.
    ORDERS = {
        "": ("name", "sku"),
        "sku": ("sku",),
        "price": ("price", "sku"),
        "-price": ("-price", "sku"),
    }

    q = forms.CharField(label="Nombre o SKU", max_length=100, required=False)
    category = forms.ModelChoiceField(
        Category.objects.none(), label="Categoría", required=False, empty_label="Todas"
    )
    active = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos"), ("1", "Activos"), ("0", "Inactivos")],
    )
    order = forms.ChoiceField(
        label="Orden",
        required=False,
        choices=[
            ("", "Nombre"),
            ("sku", "SKU"),
            ("price", "Precio: menor a mayor"),
            ("-price", "Precio: mayor a menor"),
        ],
    )

    def __init__(self, *args, categories, sees_inactive, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = categories
        if not sees_inactive:
            del self.fields["active"]
