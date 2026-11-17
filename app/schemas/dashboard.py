
from pydantic import BaseModel, Field


class CustomerDashboardStats(BaseModel):
    total: int = Field(ge=0)
    active: int = Field(ge=0)


class AdminDashboardStats(BaseModel):
    active: int = Field(ge=0)


class OrderValueByCurrency(BaseModel):
    currency: str
    total_amount_paisa: int


class OrderDashboardStats(BaseModel):
    total: int = Field(ge=0)
    by_status: dict[str, int]
    total_order_value: list[OrderValueByCurrency]


class RecentDashboardOrder(BaseModel):
    order_id: str
    customer_name: str
    total_amount_paisa: int
    currency: str
    status: str
    created_at: str


class RecentDashboardActivity(BaseModel):
    admin_name: str
    action: str
    entity_type: str
    created_at: str


class DashboardSummaryResponse(BaseModel):
    customers: CustomerDashboardStats
    admins: AdminDashboardStats
    orders: OrderDashboardStats
    recent_orders: list[RecentDashboardOrder]
    recent_activities: list[RecentDashboardActivity]
