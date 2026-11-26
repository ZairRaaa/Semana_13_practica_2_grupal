# APIs REST de la Semana 13

Práctica individual de Desarrollo de Aplicaciones Web. El proyecto reúne dos aplicaciones de Django, Biblioteca Universitaria y TecnoMarket, con una API documentada en Swagger y ReDoc.

## Tramos de trabajo

- [x] Base de Django REST Framework y catálogo de libros de Biblioteca.
- [x] Usuarios, préstamos y devoluciones de Biblioteca, con sus datos de prueba.
- [x] Catálogo inicial de TecnoMarket, inventario y permisos de vendedores.
- [ ] Carrito, checkout, órdenes y reseñas de TecnoMarket, con sus datos de prueba.
- [ ] Pruebas integrales, colección Postman, evidencias e informe técnico.

## Ejecutar en Windows

Desde la carpeta del repositorio, con Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py populate_data
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

El comando `populate_data` crea 50 libros, 10 lectores, 30 préstamos, 100 productos, y los grupos `Bibliotecarios` y `Vendedores`. Las cuentas de muestra empiezan sin contraseña utilizable. Para probar un rol, asigna una contraseña local con `manage.py changepassword demo_bibliotecario`, `manage.py changepassword demo_lector_01` o `manage.py changepassword demo_vendedor`. El panel `http://127.0.0.1:8000/admin/` permite gestionar autores, perfiles, categorías y grupos.

## Catálogo de Biblioteca

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/api/libros/` | Público |
| GET | `/api/libros/{id}/` | Público |
| POST | `/api/libros/` | Administrador o bibliotecario |
| PUT, PATCH | `/api/libros/{id}/` | Administrador o bibliotecario |
| DELETE | `/api/libros/{id}/` | Administrador |
| POST | `/api/token/` | Envía `username` y `password` |
| GET | `/api/docs/`, `/api/redoc/`, `/api/schema/` | Público |

Ejemplo de búsqueda paginada (20 resultados por página):

```text
GET /api/libros/?categoria=ingenieria&anio__gte=2020&disponible=true&search=algoritmos&ordering=-anio&page=1
```

Para crear un libro, usa `Content-Type: application/json` y `Authorization: Token <token>`. Sustituye `autor_id` por el ID del autor registrado. La respuesta devuelve el autor anidado, la URL de detalle y el campo calculado `disponible`.

```json
{
  "isbn": "9780262046305",
  "titulo": "Introduction to Algorithms",
  "autor_id": 1,
  "editorial": "MIT Press",
  "anio": 2022,
  "categoria": "ingenieria",
  "stock": 4,
  "ubicacion": "Piso 2, estante A"
}
```

## Préstamos y perfiles de Biblioteca

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/api/prestamos/`, `/api/prestamos/{id}/` | Titular o administrador |
| POST | `/api/prestamos/` | Bibliotecario o administrador |
| POST | `/api/prestamos/{id}/devolver/` | Bibliotecario o administrador |
| GET | `/api/prestamos/vencidos/?limit=20&offset=0` | Titular o administrador |
| GET | `/api/usuarios/` | Administrador, con datos básicos |
| GET | `/api/usuarios/{id}/`, `/api/usuarios/perfil/` | Titular o administrador para el detalle |

Para registrar un préstamo, envía `usuario` (ID de un usuario con perfil), `libro` (ID del libro) y `fecha_devolucion` (fecha ISO `AAAA-MM-DD`) con un token de bibliotecario o administrador. El límite de cinco incluye todos los préstamos sin devolver. Cada día de atraso cuesta S/ 2,00. Al devolver un libro se repone una unidad y la multa queda calculada según la fecha real de devolución.

## Catálogo de TecnoMarket

| Método | Ruta | Acceso |
|---|---|---|
| GET | `/api/productos/`, `/api/productos/{id}/` | Público |
| POST | `/api/productos/` | Vendedor o administrador |
| PUT, PATCH | `/api/productos/{id}/` | Vendedor del producto o administrador |
| DELETE | `/api/productos/{id}/` | Administrador |
| GET | `/api/vendedores/{id}/` | Público, con nombre del vendedor |

El catálogo pagina de 24 en 24. Para dar de alta un producto, envía `sku`, `nombre`, `descripcion`, `marca`, `categoria_id` y `precio` con un token de vendedor o administrador. La respuesta incluye la categoría anidada y el precio con descuento.

```text
GET /api/productos/?categoria=laptops&marca=lenovo&precio_min=2000&precio_max=2500&disponible=true&search=ideapad&ordering=-precio
```

## Arquitectura

```mermaid
flowchart LR
    Cliente --> Router["Router Django REST Framework"]
    Router --> Biblioteca["Biblioteca"]
    Router --> TecnoMarket["TecnoMarket"]
    Biblioteca --> Prestamos["Servicio de préstamos y devoluciones"]
    Biblioteca --> ModelosBiblioteca["Autores, libros, perfiles y préstamos"]
    Prestamos --> ModelosBiblioteca
    TecnoMarket --> ModelosTienda["Categorías y productos"]
    ModelosBiblioteca --> SQLite
    ModelosTienda --> SQLite
    Router --> OpenAPI["Swagger y ReDoc"]
```

SQLite y el caché en memoria se usan para el desarrollo local. La API usa nombres de campos sin tildes, como `anio` y `titulo`. El catálogo usa límites de 100 solicitudes por hora para anónimos, 1000 por hora para autenticados y 20 por minuto por cliente. Los tokens estándar de DRF se usan en este tramo y su expiración queda pendiente para la fase de seguridad.

## Verificación

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn
```
