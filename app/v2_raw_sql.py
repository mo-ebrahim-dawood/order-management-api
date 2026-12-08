from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv

app = FastAPI()


load_dotenv()


def get_db():
    """Open a separate database connection and cursor for each request."""
    conn = None
    try:
        conn = psycopg2.connect(os.environ["DATABASE_URL"], cursor_factory=RealDictCursor)
    except (KeyError, psycopg2.Error):
        raise HTTPException(status_code=503, detail="Database unavailable.")
    try:
        with conn.cursor() as cursor:
            yield conn, cursor
    finally:
        conn.close()


class OrderItem(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)

class OrderCreate(BaseModel):
    customer_id: int = Field(gt=0)
    products: list[OrderItem] = Field(min_length=1)

class OrderUpdate(BaseModel):
    customer_id: int | None = Field(default=None, gt=0)
    products: list[OrderItem] | None = Field(
        default=None, min_length=1
    )


@app.get("/")
def root():
    return{"message": "Hello World"}


@app.get("/orders")
def get_orders(db=Depends(get_db)):
    conn, cursor = db
    try:
        cursor.execute("""
            SELECT o.order_id, c.customer_name, SUM(oi.unit_price * oi.quantity) AS total_value
            FROM customers c
            JOIN orders o
            ON c.customer_id = o.customer_id
            JOIN order_items oi
            ON o.order_id = oi.order_id
            GROUP BY o.order_id, c.customer_name
            ORDER BY o.order_id
        """)
        return cursor.fetchall()
    
    except psycopg2.Error:
        raise HTTPException(status_code=500, detail="Internal database error.")
    finally:
        conn.rollback()


@app.get("/orders/{id}")
def get_order(id: int, db=Depends(get_db)):
    conn, cursor = db
    try:
        cursor.execute("""
            SELECT
                o.order_id,
                c.customer_name,
                JSON_AGG(
                    JSON_BUILD_OBJECT(
                        'product_id', p.product_id,
                        'product_name', p.product_name,
                        'unit_price', oi.unit_price,
                        'quantity', oi.quantity
                    )
                ) AS products,
                SUM(oi.unit_price * oi.quantity) AS order_total
            FROM customers c
            JOIN orders o
                ON c.customer_id = o.customer_id
            JOIN order_items oi
                ON o.order_id = oi.order_id
            JOIN products p
                ON oi.product_id = p.product_id
            WHERE o.order_id = %s
            GROUP BY o.order_id, c.customer_name
        """, (id,))

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail=f"Order {id} not found."
            )

        return order

    except psycopg2.Error as error:
        print(f"Database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )

    finally:
        conn.rollback()


@app.post("/orders", status_code=201)
def create_order(order: OrderCreate, db=Depends(get_db)):
    conn, cursor = db
    try:
        cursor.execute("""
            SELECT customer_id FROM customers
            WHERE customer_id = %s
        """, (order.customer_id,))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail=f"Customer {order.customer_id} not found."
            )

        cursor.execute("""
            INSERT INTO orders (customer_id)
            VALUES (%s)
            RETURNING order_id
        """, (order.customer_id,))

        order_id = cursor.fetchone()["order_id"]

        for product in order.products:

            cursor.execute("""
                SELECT price, stock FROM products
                WHERE product_id = %s
                FOR UPDATE
            """, (product.product_id,))

            db_product = cursor.fetchone()

            if not db_product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {product.product_id} not found."
                )

            if product.quantity > db_product["stock"]:
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {product.product_id}. "
                           f"Available: {db_product['stock']}"
                )

            cursor.execute("""
                INSERT INTO order_items
                    (order_id, product_id, quantity, unit_price)
                VALUES (%s, %s, %s, %s)
            """, (
                order_id,
                product.product_id,
                product.quantity,
                db_product["price"]
            ))

            cursor.execute("""
                UPDATE products
                SET stock = stock - %s
                WHERE product_id = %s AND stock >= %s
            """, (
                product.quantity,
                product.product_id,
                product.quantity
            ))

            if cursor.rowcount != 1:
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {product.product_id}."
                )

        conn.commit()

        return {
            "message": "Order created successfully.",
            "order_id": order_id
        }

    except HTTPException:
        conn.rollback()
        raise

    except psycopg2.Error as error:
        conn.rollback()
        print(f"Database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )
    

@app.delete("/orders/{id}", status_code=204)
def delete_order(id: int, db=Depends(get_db)):
    conn, cursor = db
    try:
        cursor.execute("""
            SELECT order_id
            FROM orders
            WHERE order_id = %s
            FOR UPDATE
        """, (id,))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail=f"Order {id} not found."
            )

        cursor.execute("""
            UPDATE products p
            SET stock = p.stock + items.total_quantity
            FROM (
                SELECT product_id, SUM(quantity) AS total_quantity
                FROM order_items
                WHERE order_id = %s
                GROUP BY product_id
            ) AS items
            WHERE p.product_id = items.product_id
        """, (id,))

        cursor.execute("""
            DELETE FROM orders
            WHERE order_id = %s
        """, (id,))

        conn.commit()
       
    except HTTPException:
        conn.rollback()
        raise

    except psycopg2.Error as error:
        conn.rollback()
        print(f"Database error: {error}")

        raise HTTPException(
           status_code=500,
           detail="Internal database error."
       ) 

@app.put("/orders/{id}", status_code=200)
def update_order(id: int, order: OrderCreate, db=Depends(get_db)):
    conn, cursor = db
    try:
        cursor.execute("""
            SELECT order_id FROM orders
            WHERE order_id = %s
            FOR UPDATE
        """, (id,))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail=f"Order {id} not found."
            )

        cursor.execute("""
            SELECT customer_id FROM customers
            WHERE customer_id = %s
        """, (order.customer_id,))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail=f"Customer {order.customer_id} not found."
            )

        cursor.execute("""
            UPDATE products p
            SET stock = p.stock + items.total_quantity
            FROM (
                SELECT product_id, SUM(quantity) AS total_quantity
                FROM order_items
                WHERE order_id = %s
                GROUP BY product_id
            ) AS items
            WHERE p.product_id = items.product_id
        """, (id,))

        cursor.execute("""
            DELETE FROM order_items
            WHERE order_id = %s
        """, (id,))

        cursor.execute("""
            UPDATE orders
            SET customer_id = %s
            WHERE order_id = %s
        """, (order.customer_id, id))

        for product in order.products:

            cursor.execute("""
                SELECT price, stock FROM products
                WHERE product_id = %s
                FOR UPDATE
            """, (product.product_id,))

            db_product = cursor.fetchone()

            if not db_product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {product.product_id} not found."
                )

            if product.quantity > db_product["stock"]:
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {product.product_id}."
                )

            cursor.execute("""
                INSERT INTO order_items
                    (order_id, product_id, quantity, unit_price)
                VALUES (%s, %s, %s, %s)
            """, (
                id,
                product.product_id,
                product.quantity,
                db_product["price"]
            ))

            cursor.execute("""
                UPDATE products
                SET stock = stock - %s
                WHERE product_id = %s AND stock >= %s
            """, (
                product.quantity,
                product.product_id,
                product.quantity
            ))

            if cursor.rowcount != 1:
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {product.product_id}."
                )

        conn.commit()

        return {
            "message": "Order updated successfully.",
            "order_id": id
        }

    except HTTPException:
        conn.rollback()
        raise

    except psycopg2.Error as error:
        conn.rollback()
        print(f"Database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )



@app.patch("/orders/{id}", status_code=200)
def patch_order(id: int, order: OrderUpdate, db=Depends(get_db)):
    conn, cursor = db

    updated_data = order.model_dump(exclude_unset=True)

    if not updated_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided to update."
        )

    if any(value is None for value in updated_data.values()):
        raise HTTPException(
            status_code=422,
            detail="Order fields cannot be null."
        )

    try:
        cursor.execute("""
            SELECT order_id FROM orders
            WHERE order_id = %s
            FOR UPDATE
        """, (id,))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail=f"Order {id} not found."
            )

        if "customer_id" in updated_data:

            cursor.execute("""
                SELECT customer_id FROM customers
                WHERE customer_id = %s
            """, (order.customer_id,))

            if not cursor.fetchone():
                raise HTTPException(
                    status_code=404,
                    detail=f"Customer {order.customer_id} not found."
                )

            cursor.execute("""
                UPDATE orders
                SET customer_id = %s
                WHERE order_id = %s
            """, (order.customer_id, id))

        if "products" in updated_data:

            cursor.execute("""
                UPDATE products p
                SET stock = p.stock + items.total_quantity
                FROM (
                    SELECT product_id,
                           SUM(quantity) AS total_quantity
                    FROM order_items
                    WHERE order_id = %s
                    GROUP BY product_id
                ) AS items
                WHERE p.product_id = items.product_id
            """, (id,))

            cursor.execute("""
                DELETE FROM order_items
                WHERE order_id = %s
            """, (id,))

            for product in order.products:

                cursor.execute("""
                    SELECT price, stock FROM products
                    WHERE product_id = %s
                    FOR UPDATE
                """, (product.product_id,))

                db_product = cursor.fetchone()

                if not db_product:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Product {product.product_id} not found."
                    )

                if product.quantity > db_product["stock"]:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Insufficient stock for product {product.product_id}."
                    )

                cursor.execute("""
                    INSERT INTO order_items
                        (order_id, product_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s)
                """, (
                    id,
                    product.product_id,
                    product.quantity,
                    db_product["price"]
                ))

                cursor.execute("""
                    UPDATE products
                    SET stock = stock - %s
                    WHERE product_id = %s AND stock >= %s
                """, (
                    product.quantity,
                    product.product_id,
                    product.quantity
                ))

                if cursor.rowcount != 1:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Insufficient stock for product {product.product_id}."
                    )

        conn.commit()

        return {
            "message": "Order updated successfully.",
            "order_id": id
        }

    except HTTPException:
        conn.rollback()
        raise

    except psycopg2.Error as error:
        conn.rollback()
        print(f"Database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )
