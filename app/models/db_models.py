# db_models.py
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.session import Base

class Token(Base):
    __tablename__ = 'tokens'
    id = Column(Integer, primary_key=True)
    access_token = Column(String)
    refresh_token = Column(String)
    expires_at = Column(Integer)
    obtained_at = Column(DateTime, default=datetime.utcnow)

class UploadedFile(Base):
    __tablename__ = 'uploaded_files'
    id = Column(Integer, primary_key=True)
    filename = Column(String, nullable=False)
    path = Column(String, nullable=False)
    upload_time = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="Pending")
    xero_invoice_id = Column(String, nullable=True)
    error = Column(Text, nullable=True)

    invoices = relationship(
        "InvoiceData",
        back_populates="uploaded_file",
        cascade="all, delete",
        foreign_keys="InvoiceData.uploaded_file_id"
    )

class InvoiceData(Base):
    __tablename__ = "invoice_data"

    id = Column(Integer, primary_key=True)
    uploaded_file_id = Column(Integer, ForeignKey("uploaded_files.id"), nullable=False)

    invoice_number = Column(String)
    date = Column(String)
    due_date = Column(String)
    total_amount = Column(String)
    vendor_name = Column(String)
    customer_name = Column(String)
    currency = Column(String)
    vat_percentage = Column(String)
    vat_amount = Column(String)
    raw_total_category = Column(String)
    total_category = Column(String)

    uploaded_file = relationship("UploadedFile", back_populates="invoices")
    items = relationship("InvoiceLineItem", back_populates="invoice", cascade="all, delete")


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_item"

    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey("invoice_data.id"), nullable=False)

    description = Column(String)
    quantity = Column(Float)
    unit_price = Column(Float)
    line_total = Column(Float)
    line_vat = Column(Float)
    raw_line_category = Column(String)
    category = Column(String)
    tax_type = Column(String)

    invoice = relationship("InvoiceData", back_populates="items")
