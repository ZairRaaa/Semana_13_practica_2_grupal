from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Categoria, Producto
from .permissions import GRUPO_VENDEDORES


class ProductosTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        grupo = Group.objects.create(name=GRUPO_VENDEDORES)
        cls.vendedor = User.objects.create_user(username="vendedor", email="privado@example.test")
        cls.otro_vendedor = User.objects.create_user(username="otro")
        cls.admin = User.objects.create_user(username="admin", is_staff=True)
        cls.vendedor.groups.add(grupo)
        cls.otro_vendedor.groups.add(grupo)
        cls.categoria = Categoria.objects.create(nombre="Laptops", slug="laptops")
        cls.producto = Producto.objects.create(
            sku="TEST-1", nombre="Laptop Gaming", descripcion="Equipo de prueba", marca="Dell",
            categoria=cls.categoria, vendedor=cls.vendedor, precio=Decimal("1490.90"),
            descuento=Decimal("10"), stock=2,
        )
        cls.lista = reverse("producto-list")
        cls.detalle = reverse("producto-detail", args=[cls.producto.pk])

    def setUp(self):
        cache.clear()

    def test_catalogo_publico_con_filtros_y_vendedor(self):
        respuesta = self.client.get(self.lista, {
            "categoria": "laptops", "marca": "dell", "precio_min": "1000",
            "precio_max": "1600", "disponible": "true", "search": "gaming", "ordering": "-precio",
        })
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["count"], 1)
        producto = respuesta.data["results"][0]
        self.assertEqual(producto["precio_con_descuento"], "1341.81")
        self.assertEqual(producto["categoria"]["slug"], "laptops")
        enlace = reverse("vendedor-detail", args=[self.vendedor.pk])
        self.assertTrue(producto["vendedor"].endswith(enlace))
        self.assertNotIn("email", self.client.get(enlace).data)
        self.assertEqual(self.client.get(self.lista, {"precio_max": 100}).data["count"], 0)

    def test_validacion_y_escritura_por_vendedor(self):
        datos = {
            "sku": "TEST-2", "nombre": "Monitor", "descripcion": "Prueba", "marca": "LG",
            "categoria_id": self.categoria.pk, "precio": "850", "stock": 2,
        }
        self.assertEqual(self.client.post(self.lista, datos, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(self.otro_vendedor)
        self.assertEqual(self.client.patch(self.detalle, {"stock": 9}).status_code, status.HTTP_403_FORBIDDEN)
        fallido = self.client.post(self.lista, {**datos, "imagenes": ["hola"]}, format="json")
        self.assertEqual(fallido.status_code, status.HTTP_400_BAD_REQUEST)
        nuevo = self.client.post(self.lista, {**datos, "vendedor": self.vendedor.pk}, format="json")
        self.assertEqual(nuevo.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Producto.objects.get(sku="TEST-2").vendedor_id, self.otro_vendedor.pk)
        self.client.force_authenticate(self.vendedor)
        self.assertEqual(self.client.patch(self.detalle, {"stock": 9}).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(self.detalle).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(self.detalle).status_code, status.HTTP_204_NO_CONTENT)
