from rest_framework.permissions import SAFE_METHODS, BasePermission

GRUPO_VENDEDORES = "Vendedores"


class PuedeVender(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        usuario = request.user
        if request.method == "DELETE":
            return usuario.is_staff
        return usuario.is_authenticated and (
            usuario.is_staff or usuario.groups.filter(name=GRUPO_VENDEDORES).exists()
        )

    def has_object_permission(self, request, view, producto):
        return (
            request.method in SAFE_METHODS
            or request.user.is_staff
            or request.user.pk == producto.vendedor_id
        )
