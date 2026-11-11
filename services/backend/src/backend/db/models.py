import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    REAL,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import BYTEA, ENUM, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


INVOICE_TYPE = ENUM(
    "TAX_SALES", "TAX_PURCHASE", "CREDIT_NOTE", "DEBIT_NOTE",
    name="invoice_type", create_type=False,
)
INVOICE_STATUS = ENUM(
    "pending", "confirmed", "flagged", "duplicate", "rejected",
    name="invoice_status", create_type=False,
)
SUPPLY_TYPE = ENUM("intra_state", "inter_state", name="supply_type", create_type=False)


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone_hash: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    phone_encrypted: Mapped[bytes | None] = mapped_column(BYTEA)
    business_name: Mapped[str | None] = mapped_column(Text)
    gstin: Mapped[str | None] = mapped_column(Text)
    settings: Mapped[dict] = mapped_column(JSONB, default={})
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("business_id", "invoice_number", "seller_gstin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    invoice_type: Mapped[str] = mapped_column(INVOICE_TYPE, default="TAX_SALES")
    invoice_number: Mapped[str] = mapped_column(Text, nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    seller_gstin: Mapped[str] = mapped_column(Text, nullable=False)
    buyer_gstin: Mapped[str] = mapped_column(Text, nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    cgst_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    sgst_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    igst_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    cess_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    round_off: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=0)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    raw_image_key: Mapped[str] = mapped_column(Text, nullable=False)
    extraction_confidence: Mapped[float | None] = mapped_column(REAL)
    status: Mapped[str] = mapped_column(INVOICE_STATUS, default="pending")
    supply_type: Mapped[str] = mapped_column(SUPPLY_TYPE, default="intra_state")
    reverse_charge: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    line_items: Mapped[list["LineItem"]] = relationship(
        "LineItem", back_populates="invoice", cascade="all, delete-orphan"
    )


class LineItem(Base):
    __tablename__ = "line_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False
    )
    sl_no: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    hsn_sac_code: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    cgst_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    cgst_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    sgst_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    sgst_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    igst_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    igst_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    invoice: Mapped["Invoice"] = relationship("Invoice", back_populates="line_items")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (UniqueConstraint("business_id", "item_name", "hsn_sac_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    item_name: Mapped[str] = mapped_column(Text, nullable=False)
    hsn_sac_code: Mapped[str | None] = mapped_column(Text)
    current_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=0)
    unit: Mapped[str | None] = mapped_column(Text)
    avg_cost: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class Party(Base):
    __tablename__ = "parties"
    __table_args__ = (UniqueConstraint("business_id", "gstin"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    gstin: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    invoice_count: Mapped[int] = mapped_column(Integer, default=0)
    total_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
