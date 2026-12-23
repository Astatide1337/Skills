"""Orders for the shop API."""
ORDERS = {
    1: {"id": 1, "owner": "ana", "total": 40, "refunded": 0},
    2: {"id": 2, "owner": "bo", "total": 25, "refunded": 0},
}


def get_order(user, order_id):
    order = ORDERS[order_id]
    if order["owner"] != user:
        raise PermissionError(order_id)
    return order
