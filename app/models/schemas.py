from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing" 
    COMPLETED = "completed"
    FAILED = "failed"


class InvoiceLineItem(BaseModel):
    description: Optional[str]
    quantity: Optional[float]
    unit_price: Optional[float]
    line_total: Optional[float]
    line_vat: Optional[float]
    raw_line_category: Optional[str]
    category: Optional[str]
    tax_type: Optional[str] = "NONE"
        
    model_config = {
        "from_attributes": True
    }

class InvoiceData(BaseModel):
    invoice_number: Optional[str]
    date: Optional[str]
    due_date: Optional[str]
    total_amount: Optional[str]
    vendor_name: Optional[str]
    customer_name: Optional[str]
    currency: Optional[str]
    vat_percentage: Optional[str]
    vat_amount: Optional[str]
    raw_total_category: Optional[str]
    total_category: Optional[str]
    items: List[InvoiceLineItem] = []


class FileStatus(BaseModel):
    filename: str
    upload_time: datetime
    status: str
    xero_invoice_id: str | None = None
    error: str | None = None

    model_config = {
        "from_attributes": True
    }
