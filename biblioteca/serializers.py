from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Autor, Libro, Perfil, Prestamo


class AutorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Autor
        fields = ("id", "nombre", "nacionalidad", "biografia")


class LibroSerializer(serializers.ModelSerializer):
    url = serializers.HyperlinkedIdentityField(view_name="libro-detail")
    autor = AutorSerializer(read_only=True)
    autor_id = serializers.PrimaryKeyRelatedField(
        source="autor", queryset=Autor.objects.all(), write_only=True
    )
    disponible = serializers.SerializerMethodField()

    class Meta:
        model = Libro
        fields = (
            "id", "url", "isbn", "titulo", "autor", "autor_id", "editorial",
            "anio", "categoria", "stock", "ubicacion", "disponible",
        )

    def get_disponible(self, libro) -> bool:
        return libro.stock > 0


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField()
    expira_en = serializers.DateTimeField()


class PrestamoSerializer(serializers.ModelSerializer):
    usuario = serializers.PrimaryKeyRelatedField(read_only=True)
    libro = serializers.PrimaryKeyRelatedField(read_only=True)
    estado = serializers.ChoiceField(choices=("activo", "devuelto", "vencido"), read_only=True)
    dias_restantes = serializers.SerializerMethodField()
    multa = serializers.SerializerMethodField()

    class Meta:
        model = Prestamo
        fields = (
            "id", "usuario", "libro", "fecha_prestamo", "fecha_devolucion",
            "devuelto_en", "estado", "dias_restantes", "multa",
        )

    def get_dias_restantes(self, prestamo) -> int:
        referencia = prestamo.devuelto_en or timezone.localdate()
        return (prestamo.fecha_devolucion - referencia).days

    @extend_schema_field(serializers.DecimalField(max_digits=10, decimal_places=2))
    def get_multa(self, prestamo):
        dias_atraso = max(0, -self.get_dias_restantes(prestamo))
        return f"{Decimal('2.00') * dias_atraso:.2f}"


class CrearPrestamoSerializer(serializers.Serializer):
    usuario = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True, perfil_biblioteca__isnull=False)
    )
    libro = serializers.PrimaryKeyRelatedField(queryset=Libro.objects.all())
    fecha_devolucion = serializers.DateField()

    def validate_fecha_devolucion(self, fecha):
        if fecha < timezone.localdate():
            raise serializers.ValidationError("La fecha no puede ser anterior a hoy.")
        return fecha


class PerfilPublicoSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="usuario_id", read_only=True)
    nombre = serializers.SerializerMethodField()

    class Meta:
        model = Perfil
        fields = ("id", "nombre", "tipo", "carrera")

    def get_nombre(self, perfil) -> str:
        return perfil.usuario.get_full_name() or perfil.usuario.get_username()


class PerfilPrivadoSerializer(PerfilPublicoSerializer):
    email = serializers.EmailField(source="usuario.email", read_only=True)
    historial = PrestamoSerializer(source="usuario.prestamos_biblioteca", many=True, read_only=True)
    prestamos_activos = serializers.IntegerField(read_only=True)

    class Meta(PerfilPublicoSerializer.Meta):
        fields = PerfilPublicoSerializer.Meta.fields + ("email", "telefono", "historial", "prestamos_activos")
