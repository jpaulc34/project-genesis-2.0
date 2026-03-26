from pydantic import BaseModel


class SalesReport(BaseModel):
    range: str
    start_date: str | None = None
    end_date: str | None = None
    total_income: float
    total_sales: float
    total_profit: float


class OrderReportRow(BaseModel):
    id: int
    order_no: str
    status: str
    total: float
    created_at: str | None
    completed_at: str | None


class OrdersReport(BaseModel):
    range: str
    start_date: str | None = None
    end_date: str | None = None
    status_filter: str | None
    total_count: int
    total_sales: float
    orders: list[OrderReportRow]


class OrderStatsBucket(BaseModel):
    """Aggregated order stats for a single time bucket."""

    period: str  # YYYY-MM-DD (first day of bucket)
    period_end: str | None = None  # last day of bucket (for month/year/quarter)
    order_count: int
    total_sales: float


class OrderStatsByStatusRow(BaseModel):
    """Order count and total sales for one status in the date range."""

    status: str
    order_count: int
    total_sales: float


class OrderStatsReport(BaseModel):
    """Order statistics over a date range, grouped by time buckets."""

    group_by: str  # day | month | year | quarter
    start_date: str
    end_date: str
    statuses: list[str] | None = None  # None or ["all"] when status=all
    total_order_count: int
    total_sales: float
    by_status: list[OrderStatsByStatusRow]  # e.g. active: 44, completed: 65, ...
    buckets: list[OrderStatsBucket]


class ProductReportRow(BaseModel):
    product_id: int
    name: str
    units_sold: int
    revenue: float
    profit: float


class ProductsReport(BaseModel):
    range: str
    start_date: str | None = None
    end_date: str | None = None
    products: list[ProductReportRow]


class CustomerReportRow(BaseModel):
    customer_id: int
    name: str
    customer_type: str
    order_count: int
    total_sales: float
    total_discount: float


class CustomersReport(BaseModel):
    range: str
    start_date: str | None = None
    end_date: str | None = None
    customers: list[CustomerReportRow]


class AnalyticsSummary(BaseModel):
    order_count: int
    total_sales: float
    total_profit: float
    profit_margin_pct: float | None  # (profit/sales)*100 when sales > 0
    average_order_value: float


class AnalyticsDailyRow(BaseModel):
    date: str
    order_count: int
    sales: float
    profit: float


class AnalyticsTimeBucketRow(BaseModel):
    """One bucket for graph time series (daily, monthly, or yearly)."""
    period: str  # YYYY-MM-DD (first day of period)
    period_end: str | None = None  # last day of period (for monthly/yearly)
    order_count: int
    revenue: float
    profit: float


class AnalyticsTopProductRow(BaseModel):
    product_id: int
    name: str
    units_sold: int
    revenue: float


class AnalyticsCategoryRow(BaseModel):
    category_id: int | None
    category_name: str
    revenue: float
    units_sold: int


class AnalyticsPreviousPeriod(BaseModel):
    """Same-length period before current range for trend comparison."""
    order_count: int
    total_sales: float
    total_profit: float
    pct_change_orders: float | None
    pct_change_sales: float | None
    pct_change_profit: float | None


class OrdersByStatusRow(BaseModel):
    status: str
    count: int


class LowStockSnapshotItem(BaseModel):
    variant_id: int
    product_id: int
    product_name: str
    variant_name: str
    stocks: int
    low_stock_threshold: int


class LowStockSnapshot(BaseModel):
    count: int
    items: list[LowStockSnapshotItem]


class AnalyticsReport(BaseModel):
    """One-call owner dashboard: KPIs, trends, time series, top products, categories, pipeline, low stock."""
    range: str
    start_date: str | None = None
    end_date: str | None = None
    granularity: str  # daily | monthly | yearly
    summary: AnalyticsSummary
    previous_period: AnalyticsPreviousPeriod | None = None  # trend vs same-length prior period
    daily: list[AnalyticsDailyRow]  # same as time_series when granularity=daily (legacy shape)
    time_series: list[AnalyticsTimeBucketRow]  # revenue/profit per period (requested granularity)
    time_series_monthly: list[AnalyticsTimeBucketRow]  # last 12 months for monthly chart
    top_products: list[AnalyticsTopProductRow]
    revenue_by_category: list[AnalyticsCategoryRow]
    orders_by_status: list[OrdersByStatusRow]  # pipeline in date range
    low_stock_snapshot: LowStockSnapshot  # items at or below threshold (current state)


class InventoryReportItem(BaseModel):
    variant_id: int
    product_id: int
    product_code: str
    name: str
    category: str
    variant_name: str
    stocks: int
    low_stock_threshold: int
    is_low_stock: bool
    value_at_cost: float


class InventoryReport(BaseModel):
    generated_at: str
    total_products: int
    low_stock_count: int
    total_quantity: int
    total_value_at_cost: float
    items: list[InventoryReportItem]
