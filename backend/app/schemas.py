from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.enums import ClaimStatus, CollectionStatus, ItemStatus, MatchStatus, ReportStatus, ReportType


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class ReportCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    item_name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    category_id: int
    color: str | None = Field(default=None, max_length=40)
    brand: str | None = Field(default=None, max_length=60)
    location: str = Field(min_length=2, max_length=160)
    event_date: date
    reporter_name: str = Field(min_length=2, max_length=100)
    reporter_email: EmailStr
    reporter_phone: str | None = Field(default=None, pattern=r"^[0-9]{10}$")

    @field_validator("color", "brand", "reporter_phone", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("event_date")
    @classmethod
    def not_in_future(cls, v: date):
        if v > date.today():
            raise ValueError("event_date cannot be in the future")
        return v


class OtpVerifyIn(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class LostReportCreated(BaseModel):
    tracking_code: str
    status: ReportStatus
    otp_sent_to: str
    otp_expires_in_seconds: int
    message: str


class OtpSentOut(BaseModel):
    otp_sent_to: str
    otp_expires_in_seconds: int
    message: str


class FoundReportCreated(BaseModel):
    tracking_code: str
    status: ReportStatus
    message: str


class ReportTrackOut(BaseModel):
    """Public view: never exposes phone or full email."""
    tracking_code: str
    type: ReportType
    status: ReportStatus
    item_name: str
    category: str
    location: str
    event_date: date
    image_url: str | None
    reporter_email_masked: str
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime


# ---------------- admin ----------------
class AdminLoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str


class ApproveIn(BaseModel):
    storage_location: str | None = Field(default=None, max_length=120)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class AdminReportOut(BaseModel):
    id: int
    tracking_code: str
    type: ReportType
    status: ReportStatus
    item_name: str
    description: str
    category: str
    color: str | None
    brand: str | None
    location: str
    event_date: date
    image_url: str | None
    reporter_name: str
    reporter_email: str
    reporter_phone: str | None
    rejection_reason: str | None
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    item_id: int | None
    created_at: datetime
    updated_at: datetime


class ReportPage(BaseModel):
    items: list[AdminReportOut]
    total: int
    page: int
    page_size: int


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    admin_id: int | None
    action: str
    entity_type: str
    entity_id: int | None
    details: dict
    created_at: datetime


class AuditPage(BaseModel):
    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int


# ---------------- matching ----------------
class MatchReportBrief(BaseModel):
    id: int
    tracking_code: str
    item_name: str
    category: str
    color: str | None
    brand: str | None
    location: str
    event_date: date
    description: str
    image_url: str | None


class MatchOut(BaseModel):
    id: int
    score: float
    status: MatchStatus
    breakdown: dict
    created_at: datetime
    lost: MatchReportBrief
    found: MatchReportBrief


class MatchPage(BaseModel):
    items: list[MatchOut]
    total: int
    page: int
    page_size: int


class RescanOut(BaseModel):
    created: int


# ---------------- claims & handover ----------------
class ClaimCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    tracking_code: str = Field(min_length=4, max_length=20)
    claimant_name: str = Field(min_length=2, max_length=100)
    claimant_phone: str | None = Field(default=None, pattern=r"^[0-9+\-\s]{7,20}$")
    proof_description: str = Field(min_length=20, max_length=2000)

    @field_validator("claimant_phone", mode="before")
    @classmethod
    def blank_phone(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


class ClaimCreated(BaseModel):
    tracking_code: str
    status: ClaimStatus
    otp_sent_to: str
    otp_expires_in_seconds: int
    message: str


class ClaimTrackOut(BaseModel):
    """Public view of a claim, looked up by the lost report's tracking code."""
    tracking_code: str
    status: ClaimStatus
    item_name: str
    rejection_reason: str | None
    created_at: datetime
    verified_at: datetime | None
    handed_over_at: datetime | None


class RemarksIn(BaseModel):
    remarks: str | None = Field(default=None, max_length=500)


ID_PROOF_TYPES = Literal["AADHAAR", "PAN", "DRIVING_LICENCE", "PASSPORT", "VOTER_ID", "COLLEGE_ID", "OTHER"]


class HandoverIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    received_by_name: str = Field(min_length=2, max_length=100)
    id_proof_type: ID_PROOF_TYPES
    id_proof_last4: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{4}$")  # never the full number
    notes: str | None = Field(default=None, max_length=500)


class HandoverOut(BaseModel):
    id: int
    kind: str  # CLAIM | COLLECTION
    claim_id: int | None
    collection_request_id: int | None
    claimant_name: str  # person who received the item
    lost_tracking_code: str | None
    found_tracking_code: str
    received_by_name: str
    id_proof_type: str
    id_proof_last4: str | None
    notes: str | None
    handed_by_id: int
    handed_over_at: datetime


class ClaimAdminOut(BaseModel):
    id: int
    status: ClaimStatus
    claimant_name: str
    claimant_email: str
    claimant_phone: str | None
    proof_description: str
    remarks: str | None
    match_score: float | None
    storage_location: str | None
    created_at: datetime
    verified_at: datetime | None
    verified_by_id: int | None
    lost: MatchReportBrief
    found: MatchReportBrief
    handover: HandoverOut | None


class ClaimPage(BaseModel):
    items: list[ClaimAdminOut]
    total: int
    page: int
    page_size: int


class HandoverPage(BaseModel):
    items: list[HandoverOut]
    total: int
    page: int
    page_size: int


# ---------------- items, unclaimed & collection (Phase 6) ----------------
class AdminItemOut(BaseModel):
    id: int
    status: ItemStatus
    storage_location: str | None
    age_days: int
    created_at: datetime
    opened_for_collection_at: datetime | None
    found: MatchReportBrief


class ItemPage(BaseModel):
    items: list[AdminItemOut]
    total: int
    page: int
    page_size: int


class SweepOut(BaseModel):
    flagged: int
    item_ids: list[int]


class DashboardOut(BaseModel):
    reports: dict[str, int]
    items: dict[str, int]
    pending: dict[str, int]


class PublicItemOut(BaseModel):
    """What anyone may see. Brand, description and photo are withheld: the owner must supply them as proof."""
    tracking_code: str
    item_name: str
    category: str
    color: str | None
    location: str
    found_date: date
    opened_at: datetime | None


class PublicItemPage(BaseModel):
    items: list[PublicItemOut]
    total: int
    page: int
    page_size: int


class CollectionRequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    tracking_code: str = Field(min_length=4, max_length=20)
    requester_name: str = Field(min_length=2, max_length=100)
    requester_email: EmailStr
    requester_phone: str | None = Field(default=None, pattern=r"^[0-9+\-\s]{7,20}$")
    reason: str = Field(min_length=20, max_length=2000)

    @field_validator("requester_phone", mode="before")
    @classmethod
    def blank_phone(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


class CollectionRequestCreated(BaseModel):
    reference: str
    status: CollectionStatus
    otp_sent_to: str
    otp_expires_in_seconds: int
    message: str


class CollectionTrackOut(BaseModel):
    reference: str
    status: CollectionStatus
    item_name: str
    rejection_reason: str | None
    created_at: datetime
    decided_at: datetime | None
    collected_at: datetime | None


class CollectionAdminOut(BaseModel):
    id: int
    reference: str
    status: CollectionStatus
    requester_name: str
    requester_email: str
    requester_phone: str | None
    reason: str
    remarks: str | None
    storage_location: str | None
    created_at: datetime
    decided_at: datetime | None
    decided_by_id: int | None
    found: MatchReportBrief
    handover: HandoverOut | None


class CollectionPage(BaseModel):
    items: list[CollectionAdminOut]
    total: int
    page: int
    page_size: int
