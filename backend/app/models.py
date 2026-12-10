"""Database schema (SQLAlchemy 2.0). 11 tables, all state machines in app/enums.py."""
import secrets
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, Date, DateTime, Enum, Float, ForeignKey,
                        Integer, String, Text, UniqueConstraint, CheckConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import (ClaimStatus, CollectionStatus, ItemStatus, MatchStatus,
                       NotificationStatus, ReportStatus, ReportType)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_tracking_code() -> str:
    return "LF-" + secrets.token_hex(4).upper()


class Admin(Base):
    __tablename__ = "admins"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    tracking_code: Mapped[str] = mapped_column(String(20), unique=True, index=True, default=new_tracking_code)
    type: Mapped[ReportType] = mapped_column(Enum(ReportType), index=True)
    status: Mapped[ReportStatus] = mapped_column(Enum(ReportStatus), index=True)

    item_name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    color: Mapped[str | None] = mapped_column(String(40))
    brand: Mapped[str | None] = mapped_column(String(60))
    location: Mapped[str] = mapped_column(String(160))
    event_date: Mapped[date] = mapped_column(Date)  # date lost / found
    image_path: Mapped[str | None] = mapped_column(String(255))

    reporter_name: Mapped[str] = mapped_column(String(100))
    reporter_email: Mapped[str] = mapped_column(String(120))
    reporter_phone: Mapped[str | None] = mapped_column(String(20))

    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    category: Mapped[Category] = relationship()
    item: Mapped["Item | None"] = relationship(back_populates="report", uselist=False)


class Item(Base):
    """Physical item in custody. Created when a FOUND report is approved."""
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id"), unique=True)
    status: Mapped[ItemStatus] = mapped_column(Enum(ItemStatus), default=ItemStatus.IN_CUSTODY, index=True)
    storage_location: Mapped[str | None] = mapped_column(String(120))
    opened_for_collection_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    report: Mapped[Report] = relationship(back_populates="item")


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (UniqueConstraint("lost_report_id", "found_report_id", name="uq_match_pair"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    lost_report_id: Mapped[int] = mapped_column(ForeignKey("reports.id"), index=True)
    found_report_id: Mapped[int] = mapped_column(ForeignKey("reports.id"), index=True)
    score: Mapped[float] = mapped_column(Float)
    breakdown: Mapped[dict] = mapped_column(JSON, default=dict)  # per-field score
    status: Mapped[MatchStatus] = mapped_column(Enum(MatchStatus), default=MatchStatus.SUGGESTED)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    lost_report: Mapped[Report] = relationship(foreign_keys=[lost_report_id])
    found_report: Mapped[Report] = relationship(foreign_keys=[found_report_id])


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), index=True)
    match_id: Mapped[int | None] = mapped_column(ForeignKey("matches.id"))
    claimant_name: Mapped[str] = mapped_column(String(100))
    claimant_email: Mapped[str] = mapped_column(String(120))
    claimant_phone: Mapped[str | None] = mapped_column(String(20))
    proof_description: Mapped[str] = mapped_column(Text)  # unique marks, contents, etc.
    status: Mapped[ClaimStatus] = mapped_column(Enum(ClaimStatus), default=ClaimStatus.PENDING, index=True)
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    remarks: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    item: Mapped["Item"] = relationship()
    match: Mapped["Match | None"] = relationship()
    handover: Mapped["HandoverRecord | None"] = relationship(back_populates="claim", uselist=False)



class HandoverRecord(Base):
    __tablename__ = "handover_records"
    __table_args__ = (CheckConstraint("(claim_id IS NULL) + (collection_request_id IS NULL) = 1",
                                      name="ck_handover_exactly_one_subject"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id"), unique=True)
    collection_request_id: Mapped[int | None] = mapped_column(ForeignKey("collection_requests.id"), unique=True)
    handed_by_id: Mapped[int] = mapped_column(ForeignKey("admins.id"))
    received_by_name: Mapped[str] = mapped_column(String(100))
    id_proof_type: Mapped[str] = mapped_column(String(50))
    id_proof_last4: Mapped[str | None] = mapped_column(String(4))
    notes: Mapped[str | None] = mapped_column(Text)
    handed_over_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    claim: Mapped[Claim | None] = relationship(back_populates="handover")
    collection_request: Mapped["CollectionRequest | None"] = relationship(back_populates="handover")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_email: Mapped[str] = mapped_column(String(120))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[NotificationStatus] = mapped_column(Enum(NotificationStatus), default=NotificationStatus.QUEUED)
    report_id: Mapped[int | None] = mapped_column(ForeignKey("reports.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class OtpVerification(Base):
    __tablename__ = "otp_verifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id"), index=True)
    email: Mapped[str] = mapped_column(String(120))
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id"), index=True)
    collection_request_id: Mapped[int | None] = mapped_column(ForeignKey("collection_requests.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(12), default="REPORT")  # REPORT | CLAIM | COLLECTION
    code_hash: Mapped[str] = mapped_column(String(128))  # never store the raw OTP
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def new_collection_ref() -> str:
    return "CR-" + secrets.token_hex(4).upper()


class CollectionRequest(Base):
    """Public request to collect an item the admin opened for collection (OPEN_FOR_COLLECTION)."""
    __tablename__ = "collection_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(20), unique=True, index=True, default=new_collection_ref)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), index=True)
    requester_name: Mapped[str] = mapped_column(String(100))
    requester_email: Mapped[str] = mapped_column(String(120), index=True)
    requester_phone: Mapped[str | None] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text)  # why they believe it is theirs / proof
    remarks: Mapped[str | None] = mapped_column(Text)  # admin decision note
    status: Mapped[CollectionStatus] = mapped_column(Enum(CollectionStatus), default=CollectionStatus.PENDING_OTP,
                                                     index=True)
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    item: Mapped[Item] = relationship()
    handover: Mapped["HandoverRecord | None"] = relationship(back_populates="collection_request", uselist=False)
