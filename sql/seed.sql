-- Optional synthetic data; run once in a new database after schema.sql.
BEGIN;
INSERT INTO customers (customer_name) VALUES ('Demo Customer'), ('Sample Customer');
INSERT INTO products (product_name, price, stock) VALUES
    ('Laptop', 25000.00, 10), ('Mouse', 350.00, 50), ('Keyboard', 750.00, 30);
COMMIT;
