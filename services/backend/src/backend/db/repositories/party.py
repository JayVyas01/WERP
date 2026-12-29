import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import Party


class PartyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert(
        self, business_id: uuid.UUID, gstin: str, name: str, invoice_value: Decimal
    ) -> None:
        stmt = (
            insert(Party)
            .values(business_id=business_id, gstin=gstin, name=name,
                    invoice_count=1, total_value=invoice_value, last_seen=datetime.utcnow())
            .on_conflict_do_update(
                index_elements=["business_id", "gstin"],
                set_=dict(
                    invoice_count=Party.invoice_count + 1,
                    total_value=Party.total_value + invoice_value,
                    last_seen=datetime.utcnow(),
                ),
            )
        )
        await self.session.execute(stmt)
        await self.session.commit()
