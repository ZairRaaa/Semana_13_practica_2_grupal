from rest_framework.permissions import SAFE_METHODS, BasePermission

GRUPO_BIBLIOTECARIOS = "Bibliotecarios"


def es_bibliotecario(usuario):
    return usuario.is_authenticated and (
        usuario.is_staff or usuario.groups.filter(name=GRUPO_BIBLIOTECARIOS).exists()
    )


class PermisoCatalogo(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True

        if request.method == "DELETE":
            return request.user.is_staff
        return es_bibliotecario(request.user)


class PuedeCrearPrestamo(BasePermission):
    def has_permission(self, request, view):
        return es_bibliotecario(request.user)


class IsOwnerOrReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or (
            request.method in SAFE_METHODS and obj.usuario_id == request.user.pk
        )
