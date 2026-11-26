from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from config.auditoria import registrar_evento

from .filters import LibroFilter
from .models import Libro, Perfil, Prestamo
from .permissions import IsOwnerOrReadOnly, PermisoCatalogo, PuedeCrearPrestamo
from .serializers import (
    CrearPrestamoSerializer, LibroSerializer, PerfilPrivadoSerializer,
    PerfilPublicoSerializer, PrestamoSerializer,
)
from .services import devolver_prestamo, registrar_prestamo
from .throttling import BibliotecaAnonThrottle, BibliotecaBurstThrottle, BibliotecaUserThrottle

BIBLIOTECA_THROTTLES = [BibliotecaAnonThrottle, BibliotecaUserThrottle, BibliotecaBurstThrottle]

EJEMPLO_LIBRO = {
    "isbn": "9780262046305",
    "titulo": "Introduction to Algorithms",
    "editorial": "MIT Press",
    "anio": 2022,
    "categoria": "ingenieria",
    "stock": 4,
    "ubicacion": "Piso 2, estante A",
}


@extend_schema_view(
    create=extend_schema(
        examples=[OpenApiExample("Alta de libro", value={**EJEMPLO_LIBRO, "autor_id": 1}, request_only=True)]
    ),
    retrieve=extend_schema(
        examples=[
            OpenApiExample(
                "Detalle de libro",
                value={
                    **EJEMPLO_LIBRO,
                    "id": 1,
                    "url": "http://127.0.0.1:8000/api/libros/1/",
                    "autor": {"id": 1, "nombre": "Thomas H. Cormen", "nacionalidad": "Estadounidense", "biografia": ""},
                    "disponible": True,
                },
                response_only=True,
            ),
        ]
    ),
)
class LibroViewSet(viewsets.ModelViewSet):
    queryset = Libro.objects.select_related("autor").all()
    serializer_class = LibroSerializer
    permission_classes = [PermisoCatalogo]
    throttle_classes = BIBLIOTECA_THROTTLES
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = LibroFilter
    search_fields = ("titulo", "autor__nombre")
    ordering_fields = ("anio", "titulo")
    ordering = ("id",)

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in ("update", "partial_update", "destroy"):
            return queryset.select_for_update(of=("self",))
        return queryset

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        try:
            super().perform_destroy(instance)
        except ProtectedError as error:
            raise ValidationError({"libro": "El libro tiene un historial de préstamos."}) from error


class PrestamoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Prestamo.objects.all()
    serializer_class = PrestamoSerializer
    throttle_classes = BIBLIOTECA_THROTTLES

    def get_permissions(self):
        if self.action in ("create", "devolver"):
            return [PuedeCrearPrestamo()]
        return [IsAuthenticated(), IsOwnerOrReadOnly()]

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        usuario = self.request.user
        if usuario.is_staff or self.action == "devolver":
            return queryset
        return queryset.filter(usuario_id=usuario.pk)

    @extend_schema(
        request=CrearPrestamoSerializer,
        responses={201: PrestamoSerializer},
        examples=[OpenApiExample(
            "Registro de préstamo",
            value={"usuario": 2, "libro": 1, "fecha_devolucion": "2026-12-15"},
            request_only=True,
        )],
    )
    def create(self, request):
        datos = CrearPrestamoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        prestamo = registrar_prestamo(**datos.validated_data)
        registrar_evento("prestamo.registrado", actor_id=request.user.pk, recurso_id=prestamo.pk)
        return Response(self.get_serializer(prestamo).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=PrestamoSerializer)
    @action(detail=True, methods=["post"])
    def devolver(self, request, pk=None):
        prestamo = devolver_prestamo(self.get_object())
        registrar_evento("prestamo.devolucion_solicitada", actor_id=request.user.pk, recurso_id=prestamo.pk)
        return Response(self.get_serializer(prestamo).data)

    @extend_schema(responses=PrestamoSerializer(many=True))
    @action(detail=False, methods=["get"], pagination_class=LimitOffsetPagination)
    def vencidos(self, request):
        queryset = self.get_queryset().filter(
            devuelto_en__isnull=True, fecha_devolucion__lt=timezone.localdate()
        )
        pagina = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(pagina, many=True).data)


class UsuarioViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Perfil.objects.select_related("usuario").order_by("usuario_id")
    serializer_class = PerfilPrivadoSerializer
    throttle_classes = BIBLIOTECA_THROTTLES
    lookup_field = "usuario_id"
    lookup_url_kwarg = "pk"

    def get_permissions(self):
        if self.action == "list":
            return [IsAdminUser()]
        return [IsAuthenticated(), IsOwnerOrReadOnly()]

    def get_serializer_class(self):
        if self.action == "list":
            return PerfilPublicoSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "list":
            return queryset
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        if not self.request.user.is_staff:
            queryset = queryset.filter(usuario_id=self.request.user.pk)
        return queryset.annotate(
            prestamos_activos=Count(
                "usuario__prestamos_biblioteca",
                filter=Q(usuario__prestamos_biblioteca__devuelto_en__isnull=True),
            ),
        ).prefetch_related("usuario__prestamos_biblioteca")

    @action(detail=False, methods=["get"])
    def perfil(self, request):
        perfil = get_object_or_404(self.get_queryset(), usuario_id=request.user.pk)
        return Response(self.get_serializer(perfil).data)
