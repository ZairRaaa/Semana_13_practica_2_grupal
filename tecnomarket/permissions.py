from rest_framework.permissions import SAFE_METHODS, BasePermission

from .services import tiene_compra_verificada

GRUPO_VENDEDORES = "Vendedores"


def es_vendedor(usuario):
    return usuario.is_authenticated and (
        usuario.is_staff or usuario.groups.filter(name=GRUPO_VENDEDORES).exists()
    )


class PuedeVender(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        usuario = request.user
        if request.method == "DELETE":
            return usuario.is_staff
        return es_vendedor(usuario)

    def has_object_permission(self, request, view, producto):
        return (
            request.method in SAFE_METHODS
            or request.user.is_staff
            or request.user.pk == producto.vendedor_id
        )


class IsOwnerOrReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or request.user.is_staff or obj.usuario_id == request.user.pk


class EsCompradorVerificado(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, producto):
        return tiene_compra_verificada(request.user, producto)
