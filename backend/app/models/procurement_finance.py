"""Shared, simulation-only supply-chain finance and accounting records."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base, utc_now


class FinanceRequest(Base):
    __tablename__ = "b2b_finance_requests"
    __table_args__ = (
        CheckConstraint("status IN ('open','accepted','funded','settled','cancelled')", name="ck_b2b_finance_state"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("b2b_invoices.id", ondelete="RESTRICT"), unique=True)
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class FinanceOffer(Base):
    __tablename__ = "b2b_finance_offers"
    __table_args__ = (
        UniqueConstraint("request_id", "financier_id", name="uq_b2b_financier_offer"),
        CheckConstraint(
            "rate BETWEEN 0 AND 100 AND fee >= 0 AND charge >= 0 AND payout > 0 AND days > 0", name="ck_b2b_offer_money"
        ),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    request_id: Mapped[str] = mapped_column(ForeignKey("b2b_finance_requests.id", ondelete="RESTRICT"), index=True)
    financier_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    fee: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    charge: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    payout: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    days: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FinanceArrangement(Base):
    __tablename__ = "b2b_finance_arrangements"
    request_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_finance_requests.id", ondelete="RESTRICT"), primary_key=True
    )
    offer_id: Mapped[str] = mapped_column(ForeignKey("b2b_finance_offers.id", ondelete="RESTRICT"), unique=True)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    funded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Obligation(Base):
    __tablename__ = "b2b_obligations"
    __table_args__ = (
        CheckConstraint("amount > 0 AND outstanding >= 0 AND outstanding <= amount", name="ck_b2b_obligation_money"),
    )
    invoice_id: Mapped[str] = mapped_column(ForeignKey("b2b_invoices.id", ondelete="RESTRICT"), primary_key=True)
    debtor_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    creditor_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    outstanding: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class Payment(Base):
    __tablename__ = "b2b_payments"
    __table_args__ = (
        CheckConstraint("amount > 0 AND payer_id <> payee_id", name="ck_b2b_payment_money"),
        UniqueConstraint("payer_id", "reference", name="uq_b2b_payment_reference"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("b2b_invoices.id", ondelete="RESTRICT"), index=True)
    reference: Mapped[str] = mapped_column(String(64))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    payer_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    payee_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Journal(Base):
    __tablename__ = "b2b_journals"
    __table_args__ = (UniqueConstraint("organization_id", "invoice_id", "event_key", name="uq_b2b_journal_event"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"), index=True
    )
    invoice_id: Mapped[str] = mapped_column(ForeignKey("b2b_invoices.id", ondelete="RESTRICT"))
    event_key: Mapped[str] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class JournalLine(Base):
    __tablename__ = "b2b_journal_lines"
    __table_args__ = (
        CheckConstraint("(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)", name="ck_b2b_journal_line"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    journal_id: Mapped[str] = mapped_column(ForeignKey("b2b_journals.id", ondelete="RESTRICT"), index=True)
    account: Mapped[str] = mapped_column(String(32))
    debit: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    credit: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class BankRecord(Base):
    __tablename__ = "b2b_bank_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "reference", name="uq_b2b_bank_reference"),
        CheckConstraint("amount > 0 AND status IN ('matched','unmatched','discrepancy')", name="ck_b2b_bank_record"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"))
    reference: Mapped[str] = mapped_column(String(64))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(16))
    payment_id: Mapped[str | None] = mapped_column(ForeignKey("b2b_payments.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RiskReview(Base):
    __tablename__ = "b2b_risk_reviews"
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    reviewed_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    comment: Mapped[str] = mapped_column(String(500))
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class NotificationRead(Base):
    __tablename__ = "b2b_notification_reads"
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_organizations.workspace_id", ondelete="RESTRICT"), primary_key=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("b2b_procurement_events.id", ondelete="RESTRICT"), primary_key=True
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
