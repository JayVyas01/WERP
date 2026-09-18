import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.models import Invoice


class InvoiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: dict) -> Invoice:
        invoice = Invoice(**data)
        self.session.add(invoice)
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
