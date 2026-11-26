from django_filters import rest_framework as filters

from .models import Producto


class ProductoFilter(filters.FilterSet):
    categoria = filters.CharFilter(field_name="categoria__slug")
    marca = filters.CharFilter(lookup_expr="iexact")
    precio_min = filters.NumberFilter(field_name="precio", lookup_expr="gte")
    precio_max = filters.NumberFilter(field_name="precio", lookup_expr="lte")
    disponible = filters.BooleanFilter(method="por_disponibilidad")

    class Meta:
        model = Producto
        fields = ()

    def por_disponibilidad(self, queryset, name, value):
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock=0)
