from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Categoria, ItemCarrito, ItemOrden, Orden, Producto, Resena
from .services import precio_producto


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
    rating_promedio = serializers.FloatField(read_only=True, allow_null=True, default=None)
    resenas = serializers.HyperlinkedIdentityField(view_name="producto-resenas")

    class Meta:
        model = Producto
        fields = (
            "id", "sku", "nombre", "descripcion", "marca", "categoria", "categoria_id",
            "vendedor", "precio", "descuento", "precio_con_descuento", "stock",
            "disponible", "imagenes", "especificaciones", "fecha_creacion",
            "rating_promedio", "resenas",
        )

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_precio_con_descuento(self, producto):
        return str(precio_producto(producto))

    def get_disponible(self, producto) -> bool:
        return producto.stock > 0


class VendedorSerializer(serializers.ModelSerializer):
    nombre = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = ("id", "nombre")

    def get_nombre(self, usuario) -> str:
        return usuario.get_full_name() or usuario.get_username()


class ItemCarritoSerializer(serializers.ModelSerializer):
    producto = serializers.PrimaryKeyRelatedField(read_only=True)
    nombre = serializers.CharField(source="producto.nombre", read_only=True)
    precio_unitario = serializers.SerializerMethodField()

    class Meta:
        model = ItemCarrito
        fields = ("producto", "nombre", "cantidad", "precio_unitario")

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_precio_unitario(self, item):
        return str(precio_producto(item.producto))


class CarritoSerializer(serializers.Serializer):
    usuario = serializers.IntegerField()
    items = ItemCarritoSerializer(many=True)
    cantidad_items = serializers.IntegerField()
    cupon = serializers.CharField(allow_null=True)
    subtotal = serializers.DecimalField(max_digits=22, decimal_places=2)
    impuestos = serializers.DecimalField(max_digits=22, decimal_places=2)
    total = serializers.DecimalField(max_digits=22, decimal_places=2)
    total_con_descuento = serializers.DecimalField(max_digits=22, decimal_places=2)


class ProductoCarritoSerializer(serializers.Serializer):
    producto = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all())


class CantidadCarritoSerializer(ProductoCarritoSerializer):
    cantidad = serializers.IntegerField(min_value=1)


class AplicarCuponSerializer(serializers.Serializer):
    codigo = serializers.CharField(max_length=24, allow_blank=True)


class CheckoutSerializer(serializers.Serializer):
    direccion_envio = serializers.CharField(max_length=250)
    metodo_pago = serializers.ChoiceField(choices=Orden.MetodoPago.choices)


class ItemOrdenSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemOrden
        fields = ("producto", "vendedor", "sku", "nombre", "precio_unitario", "cantidad")
        read_only_fields = fields


class PlazoEntregaSerializer(serializers.Serializer):
    desde = serializers.DateField()
    hasta = serializers.DateField()


class OrdenSerializer(serializers.ModelSerializer):
    items = ItemOrdenSerializer(many=True, read_only=True)
    tiempo_estimado_entrega = serializers.SerializerMethodField()

    class Meta:
        model = Orden
        fields = (
            "id", "usuario", "items", "direccion_envio", "metodo_pago", "estado",
            "subtotal", "descuento", "impuestos", "total", "fecha_creacion",
            "numero_seguimiento", "tiempo_estimado_entrega",
        )
        read_only_fields = fields

    @extend_schema_field(PlazoEntregaSerializer)
    def get_tiempo_estimado_entrega(self, orden):
        fecha = timezone.localtime(orden.fecha_creacion).date()
        return {
            "desde": (fecha + timedelta(days=3)).isoformat(),
            "hasta": (fecha + timedelta(days=5)).isoformat(),
        }


class EstadoOrdenSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=(
        Orden.Estado.PAGADA, Orden.Estado.ENVIADA, Orden.Estado.ENTREGADA,
    ))


class ResenaSerializer(serializers.ModelSerializer):
    es_compra_verificada = serializers.BooleanField(default=True, read_only=True)

    class Meta:
        model = Resena
        fields = (
            "id", "usuario", "producto", "calificacion", "titulo", "comentario",
            "fecha_creacion", "es_compra_verificada",
        )
        read_only_fields = fields


class CrearResenaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resena
        fields = ("producto", "calificacion", "titulo", "comentario")
