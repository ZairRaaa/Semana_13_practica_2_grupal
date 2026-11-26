from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Categoria(models.Model):
    nombre = models.CharField(max_length=120)
    slug = models.SlugField(max_length=120, unique=True)
    descripcion = models.TextField(blank=True)
    imagen = models.URLField(blank=True)

    def __str__(self):
        return self.nombre


class Cupon(models.Model):
    codigo = models.CharField(max_length=24, unique=True)
    descuento = models.DecimalField(
        max_digits=5, decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    activo = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(descuento__gte=0, descuento__lte=100), name="cupon_descuento_valido"
            ),
        ]

    def __str__(self):
        return self.codigo


class Carrito(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="carrito_tecnomarket"
    )
    cupon = models.ForeignKey(Cupon, null=True, blank=True, on_delete=models.SET_NULL)


class ItemCarrito(models.Model):
    carrito = models.ForeignKey(Carrito, on_delete=models.CASCADE, related_name="items")
    producto = models.ForeignKey("Producto", on_delete=models.CASCADE)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["producto_id"]
        constraints = [
            models.UniqueConstraint(fields=["carrito", "producto"], name="carrito_producto_unico"),
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="carrito_cantidad_positiva"),
        ]


class Orden(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        PAGADA = "pagada", "Pagada"
        ENVIADA = "enviada", "Enviada"
        ENTREGADA = "entregada", "Entregada"
        CANCELADA = "cancelada", "Cancelada"

    class MetodoPago(models.TextChoices):
        TARJETA = "tarjeta", "Tarjeta"
        TRANSFERENCIA = "transferencia", "Transferencia"
        CONTRAENTREGA = "contraentrega", "Contraentrega"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ordenes_tecnomarket"
    )
    direccion_envio = models.CharField(max_length=250)
    metodo_pago = models.CharField(max_length=16, choices=MetodoPago.choices)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    subtotal = models.DecimalField(max_digits=22, decimal_places=2)
    descuento = models.DecimalField(max_digits=22, decimal_places=2)
    impuestos = models.DecimalField(max_digits=22, decimal_places=2)
    total = models.DecimalField(max_digits=22, decimal_places=2)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    numero_seguimiento = models.CharField(max_length=28, blank=True)

    class Meta:
        ordering = ["-fecha_creacion", "-id"]


class ItemOrden(models.Model):
    orden = models.ForeignKey(Orden, on_delete=models.CASCADE, related_name="items")
    producto = models.ForeignKey("Producto", on_delete=models.PROTECT, related_name="ventas")
    vendedor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    sku = models.CharField(max_length=40)
    nombre = models.CharField(max_length=180)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="orden_cantidad_positiva"),
        ]


class Resena(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    producto = models.ForeignKey("Producto", on_delete=models.CASCADE, related_name="resenas")
    calificacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    titulo = models.CharField(max_length=140)
    comentario = models.TextField()
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_creacion", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["usuario", "producto"], name="resena_compra_unica"),
            models.CheckConstraint(
                condition=Q(calificacion__gte=1, calificacion__lte=5), name="resena_calificacion_valida"
            ),
        ]


class Producto(models.Model):
    sku = models.CharField(max_length=40, unique=True)
    nombre = models.CharField(max_length=180)
    descripcion = models.TextField()
    marca = models.CharField(max_length=80, db_index=True)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="productos")
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="productos_tecnomarket"
    )
    precio = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    descuento = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    stock = models.PositiveIntegerField(default=0)
    imagenes = models.JSONField(default=list, blank=True)
    especificaciones = models.JSONField(default=dict, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=Q(precio__gte=0), name="producto_precio_valido"),
            models.CheckConstraint(
                condition=Q(descuento__gte=0, descuento__lte=100), name="producto_descuento_valido"
            ),
        ]

    def __str__(self):
        return self.nombre
