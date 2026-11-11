# services/backend/src/backend/pipeline/query.py
import hashlib
import logging
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from werp_shared.contracts import QueryRequest

from backend.db.repositories.business import BusinessRepository
from backend.messaging.sender import Sender
from backend.services.ai_client import AIServiceClient

logger = logging.getLogger(__name__)


def _format_value(value: object) -> str:
    if isinstance(value, Decimal):
        return f"{value:.0f}" if value == value.to_integral_value() else f"{value:.2f}"
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def format_row(row: dict) -> str:
    return " · ".join(
        f"{key.replace('_', ' ')}: {_format_value(value)}"
        for key, value in row.items()
        if value is not None
    )


async def handle_query(
    from_phone: str,
    message_text: str,
    session: AsyncSession,
    ai: AIServiceClient,
    sender: Sender,
) -> None:
    phone_hash = hashlib.sha256(from_phone.encode()).hexdigest()
    biz_repo = BusinessRepository(session)
    business = await biz_repo.get_or_create_by_phone(phone_hash)

    query_result = await ai.query(QueryRequest(
        message_id=f"q-{from_phone}",
        business_id=str(business.id),
        message_text=message_text,
    ))

    if not query_result.is_safe:
        await sender.send_text(
            from_phone,
            "Sorry, I can't run that query safely. Try one of the menu options.",
        )
        return

    try:
        rows = await session.execute(
            text(query_result.sql_template), {"business_id": str(business.id)}
        )
        results = rows.fetchmany(20)
        if not results:
            await sender.send_text(from_phone, f"{query_result.response_prefix}\n\nNo data found.")
            return
        lines = "\n".join(format_row(dict(row._mapping)) for row in results[:10])
        await sender.send_text(from_phone, f"{query_result.response_prefix}\n\n{lines}")
    except Exception as e:
        logger.error("Query execution failed: %s", e)
        await sender.send_text(from_phone, "Could not run that query. Try a simpler question.")
