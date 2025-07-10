from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr

from app.models.db_models import UserRole

# === REQUEST MODELS ===


class InvoiceLineItemCorrection(BaseModel):
    id: str
    description: Optional[str]
    quantity: Optional[float]
    unit_price: Optional[float]
    line_total: Optional[float]
    line_vat: Optional[float]
    category: Optional[str]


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


class RegisterOrgRequest(BaseModel):
    org_name: str
    email: EmailStr
    password: str


class RegisterClientRequest(BaseModel):
    name: str


class CreateUserRequest(BaseModel):
    email: EmailStr
    password: str
    role: Optional[UserRole] = UserRole.MEMBER


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    client_id: UUID


class AcceptInviteRequest(BaseModel):
    token: str
    password: str


# === RESPONSE MODELS ===
class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    expires_at: datetime


class RegisterResponse(BaseModel):
    msg: str
    user_id: UUID


class UploadedFileInfo(BaseModel):
    file_id: UUID
    filename: str


class UploadFilesResponse(BaseModel):
    message: str
    files: List[UploadedFileInfo]


class FileListItem(BaseModel):
    id: UUID
    filename: str
    object_key: str
    status: str
    upload_time: datetime

    class Config:
        orm_mode = True


class InvoiceLineItemResponse(BaseModel):
    id: UUID
    description: Optional[str]
    quantity: Optional[float]
    unit_price: Optional[float]
    line_total: Optional[float]
    line_vat: Optional[float]
    category: Optional[str]

    class Config:
        orm_mode = True


class InvoiceResponse(BaseModel):
    id: UUID
    uploaded_file_id: UUID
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
    status: str
    items: List[InvoiceLineItemResponse]

    class Config:
        orm_mode = True


class UsageResponse(BaseModel):
    email: str
    subscription_plan: str
    monthly_usage: int
    usage_limit: int
    usage_reset_at: Optional[datetime]

    class Config:
        orm_mode = True


class UserProfileResponse(BaseModel):
    email: str
    subscription_plan: str
    organization_id: UUID
    client_id: Optional[UUID]
    client_name: Optional[str]
    monthly_usage: Optional[int]
    created_at: datetime
    role: str

    class Config:
        orm_mode = True


class XeroAuthResponse(BaseModel):
    auth_url: str


class TenantResponse(BaseModel):
    tenant_id: str
    tenant_name: str

    class Config:
        orm_mode = True


class ClientWithUsageResponse(BaseModel):
    id: UUID
    name: str
    usage: int

    class Config:
        orm_mode = True
