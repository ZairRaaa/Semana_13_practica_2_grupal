from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from biblioteca.models import Autor, Libro, Perfil, Prestamo
from biblioteca.permissions import GRUPO_BIBLIOTECARIOS
from biblioteca.services import devolver_prestamo, registrar_prestamo
from tecnomarket.models import Categoria, Cupon, Orden, Producto, Resena
from tecnomarket.permissions import GRUPO_VENDEDORES
from tecnomarket.services import cambiar_estado, checkout, guardar_cantidad

LIBROS = [
    ("Thomas H. Cormen", "Estadounidense", "Introducción a los algoritmos", "ingenieria", "MIT Press"),
    ("Robert C. Martin", "Estadounidense", "Código limpio", "ingenieria", "Pearson"),
    ("Gabriel García Márquez", "Colombiana", "Cien años de soledad", "literatura", "Sudamericana"),
    ("Julio Ramón Ribeyro", "Peruana", "La palabra del mudo", "literatura", "Seix Barral"),
    ("Carl Sagan", "Estadounidense", "Cosmos", "ciencias", "Random House"),
]
PRODUCTOS = [
    ("laptops", "Laptops", "Lenovo", "Laptop IdeaPad", "2199.00"),
    ("smartphones", "Smartphones", "Samsung", "Galaxy A", "749.00"),
    ("almacenamiento", "Almacenamiento", "Kingston", "SSD NVMe", "229.90"),
    ("monitores", "Monitores", "LG", "Monitor IPS", "529.90"),
    ("accesorios", "Accesorios", "Logitech", "Teclado inalámbrico", "119.90"),
]


class Command(BaseCommand):
    help = "Crea datos de demostración para Biblioteca y TecnoMarket."

    @transaction.atomic
    def handle(self, *args, **options):
        hoy = timezone.localdate()
        User = get_user_model()
        grupo_bibliotecarios, _ = Group.objects.get_or_create(name=GRUPO_BIBLIOTECARIOS)
        grupo_vendedores, _ = Group.objects.get_or_create(name=GRUPO_VENDEDORES)
        bibliotecario, _ = User.objects.get_or_create(username="demo_bibliotecario")
        vendedor, _ = User.objects.get_or_create(
            username="demo_vendedor", defaults={"first_name": "TecnoMarket", "last_name": "Andes"}
        )
        bibliotecario.groups.add(grupo_bibliotecarios)
        vendedor.groups.add(grupo_vendedores)
        for usuario in (bibliotecario, vendedor):
            if not usuario.password:
                usuario.set_unusable_password()
                usuario.save(update_fields=["password"])

        libros = []
        for numero, ficha in enumerate(LIBROS):
            nombre, nacionalidad, titulo, categoria, editorial = ficha
            autor, _ = Autor.objects.get_or_create(nombre=nombre, defaults={"nacionalidad": nacionalidad})
            for edicion in range(1, 11):
                base_isbn = f"97890000{numero * 10 + edicion:04d}"
                suma = sum(int(digito) * (1 if i % 2 == 0 else 3) for i, digito in enumerate(base_isbn))
                isbn = f"{base_isbn}{(-suma) % 10}"
                libro, _ = Libro.objects.get_or_create(
                    isbn=isbn,
                    defaults={
                        "titulo": f"{titulo} (edición de muestra {edicion})",
                        "autor": autor, "categoria": categoria, "editorial": editorial,
                        "anio": 2013 + edicion, "stock": 4,
                        "ubicacion": f"Piso {numero + 1}, estante {edicion:02}",
                    },
                )
                libros.append(libro)

        nombres = ("Ana", "Luis", "María", "Jorge", "Lucía", "Carlos", "Elena", "Diego", "Rosa", "Mario")
        for numero, nombre in enumerate(nombres, start=1):
            usuario, creado = User.objects.get_or_create(
                username=f"demo_lector_{numero:02}",
                defaults={"first_name": nombre, "last_name": "Rojas", "email": f"lector{numero}@example.test"},
            )
            if creado:
                usuario.set_unusable_password()
                usuario.save(update_fields=["password"])
            Perfil.objects.get_or_create(
                usuario=usuario,
                defaults={
                    "tipo": Perfil.Tipo.DOCENTE if numero % 5 == 0 else Perfil.Tipo.ESTUDIANTE,
                    "carrera": "Ingeniería de Sistemas" if numero % 2 else "Educación",
                },
            )
            for tipo, plazo in enumerate((-10, -2, 7)):
                libro = libros[(numero - 1) * 3 + tipo]
                if Prestamo.objects.filter(usuario=usuario, libro=libro).exists():
                    continue
                prestamo = registrar_prestamo(
                    usuario=usuario, libro=libro, fecha_prestamo=hoy - timedelta(days=15),
                    fecha_devolucion=hoy + timedelta(days=plazo),
                )
                if tipo == 0:
                    devolver_prestamo(prestamo, fecha=hoy - timedelta(days=11))

        productos_compra = []
        for slug, nombre, marca, linea, precio in PRODUCTOS:
            categoria, _ = Categoria.objects.get_or_create(slug=slug, defaults={"nombre": nombre})
            for variante in range(1, 21):
                producto, _ = Producto.objects.get_or_create(
                    sku=f"DEMO-{slug.upper()}-{variante:02}",
                    defaults={
                        "nombre": f"{linea} serie {variante:02}", "marca": marca,
                        "descripcion": f"{linea}, variante de demostración {variante:02}.",
                        "categoria": categoria, "vendedor": vendedor, "stock": variante % 8,
                        "precio": Decimal(precio) + (variante - 1) * Decimal("18.50"),
                        "descuento": 10 if variante % 4 == 0 else 0,
                        "especificaciones": {"serie": f"{variante:02}", "garantia_meses": 12},
                    },
                )
                if variante % 8 >= 2:
                    productos_compra.append(producto)

        Cupon.objects.get_or_create(codigo="BIENVENIDA10", defaults={"descuento": Decimal("10")})
        clientes = []
        for numero in range(1, 21):
            cliente, creado = User.objects.get_or_create(
                username=f"demo_cliente_{numero:02}",
                defaults={
                    "first_name": nombres[(numero - 1) % len(nombres)],
                    "last_name": "Flores",
                    "email": f"cliente{numero:02}@example.test",
                },
            )
            if creado:
                cliente.set_unusable_password()
                cliente.save(update_fields=["password"])
            clientes.append(cliente)

        for numero in range(50):
            cliente = clientes[numero % len(clientes)]
            direccion = f"Av. Los Andes {400 + numero}, Huancayo (demo {numero + 1:02})"
            orden = Orden.objects.filter(usuario=cliente, direccion_envio=direccion).first()
            if orden is None:
                for indice in range(numero * 2, numero * 2 + 2):
                    producto = productos_compra[indice % len(productos_compra)]
                    guardar_cantidad(cliente, producto, 1)
                orden = checkout(usuario=cliente, direccion_envio=direccion, metodo_pago=Orden.MetodoPago.TARJETA)
                orden = cambiar_estado(orden.pk, Orden.Estado.PAGADA, vendedor)
                if numero % 3:
                    orden = cambiar_estado(orden.pk, Orden.Estado.ENVIADA, vendedor)
                if numero % 3 == 2:
                    orden = cambiar_estado(orden.pk, Orden.Estado.ENTREGADA, vendedor)
            for item in orden.items.all():
                calificacion = 3 + (numero + item.producto_id) % 3
                titulo, comentario = {
                    3: ("Cumple lo básico", "El producto funciona correctamente. El embalaje podría mejorar."),
                    4: ("Buena compra", "Llegó completo y coincide con la ficha técnica."),
                    5: ("Muy buen producto", "Llegó a tiempo y el rendimiento coincide con lo esperado."),
                }[calificacion]
                Resena.objects.get_or_create(
                    usuario=cliente, producto_id=item.producto_id,
                    defaults={"calificacion": calificacion, "titulo": titulo, "comentario": comentario},
                )

        self.stdout.write(self.style.SUCCESS(
            "Biblioteca: 50 libros, 10 lectores, 30 préstamos. "
            "TecnoMarket: 100 productos, 20 clientes, 50 órdenes, 100 reseñas."
        ))
