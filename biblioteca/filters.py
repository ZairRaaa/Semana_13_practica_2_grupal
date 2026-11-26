from django_filters import rest_framework as filters

from .models import Libro


class LibroFilter(filters.FilterSet):
    anio__gte = filters.NumberFilter(field_name="anio", lookup_expr="gte")
    disponible = filters.BooleanFilter(field_name="stock", lookup_expr="gt", method="por_disponibilidad")

    class Meta:
        model = Libro
        fields = ("categoria",)

    def por_disponibilidad(self, queryset, name, value):
        if value:
            return queryset.filter(stock__gt=0)
        return queryset.filter(stock=0)
