from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class Autor(models.Model):
    nombre = models.CharField(max_length=180)
    nacionalidad = models.CharField(max_length=100)
    biografia = models.TextField(blank=True)

    def __str__(self):
        return self.nombre


class Libro(models.Model):
    isbn = models.CharField("ISBN", max_length=17, unique=True)
    titulo = models.CharField("título", max_length=250)
    autor = models.ForeignKey(Autor, on_delete=models.PROTECT, related_name="libros")
    editorial = models.CharField(max_length=150)
    anio = models.PositiveSmallIntegerField("año", db_index=True)
    categoria = models.SlugField("categoría", max_length=100)
    stock = models.PositiveIntegerField(default=0)
    ubicacion = models.CharField("ubicación", max_length=150)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.titulo


class Perfil(models.Model):
    class Tipo(models.TextChoices):
        ESTUDIANTE = "estudiante", "Estudiante"
        DOCENTE = "docente", "Docente"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil_biblioteca"
    )
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    carrera = models.CharField(max_length=120)
    telefono = models.CharField(max_length=30, blank=True)


class Prestamo(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="prestamos_biblioteca"
    )
    libro = models.ForeignKey(Libro, on_delete=models.PROTECT, related_name="prestamos")
    fecha_prestamo = models.DateField(default=timezone.localdate, editable=False)
    fecha_devolucion = models.DateField()
    devuelto_en = models.DateField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-fecha_prestamo", "-id"]
        indexes = [
            models.Index(fields=["usuario", "devuelto_en"], name="prestamo_usuario_abierto_idx"),
            models.Index(fields=["devuelto_en", "fecha_devolucion"], name="prestamo_vencimiento_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_devolucion__gte=F("fecha_prestamo")), name="prestamo_plazo_valido"
            ),
        ]

    @property
    def estado(self):
        if self.devuelto_en is not None:
            return "devuelto"
        if self.fecha_devolucion < timezone.localdate():
            return "vencido"
        return "activo"
