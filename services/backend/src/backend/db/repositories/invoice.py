import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.models import Invoice, LineItem


class InvoiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: dict) -> Invoice:
        line_items_data = data.pop("line_items", [])
        invoice = Invoice(**data)
        self.session.add(invoice)
        await self.session.flush()
        for i, li in enumerate(line_items_data):
            self.session.add(LineItem(
                invoice_id=invoice.id,
                sl_no=i + 1,
                description=li.description,
                hsn_sac_code=li.hsn_sac_code or "",
                quantity=li.quantity,
                unit=li.unit,
                rate=li.rate,
                amount=li.amount,
                cgst_rate=getattr(li, "cgst_rate", None),
                cgst_amount=getattr(li, "cgst_amount", None),
                sgst_rate=getattr(li, "sgst_rate", None),
                sgst_amount=getattr(li, "sgst_amount", None),
                igst_rate=getattr(li, "igst_rate", None),
                igst_amount=getattr(li, "igst_amount", None),
            ))
        await self.session.commit()
        await self.session.refresh(invoice)
        return invoice

    async def find_duplicate(
        self, business_id: uuid.UUID, invoice_number: str, seller_gstin: str
    ) -> Invoice | None:
        result = await self.session.execute(
            select(Invoice).where(
                Invoice.business_id == business_id,
                Invoice.invoice_number == invoice_number,
                Invoice.seller_gstin == seller_gstin,
            )
        )
        return result.scalar_one_or_none()

    async def confirm(self, invoice_id: uuid.UUID) -> Invoice:
        result = await self.session.execute(
            select(Invoice)
            .where(Invoice.id == invoice_id)
            .options(selectinload(Invoice.line_items))
        )
        invoice = result.scalar_one()
        invoice.status = "confirmed"
        invoice.confirmed_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(invoice)
        return invoice

    async def get_pending(self, business_id: uuid.UUID) -> Invoice | None:
        result = await self.session.execute(
            select(Invoice)
            .where(Invoice.business_id == business_id, Invoice.status == "pending")
            .options(selectinload(Invoice.line_items))
            .order_by(Invoice.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
