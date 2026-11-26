from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Libro, Prestamo


@transaction.atomic
def registrar_prestamo(*, usuario, libro, fecha_devolucion, fecha_prestamo=None):
    get_user_model().objects.select_for_update().get(pk=usuario.pk)
    abiertos = Prestamo.objects.filter(usuario=usuario, devuelto_en__isnull=True).count()
    if abiertos >= 5:
        raise ValidationError({"usuario": "El usuario ya tiene cinco préstamos sin devolver."})

    actualizado = Libro.objects.filter(pk=libro.pk, stock__gt=0).update(stock=F("stock") - 1)
    if not actualizado:
        raise ValidationError({"libro": "El libro no tiene stock disponible."})

    return Prestamo.objects.create(
        usuario=usuario, libro=libro, fecha_devolucion=fecha_devolucion,
        fecha_prestamo=fecha_prestamo or timezone.localdate(),
    )


@transaction.atomic
def devolver_prestamo(prestamo, *, fecha=None):
    prestamo = Prestamo.objects.select_for_update().get(pk=prestamo.pk)
    if prestamo.devuelto_en is None:
        prestamo.devuelto_en = fecha or timezone.localdate()
        prestamo.save(update_fields=["devuelto_en"])
        Libro.objects.filter(pk=prestamo.libro_id).update(stock=F("stock") + 1)
    return prestamo
