import os
from decimal import Decimal
from typing import List, Literal, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import pymysql
from pymysql.cursors import DictCursor

app = FastAPI(
    title="API Cafeteria POS",
    description="API REST para gestion de base de datos de cafeteria (CRUD + 20 consultas clave)",
    version="2.0.0",
)

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "cafeteria_pos")
DB_USER = os.getenv("DB_USER", "barista_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "barista_password")


def get_connection(autocommit: bool = True):
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=DictCursor,
        autocommit=autocommit,
    )


class ClienteCreate(BaseModel):
    Nombre: str
    Telefono: Optional[str] = None
    Correo: Optional[str] = None


class ClienteUpdate(BaseModel):
    Nombre: Optional[str] = None
    Telefono: Optional[str] = None
    Correo: Optional[str] = None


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


class ProductoEnPedido(BaseModel):
    idProducto: int
    Cantidad: int = Field(gt=0)


class PedidoCreate(BaseModel):
    idCliente: int
    idEmpleado: int
    Estado: Literal["pagado", "pendiente"] = "pagado"
    productos: List[ProductoEnPedido] = Field(min_length=1)


class PedidoEstadoUpdate(BaseModel):
    Estado: Literal["pagado", "pendiente", "cancelado"]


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


def run_transaction(funcion):
    """Ejecuta funcion(cursor) dentro de una transaccion: si algo falla, no se guarda nada."""
    conn = None
    try:
        conn = get_connection(autocommit=False)
        with conn.cursor() as cursor:
            resultado = funcion(cursor)
        conn.commit()
        return resultado
    except HTTPException:
        if conn:
            conn.rollback()
        raise
    except pymysql.MySQLError as exc:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=400, detail=f"Error en base de datos: {exc}")
    finally:
        if conn:
            conn.close()


def descontar_stock(cursor, id_pedido: int):
    """Resta del inventario los productos de un pedido; falla si alguno no alcanza."""
    cursor.execute("SELECT idProducto, Cantidad FROM DetallePedido WHERE idPedido = %s", (id_pedido,))
    for item in cursor.fetchall():
        cursor.execute(
            "SELECT Nombre, Stock FROM Producto WHERE idProducto = %s FOR UPDATE",
            (item["idProducto"],),
        )
        prod = cursor.fetchone()
        if prod["Stock"] < item["Cantidad"]:
            raise HTTPException(
                status_code=409,
                detail=f"Stock insuficiente para '{prod['Nombre']}': hay {prod['Stock']}, se necesitan {item['Cantidad']}",
            )
        cursor.execute(
            "UPDATE Producto SET Stock = Stock - %s WHERE idProducto = %s",
            (item["Cantidad"], item["idProducto"]),
        )


def regresar_stock(cursor, id_pedido: int):
    """Devuelve al inventario los productos de un pedido (al cancelarlo o borrarlo)."""
    cursor.execute(
        """
        UPDATE Producto pr
        JOIN DetallePedido d ON pr.idProducto = d.idProducto
        SET pr.Stock = pr.Stock + d.Cantidad
        WHERE d.idPedido = %s
        """,
        (id_pedido,),
    )


@app.get("/")
def root():
    return {"mensaje": "API Cafeteria POS activa", "docs": "/docs"}


# --- CRUD CLIENTES ---

@app.get("/clientes")
def listar_clientes():
    return run_query("SELECT idCliente, Nombre, Telefono, Correo FROM Cliente ORDER BY idCliente")


@app.get("/clientes/{id_cliente}")
def obtener_cliente(id_cliente: int):
    res = run_query("SELECT idCliente, Nombre, Telefono, Correo FROM Cliente WHERE idCliente = %s", (id_cliente,))
    if not res:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return res[0]


@app.post("/clientes", status_code=201)
def crear_cliente(cliente: ClienteCreate):
    res = run_query(
        "INSERT INTO Cliente (Nombre, Telefono, Correo) VALUES (%s, %s, %s)",
        (cliente.Nombre, cliente.Telefono, cliente.Correo),
    )
    return {"idCliente": res["last_id"], **cliente.model_dump()}


@app.put("/clientes/{id_cliente}")
def actualizar_cliente(id_cliente: int, cliente: ClienteUpdate):
    actual = run_query("SELECT * FROM Cliente WHERE idCliente = %s", (id_cliente,))
    if not actual:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    datos = actual[0]
    nuevo_nom = cliente.Nombre if cliente.Nombre is not None else datos["Nombre"]
    nuevo_tel = cliente.Telefono if cliente.Telefono is not None else datos["Telefono"]
    nuevo_cor = cliente.Correo if cliente.Correo is not None else datos["Correo"]
    run_query(
        "UPDATE Cliente SET Nombre = %s, Telefono = %s, Correo = %s WHERE idCliente = %s",
        (nuevo_nom, nuevo_tel, nuevo_cor, id_cliente),
    )
    return {"idCliente": id_cliente, "Nombre": nuevo_nom, "Telefono": nuevo_tel, "Correo": nuevo_cor}


@app.delete("/clientes/{id_cliente}")
def eliminar_cliente(id_cliente: int):
    if run_query("SELECT 1 FROM Pedido WHERE idCliente = %s LIMIT 1", (id_cliente,)):
        raise HTTPException(status_code=409, detail="No se puede borrar: el cliente tiene pedidos registrados")
    res = run_query("DELETE FROM Cliente WHERE idCliente = %s", (id_cliente,))
    if res["affected_rows"] == 0:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return {"eliminado": True, "idCliente": id_cliente}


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
    if run_query("SELECT 1 FROM DetallePedido WHERE idProducto = %s LIMIT 1", (id_producto,)):
        raise HTTPException(status_code=409, detail="No se puede borrar: el producto aparece en pedidos registrados")
    res = run_query("DELETE FROM Producto WHERE idProducto = %s", (id_producto,))
    if res["affected_rows"] == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return {"eliminado": True, "idProducto": id_producto}


# --- CRUD PEDIDOS ---

@app.get("/pedidos")
def listar_pedidos():
    return run_query(
        """
        SELECT pe.idPedido, pe.Fecha_Pedido, pe.Estado, pe.Total,
               cl.Nombre AS cliente, e.Nombre AS empleado,
               COUNT(d.idDetalle) AS num_productos
        FROM Pedido pe
        JOIN Cliente cl ON pe.idCliente = cl.idCliente
        JOIN Empleado e ON pe.idEmpleado = e.idEmpleado
        LEFT JOIN DetallePedido d ON pe.idPedido = d.idPedido
        GROUP BY pe.idPedido, pe.Fecha_Pedido, pe.Estado, pe.Total, cl.Nombre, e.Nombre
        ORDER BY pe.idPedido DESC
        """
    )


@app.get("/pedidos/{id_pedido}")
def obtener_pedido(id_pedido: int):
    pedido = run_query(
        """
        SELECT pe.idPedido, pe.Fecha_Pedido, pe.Estado, pe.Total,
               pe.idCliente, cl.Nombre AS cliente, pe.idEmpleado, e.Nombre AS empleado
        FROM Pedido pe
        JOIN Cliente cl ON pe.idCliente = cl.idCliente
        JOIN Empleado e ON pe.idEmpleado = e.idEmpleado
        WHERE pe.idPedido = %s
        """,
        (id_pedido,),
    )
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    detalle = run_query(
        """
        SELECT d.idProducto, pr.Nombre AS producto, d.Cantidad, d.PrecioUnitario, d.Subtotal
        FROM DetallePedido d
        JOIN Producto pr ON d.idProducto = pr.idProducto
        WHERE d.idPedido = %s
        ORDER BY d.idDetalle
        """,
        (id_pedido,),
    )
    return {**pedido[0], "productos": detalle}


@app.post("/pedidos", status_code=201)
def crear_pedido(pedido: PedidoCreate):
    # Si el mismo producto viene dos veces en la lista, se suman las cantidades
    cantidades = {}
    for item in pedido.productos:
        cantidades[item.idProducto] = cantidades.get(item.idProducto, 0) + item.Cantidad

    def crear(cursor):
        cursor.execute("SELECT idCliente FROM Cliente WHERE idCliente = %s", (pedido.idCliente,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Cliente no encontrado")
        cursor.execute("SELECT idEmpleado FROM Empleado WHERE idEmpleado = %s", (pedido.idEmpleado,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Empleado no encontrado")

        # Busca cada producto, toma su precio actual y calcula el total
        lineas = []
        total = Decimal("0")
        for id_producto, cantidad in cantidades.items():
            cursor.execute("SELECT Precio FROM Producto WHERE idProducto = %s", (id_producto,))
            prod = cursor.fetchone()
            if not prod:
                raise HTTPException(status_code=404, detail=f"Producto {id_producto} no encontrado")
            subtotal = prod["Precio"] * cantidad
            total += subtotal
            lineas.append((id_producto, cantidad, prod["Precio"], subtotal))

        cursor.execute(
            "INSERT INTO Pedido (idCliente, idEmpleado, Estado, Total) VALUES (%s, %s, %s, %s)",
            (pedido.idCliente, pedido.idEmpleado, pedido.Estado, total),
        )
        id_pedido = cursor.lastrowid
        cursor.executemany(
            """
            INSERT INTO DetallePedido (idPedido, idProducto, Cantidad, PrecioUnitario, Subtotal)
            VALUES (%s, %s, %s, %s, %s)
            """,
            [(id_pedido, *linea) for linea in lineas],
        )
        descontar_stock(cursor, id_pedido)
        return id_pedido

    id_pedido = run_transaction(crear)
    return obtener_pedido(id_pedido)


@app.put("/pedidos/{id_pedido}/estado")
def actualizar_estado_pedido(id_pedido: int, body: PedidoEstadoUpdate):
    def actualizar(cursor):
        cursor.execute("SELECT Estado FROM Pedido WHERE idPedido = %s FOR UPDATE", (id_pedido,))
        actual = cursor.fetchone()
        if not actual:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        anterior = actual["Estado"]
        if body.Estado == "cancelado" and anterior != "cancelado":
            regresar_stock(cursor, id_pedido)
        elif anterior == "cancelado" and body.Estado != "cancelado":
            descontar_stock(cursor, id_pedido)
        cursor.execute("UPDATE Pedido SET Estado = %s WHERE idPedido = %s", (body.Estado, id_pedido))
        return anterior

    anterior = run_transaction(actualizar)
    return {"idPedido": id_pedido, "EstadoAnterior": anterior, "Estado": body.Estado}


@app.delete("/pedidos/{id_pedido}")
def eliminar_pedido(id_pedido: int):
    def eliminar(cursor):
        cursor.execute("SELECT Estado FROM Pedido WHERE idPedido = %s FOR UPDATE", (id_pedido,))
        actual = cursor.fetchone()
        if not actual:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        if actual["Estado"] != "cancelado":
            regresar_stock(cursor, id_pedido)
        # ON DELETE CASCADE borra tambien sus filas de DetallePedido
        cursor.execute("DELETE FROM Pedido WHERE idPedido = %s", (id_pedido,))

    run_transaction(eliminar)
    return {"eliminado": True, "idPedido": id_pedido}


# --- 20 CONSULTAS CLAVE ---

@app.get("/consultas/01-ventas-hoy")
def consulta_01_ventas_hoy():
    return run_query(
        """
        SELECT COALESCE(SUM(Total), 0) AS total_ventas_hoy, COUNT(*) AS pedidos_hoy
        FROM Pedido
        WHERE DATE(Fecha_Pedido) = CURDATE() AND Estado = 'pagado'
        """
    )


@app.get("/consultas/02-productos-mas-vendidos")
def consulta_02_productos_mas_vendidos():
    return run_query(
        """
        SELECT pr.Nombre, SUM(d.Cantidad) AS unidades_vendidas
        FROM DetallePedido d
        JOIN Pedido pe ON d.idPedido = pe.idPedido
        JOIN Producto pr ON d.idProducto = pr.idProducto
        WHERE pe.Estado = 'pagado'
        GROUP BY pr.idProducto, pr.Nombre
        ORDER BY unidades_vendidas DESC
        """
    )


@app.get("/consultas/03-ingresos-por-categoria")
def consulta_03_ingresos_por_categoria():
    return run_query(
        """
        SELECT c.Nombre AS categoria, SUM(d.Subtotal) AS ingresos
        FROM DetallePedido d
        JOIN Pedido pe ON d.idPedido = pe.idPedido
        JOIN Producto pr ON d.idProducto = pr.idProducto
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
        SELECT cl.Nombre, COUNT(pe.idPedido) AS total_pedidos, SUM(pe.Total) AS gasto_total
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
        SELECT e.Nombre, e.Rol, COUNT(pe.idPedido) AS pedidos_atendidos, COALESCE(SUM(pe.Total), 0) AS monto_cobrado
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
               GROUP_CONCAT(CONCAT(d.Cantidad, 'x ', pr.Nombre) ORDER BY d.idDetalle SEPARATOR ', ') AS productos,
               pe.Total, pe.Estado
        FROM Pedido pe
        JOIN Cliente cl ON pe.idCliente = cl.idCliente
        JOIN Empleado e ON pe.idEmpleado = e.idEmpleado
        JOIN DetallePedido d ON pe.idPedido = d.idPedido
        JOIN Producto pr ON d.idProducto = pr.idProducto
        GROUP BY pe.idPedido, pe.Fecha_Pedido, cl.Nombre, e.Nombre, pe.Total, pe.Estado
        ORDER BY pe.Fecha_Pedido DESC
        """
    )


@app.get("/consultas/08-pedidos-pendientes-cancelados")
def consulta_08_pedidos_pendientes_cancelados():
    return run_query(
        """
        SELECT idPedido, Fecha_Pedido, Total, Estado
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
        WHERE pr.idProducto NOT IN (
            SELECT DISTINCT d.idProducto
            FROM DetallePedido d
            JOIN Pedido pe ON d.idPedido = pe.idPedido
            WHERE pe.Estado = 'pagado'
        """
    )


@app.get("/consultas/10-ticket-promedio")
def consulta_10_ticket_promedio():
    return run_query(
        """
        SELECT ROUND(AVG(Total), 2) AS ticket_promedio
        FROM Pedido
        WHERE Estado = 'pagado'
        """
    )


@app.get("/consultas/11-ventas-por-dia")
def consulta_11_ventas_por_dia():
    return run_query(
        """
        SELECT DATE(Fecha_Pedido) AS dia, COUNT(*) AS pedidos, SUM(Total) AS total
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
            SELECT c.Nombre AS categoria, pr.Nombre AS producto, SUM(d.Cantidad) AS unidades,
                   RANK() OVER (PARTITION BY c.idCategoria ORDER BY SUM(d.Cantidad) DESC) AS rk
            FROM DetallePedido d
            JOIN Pedido pe ON d.idPedido = pe.idPedido
            JOIN Producto pr ON d.idProducto = pr.idProducto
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
          SUM(CASE WHEN Fecha_Pedido >= NOW() - INTERVAL 7 DAY THEN Total ELSE 0 END) AS ultimos_7_dias,
          SUM(CASE WHEN Fecha_Pedido <  NOW() - INTERVAL 7 DAY
                    AND Fecha_Pedido >= NOW() - INTERVAL 14 DAY THEN Total ELSE 0 END) AS semana_anterior
        FROM Pedido
        WHERE Estado = 'pagado'
        """
    )


@app.get("/consultas/19-top-clientes")
def consulta_19_top_clientes(limite: int = 3):
    return run_query(
        """
        SELECT cl.Nombre, cl.Correo, SUM(pe.Total) AS gasto_total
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
