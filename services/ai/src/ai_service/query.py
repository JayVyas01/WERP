import json
import logging

from fastapi import APIRouter
from werp_shared.contracts import QueryRequest, QueryResult

from ai_service.extraction import get_gemini

logger = logging.getLogger(__name__)
router = APIRouter()

FORBIDDEN_KEYWORDS = {"DROP", "DELETE", "UPDATE", "INSERT", "TRUNCATE", "ALTER", "CREATE"}

MENU_QUERIES: dict[str, dict] = {
    "monthly_spend": {
        "sql": (
            "SELECT SUM(total_amount) AS total FROM invoices"
            " WHERE business_id = :business_id"
            " AND invoice_date >= date_trunc('month', CURRENT_DATE)"
        ),
        "params_hint": ["business_id"],
        "prefix": "Here is your spend this month:",
        "triggers": ["monthly spend", "month kharcha", "is mahine"],
    },
    "top_suppliers": {
        "sql": (
            "SELECT seller_gstin, COUNT(*) AS invoices, SUM(total_amount) AS total"
            " FROM invoices WHERE business_id = :business_id"
            " GROUP BY seller_gstin ORDER BY total DESC LIMIT 5"
        ),
        "params_hint": ["business_id"],
        "prefix": "Here are your top 5 suppliers:",
        "triggers": ["top supplier", "best supplier", "sabse bada supplier"],
    },
    "gst_liability": {
        "sql": (
            "SELECT SUM(cgst_total + sgst_total + igst_total) AS liability"
            " FROM invoices WHERE business_id = :business_id"
            " AND invoice_date >= date_trunc('quarter', CURRENT_DATE)"
        ),
        "params_hint": ["business_id"],
        "prefix": "Your GST liability this quarter:",
        "triggers": ["gst liability", "gst kitna", "tax liability"],
    },
    "inventory_status": {
        "sql": (
            "SELECT item_name, current_qty, unit, reorder_level"
            " FROM inventory WHERE business_id = :business_id ORDER BY item_name"
        ),
        "params_hint": ["business_id"],
        "prefix": "Here is your current inventory:",
        "triggers": ["inventory", "stock", "stock level", "maal"],
    },
    "invoice_history": {
        "sql": (
            "SELECT invoice_number, invoice_date, total_amount, status"
            " FROM invoices WHERE business_id = :business_id"
            " ORDER BY invoice_date DESC LIMIT 20"
        ),
        "params_hint": ["business_id"],
        "prefix": "Your recent invoices:",
        "triggers": ["invoice history", "recent invoice", "invoice list"],
    },
}


def match_menu_query(text: str) -> QueryResult | None:
    t = text.strip().lower()
    for query_type, meta in MENU_QUERIES.items():
        if any(trigger in t for trigger in meta["triggers"]):
            return QueryResult(
                sql_template=meta["sql"],
                params=[],
                query_type=query_type,
                method="menu",
                response_prefix=meta["prefix"],
                is_safe=True,
            )
    return None


def validate_sql_safety(sql: str) -> bool:
    upper = sql.upper().strip()
    if not upper.startswith("SELECT"):
        return False
    if any(kw in upper for kw in FORBIDDEN_KEYWORDS):
        return False
    if "BUSINESS_ID" not in upper:
        return False
    return True


SQL_PROMPT = """Generate a PostgreSQL SELECT query for an Indian GST invoice database.
The user is asking: {message}

Tables available:
- invoices(id, business_id, invoice_number, invoice_date, seller_gstin, buyer_gstin, \
subtotal, cgst_total, sgst_total, igst_total, total_amount, status)
- line_items(id, invoice_id, description, hsn_sac_code, quantity, unit, rate, amount)
- inventory(id, business_id, item_name, hsn_sac_code, current_qty, unit, avg_cost)
- parties(id, business_id, gstin, name, invoice_count, total_value)

Rules:
- Always filter by business_id = $1 (first parameter, always required)
- Return parameterized SQL with $1, $2 etc
- SELECT only, max 100 rows, no subqueries modifying data
- Reply ONLY JSON: {{"sql": "...", "params": ["business_id"], "type": "custom", \
"prefix": "Here are your results:"}}"""


@router.post("/query")
async def handle_query(req: QueryRequest) -> QueryResult:
    menu_result = match_menu_query(req.message_text)
    if menu_result:
        menu_result.params = [req.business_id]
        return menu_result

    prompt = SQL_PROMPT.format(message=req.message_text)
    try:
        response = await get_gemini().generate_content_async(
            prompt,
            generation_config={"max_output_tokens": 300},
        )
        data = json.loads(response.text.strip())
        sql = data.get("sql", "")
        if not validate_sql_safety(sql):
            return QueryResult(
                sql_template="SELECT 'Query not supported' AS message",
                params=[req.business_id],
                query_type="unsupported",
                method="ai_sql",
                response_prefix="Sorry, I can't run that query safely.",
                is_safe=False,
            )
        return QueryResult(
            sql_template=sql,
            params=[req.business_id] + data.get("params", [])[1:],
            query_type=data.get("type", "custom"),
            method="ai_sql",
            response_prefix=data.get("prefix", "Here are your results:"),
            is_safe=True,
        )
    except Exception as e:
        logger.error("Query AI error: %s", e)
        return QueryResult(
            sql_template="SELECT 'Service unavailable' AS message",
            params=[req.business_id],
            query_type="error",
            method="ai_sql",
            response_prefix="Query service is temporarily unavailable.",
            is_safe=False,
        )
