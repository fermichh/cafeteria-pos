import os
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pymysql
from pymysql.cursors import DictCursor

app = FastAPI(
    title="API Cafeteria POS",
    description="API REST para gestion de base de datos de cafeteria (CRUD + 20 consultas clave)",
    version="1.0.0",
)

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "cafeteria_pos")
DB_USER = os.getenv("DB_USER", "barista_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "barista_password")


def get_connection():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=DictCursor,
        autocommit=True,
    )

class ProductoCreate(BaseModel):
    idCategoria: int
    Nombre: str
    Precio: float
    Stock: int = 0


class ProductoUpdate(BaseModel):
    idCategoria: Optional[int] = None
    Nombre: Optional[str] = None
    Precio: Optional[float] = None
    Stock: Optional[int] = None


class PedidoCreate(BaseModel):
    idCliente: int
    idEmpleado: int
    idProducto: int
    Cantidad: int
    Monto: float
    Estado: str = "pagado"


class PedidoEstadoUpdate(BaseModel):
    Estado: str


def run_query(query: str, params: tuple = ()):
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            if query.strip().upper().startswith("SELECT"):
                return cursor.fetchall()
            return {"affected_rows": cursor.rowcount, "last_id": cursor.lastrowid}
    except pymysql.MySQLError as exc:
        raise HTTPException(status_code=400, detail=f"Error en base de datos: {exc}")
    finally:
        if conn:
            conn.close()


@app.get("/")
def root():
    return {"mensaje": "API Cafeteria POS activa", "docs": "/docs"}


# --- CRUD PRODUCTOS ---

@app.get("/productos")
def listar_productos():
    return run_query(
        """
        SELECT p.idProducto, p.Nombre, p.Precio, p.Stock, c.idCategoria, c.Nombre AS Categoria
        FROM Producto p
        JOIN Categoria c ON p.idCategoria = c.idCategoria
        ORDER BY p.idProducto
        """
    )


@app.post("/productos", status_code=201)
def crear_producto(producto: ProductoCreate):
    res = run_query(
        "INSERT INTO Producto (idCategoria, Nombre, Precio, Stock) VALUES (%s, %s, %s, %s)",
        (producto.idCategoria, producto.Nombre, producto.Precio, producto.Stock),
    )
    return {"idProducto": res["last_id"], **producto.model_dump()}


@app.put("/productos/{id_producto}")
def actualizar_producto(id_producto: int, producto: ProductoUpdate):
    actual = run_query("SELECT * FROM Producto WHERE idProducto = %s", (id_producto,))
    if not actual:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    datos = actual[0]
    nuevo_cat = producto.idCategoria if producto.idCategoria is not None else datos["idCategoria"]
    nuevo_nom = producto.Nombre if producto.Nombre is not None else datos["Nombre"]
    nuevo_pre = producto.Precio if producto.Precio is not None else float(datos["Precio"])
    nuevo_stk = producto.Stock if producto.Stock is not None else datos["Stock"]

    run_query(
        """
        UPDATE Producto
        SET idCategoria = %s, Nombre = %s, Precio = %s, Stock = %s
        WHERE idProducto = %s
        """,
        (nuevo_cat, nuevo_nom, nuevo_pre, nuevo_stk, id_producto),
    )
    return {"idProducto": id_producto, "idCategoria": nuevo_cat, "Nombre": nuevo_nom, "Precio": nuevo_pre, "Stock": nuevo_stk}


@app.delete("/productos/{id_producto}")
def eliminar_producto(id_producto: int):
    res = run_query("DELETE FROM Producto WHERE idProducto = %s", (id_producto,))
    if res["affected_rows"] == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return {"eliminado": True, "idProducto": id_producto}


# --- CRUD PEDIDOS ---

@app.get("/pedidos")
def listar_pedidos():
    return run_query("SELECT * FROM Pedido ORDER BY idPedido DESC")


@app.post("/pedidos", status_code=201)
def crear_pedido(pedido: PedidoCreate):
    res = run_query(
        """
        INSERT INTO Pedido (idCliente, idEmpleado, idProducto, Cantidad, Monto, Estado)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (pedido.idCliente, pedido.idEmpleado, pedido.idProducto, pedido.Cantidad, pedido.Monto, pedido.Estado),
    )
    return {"idPedido": res["last_id"], **pedido.model_dump()}


@app.put("/pedidos/{id_pedido}/estado")
def actualizar_estado_pedido(id_pedido: int, body: PedidoEstadoUpdate):
    res = run_query("UPDATE Pedido SET Estado = %s WHERE idPedido = %s", (body.Estado, id_pedido))
    if res["affected_rows"] == 0:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return {"idPedido": id_pedido, "Estado": body.Estado}


@app.delete("/pedidos/{id_pedido}")
def eliminar_pedido(id_pedido: int):
    res = run_query("DELETE FROM Pedido WHERE idPedido = %s", (id_pedido,))
    if res["affected_rows"] == 0:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return {"eliminado": True, "idPedido": id_pedido}


# --- 20 CONSULTAS CLAVE ---

@app.get("/consultas/01-ventas-hoy")
def consulta_01_ventas_hoy():
    return run_query(
        """
        SELECT COALESCE(SUM(Monto), 0) AS total_ventas_hoy
        FROM Pedido
        WHERE DATE(Fecha_Pedido) = CURDATE() AND Estado = 'pagado'
        """
    )

@app.get("/consultas/02-productos-mas-vendidos")
def consulta_02_productos_mas_vendidos():
    return run_query(
        """
        SELECT pr.Nombre, SUM(pe.Cantidad) AS unidades_vendidas
        FROM Pedido pe
        JOIN Producto pr ON pe.idProducto = pr.idProducto
        WHERE pe.Estado = 'pagado'
        GROUP BY pr.idProducto, pr.Nombre
        ORDER BY unidades_vendidas DESC
        """
    )

@app.get("/consultas/03-ingresos-por-categoria")
def consulta_03_ingresos_por_categoria():
    return run_query(
        """
        SELECT c.Nombre AS categoria, SUM(pe.Monto) AS ingresos
        FROM Pedido pe
        JOIN Producto pr ON pe.idProducto = pr.idProducto
        JOIN Categoria c ON pr.idCategoria = c.idCategoria
        WHERE pe.Estado = 'pagado'
        GROUP BY c.idCategoria, c.Nombre
        ORDER BY ingresos DESC
        """
    )

@app.get("/consultas/04-stock-bajo")
def consulta_04_stock_bajo(limite: int = 5):
    return run_query(
        """
        SELECT idProducto, Nombre, Stock
        FROM Producto
        WHERE Stock <= %s
        ORDER BY Stock ASC
        """,
        (limite,),
    )

@app.get("/consultas/05-clientes-frecuentes")
def consulta_05_clientes_frecuentes():
    return run_query(
        """
        SELECT cl.Nombre, COUNT(pe.idPedido) AS total_pedidos, SUM(pe.Monto) AS gasto_total
        FROM Cliente cl
        JOIN Pedido pe ON cl.idCliente = pe.idCliente
        WHERE pe.Estado = 'pagado'
        GROUP BY cl.idCliente, cl.Nombre
        ORDER BY total_pedidos DESC
        """
    )

@app.get("/consultas/06-rendimiento-empleados")
def consulta_06_rendimiento_empleados():
    return run_query(
        """
        SELECT e.Nombre, e.Rol, COUNT(pe.idPedido) AS pedidos_atendidos, COALESCE(SUM(pe.Monto), 0) AS monto_cobrado
        FROM Empleado e
        LEFT JOIN Pedido pe ON e.idEmpleado = pe.idEmpleado AND pe.Estado = 'pagado'
        GROUP BY e.idEmpleado, e.Nombre, e.Rol
        ORDER BY monto_cobrado DESC
        """
    )

@app.get("/consultas/07-historial-pedidos")
def consulta_07_historial_pedidos():
    return run_query(
        """
        SELECT pe.idPedido, pe.Fecha_Pedido, cl.Nombre AS cliente, e.Nombre AS empleado,
               pr.Nombre AS producto, pe.Cantidad, pe.Monto, pe.Estado
        FROM Pedido pe
        JOIN Cliente cl ON pe.idCliente = cl.idCliente
        JOIN Empleado e ON pe.idEmpleado = e.idEmpleado
        JOIN Producto pr ON pe.idProducto = pr.idProducto
        ORDER BY pe.Fecha_Pedido DESC
        """
    )

@app.get("/consultas/08-pedidos-pendientes-cancelados")
def consulta_08_pedidos_pendientes_cancelados():
    return run_query(
        """
        SELECT idPedido, Fecha_Pedido, Monto, Estado
        FROM Pedido
        WHERE Estado IN ('pendiente', 'cancelado')
        ORDER BY Fecha_Pedido DESC
        """
    )

@app.get("/consultas/09-productos-sin-ventas")
def consulta_09_productos_sin_ventas():
    return run_query(
        """
        SELECT pr.idProducto, pr.Nombre, c.Nombre AS categoria
        FROM Producto pr
        JOIN Categoria c ON pr.idCategoria = c.idCategoria
        LEFT JOIN Pedido pe ON pr.idProducto = pe.idProducto
        WHERE pe.idPedido IS NULL
        """
    )

@app.get("/consultas/10-ticket-promedio")
def consulta_10_ticket_promedio():
    return run_query(
        """
        SELECT ROUND(AVG(Monto), 2) AS ticket_promedio
        FROM Pedido
        WHERE Estado = 'pagado'
        """
    )

@app.get("/consultas/11-ventas-por-dia")
def consulta_11_ventas_por_dia():
    return run_query(
        """
        SELECT DATE(Fecha_Pedido) AS dia, COUNT(*) AS pedidos, SUM(Monto) AS total
        FROM Pedido
        WHERE Estado = 'pagado'
        GROUP BY DATE(Fecha_Pedido)
        ORDER BY dia DESC
        """
    )

@app.get("/consultas/12-hora-pico")
def consulta_12_hora_pico():
    return run_query(
        """
        SELECT HOUR(Fecha_Pedido) AS hora, COUNT(*) AS pedidos
        FROM Pedido
        WHERE Estado = 'pagado'
        GROUP BY HOUR(Fecha_Pedido)
        ORDER BY pedidos DESC
        """
    )

@app.get("/consultas/13-top-producto-por-categoria")
def consulta_13_top_producto_por_categoria():
    return run_query(
        """
        SELECT categoria, producto, unidades
        FROM (
            SELECT c.Nombre AS categoria, pr.Nombre AS producto, SUM(pe.Cantidad) AS unidades,
                   RANK() OVER (PARTITION BY c.idCategoria ORDER BY SUM(pe.Cantidad) DESC) AS rk
            FROM Pedido pe
            JOIN Producto pr ON pe.idProducto = pr.idProducto
            JOIN Categoria c ON pr.idCategoria = c.idCategoria
            WHERE pe.Estado = 'pagado'
            GROUP BY c.idCategoria, c.Nombre, pr.idProducto, pr.Nombre
        ) t
        WHERE rk = 1
        """
    )

@app.get("/consultas/14-clientes-inactivos")
def consulta_14_clientes_inactivos(dias: int = 7):
    return run_query(
        """
        SELECT cl.idCliente, cl.Nombre, MAX(pe.Fecha_Pedido) AS ultima_compra
        FROM Cliente cl
        LEFT JOIN Pedido pe ON cl.idCliente = pe.idCliente AND pe.Estado = 'pagado'
        GROUP BY cl.idCliente, cl.Nombre
        HAVING ultima_compra IS NULL OR ultima_compra < NOW() - INTERVAL %s DAY
        ORDER BY ultima_compra
        """,
        (dias,),
    )

@app.get("/consultas/15-productos-sobre-promedio")
def consulta_15_productos_sobre_promedio():
    return run_query(
        """
        SELECT Nombre, Precio
        FROM Producto
        WHERE Precio > (SELECT AVG(Precio) FROM Producto)
        ORDER BY Precio DESC
        """
    )

@app.get("/consultas/16-valor-inventario")
def consulta_16_valor_inventario():
    return run_query(
        """
        SELECT c.Nombre AS categoria, SUM(p.Stock) AS piezas, SUM(p.Precio * p.Stock) AS valor_inventario
        FROM Categoria c
        JOIN Producto p ON c.idCategoria = p.idCategoria
        GROUP BY c.idCategoria, c.Nombre
        ORDER BY valor_inventario DESC
        """
    )

@app.get("/consultas/17-cancelaciones-por-empleado")
def consulta_17_cancelaciones_por_empleado():
    return run_query(
        """
        SELECT e.Nombre, COUNT(pe.idPedido) AS total,
               SUM(pe.Estado = 'cancelado') AS cancelados,
               ROUND(100 * SUM(pe.Estado = 'cancelado') / COUNT(pe.idPedido), 1) AS pct_cancelados
        FROM Empleado e
        JOIN Pedido pe ON e.idEmpleado = pe.idEmpleado
        GROUP BY e.idEmpleado, e.Nombre
        ORDER BY pct_cancelados DESC
        """
    )

@app.get("/consultas/18-comparativo-semanal")
def consulta_18_comparativo_semanal():
    return run_query(
        """
        SELECT
          SUM(CASE WHEN Fecha_Pedido >= NOW() - INTERVAL 7 DAY THEN Monto ELSE 0 END) AS ultimos_7_dias,
          SUM(CASE WHEN Fecha_Pedido <  NOW() - INTERVAL 7 DAY
                    AND Fecha_Pedido >= NOW() - INTERVAL 14 DAY THEN Monto ELSE 0 END) AS semana_anterior
        FROM Pedido
        WHERE Estado = 'pagado'
        """
    )

@app.get("/consultas/19-top-clientes")
def consulta_19_top_clientes(limite: int = 3):
    return run_query(
        """
        SELECT cl.Nombre, cl.Correo, SUM(pe.Monto) AS gasto_total
        FROM Cliente cl
        JOIN Pedido pe ON cl.idCliente = pe.idCliente
        WHERE pe.Estado = 'pagado'
        GROUP BY cl.idCliente, cl.Nombre, cl.Correo
        ORDER BY gasto_total DESC
        LIMIT %s
        """,
        (limite,),
    )

@app.get("/consultas/20-buscar-producto")
def consulta_20_buscar_producto(texto: str):
    return run_query(
        """
        SELECT p.idProducto, p.Nombre, p.Precio, c.Nombre AS categoria
        FROM Producto p
        JOIN Categoria c ON p.idCategoria = c.idCategoria
        WHERE p.Nombre LIKE CONCAT('%%', %s, '%%')
        """,
        (texto,),
    )