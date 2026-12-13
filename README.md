# Sistema POS – Cafetería (`cafeteria_pos`)

Punto de venta (POS) para una cafetería: base de datos relacional en **MySQL 8**, API REST con **FastAPI** y todo empaquetado con **Docker Compose**. Incluye **phpMyAdmin** para ver la base de datos desde el navegador.

El sistema administra clientes, empleados, categorías, productos y pedidos. Permite registrar ventas, controlar el stock, cambiar el estado de los pedidos y obtener 10 reportes clave de la operación.

---

## Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado y **abierto** (debe decir *running*).
- Puertos libres: `8000`, `8281` y `3306`.

No necesitas instalar Python ni MySQL; Docker se encarga de todo.

---

## Cómo levantar el proyecto

1. Abre una terminal en la carpeta del proyecto (donde está `docker-compose.yml`).
2. Ejecuta:

   ```bash
   docker compose up -d --build
   ```

   > Si tu versión de Docker es antigua, usa `docker-compose` (con guion).

3. Espera ~30 segundos la primera vez: MySQL se inicializa y carga automáticamente `db/01_schema.sql` y `db/02_seed.sql`. La API arranca cuando la base de datos ya está lista.

4. Verifica que los 3 contenedores estén arriba:

   ```bash
   docker compose ps
   ```

---

## Cómo entrar en localhost

| Servicio | URL | Para qué sirve |
|---|---|---|
| **Documentación de la API (Swagger)** | http://localhost:8000/docs | Probar todos los endpoints desde el navegador |
| Documentación alternativa (ReDoc) | http://localhost:8000/redoc | Ver la documentación en formato lectura |
| Raíz de la API | http://localhost:8000 | Comprobar que la API está activa |
| **phpMyAdmin** | http://localhost:8281 | Ver y editar las tablas de MySQL |

**Probar un endpoint en Swagger:** abre `/docs` → elige un endpoint (por ejemplo `GET /productos`) → **Try it out** → **Execute**.

**Credenciales de phpMyAdmin / MySQL:**

| Campo | Valor |
|---|---|
| Servidor | `db` (ya viene configurado) |
| Usuario | `barista_user` |
| Contraseña | `barista_password` |
| Usuario root | `root` / `rootpassword` |
| Base de datos | `cafeteria_pos` |

> Desde un cliente externo (MySQL Workbench, DBeaver, etc.) conéctate a `localhost:3306` con las mismas credenciales.

---

## Arquitectura

| Servicio | Contenedor | Puerto | Descripción |
|---|---|---|---|
| `db` | `cafeteria_mysql` | `3306` | MySQL 8.0 con volumen persistente `mysql_data` |
| `api` | `cafeteria_api` | `8000` | API FastAPI (Python 3.12 + Uvicorn) conectada a `db` |
| `phpmyadmin` | `cafeteria_phpmyadmin` | `8281` | Interfaz visual para MySQL |

```
cafeteria-pos-main/
├── docker-compose.yml     # Orquesta los 3 servicios
├── api/
│   ├── Dockerfile         # Imagen de la API
│   ├── main.py            # Endpoints (CRUD + consultas)
│   └── requirements.txt   # Dependencias de Python
└── db/
    ├── 01_schema.sql      # Creación de tablas
    └── 02_seed.sql        # Datos de ejemplo
```

---

## Endpoints

### CRUD de Productos

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/productos` | Lista los productos con su categoría |
| `POST` | `/productos` | Crea un producto |
| `PUT` | `/productos/{id_producto}` | Actualiza un producto (solo los campos enviados) |
| `DELETE` | `/productos/{id_producto}` | Elimina un producto |

Ejemplo de cuerpo para `POST /productos`:

```json
{
  "idCategoria": 1,
  "Nombre": "Latte",
  "Precio": 55.00,
  "Stock": 20
}
```

### CRUD de Pedidos

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/pedidos` | Lista los pedidos (más recientes primero) |
| `POST` | `/pedidos` | Registra un pedido |
| `PUT` | `/pedidos/{id_pedido}/estado` | Cambia el estado de un pedido |
| `DELETE` | `/pedidos/{id_pedido}` | Elimina un pedido |

**Estados de un pedido:** `pagado` (por defecto), `pendiente`, `cancelado`.

Ejemplo de cuerpo para `POST /pedidos`:

```json
{
  "idCliente": 1,
  "idEmpleado": 1,
  "idProducto": 2,
  "Cantidad": 2,
  "Monto": 112.00,
  "Estado": "pagado"
}
```

Ejemplo de cuerpo para `PUT /pedidos/{id_pedido}/estado`:

```json
{ "Estado": "pagado" }
```

### Consultas (reportes)

| # | Ruta | Qué devuelve | Cómo lo calcula |
|---|---|---|---|
| 1 | `/consultas/01-ventas-hoy` | Ventas totales del día | `SUM(Monto)` de pedidos pagados de `CURDATE()`; `COALESCE` devuelve 0 si no hay ventas |
| 2 | `/consultas/02-productos-mas-vendidos` | Productos más vendidos | `JOIN` Pedido–Producto, agrupa y suma `Cantidad` en orden descendente |
| 3 | `/consultas/03-ingresos-por-categoria` | Ingresos por categoría | `JOIN` Pedido–Producto–Categoría y suma `Monto` por categoría |
| 4 | `/consultas/04-stock-bajo?limite=5` | Productos con poco inventario | Filtra `Stock <= limite` (5 por defecto), de menor a mayor |
| 5 | `/consultas/05-clientes-frecuentes` | Clientes frecuentes | Cuenta pedidos pagados y monto gastado por cliente |
| 6 | `/consultas/06-rendimiento-empleados` | Rendimiento por empleado | `LEFT JOIN` Empleado→Pedido; pedidos atendidos y monto cobrado |
| 7 | `/consultas/07-historial-pedidos` | Historial detallado | `JOIN` de las 4 tablas, ordenado por fecha reciente |
| 8 | `/consultas/08-pedidos-pendientes-cancelados` | Pedidos no cerrados | Filtra `Estado IN ('pendiente', 'cancelado')` |
| 9 | `/consultas/09-productos-sin-ventas` | Productos sin ventas | `LEFT JOIN` Producto→Pedido con `idPedido IS NULL` |
| 10 | `/consultas/10-ticket-promedio` | Ticket promedio | `ROUND(AVG(Monto), 2)` de pedidos pagados |

---

## Datos de ejemplo

Al iniciar por primera vez, `db/02_seed.sql` carga:

| Tabla | Registros | Detalle |
|---|---|---|
| Cliente | 15 | Con nombre, teléfono y correo |
| Empleado | 5 | 2 baristas, 2 cajeros y 1 gerente |
| Categoria | 6 | Bebidas Calientes, Bebidas Frias, Panaderia, Postres, Comida, Snacks |
| Producto | 32 | Precios de $18 a $95; 7 con stock bajo (≤ 5) y 3 sin ventas |
| Pedido | 60 | Repartidos en los últimos 20 días: 52 pagados, 4 pendientes y 4 cancelados |

Las fechas de los pedidos se calculan con `NOW()`, así que siempre hay ventas "de hoy" sin importar cuándo se levante el proyecto.

---

## Comandos útiles

| Acción | Comando |
|---|---|
| Levantar todo | `docker compose up -d --build` |
| Ver estado de los contenedores | `docker compose ps` |
| Ver logs de la API | `docker compose logs -f api` |
| Ver logs de MySQL | `docker compose logs -f db` |
| Apagar (conserva los datos) | `docker compose down` |
| Apagar y **borrar la base** (se vuelve a crear desde los `.sql`) | `docker compose down -v` |

---

## Solución de problemas

**`localhost:8000` no abre**
- Espera unos segundos más: la API espera a que MySQL esté listo.
- Revisa `docker compose ps` y `docker compose logs api`.

**Error `port is already allocated`**
Otro programa usa ese puerto (por ejemplo XAMPP o un MySQL local en el `3306`). Ciérralo o cambia el puerto del lado izquierdo en `docker-compose.yml`, por ejemplo `"3307:3306"`.

**Cambié los archivos `.sql` y no se reflejan**
Los scripts solo se ejecutan cuando el volumen está vacío. Reinicia desde cero:

```bash
docker compose down -v
docker compose up -d --build
```

**Docker dice que no puede conectarse al daemon**
Abre Docker Desktop y espera a que termine de iniciar.
