from pydantic import BaseModel


class DashboardSummary(BaseModel):
    total_sales: float
    total_orders: int
    profit: float
    products_sold: int
    top_selling_product_sold: int
    total_products: int = 0
    low_stock_count: int = 0
