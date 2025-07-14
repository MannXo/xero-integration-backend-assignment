import datetime
import enum
import uuid as uuid_lib

from sqlalchemy import UUID, Boolean, Column, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.core.session import Base


class InvoiceStatus(enum.Enum):
    IN_PROGRESS = "In Progress"
    READY = "Ready"
    REVIEW = "Review"
    PUBLISHED = "Published"
    FAILED = "Failed"


class UserRole(enum.Enum):
    ADMIN = "admin"
    MEMBER = "member"
    CLIENT_USER = "client_user"


class UsageEventType(str, enum.Enum):
    FILE_UPLOAD = "file_upload"
    INVOICE_PROCESSED = "invoice_processed"
    XERO_SYNC = "xero_sync"
    LOGIN = "login"


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    invoice_limit = Column(Integer, default=100, nullable=False)
    usage_reset_at = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))
    created_at = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))

    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")
    client = relationship("Client", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))

    subscription_plan = Column(String(50), default="Free")
    monthly_usage = Column(Integer, default=0, nullable=False)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    client_id = Column(UUID(as_uuid=True), ForeignKey("client.id"), nullable=True)
    role = Column(Enum(UserRole), default=UserRole.MEMBER, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    verification_token = Column(String(length=64), nullable=True)
    token_created_at = Column(DateTime(timezone=True), nullable=True)

    client = relationship("Client", back_populates="user")
    organization = relationship("Organization", back_populates="users")


class Client(Base):
    __tablename__ = "client"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))

    user = relationship("User", back_populates="client")
    organization = relationship("Organization", back_populates="client")
    uploads = relationship("UploadedFile", back_populates="client", cascade="all, delete")
    tenant = relationship("Tenant", uselist=False, back_populates="client", cascade="all, delete-orphan")
    expense_accounts = relationship("ExpenseAccount", back_populates="client", cascade="all, delete-orphan")


class Token(Base):
    __tablename__ = "tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    access_token = Column(String, nullable=False)
    refresh_token = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    obtained_at = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))
    revoked = Column(Boolean, default=False)
    last_used_at = Column(DateTime(timezone=True))

    tenants = relationship("Tenant", back_populates="token", cascade="all, delete-orphan")


class Tenant(Base):
    __tablename__ = "tenants"

    tenant_id = Column(String(255), primary_key=True)
    token_id = Column(UUID(as_uuid=True), ForeignKey("tokens.id", ondelete="CASCADE"), nullable=False)
    client_id = Column(UUID(as_uuid=True), ForeignKey("client.id", ondelete="CASCADE"), nullable=False)
    tenant_type = Column(String(50), nullable=False)
    tenant_name = Column(String(255), nullable=False)

    token = relationship("Token", back_populates="tenants")
    client = relationship("Client", back_populates="tenant")


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    client_id = Column(UUID(as_uuid=True), ForeignKey("client.id"), nullable=False)
    filename = Column(String, nullable=False)
    upload_time = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))
    status = Column(
        Enum(InvoiceStatus),
        nullable=False,
        default=InvoiceStatus.IN_PROGRESS,
    )
    xero_invoice_id = Column(String, nullable=True)  # drop
    minio_object_name = Column(String, nullable=False)
    error = Column(Text, nullable=True)

    client = relationship("Client", back_populates="uploads")
    invoice = relationship("InvoiceData", back_populates="uploaded_file", cascade="all, delete")


class InvoiceData(Base):
    __tablename__ = "invoice_data"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    uploaded_file_id = Column(UUID(as_uuid=True), ForeignKey("uploaded_files.id"), nullable=False)

    invoice_number = Column(String, nullable=True)
    date = Column(DateTime(timezone=True), nullable=True)
    due_date = Column(DateTime(timezone=True), nullable=True)
    total_amount = Column(Float, nullable=True)
    currency = Column(String(10), nullable=True)
    vendor_name = Column(String(255), nullable=True)
    customer_name = Column(String(255), nullable=True)
    vat_percentage = Column(Float, nullable=True)
    vat_amount = Column(Float, nullable=True)
    total_category = Column(String(100), nullable=True)
    modified_at = Column(DateTime(timezone=True), nullable=True)
    client_id = Column(UUID(as_uuid=True), ForeignKey("client.id"), nullable=False)

    uploaded_file = relationship("UploadedFile", back_populates="invoice")
    items = relationship("InvoiceLineItem", back_populates="invoice", cascade="all, delete")


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoice_data.id"), nullable=False)

    description = Column(String, nullable=True)
    quantity = Column(Float, nullable=True)
    unit_price = Column(Float, nullable=True)
    line_total = Column(Float, nullable=True)
    line_vat = Column(Float, nullable=True)
    category = Column(String(100), nullable=True)

    modified_at = Column(DateTime(timezone=True), nullable=True)

    invoice = relationship("InvoiceData", back_populates="items")


class InvoiceDataAudit(Base):
    __tablename__ = "invoice_data_audit"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    invoice_data_id = Column(UUID(as_uuid=True), ForeignKey("invoice_data.id"), nullable=False)

    modified_at = Column(
        DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc), nullable=False
    )
    field_name = Column(String, nullable=False)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)


class InvoiceLineItemAudit(Base):
    __tablename__ = "invoice_line_item_audit"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    line_item_id = Column(UUID(as_uuid=True), ForeignKey("invoice_line_items.id"), nullable=False)

    modified_at = Column(
        DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc), nullable=False
    )
    field_name = Column(String, nullable=False)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)


class UsageEvent(Base):
    __tablename__ = "usage_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    event_type = Column(Enum(UsageEventType), nullable=False)
    timestamp = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoice_data.id"), nullable=True)
    notes = Column(Text, nullable=True)


class MonthlyUsageView(Base):
    __tablename__ = "monthly_usage_view"
    __table_args__ = {"info": {"is_view": True}}

    organization_id = Column(UUID(as_uuid=True), primary_key=True)
    month = Column(DateTime(timezone=True), primary_key=True)
    event_count = Column(Integer)


class ExpenseAccount(Base):
    __tablename__ = "expense_accounts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    client_id = Column(UUID(as_uuid=True), ForeignKey("client.id"), nullable=True)
    xero_account_id = Column(String, nullable=True)
    code = Column(String(10), nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(String(255), nullable=False)
    type = Column(String(50), nullable=False, default="EXPENSE")
    status = Column(String(50), nullable=False)
    tax_type = Column(String(50), nullable=True)
    is_default = Column(Boolean, default=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=datetime.datetime.now(datetime.timezone.utc),
        onupdate=datetime.datetime.now(datetime.timezone.utc),
    )

    client = relationship("Client", back_populates="expense_accounts")


class Invitation(Base):
    __tablename__ = "invitations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid_lib.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    token = Column(String(255), unique=True, nullable=False)
    client_id = Column(UUID(as_uuid=True), ForeignKey("client.id"), nullable=False)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    invited_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    used = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.datetime.now(datetime.timezone.utc))

    client = relationship("Client")
    inviter = relationship("User")
    organization = relationship("Organization")
