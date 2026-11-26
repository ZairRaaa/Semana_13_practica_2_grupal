from django.contrib.auth import get_user_model
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import filters, mixins, viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny

from .filters import ProductoFilter
from .models import Producto
from .permissions import PuedeVender
from .serializers import ProductoSerializer, VendedorSerializer
from .throttling import CatalogoAnonThrottle, CatalogoUserThrottle, SearchThrottle

CATALOGO_THROTTLES = [CatalogoAnonThrottle, CatalogoUserThrottle]


class PaginacionProductos(PageNumberPagination):
    page_size = 24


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
    queryset = Producto.objects.select_related("categoria", "vendedor").all()
    serializer_class = ProductoSerializer
    permission_classes = [PuedeVender]
    throttle_classes = CATALOGO_THROTTLES + [SearchThrottle]
    pagination_class = PaginacionProductos
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ProductoFilter
    search_fields = ("nombre", "descripcion", "marca")
    ordering_fields = ("precio", "fecha_creacion")
    ordering = ("id",)

    def perform_create(self, serializer):
        serializer.save(vendedor=self.request.user)


class VendedorViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = get_user_model().objects.filter(productos_tecnomarket__isnull=False).distinct()
    serializer_class = VendedorSerializer
    permission_classes = [AllowAny]
    throttle_classes = CATALOGO_THROTTLES
