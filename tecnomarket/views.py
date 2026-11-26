from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Exists, OuterRef, ProtectedError, Q, Subquery
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.helpers import forced_singular_serializer
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import LimitOffsetPagination, PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from config.auditoria import registrar_evento

from .filters import ProductoFilter
from .models import Carrito, Cupon, ItemOrden, Orden, Producto, Resena
from .permissions import EsCompradorVerificado, IsOwnerOrReadOnly, PuedeVender, es_vendedor
from .serializers import (
    AplicarCuponSerializer, CantidadCarritoSerializer, CarritoSerializer, CheckoutSerializer,
    CrearResenaSerializer, EstadoOrdenSerializer, OrdenSerializer, ProductoCarritoSerializer,
    ProductoSerializer, ResenaSerializer, VendedorSerializer,
)
from .services import (
    aplicar_cupon, calcular_importes, cambiar_estado, cancelar_orden, checkout,
    guardar_cantidad, limpiar_carrito,
)
from .throttling import CatalogoAnonThrottle, CatalogoUserThrottle, CheckoutThrottle, SearchThrottle

CATALOGO_THROTTLES = [CatalogoAnonThrottle, CatalogoUserThrottle]
EJEMPLO_CHECKOUT = OpenApiExample(
    "Datos de envío", value={"direccion_envio": "Av. Los Andes 420, Huancayo", "metodo_pago": "tarjeta"},
    request_only=True,
)


class PaginacionProductos(PageNumberPagination):
    page_size = 24


class PaginacionOrdenes(LimitOffsetPagination):
    default_limit = 50


@extend_schema_view(
    create=extend_schema(examples=[OpenApiExample(
        "Alta de producto",
        value={
            "sku": "TEC-SSD-001", "nombre": "SSD NVMe 1 TB",
            "descripcion": "SSD M.2 PCIe 4.0", "marca": "Kingston",
            "categoria_id": 1, "precio": "389.90", "descuento": "10.00",
            "stock": 8, "imagenes": [], "especificaciones": {"capacidad": "1 TB"},
        },
        request_only=True,
    )]),
)
class ProductoViewSet(viewsets.ModelViewSet):
    promedio = (
        Resena.objects.filter(producto_id=OuterRef("pk"))
        .order_by().values("producto_id").annotate(promedio=Avg("calificacion")).values("promedio")
    )
    queryset = Producto.objects.select_related("categoria").annotate(rating_promedio=Subquery(promedio))
    serializer_class = ProductoSerializer
    permission_classes = [PuedeVender]
    throttle_classes = CATALOGO_THROTTLES + [SearchThrottle]
    pagination_class = PaginacionProductos
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ProductoFilter
    search_fields = ("nombre", "descripcion", "marca")
    ordering_fields = ("precio", "fecha_creacion", "rating_promedio")
    ordering = ("id",)

    def perform_create(self, serializer):
        serializer.save(vendedor=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in ("update", "partial_update", "destroy"):
            return queryset.select_for_update(of=("self",))
        return queryset

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        try:
            super().perform_destroy(instance)
        except ProtectedError as error:
            raise ValidationError({"producto": "El producto tiene historial de órdenes."}) from error

    @extend_schema(responses=ResenaSerializer(many=True))
    @action(detail=True, methods=["get"])
    def resenas(self, request, pk=None):
        producto = self.get_object()
        pagina = self.paginate_queryset(producto.resenas.all())
        return self.get_paginated_response(ResenaSerializer(pagina, many=True).data)


class VendedorViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = get_user_model().objects.filter(productos_tecnomarket__isnull=False).distinct()
    serializer_class = VendedorSerializer
    permission_classes = [AllowAny]
    throttle_classes = CATALOGO_THROTTLES


class CarritoViewSet(viewsets.GenericViewSet):
    serializer_class = CarritoSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [CatalogoUserThrottle]
    pagination_class = None

    def mostrar(self):
        carrito, _ = Carrito.objects.get_or_create(usuario=self.request.user)
        items = list(carrito.items.select_related("producto"))
        importes = calcular_importes(items)
        cupon = carrito.cupon
        descuento = calcular_importes(items, cupon) if cupon and cupon.activo else importes
        datos = {
            "usuario": carrito.usuario_id,
            "items": items,
            "cantidad_items": sum(item.cantidad for item in items),
            "cupon": cupon.codigo if cupon and cupon.activo else None,
            "subtotal": importes.subtotal,
            "impuestos": importes.impuestos,
            "total": importes.total,
            "total_con_descuento": descuento.total,
        }
        return Response(self.get_serializer(datos).data)

    @extend_schema(responses=forced_singular_serializer(CarritoSerializer))
    def list(self, request):
        return self.mostrar()

    @extend_schema(request=CantidadCarritoSerializer, responses=CarritoSerializer)
    @action(detail=False, methods=["post"])
    def agregar(self, request):
        datos = CantidadCarritoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        guardar_cantidad(request.user, sumar=True, **datos.validated_data)
        return self.mostrar()

    @extend_schema(request=CantidadCarritoSerializer, responses=CarritoSerializer)
    @action(detail=False, methods=["post"])
    def actualizar(self, request):
        datos = CantidadCarritoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        guardar_cantidad(request.user, **datos.validated_data)
        return self.mostrar()

    @extend_schema(request=ProductoCarritoSerializer, responses=CarritoSerializer)
    @action(detail=False, methods=["post"])
    def eliminar(self, request):
        datos = ProductoCarritoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        limpiar_carrito(request.user, **datos.validated_data)
        return self.mostrar()

    @extend_schema(request=None, responses=CarritoSerializer)
    @action(detail=False, methods=["post"])
    def vaciar(self, request):
        limpiar_carrito(request.user)
        return self.mostrar()

    @extend_schema(request=AplicarCuponSerializer, responses=CarritoSerializer)
    @action(detail=False, methods=["post"], url_path="aplicar-cupon")
    def aplicar_cupon(self, request):
        datos = AplicarCuponSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        codigo = datos.validated_data["codigo"].upper()
        cupon = Cupon.objects.filter(codigo=codigo, activo=True).first() if codigo else None
        if codigo and cupon is None:
            raise ValidationError({"codigo": "El cupón no está disponible."})
        aplicar_cupon(request.user, cupon)
        return self.mostrar()

    @extend_schema(request=CheckoutSerializer, responses={201: OrdenSerializer}, examples=[EJEMPLO_CHECKOUT])
    @action(detail=False, methods=["post"], throttle_classes=[CatalogoUserThrottle, CheckoutThrottle])
    def checkout(self, request):
        return crear_orden_desde_carrito(request)


def crear_orden_desde_carrito(request):
    datos = CheckoutSerializer(data=request.data)
    datos.is_valid(raise_exception=True)
    orden = checkout(usuario=request.user, **datos.validated_data)
    registrar_evento("orden.creada", actor_id=request.user.pk, recurso_id=orden.pk)
    return Response(OrdenSerializer(orden).data, status=status.HTTP_201_CREATED)


class OrdenViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Orden.objects.prefetch_related("items")
    serializer_class = OrdenSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [CatalogoUserThrottle]
    pagination_class = PaginacionOrdenes

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        usuario = self.request.user
        if self.action == "mis_ordenes":
            return queryset.filter(usuario=usuario)
        if usuario.is_staff:
            return queryset
        if self.action == "partial_update":
            return queryset.filter(Exists(ItemOrden.objects.filter(orden_id=OuterRef("pk"), vendedor=usuario)))
        return queryset.filter(usuario=usuario)

    def get_throttles(self):
        if self.action == "create":
            return [CatalogoUserThrottle(), CheckoutThrottle()]
        return super().get_throttles()

    @extend_schema(request=CheckoutSerializer, responses={201: OrdenSerializer}, examples=[EJEMPLO_CHECKOUT])
    def create(self, request):
        return crear_orden_desde_carrito(request)

    @extend_schema(request=EstadoOrdenSerializer, responses=OrdenSerializer)
    def partial_update(self, request, pk=None):
        if not es_vendedor(request.user):
            raise PermissionDenied("Solo un vendedor o administrador puede actualizar la orden.")
        orden = self.get_object()
        datos = EstadoOrdenSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        orden = cambiar_estado(orden.pk, datos.validated_data["estado"], request.user)
        registrar_evento(f"orden.{orden.estado}", actor_id=request.user.pk, recurso_id=orden.pk)
        return Response(self.get_serializer(orden).data)

    @extend_schema(request=None, responses=OrdenSerializer)
    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        orden = cancelar_orden(self.get_object().pk)
        registrar_evento("orden.cancelada", actor_id=request.user.pk, recurso_id=orden.pk)
        return Response(self.get_serializer(orden).data)

    @extend_schema(responses=OrdenSerializer(many=True))
    @action(detail=False, methods=["get"], url_path="mis-ordenes")
    def mis_ordenes(self, request):
        return self.list(request)


class ResenaViewSet(mixins.ListModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    queryset = Resena.objects.all()
    serializer_class = ResenaSerializer
    throttle_classes = CATALOGO_THROTTLES

    def get_permissions(self):
        if self.action == "create":
            return [EsCompradorVerificado()]
        if self.action == "destroy":
            return [IsAuthenticated(), IsOwnerOrReadOnly()]
        return [AllowAny()]

    @extend_schema(
        request=CrearResenaSerializer,
        responses={201: ResenaSerializer},
        examples=[OpenApiExample(
            "Reseña de producto",
            value={"producto": 1, "calificacion": 5, "titulo": "Muy rápido", "comentario": "Buen rendimiento."},
            request_only=True,
        )],
    )
    def create(self, request):
        datos = CrearResenaSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        producto = datos.validated_data["producto"]
        self.check_object_permissions(request, producto)
        resena, creada = Resena.objects.get_or_create(
            usuario=request.user, producto=producto,
            defaults={campo: valor for campo, valor in datos.validated_data.items() if campo != "producto"},
        )
        if not creada:
            raise ValidationError({"producto": "Ya publicaste una reseña para este producto."})
        registrar_evento("resena.creada", actor_id=request.user.pk, recurso_id=resena.pk)
        return Response(self.get_serializer(resena).data, status=status.HTTP_201_CREATED)
