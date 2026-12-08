from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from random import randrange

app = FastAPI()


orders = [
    {
        "product": "Laptop",
        "quantity": 5,
        "price": 1000,
        "id": 1

    },
    {
        "product": "Phone",
        "quantity": 2,
        "price": 500,
        "id": 2
    }
]


class OrderData(BaseModel):
    product: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    price: float = Field(gt=0)


class Order(OrderData):
    id: int


class OrderUpdate(BaseModel):
    product: str | None = Field(default=None, min_length=1)
    quantity: int | None = Field(default=None, gt=0)
    price: float | None = Field(default=None, gt=0)



@app.get("/")
def root():
    return{"message": "Hello World"}


@app.get("/orders")
def get_orders():
    return orders


@app.get("/orders/{id}")
def get_order(id: int):
    for order in orders:     
        if id == order["id"]:
            return order
        
    raise HTTPException(
        status_code=404,
        detail="Order not found."
    )


@app.post("/orders", status_code= 201)
def create_orders(order: OrderData):
    order = order.model_dump()
    order["id"] = randrange(0, 1000)
    orders.append(order)
    print(orders)
    return order


@app.delete("/orders/{id}", status_code=204)
def delete_order(id: int):
    for order in orders:
        if id == order["id"]:
            orders.remove(order)
            return
        
    raise HTTPException(
        status_code= 404,
        detail=f"Order {id} not found."
    )


@app.put("/orders/{id}")
def put_order(id: int, new_order: OrderData):
    for index, order in enumerate(orders):
        if id == order["id"]:
             updated_order = new_order.model_dump()
             updated_order["id"] = id

             orders[index] = updated_order
        
             return updated_order

    raise HTTPException(
        status_code= 404,
        detail=f"Order: {id} not exist."
    )


@app.patch("/orders/{id}")
def patch_order(id: int, new_order: OrderUpdate):
    for order in orders:
        if id == order["id"]:
            updated_order = new_order.model_dump(
                exclude_unset=True
            )

            order.update(updated_order) 
                    
            return order

    raise HTTPException(
            status_code= 404,
            detail=f"Order: {id} not exist."
        )
