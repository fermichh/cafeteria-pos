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

