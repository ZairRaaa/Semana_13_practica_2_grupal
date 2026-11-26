from django.contrib import admin
from django.urls import include, path
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.routers import DefaultRouter

from biblioteca.serializers import TokenSerializer
from biblioteca.throttling import BibliotecaAnonThrottle, BibliotecaBurstThrottle
from biblioteca.views import LibroViewSet, PrestamoViewSet, UsuarioViewSet
from tecnomarket.views import CarritoViewSet, OrdenViewSet, ProductoViewSet, ResenaViewSet, VendedorViewSet


class SolicitarTokenView(ObtainAuthToken):
    throttle_classes = [BibliotecaAnonThrottle, BibliotecaBurstThrottle]

    @extend_schema(request=ObtainAuthToken.serializer_class, responses=TokenSerializer)
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


router = DefaultRouter()
router.register("libros", LibroViewSet)
router.register("prestamos", PrestamoViewSet)
router.register("usuarios", UsuarioViewSet, basename="usuario")
router.register("productos", ProductoViewSet)
router.register("vendedores", VendedorViewSet, basename="vendedor")
router.register("carrito", CarritoViewSet, basename="carrito")
router.register("ordenes", OrdenViewSet)
router.register("resenas", ResenaViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/token/", SolicitarTokenView.as_view(), name="api-token"),
    path("api/", include(router.urls)),
]
