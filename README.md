# Sistema POS - Cafeteria (`cafeteria_pos`)

Proyecto de base de datos relacional, API REST con FastAPI y contenedores Docker para el punto de venta (POS) de una cafetería.

## 1. Descripcion del proyecto
El sistema administra clientes, empleados, categorias, productos y pedidos de una cafetería. Permite registrar ventas, controlar el stock, consultar el estado de pedidos y obtener reportes clave de operación mediante una API en FastAPI conectada a MySQL 8, apoyada en phpMyAdmin para inspección visual en local.

## 2. Arquitectura y contenedores
El proyecto se ejecuta en `localhost` mediante Docker Compose con los siguientes servicios:
- **`db` (`cafeteria_mysql`):** MySQL 8.0 en el puerto `3306`, inicializado automáticamente con `db/01_schema.sql` y `db/02_seed.sql`, respaldado por el volumen persistente `mysql_data`.
- **`api` (`cafeteria_api`):** API en FastAPI expuesta en el puerto `8000` (`http://localhost:8000/docs`), conectada al servicio `db`.
- **`phpmyadmin` (`cafeteria_phpmyadmin`):** Interfaz visual para MySQL expuesta en el puerto `8281` (`http://localhost:8281`), conectada a `db` en el puerto `3306`.

### Como levantar el proyecto
```bash
docker-compose up -d --build

tablas utilizadas: 
erDiagram
    CLIENTE ||--o{ PEDIDO : "realiza"
    EMPLEADO ||--o{ PEDIDO : "atiende"
    CATEGORIA ||--o{ PRODUCTO : "clasifica"
    PRODUCTO ||--o{ PEDIDO : "se_vende_en"

    CLIENTE {
        int idCliente PK
        varchar Nombre
        varchar Telefono
        varchar Correo
    }
    EMPLEADO {
        int idEmpleado PK
        varchar Nombre
        varchar Rol
    }
    CATEGORIA {
        int idCategoria PK
        varchar Nombre
    }
    PRODUCTO {
        int idProducto PK
        int idCategoria FK
        varchar Nombre
        decimal Precio
        int Stock
    }
    PEDIDO {
        int idPedido PK
        int idCliente FK
        int idEmpleado FK
        int idProducto FK
        int Cantidad
        decimal Monto
        datetime Fecha_Pedido
        varchar Estado
    }

Llaves foranes utilizadas:
Producto.idCategoria -> Categoria.idCategoria: clasifica cada producto en una categoría.

Pedido.idCliente -> Cliente.idCliente: indica qué cliente realizó el pedido.

Pedido.idEmpleado -> Empleado.idEmpleado: indica qué empleado atendió o cobró el pedido.

Pedido.idProducto -> Producto.idProducto: indica qué producto se vendió en el pedido.

CRUD:
Productos: GET /productos, POST /productos, PUT /productos/{id_producto}, DELETE /productos/{id_producto}.

Pedidos: GET /pedidos, POST /pedidos, PUT /pedidos/{id_pedido}/estado, DELETE /pedidos/{id_pedido}.

CONSULTAS: 
Ventas totales del dia (/consultas/01-ventas-hoy): Suma el Monto de los pedidos con Estado = 'pagado' correspondientes al día actual (CURDATE()), usando COALESCE para devolver 0 cuando no hay ventas registradas hoy.

Productos mas vendidos (/consultas/02-productos-mas-vendidos): Une Pedido y Producto, filtra los pedidos pagados, agrupa por producto y suma Cantidad en orden descendente para identificar los productos con mayor rotación.

Ingresos por categoria (/consultas/03-ingresos-por-categoria): Une Pedido, Producto y Categoria para sumar el Monto de pedidos pagados por categoría y saber qué tipo de productos genera más ingresos.

Productos con bajo inventario (/consultas/04-stock-bajo): Filtra los productos con Stock <= limite (por defecto 5) y los ordena de menor a mayor para detectar qué reabastecer pronto.

Clientes frecuentes (/consultas/05-clientes-frecuentes): Une Cliente y Pedido en pedidos pagados, cuenta cuántos pedidos hizo cada cliente y calcula el monto total gastado.

Rendimiento por empleado (/consultas/06-rendimiento-empleados): Aplica LEFT JOIN desde Empleado hacia Pedido (Estado = 'pagado') para contar pedidos atendidos y sumar el monto cobrado por cada empleado.

Historial detallado de pedidos (/consultas/07-historial-pedidos): Une Pedido, Cliente, Empleado y Producto para mostrar el detalle completo de cada transacción ordenando por fecha reciente.

Pedidos pendientes o cancelados (/consultas/08-pedidos-pendientes-cancelados): Filtra con IN ('pendiente', 'cancelado') los pedidos que aún no se cierran como pagados o que fueron cancelados.

Productos sin ventas (/consultas/09-productos-sin-ventas): Realiza LEFT JOIN de Producto hacia Pedido y filtra WHERE pe.idPedido IS NULL para encontrar productos que nunca han tenido pedidos.

Ticket promedio (/consultas/10-ticket-promedio): Calcula el promedio (AVG) del Monto de los pedidos pagados y lo redondea a 2 decimales con ROUND.