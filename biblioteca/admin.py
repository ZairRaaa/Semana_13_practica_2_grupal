from django.contrib import admin

from .models import Autor, Libro, Perfil, Prestamo


@admin.register(Autor)
class AutorAdmin(admin.ModelAdmin):
    search_fields = ("nombre",)


@admin.register(Libro)
class LibroAdmin(admin.ModelAdmin):
    list_display = ("isbn", "titulo", "autor", "categoria", "anio", "stock")
    list_filter = ("categoria", "anio")
    search_fields = ("isbn", "titulo", "autor__nombre")
    autocomplete_fields = ("autor",)


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "tipo", "carrera")
    search_fields = ("usuario__username", "usuario__first_name", "usuario__last_name")


@admin.register(Prestamo)
class PrestamoAdmin(admin.ModelAdmin):
    list_display = ("libro", "usuario", "fecha_devolucion", "devuelto_en")
    search_fields = ("usuario__username", "libro__titulo")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
