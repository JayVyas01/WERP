import uuid

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import Inventory, LineItem


class InventoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert_from_line_items(
        self, business_id: uuid.UUID, line_items: list[LineItem]
    ) -> None:
        for item in line_items:
            stmt = (
                insert(Inventory)
                .values(
                    business_id=business_id,
                    item_name=item.description,
                    hsn_sac_code=item.hsn_sac_code,
                    current_qty=item.quantity,
                    unit=item.unit,
                    avg_cost=item.rate,
                )
                .on_conflict_do_update(
                    index_elements=["business_id", "item_name", "hsn_sac_code"],
                    set_=dict(
                        current_qty=Inventory.current_qty + item.quantity,
                        avg_cost=item.rate,
                    ),
                )
            )
            await self.session.execute(stmt)
        await self.session.commit()
