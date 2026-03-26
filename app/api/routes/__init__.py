from fastapi import APIRouter
from app.api.routes import auth, audit, dashboard, categories, products, inventory, orders, order_statuses, pos, reports, users, employees, roles, customers

api_router = APIRouter()
# health.router is mounted in main.py at /health (not under /api) so liveness/readiness stay public
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(audit.router, tags=["audit"])
api_router.include_router(dashboard.router, tags=["dashboard"])
api_router.include_router(categories.router, tags=["categories"])
api_router.include_router(products.router, tags=["products"])
api_router.include_router(inventory.router, tags=["inventory"])
api_router.include_router(orders.router, tags=["orders"])
api_router.include_router(order_statuses.router, tags=["orders"])
api_router.include_router(pos.router, tags=["pos"])
api_router.include_router(customers.router, tags=["customers"])
api_router.include_router(reports.router, tags=["reports"])
api_router.include_router(users.router, tags=["users"])
api_router.include_router(roles.router, tags=["roles"])
api_router.include_router(employees.router, tags=["employees"])