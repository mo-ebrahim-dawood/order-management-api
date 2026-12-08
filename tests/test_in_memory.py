import copy
import unittest
from fastapi.testclient import TestClient
from app import v1_in_memory as api


class InMemoryTests(unittest.TestCase):
    def setUp(self):
        original = copy.deepcopy(api.orders)
        self.addCleanup(lambda: api.orders.__setitem__(slice(None), original))
        api.orders[:] = []
        self.client = TestClient(api.app)

    def test_order_lifecycle(self):
        response = self.client.post("/orders", json={"product": "Mouse", "quantity": 2, "price": 50})
        self.assertEqual(response.status_code, 201)
        order_id = response.json()["id"]
        url = f"/orders/{order_id}"
        self.assertEqual(len(self.client.get("/orders").json()), 1)
        self.assertEqual(self.client.get(url).json()["quantity"], 2)
        self.assertEqual(self.client.put(url, json={"product": "Keyboard", "quantity": 3, "price": 100}).status_code, 200)
        self.assertEqual(self.client.patch(url, json={"quantity": 4}).json()["quantity"], 4)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_invalid_quantity(self):
        response = self.client.post("/orders", json={"product": "Mouse", "quantity": 0, "price": 50})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
