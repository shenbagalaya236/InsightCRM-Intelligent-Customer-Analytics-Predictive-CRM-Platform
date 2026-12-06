from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class OrganizationOut(BaseModel):
    id: int
    name: str
    slug: str
    industry: Optional[str] = None
    plan: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    industry: Optional[str] = None
    plan: Optional[str] = None
    settings_json: Optional[str] = None


class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=180)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = "viewer"
    organization_id: Optional[int] = None


class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=180)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: str = Field(..., min_length=2, max_length=200)
    industry: str = "Technology"


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=180)
    role: Optional[str] = None
    status: Optional[str] = None


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=180)
    current_password: Optional[str] = None
    new_password: Optional[str] = Field(None, min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    organization_id: int
    organization_name: Optional[str] = None
    role: str
    status: str
    created_at: datetime
    last_login: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CustomerCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = None
    company_name: Optional[str] = None
    industry: str = "Technology"
    location: str = "New York, USA"
    region: str = "North America"
    status: str = "active"
    source: str = "Direct"
    assigned_account_manager_id: Optional[int] = None


class CustomerUpdate(BaseModel):
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company_name: Optional[str] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    region: Optional[str] = None
    status: Optional[str] = None
    source: Optional[str] = None
    assigned_account_manager_id: Optional[int] = None


class CustomerOut(BaseModel):
    id: int
    organization_id: int
    company_id: Optional[int] = None
    first_name: str
    last_name: str
    email: str
    phone: Optional[str] = None
    company_name: Optional[str] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    region: Optional[str] = None
    registration_date: datetime
    status: str
    source: Optional[str] = None
    total_purchases: int
    total_revenue: float
    last_purchase_date: Optional[datetime] = None
    last_interaction_date: Optional[datetime] = None
    assigned_account_manager_id: Optional[int] = None
    is_synthetic: bool

    model_config = {"from_attributes": True}


class CustomerListResponse(BaseModel):
    items: List[CustomerOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class OrderCreate(BaseModel):
    customer_id: int
    product_id: int
    quantity: int = Field(1, ge=1, le=1000)
    discount_amount: float = Field(0.0, ge=0.0)
    channel: str = "Web"
    payment_method: str = "Credit Card"


class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)


class WebhookCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    url: str = Field(..., min_length=8, max_length=500)
    event_types: List[str] = ["customer.created", "transaction.completed"]


class ReportGenerateRequest(BaseModel):
    report_type: str
    format: str = "pdf"
    range_days: int = 90
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    segment: Optional[str] = None
    category: Optional[str] = None
    region: Optional[str] = None
