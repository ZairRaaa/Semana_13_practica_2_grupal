from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Autor, Libro, Perfil, Prestamo
from .permissions import GRUPO_BIBLIOTECARIOS


class CatalogoTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.autor = Autor.objects.create(nombre="Ada Lovelace", nacionalidad="Británica")
        cls.libro = Libro.objects.create(
            isbn="9780262046305",
            titulo="Algoritmos",
            autor=cls.autor,
            editorial="Editorial de prueba",
            anio=2022,
            categoria="ingenieria",
            stock=3,
            ubicacion="Piso 2, estante A",
        )
        cls.estudiante = get_user_model().objects.create_user(
            username="estudiante", password="clave-local-prueba"
        )
        cls.bibliotecario = get_user_model().objects.create_user(username="bibliotecario")
        cls.bibliotecario.groups.add(Group.objects.create(name=GRUPO_BIBLIOTECARIOS))
        cls.admin = get_user_model().objects.create_user(username="admin", is_staff=True)
        cls.lista = reverse("libro-list")
        cls.detalle = reverse("libro-detail", args=[cls.libro.pk])

    def setUp(self):
        cache.clear()

    def autenticar(self, usuario):
        token = Token.objects.create(user=usuario)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_detalle_publico_incluye_autor_y_enlace(self):
        respuesta = self.client.get(self.detalle)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["autor"]["nombre"], self.autor.nombre)
        self.assertTrue(respuesta.data["disponible"])
        self.assertTrue(respuesta.data["url"].endswith(self.detalle))

    def test_lista_combina_filtros_y_pagina_resultados_ordenados(self):
        Libro.objects.bulk_create(
            [
                Libro(
                    isbn=f"978000000{i:04d}", titulo=f"Volumen {i}", autor=self.autor,
                    editorial="Prueba", anio=2020 + i, categoria="ingenieria", stock=1,
                    ubicacion="Piso 1",
                )
                for i in range(22)
            ]
        )
        Libro.objects.filter(isbn="9780000000021").update(stock=0)
        filtros = {
            "categoria": "ingenieria", "anio__gte": 2020, "disponible": "true",
            "search": "lovelace", "ordering": "-anio",
        }
        primera = self.client.get(self.lista, filtros)
        segunda = self.client.get(self.lista, {**filtros, "page": 2})
        agotados = self.client.get(self.lista, {"disponible": "false"})
        self.assertEqual(primera.status_code, status.HTTP_200_OK)
        self.assertEqual(primera.data["count"], 22)
        self.assertEqual(len(primera.data["results"]), 20)
        self.assertEqual(primera.data["results"][0]["titulo"], "Volumen 20")
        self.assertEqual(len(segunda.data["results"]), 2)
        self.assertEqual(agotados.data["count"], 1)
        self.assertFalse(agotados.data["results"][0]["disponible"])

    def test_escritura_por_rol(self):
        self.assertEqual(self.client.post(self.lista, {}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.autenticar(self.estudiante)
        self.assertEqual(self.client.patch(self.detalle, {"stock": 2}).status_code, status.HTTP_403_FORBIDDEN)
        self.autenticar(self.bibliotecario)
        nuevo = self.client.post(
            self.lista,
            {
                "isbn": "9780201633610", "titulo": "Patrones de diseño",
                "autor_id": self.autor.pk, "editorial": "Prueba", "anio": 1994,
                "categoria": "ingenieria", "stock": 5, "ubicacion": "Piso 2",
            },
            format="json",
        )
        self.assertEqual(nuevo.status_code, status.HTTP_201_CREATED)
        self.assertEqual(nuevo.data["autor"]["id"], self.autor.pk)
        self.assertEqual(self.client.patch(self.detalle, {"stock": 0}).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(self.detalle).status_code, status.HTTP_403_FORBIDDEN)
        self.autenticar(self.admin)
        self.assertEqual(self.client.delete(self.detalle).status_code, status.HTTP_204_NO_CONTENT)

    def test_token_documentacion_y_cors(self):
        respuesta = self.client.post(
            reverse("api-token"), {"username": self.estudiante.username, "password": "clave-local-prueba"}
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data["token"], Token.objects.get(user=self.estudiante).key)
        for nombre in ("schema", "swagger-ui", "redoc"):
            self.assertEqual(self.client.get(reverse(nombre)).status_code, status.HTTP_200_OK)
        cors = self.client.get(self.lista, HTTP_ORIGIN="https://campus.uncp.edu.pe")
        self.assertEqual(cors["Access-Control-Allow-Origin"], "https://campus.uncp.edu.pe")
        self.assertEqual(cors["Access-Control-Allow-Credentials"], "true")
        otro = self.client.get(self.lista, HTTP_ORIGIN="https://ejemplo.org")
        self.assertNotIn("Access-Control-Allow-Origin", otro)

    def test_rafaga_devuelve_429(self):
        for _ in range(20):
            self.assertEqual(self.client.get(self.lista).status_code, status.HTTP_200_OK)
        with self.assertLogs("biblioteca.throttling", level="WARNING"):
            respuesta = self.client.get(self.lista)
        self.assertEqual(respuesta.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", respuesta)

    def test_token_vencido_se_rechaza_y_se_renueva_con_credenciales(self):
        self.autenticar(self.estudiante)
        token = Token.objects.get(user=self.estudiante)
        Token.objects.filter(pk=token.pk).update(created=timezone.now() - timedelta(hours=25))
        perfil = reverse("usuario-perfil")
        self.assertEqual(self.client.get(perfil).status_code, status.HTTP_401_UNAUTHORIZED)

        credenciales = {"username": self.estudiante.username, "password": "clave-local-prueba"}
        with self.assertLogs("api.auditoria", level="INFO") as registros:
            with self.captureOnCommitCallbacks(execute=True):
                respuesta = self.client.post(reverse("api-token"), credenciales)
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertNotEqual(respuesta.data["token"], token.key)
        self.assertIn("expira_en", respuesta.data)
        self.assertEqual(respuesta["Cache-Control"], "no-store")
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
        self.assertIn("evento=token.autenticado", registros.output[0])
        self.assertNotIn(respuesta.data["token"], registros.output[0])

        misma_sesion = self.client.post(reverse("api-token"), credenciales)
        self.assertEqual(misma_sesion.data["token"], respuesta.data["token"])


class PrestamosTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.lector = User.objects.create_user(username="lector", email="lector@example.test")
        cls.otro = User.objects.create_user(username="otro")
        cls.bibliotecario = User.objects.create_user(username="bibliotecario")
        cls.bibliotecario.groups.add(Group.objects.create(name=GRUPO_BIBLIOTECARIOS))
        cls.admin = User.objects.create_user(username="admin", is_staff=True)
        for usuario in (cls.lector, cls.otro):
            Perfil.objects.create(usuario=usuario, tipo=Perfil.Tipo.ESTUDIANTE, carrera="Sistemas")
        autor = Autor.objects.create(nombre="Ada Lovelace")
        cls.libro = Libro.objects.create(
            isbn="9780262046305", titulo="Algoritmos", autor=autor, editorial="Prueba",
            anio=2022, categoria="ingenieria", stock=1, ubicacion="Piso 2",
        )
        cls.lista = reverse("prestamo-list")

    def setUp(self):
        cache.clear()

    def registrar(self, usuario):
        return self.client.post(self.lista, {
            "libro": self.libro.pk, "usuario": usuario.pk,
            "fecha_devolucion": (timezone.localdate() + timedelta(days=7)).isoformat(),
        })

    def test_creacion_retorno_idempotente_y_stock(self):
        self.client.force_authenticate(self.lector)
        self.assertEqual(self.registrar(self.lector).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.bibliotecario)
        nuevo = self.registrar(self.lector)
        self.assertEqual(nuevo.status_code, status.HTTP_201_CREATED)
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.stock, 0)
        self.assertEqual(self.registrar(self.otro).status_code, status.HTTP_400_BAD_REQUEST)
        devolver = reverse("prestamo-devolver", args=[nuevo.data["id"]])
        for _ in range(2):
            respuesta = self.client.post(devolver)
            self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
            self.assertEqual(respuesta.data["estado"], "devuelto")
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.stock, 1)

    def test_limite_incluye_prestamos_vencidos(self):
        hoy = timezone.localdate()
        for _ in range(5):
            Prestamo.objects.create(
                usuario=self.lector, libro=self.libro, fecha_prestamo=hoy - timedelta(days=4),
                fecha_devolucion=hoy - timedelta(days=2),
            )
        self.client.force_authenticate(self.bibliotecario)
        respuesta = self.registrar(self.lector)
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("usuario", respuesta.data)
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.stock, 1)

    def test_privacidad_vencidos_y_multa_al_devolver(self):
        hoy = timezone.localdate()
        prestamo = Prestamo.objects.create(
            usuario=self.lector, libro=self.libro, fecha_prestamo=hoy - timedelta(days=7),
            fecha_devolucion=hoy - timedelta(days=3),
        )
        detalle = reverse("prestamo-detail", args=[prestamo.pk])
        perfil = reverse("usuario-detail", args=[self.lector.pk])
        self.client.force_authenticate(self.otro)
        self.assertEqual(self.client.get(detalle).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(perfil).status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(self.lector)
        vencidos = self.client.get(reverse("prestamo-vencidos"), {"limit": 1})
        self.assertEqual(vencidos.data["results"][0]["multa"], "6.00")
        propio = self.client.get(reverse("usuario-perfil"))
        self.assertEqual(propio.data["prestamos_activos"], 1)
        self.assertEqual(propio.data["email"], self.lector.email)
        self.assertEqual(propio.data["historial"][0]["estado"], "vencido")
        self.assertEqual(self.client.get(reverse("usuario-list")).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.admin)
        publico = self.client.get(reverse("usuario-list")).data["results"][0]
        self.assertNotIn("email", publico)
        libro = reverse("libro-detail", args=[self.libro.pk])
        self.assertEqual(self.client.delete(libro).status_code, status.HTTP_400_BAD_REQUEST)
        devolver = reverse("prestamo-devolver", args=[prestamo.pk])
        self.assertEqual(self.client.post(devolver).data["multa"], "6.00")
