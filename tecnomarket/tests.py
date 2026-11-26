from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Categoria, Cupon, Orden, Producto
from .permissions import GRUPO_VENDEDORES


class CatalogoTestCase(APITestCase):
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


class ProductosTests(CatalogoTestCase):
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


class CompraTests(CatalogoTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        User = get_user_model()
        cls.comprador = User.objects.create_user(username="comprador")
        cls.otro_cliente = User.objects.create_user(username="otro-cliente")
        cls.checkout = reverse("carrito-checkout")
        cls.direccion = {"direccion_envio": "Jr. Lima 420, Huancayo", "metodo_pago": "tarjeta"}

    def agregar(self, cantidad=1):
        return self.client.post(
            reverse("carrito-agregar"), {"producto": self.producto.pk, "cantidad": cantidad}
        )

    def test_checkout_con_cupon_guarda_precios_y_vacia_carrito(self):
        self.client.force_authenticate(self.comprador)
        self.assertEqual(self.agregar(3).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.agregar(2).data["cantidad_items"], 2)
        Cupon.objects.create(codigo="BIENVENIDA10", descuento=Decimal("10"))
        carrito = self.client.post(reverse("carrito-aplicar-cupon"), {"codigo": "bienvenida10"})
        self.assertEqual(carrito.data["total_con_descuento"], "2850.01")
        orden = self.client.post(self.checkout, self.direccion)
        self.assertEqual(orden.status_code, status.HTTP_201_CREATED)
        self.assertEqual(orden.data["total"], carrito.data["total_con_descuento"])
        self.assertEqual(orden.data["items"][0]["precio_unitario"], "1341.81")
        self.assertEqual(self.client.get(reverse("carrito-list")).data["cantidad_items"], 0)
        self.assertEqual(self.client.post(self.checkout, self.direccion).status_code, status.HTTP_400_BAD_REQUEST)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 0)
        self.producto.precio = Decimal("1800")
        self.producto.save(update_fields=["precio"])
        detalle = reverse("orden-detail", args=[orden.data["id"]])
        self.assertEqual(self.client.get(detalle).data["items"][0]["precio_unitario"], "1341.81")
        self.client.force_authenticate(self.otro_cliente)
        self.assertEqual(self.client.get(detalle).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(reverse("carrito-list")).data["cantidad_items"], 0)

    def test_checkout_revalida_stock_y_cancelacion_repone_una_vez(self):
        self.client.force_authenticate(self.comprador)
        self.agregar(2)
        self.client.force_authenticate(self.otro_cliente)
        self.agregar()
        self.client.post(self.checkout, self.direccion)
        self.client.force_authenticate(self.comprador)
        self.assertEqual(self.client.post(self.checkout, self.direccion).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(reverse("carrito-list")).data["cantidad_items"], 2)
        self.client.post(reverse("carrito-actualizar"), {"producto": self.producto.pk, "cantidad": 1})
        orden = self.client.post(reverse("orden-list"), self.direccion)
        self.assertEqual(orden.status_code, status.HTTP_201_CREATED)
        cancelar = reverse("orden-cancelar", args=[orden.data["id"]])
        self.assertEqual(self.client.post(cancelar).data["estado"], Orden.Estado.CANCELADA)
        self.assertEqual(self.client.post(cancelar).status_code, status.HTTP_400_BAD_REQUEST)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 1)

    def test_compra_verificada_rating_y_seguimiento(self):
        self.client.force_authenticate(self.comprador)
        resenas = reverse("resena-list")
        datos = {"producto": self.producto.pk, "calificacion": 5, "titulo": "Buena compra", "comentario": "Llegó bien."}
        self.assertEqual(self.client.post(resenas, datos).status_code, status.HTTP_403_FORBIDDEN)
        self.agregar()
        orden = self.client.post(self.checkout, self.direccion)
        detalle = reverse("orden-detail", args=[orden.data["id"]])
        self.assertEqual(self.client.patch(detalle, {"estado": "pagada"}).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.otro_vendedor)
        self.assertEqual(self.client.patch(detalle, {"estado": "pagada"}).status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(self.vendedor)
        self.assertEqual(self.client.patch(detalle, {"estado": "enviada"}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.patch(detalle, {"estado": "pagada"}).status_code, status.HTTP_200_OK)
        envio = self.client.patch(detalle, {"estado": "enviada"})
        self.assertTrue(envio.data["numero_seguimiento"].startswith("TM-"))
        self.client.force_authenticate(self.comprador)
        self.assertEqual(self.client.post(resenas, {**datos, "calificacion": 6}).status_code, status.HTTP_400_BAD_REQUEST)
        resena = self.client.post(resenas, datos)
        self.assertEqual(resena.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resena.data["es_compra_verificada"])
        self.assertEqual(self.client.post(resenas, datos).status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(self.otro_cliente)
        borrar = reverse("resena-detail", args=[resena.data["id"]])
        self.assertEqual(self.client.delete(borrar).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.detalle).data["rating_promedio"], 5)
        producto_resenas = reverse("producto-resenas", args=[self.producto.pk])
        self.assertEqual(self.client.get(producto_resenas).data["count"], 1)

    def test_checkout_comparte_limite_entre_las_dos_rutas(self):
        self.client.force_authenticate(self.comprador)
        for _ in range(10):
            self.assertEqual(self.client.post(self.checkout, self.direccion).status_code, status.HTTP_400_BAD_REQUEST)
        with self.assertLogs("tecnomarket.throttling", level="WARNING"):
            respuesta = self.client.post(reverse("orden-list"), self.direccion)
        self.assertEqual(respuesta.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
