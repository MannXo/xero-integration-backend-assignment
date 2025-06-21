from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class FileProcessRequest(BaseModel):
    file_ids: List[str]

class InvoiceLineItemCorrection(BaseModel):
    id: str
    description: Optional[str]
    quantity: Optional[float]
    unit_price: Optional[float]
    line_total: Optional[float]
    line_vat: Optional[float]
    category: Optional[str]
    tax_type: Optional[str]

class InvoiceCorrectionRequest(BaseModel):
    invoice_number: Optional[str]
    date: Optional[datetime]
    due_date: Optional[datetime]
    total_amount: Optional[float]
    currency: Optional[str]
    vendor_name: Optional[str]
    customer_name: Optional[str]
    vat_percentage: Optional[float]
    vat_amount: Optional[float]
    total_category: Optional[str]

    items: Optional[List[InvoiceLineItemCorrection]]

class UsageResponse(BaseModel):
    email: str
    subscription_plan: str
    monthly_usage: int
    usage_limit: int
    usage_reset_at: Optional[datetime]

class UserProfileResponse(BaseModel):
    email: str
    subscription_plan: str
    monthly_usage: int
    usage_limit: int
    usage_reset_at: Optional[datetime]
    created_at: datetime

class TenantResponse(BaseModel):
    tenant_id: str
    tenant_name: str

class SyncRequest(BaseModel):
    tenant_id: str