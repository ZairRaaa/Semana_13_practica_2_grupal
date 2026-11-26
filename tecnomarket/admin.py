from django.contrib import admin

from .models import Categoria, Cupon, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("nombre",)}
    search_fields = ("nombre",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("sku", "nombre", "marca", "categoria", "precio", "stock")
    list_filter = ("categoria", "marca")
    search_fields = ("sku", "nombre")
    autocomplete_fields = ("categoria", "vendedor")


@admin.register(Cupon)
class CuponAdmin(admin.ModelAdmin):
    list_display = ("codigo", "descuento", "activo")
    list_filter = ("activo",)
