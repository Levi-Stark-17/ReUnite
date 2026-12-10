import enum


class ReportType(str, enum.Enum):
    LOST = "LOST"
    FOUND = "FOUND"


class ReportStatus(str, enum.Enum):
    PENDING_OTP = "PENDING_OTP"        # lost report waiting for OTP verification
    PENDING_REVIEW = "PENDING_REVIEW"  # waiting for admin moderation
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MATCHED = "MATCHED"
    CLOSED = "CLOSED"


class ItemStatus(str, enum.Enum):
    IN_CUSTODY = "IN_CUSTODY"
    MATCHED = "MATCHED"
    CLAIMED = "CLAIMED"
    HANDED_OVER = "HANDED_OVER"
    UNCLAIMED = "UNCLAIMED"
    OPEN_FOR_COLLECTION = "OPEN_FOR_COLLECTION"


class MatchStatus(str, enum.Enum):
    SUGGESTED = "SUGGESTED"
    CONFIRMED = "CONFIRMED"
    DISMISSED = "DISMISSED"


class ClaimStatus(str, enum.Enum):
    PENDING_OTP = "PENDING_OTP"  # claimant must verify OTP first
    PENDING = "PENDING"          # waiting for admin verification
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"      # superseded by a newer claim attempt


class CollectionStatus(str, enum.Enum):
    PENDING_OTP = "PENDING_OTP"  # requester must verify OTP first
    PENDING = "PENDING"          # waiting for admin review
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    COLLECTED = "COLLECTED"
    CANCELLED = "CANCELLED"


class NotificationStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    FAILED = "FAILED"
