import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import Business


class BusinessRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create_by_phone(self, phone_hash: str) -> Business:
        result = await self.session.execute(
            select(Business).where(Business.phone_hash == phone_hash)
        )
        business = result.scalar_one_or_none()
        if business is None:
            business = Business(phone_hash=phone_hash)
            self.session.add(business)
            await self.session.commit()
            await self.session.refresh(business)
        return business

    async def get_by_id(self, business_id: uuid.UUID) -> Business | None:
        result = await self.session.execute(
            select(Business).where(Business.id == business_id)
        )
        return result.scalar_one_or_none()
