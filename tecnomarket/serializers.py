from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Categoria, Producto


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ("id", "nombre", "slug", "descripcion", "imagen")


class ProductoSerializer(serializers.ModelSerializer):
    categoria = CategoriaSerializer(read_only=True)
    categoria_id = serializers.PrimaryKeyRelatedField(
        source="categoria", queryset=Categoria.objects.all(), write_only=True
    )
    vendedor = serializers.HyperlinkedRelatedField(view_name="vendedor-detail", read_only=True)
    imagenes = serializers.ListField(child=serializers.URLField(), required=False)
    especificaciones = serializers.DictField(required=False)
    precio_con_descuento = serializers.SerializerMethodField()
    disponible = serializers.SerializerMethodField()

    class Meta:
        model = Producto
        fields = (
            "id", "sku", "nombre", "descripcion", "marca", "categoria", "categoria_id",
            "vendedor", "precio", "descuento", "precio_con_descuento", "stock",
            "disponible", "imagenes", "especificaciones", "fecha_creacion",
        )

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_precio_con_descuento(self, producto):
        precio = producto.precio * (1 - producto.descuento / Decimal(100))
        return str(precio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def get_disponible(self, producto) -> bool:
        return producto.stock > 0


class VendedorSerializer(serializers.ModelSerializer):
    nombre = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = ("id", "nombre")

    def get_nombre(self, usuario) -> str:
        return usuario.get_full_name() or usuario.get_username()
