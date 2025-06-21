import datetime
import uuid
from typing import Any, Dict

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.models.db_models import (InvoiceData, InvoiceDataAudit,
                                  InvoiceLineItemAudit)


async def apply_invoice_corrections(
    db: AsyncSession,
    invoice_id: str,
    corrections: Dict[str, Any]
):
    """
    Applies corrections to InvoiceData and InvoiceLineItems, logs audits.
    `corrections` is a dict parsed from InvoiceCorrectionRequest.
    """
    result = await db.execute(select(InvoiceData)
    .where(InvoiceData.id == invoice_id)
    .options(selectinload(InvoiceData.items)))
    invoice: InvoiceData = result.scalars().first()
    
    if not invoice:
        raise ValueError("Invoice not found")

    def to_str(val):
        if val is None:
            return None
        if isinstance(val, datetime.datetime):
            return val.isoformat()
        return str(val)

    invoice_updated = False

    invoice_audits = []
    line_item_audits = []

    excluded_fields = {"id", "created_at", "modified_at"}
    invoice_fields = [
        col.name for col in InvoiceData.__table__.columns
        if col.name not in excluded_fields
    ]


    for field in invoice_fields:
        if field in corrections:
            new_value = corrections[field]
            old_value = getattr(invoice, field)
            if new_value != old_value:
                invoice_updated = True
                audit = InvoiceDataAudit(
                    id=uuid.uuid4(),
                    invoice_data_id=invoice.id,
                    field_name=field,
                    old_value=to_str(old_value),
                    new_value=to_str(new_value),
                )
                invoice_audits.append(audit)
                setattr(invoice, field, new_value)

    if invoice_updated:
        invoice.modified_at = datetime.datetime.now(datetime.timezone.utc)

    items_corrections = corrections.get("items")
    if items_corrections:
        items_db = {str(item.id): item for item in invoice.items}
        line_item_fields = [
            "description", "quantity", "unit_price", "line_total",
            "line_vat", "category", "tax_type"
        ]

        for item_corr in items_corrections:
            item_id = item_corr.get("id")
            if not item_id or item_id not in items_db:
                continue

            db_item = items_db[item_id]
            item_updated = False

            for field in line_item_fields:
                if field in item_corr:
                    new_value = item_corr[field]
                    old_value = getattr(db_item, field)
                    if new_value != old_value:
                        item_updated = True
                        audit = InvoiceLineItemAudit(
                            line_item_id=db_item.id,
                            field_name=field,
                            old_value=to_str(old_value),
                            new_value=to_str(new_value),
                        )
                        line_item_audits.append(audit)
                        setattr(db_item, field, new_value)

            if item_updated:
                db_item.modified_at = datetime.datetime.now(datetime.timezone.utc)

    if invoice_audits:
        db.add_all(invoice_audits)
    if line_item_audits:
        db.add_all(line_item_audits)

    await db.commit()

    return invoice_updated
