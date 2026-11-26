from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from django.db import transaction
from django.db.models import F
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Carrito, ItemOrden, Orden, Producto

IGV = Decimal("0.18")
COMPRAS_VERIFICADAS = (Orden.Estado.PAGADA, Orden.Estado.ENVIADA, Orden.Estado.ENTREGADA)
SIGUIENTE_ESTADO = {
    Orden.Estado.PENDIENTE: Orden.Estado.PAGADA,
    Orden.Estado.PAGADA: Orden.Estado.ENVIADA,
    Orden.Estado.ENVIADA: Orden.Estado.ENTREGADA,
}


def redondear(importe):
    return importe.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def precio_producto(producto):
    return redondear(producto.precio * (1 - producto.descuento / Decimal(100)))


@dataclass
class Importes:
    subtotal: Decimal
    descuento: Decimal
    impuestos: Decimal
    total: Decimal


def calcular_importes(items, cupon=None):
    subtotal = sum(
        (precio_producto(item.producto) * item.cantidad for item in items),
        Decimal("0.00"),
    )
    descuento = redondear(subtotal * cupon.descuento / 100) if cupon and cupon.activo else Decimal("0.00")
    base = subtotal - descuento
    impuestos = redondear(base * IGV)
    return Importes(subtotal, descuento, impuestos, base + impuestos)


def bloquear_carrito(usuario):
    carrito, _ = Carrito.objects.select_for_update().get_or_create(usuario=usuario)
    return carrito


@transaction.atomic
def guardar_cantidad(usuario, producto, cantidad, *, sumar=False):
    carrito = bloquear_carrito(usuario)
    producto = Producto.objects.select_for_update().get(pk=producto.pk)
    item = carrito.items.filter(producto=producto).first()
    if sumar and item is not None:
        cantidad += item.cantidad
    if cantidad > producto.stock:
        raise ValidationError({"cantidad": "La cantidad supera el stock disponible."})
    carrito.items.update_or_create(producto=producto, defaults={"cantidad": cantidad})


@transaction.atomic
def limpiar_carrito(usuario, producto=None):
    carrito = bloquear_carrito(usuario)
    if producto is not None:
        carrito.items.filter(producto=producto).delete()
        return
    carrito.items.all().delete()
    carrito.cupon = None
    carrito.save(update_fields=["cupon"])


@transaction.atomic
def aplicar_cupon(usuario, cupon):
    carrito = bloquear_carrito(usuario)
    carrito.cupon = cupon
    carrito.save(update_fields=["cupon"])


@transaction.atomic
def checkout(*, usuario, direccion_envio, metodo_pago):
    carrito = bloquear_carrito(usuario)
    items = list(
        carrito.items.select_related("producto")
        .select_for_update(of=("producto",))
        .order_by("producto_id")
    )
    if not items:
        raise ValidationError({"carrito": "Agrega al menos un producto antes de comprar."})
    for item in items:
        if item.cantidad > item.producto.stock:
            raise ValidationError({"carrito": f"Stock insuficiente para {item.producto.sku}."})
    if carrito.cupon and not carrito.cupon.activo:
        raise ValidationError({"cupon": "El cupón del carrito ya no está activo."})

    importes = calcular_importes(items, carrito.cupon)
    orden = Orden.objects.create(
        usuario=usuario, direccion_envio=direccion_envio, metodo_pago=metodo_pago,
        subtotal=importes.subtotal, descuento=importes.descuento,
        impuestos=importes.impuestos, total=importes.total,
    )
    ItemOrden.objects.bulk_create([
        ItemOrden(
            orden=orden, producto=item.producto, vendedor_id=item.producto.vendedor_id,
            sku=item.producto.sku, nombre=item.producto.nombre,
            precio_unitario=precio_producto(item.producto), cantidad=item.cantidad,
        )
        for item in items
    ])
    for item in items:
        Producto.objects.filter(pk=item.producto_id).update(stock=F("stock") - item.cantidad)
    carrito.items.all().delete()
    carrito.cupon = None
    carrito.save(update_fields=["cupon"])
    return orden


@transaction.atomic
def cambiar_estado(orden_id, estado, usuario):
    orden = Orden.objects.select_for_update().get(pk=orden_id)
    if not usuario.is_staff and orden.items.exclude(vendedor=usuario).exists():
        raise PermissionDenied("Solo un administrador puede actualizar una orden con varios vendedores.")
    if SIGUIENTE_ESTADO.get(orden.estado) != estado:
        raise ValidationError({"estado": "Transición de estado inválida."})
    orden.estado = estado
    if estado == Orden.Estado.ENVIADA:
        orden.numero_seguimiento = f"TM-{uuid4().hex[:16].upper()}"
    orden.save(update_fields=["estado", "numero_seguimiento"])
    return orden


@transaction.atomic
def cancelar_orden(orden_id):
    orden = Orden.objects.select_for_update().get(pk=orden_id)
    if orden.estado != Orden.Estado.PENDIENTE:
        raise ValidationError({"estado": "Solo se pueden cancelar órdenes pendientes."})
    orden.estado = Orden.Estado.CANCELADA
    orden.save(update_fields=["estado"])
    for item in orden.items.order_by("producto_id"):
        Producto.objects.filter(pk=item.producto_id).update(stock=F("stock") + item.cantidad)
    return orden


def tiene_compra_verificada(usuario, producto):
    return ItemOrden.objects.filter(
        producto=producto, orden__usuario=usuario, orden__estado__in=COMPRAS_VERIFICADAS
    ).exists()
