USE cafeteria_pos;

INSERT INTO Cliente (Nombre, Telefono, Correo) VALUES
('Sofia Mendoza', '9511112233', 'sofia@ejemplo.com'),
('Diego Hernandez', '9512223344', 'diego@ejemplo.com'),
('Valeria Cruz', '9513334455', 'valeria@ejemplo.com'),
('Mateo Ramirez', '9514445566', 'mateo@ejemplo.com');

INSERT INTO Empleado (Nombre, Rol) VALUES
('Camila Torres', 'Barista'),
('Luis Morales', 'Cajero'),
('Elena Castro', 'Gerente');

INSERT INTO Categoria (Nombre) VALUES
('Bebidas Calientes'),
('Bebidas Frias'),
('Panaderia'),
('Postres');

INSERT INTO Producto (idCategoria, Nombre, Precio, Stock) VALUES
(1, 'Cafe Americano', 42.00, 40),
(1, 'Capuchino Vainilla', 56.00, 25),
(2, 'Cold Brew', 60.00, 4),
(3, 'Concha de Vainilla', 22.00, 18),
(3, 'Croissant Mantequilla', 38.00, 3),
(4, 'Rebanada Pastel Chocolate', 65.00, 10);

INSERT INTO Pedido (idCliente, idEmpleado, idProducto, Cantidad, Monto, Fecha_Pedido, Estado) VALUES
(1, 1, 2, 2, 112.00, NOW(), 'pagado'),
(2, 2, 1, 1, 42.00, NOW(), 'pagado'),
(1, 1, 4, 2, 44.00, DATE_SUB(NOW(), INTERVAL 2 DAY), 'pagado'),
(3, 2, 3, 1, 60.00, DATE_SUB(NOW(), INTERVAL 1 DAY), 'pagado'),
(4, 1, 5, 1, 38.00, NOW(), 'pendiente'),
(2, 2, 2, 1, 56.00, DATE_SUB(NOW(), INTERVAL 3 DAY), 'cancelado');
