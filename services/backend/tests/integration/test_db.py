import pytest
import sqlalchemy
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_db_session_executes_query(db_session: AsyncSession) -> None:
    result = await db_session.execute(sqlalchemy.text("SELECT 1"))
    row = result.scalar()
    assert row == 1


@pytest.mark.asyncio
async def test_business_table_exists(db_session: AsyncSession) -> None:
    result = await db_session.execute(
        sqlalchemy.text(
            "SELECT table_name FROM information_schema.tables WHERE table_name = 'businesses'"
        )
    )
    row = result.scalar()
    assert row == "businesses"
