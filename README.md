# APIs REST de la Semana 13

Práctica individual de Desarrollo de Aplicaciones Web. El proyecto reúne dos aplicaciones de Django, Biblioteca Universitaria y TecnoMarket, con una API documentada en Swagger y ReDoc.

## Tramos de trabajo

- [x] Base de Django REST Framework y catálogo de libros de Biblioteca.
- [x] Usuarios, préstamos y devoluciones de Biblioteca, con sus datos de prueba.
- [x] Catálogo inicial de TecnoMarket, inventario y permisos de vendedores.
- [x] Carrito, checkout, órdenes y reseñas de TecnoMarket, con sus datos de prueba.
- [x] Colección de Postman para demostrar los dos casos.
- [x] Expiración de tokens, auditoría y verificación automatizada con GitHub Actions.
- [x] Informe técnico con 14 capturas horizontales y reflexión individual, preparado para la entrega académica.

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

El comando `populate_data` crea 50 libros, 10 lectores y 30 préstamos para Biblioteca, y 100 productos, 20 clientes, 50 órdenes y 100 reseñas para TecnoMarket. Las cuentas de muestra empiezan sin contraseña utilizable. Para probar un rol, asigna una contraseña local con `manage.py changepassword demo_bibliotecario`, `manage.py changepassword demo_lector_01`, `manage.py changepassword demo_vendedor` o `manage.py changepassword demo_cliente_01`. El panel `http://127.0.0.1:8000/admin/` permite gestionar autores, perfiles, categorías, cupones y grupos.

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

## Compras y reseñas de TecnoMarket

| Método | Ruta | Uso |
|---|---|---|
| GET | `/api/carrito/` | Consultar el carrito propio |
| POST | `/api/carrito/agregar/`, `/api/carrito/actualizar/` | Enviar `producto` y `cantidad` |
| POST | `/api/carrito/eliminar/`, `/api/carrito/vaciar/` | Quitar un producto por su ID o vaciar el carrito |
| POST | `/api/carrito/aplicar-cupon/` | Enviar `{"codigo":"BIENVENIDA10"}` o un código vacío para retirarlo |
| POST | `/api/carrito/checkout/`, `/api/ordenes/` | Crear una orden con el contenido del carrito |
| GET | `/api/ordenes/`, `/api/ordenes/{id}/` | Consultar como titular o administrador |
| GET | `/api/ordenes/mis-ordenes/?limit=50&offset=0` | Consultar las órdenes propias |
| PATCH | `/api/ordenes/{id}/` | Actualizar el estado como administrador o vendedor a cargo |
| POST | `/api/ordenes/{id}/cancelar/` | Cancelar una orden pendiente como titular o administrador |
| GET, POST | `/api/resenas/` | Listar en público o publicar como comprador verificado |
| DELETE | `/api/resenas/{id}/` | Eliminar como autor o administrador |
| GET | `/api/productos/{id}/resenas/` | Consultar las reseñas de un producto |

Para hacer checkout, envía `{"direccion_envio":"Av. Los Andes 420, Huancayo","metodo_pago":"tarjeta"}`. Se aplican los descuentos de producto y cupón antes del IGV del 18 %. El checkout valida stock, registra los precios de compra y vacía el carrito en una transacción. Ambas rutas de compra comparten el límite de 10 solicitudes por hora por usuario.

El flujo de demostración es `pendiente → pagada → enviada → entregada`. La cancelación de una orden pendiente repone stock. Cada orden tiene un estado global, por lo que las órdenes con varios vendedores las gestiona un administrador. El pago y el seguimiento se registran en la API como parte de la simulación. La publicación de reseñas exige una orden pagada, enviada o entregada.

## Colección de Postman

Importa [la colección de Semana 13](postman/semana13.postman_collection.json). Configura los valores locales de las variables `clave_*`, `lector_id`, `libro_id`, `producto_id` y `fecha_devolucion` antes de ejecutar las carpetas. Usa un libro y un producto con stock y un cliente que aún pueda reseñar ese producto. La carpeta **Autenticación** registra los tokens en variables del entorno local de la colección. Los ejemplos utilizan datos de demostración.

## Arquitectura

```mermaid
flowchart LR
    Cliente --> Router["Router Django REST Framework"]
    Router --> Biblioteca["Biblioteca"]
    Router --> TecnoMarket["TecnoMarket"]
    Biblioteca --> Prestamos["Servicio de préstamos y devoluciones"]
    Biblioteca --> ModelosBiblioteca["Autores, libros, perfiles y préstamos"]
    Prestamos --> ModelosBiblioteca
    TecnoMarket --> Compras["Servicio de carrito y órdenes"]
    TecnoMarket --> ModelosTienda["Productos, carritos, órdenes y reseñas"]
    Compras --> ModelosTienda
    ModelosBiblioteca --> SQLite
    ModelosTienda --> SQLite
    Router --> OpenAPI["Swagger y ReDoc"]
```

SQLite y el caché en memoria se usan para el desarrollo local. Se puede seleccionar una base SQLite de demostración con `DJANGO_DB_PATH`. La API usa nombres sin tildes, como `anio`, `titulo` y `resenas`. Biblioteca limita las solicitudes a 100 por hora para anónimos, 1000 por hora para autenticados y 20 por minuto por cliente.

## Seguridad y despliegue

- `POST /api/token/` devuelve el token y `expira_en`. La vigencia predeterminada es de 24 horas y se configura con `DRF_TOKEN_TTL_HOURS`. Ante un `401` por vencimiento, vuelve a autenticarte con usuario y contraseña.
- La autenticación con token usa la cabecera `Authorization`. La autenticación de sesión mantiene la protección CSRF en el panel de administración y en las solicitudes autenticadas por sesión.
- El registro de auditoría emite el evento, el identificador del actor y el identificador del recurso. Se registran la emisión de tokens, los préstamos y devoluciones, los cambios de órdenes y la publicación de reseñas.
- Para habilitar las opciones de producción, configura `DJANGO_DEBUG=0`, un `DJANGO_SECRET_KEY` privado y los hosts autorizados en `DJANGO_ALLOWED_HOSTS`. Django activa redirección a HTTPS, HSTS y cookies seguras. Si el HTTPS termina en un proxy que elimina y reescribe `X-Forwarded-Proto`, configura `DJANGO_TRUST_HTTPS_PROXY=1`. Ejecuta `python manage.py collectstatic` y sirve el directorio `staticfiles` desde el servidor web.
- La validación de capacidad se hizo en local. Las metas de concurrencia y disponibilidad requieren una infraestructura de producción y pruebas de carga.

## Verificación

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn
```

GitHub Actions ejecuta las comprobaciones de Django, valida migraciones y OpenAPI, y exige un mínimo de 81 % de cobertura del código de aplicación. El flujo de trabajo está en [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
