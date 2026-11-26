from django.contrib import admin
from django.urls import include, path
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter

from biblioteca.serializers import TokenSerializer
from biblioteca.throttling import BibliotecaAnonThrottle, BibliotecaBurstThrottle
from biblioteca.views import LibroViewSet, PrestamoViewSet, UsuarioViewSet
from config.authentication import emitir_token, vencimiento
from config.auditoria import registrar_evento
from tecnomarket.views import CarritoViewSet, OrdenViewSet, ProductoViewSet, ResenaViewSet, VendedorViewSet


class SolicitarTokenView(ObtainAuthToken):
    authentication_classes = []
    throttle_classes = [BibliotecaAnonThrottle, BibliotecaBurstThrottle]

    @extend_schema(request=ObtainAuthToken.serializer_class, responses=TokenSerializer)
    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        usuario = serializer.validated_data["user"]
        token = emitir_token(usuario)
        registrar_evento("token.autenticado", actor_id=usuario.pk, recurso_id=usuario.pk)
        datos = TokenSerializer({"token": token.key, "expira_en": vencimiento(token)}).data
        return Response(datos, headers={"Cache-Control": "no-store"})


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
