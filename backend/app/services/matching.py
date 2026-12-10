"""Weighted keyword-based matching between LOST and FOUND reports (no ML).

Final score is 0-100: sum over fields of (similarity 0..1) * weight.
"""
import logging
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import ItemStatus, MatchStatus, ReportStatus, ReportType
from app.models import Admin, Item, Match, Report
from app.schemas import MatchOut, MatchReportBrief
from app.services.audit import log_action

logger = logging.getLogger("matching")

WEIGHTS = {
    "item_name": 25, "category": 25, "location": 20, "color": 10,
    "brand": 10, "date": 0, "description": 10,
}
assert sum(WEIGHTS.values()) == 100

OPEN_STATUSES = (ItemStatus.IN_CUSTODY, ItemStatus.UNCLAIMED)  # items that can still be matched
NEUTRAL = 0.5  # optional field missing on either side: unknown is not the same as a mismatch

STOPWORDS = {
    "a", "an", "the", "of", "and", "or", "with", "in", "on", "at", "near", "my", "is", "it", "to",
    "for", "was", "has", "have", "had", "there", "some", "this", "that", "from", "by", "inside",
}
SYNONYM_GROUPS = [
    ("phone", "mobile", "smartphone", "cellphone", "iphone", "android"),
    ("wallet", "purse", "billfold"),
    ("bag", "backpack", "handbag", "satchel", "rucksack"),
    ("earphone", "earbud", "headphone", "airpod", "headset"),
    ("laptop", "macbook"),
    ("bottle", "flask", "tumbler"),
    ("key", "keychain", "keyring"),
    ("glasse", "glasses", "spectacle", "spec", "eyeglass", "eyeglasses"),
    ("watch", "smartwatch"),
    ("umbrella", "brolly"),
    ("charger", "adapter", "adaptor"),
    ("grey", "gray", "silver"),
    ("blue", "navy"),
    ("brown", "tan"),
    ("red", "maroon"),
    ("gold", "golden"),
]
_CANON = {w: g[0] for g in SYNONYM_GROUPS for w in g}


def _stem(word: str) -> str:
    if len(word) > 3 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str | None) -> set[str]:
    out = set()
    for raw in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if raw in STOPWORDS or (len(raw) < 2 and not raw.isdigit()):
            continue
        word = _CANON.get(raw) or _CANON.get(_stem(raw)) or _stem(raw)
        out.add(word)
    return out


def set_similarity(a: set[str], b: set[str]) -> float:
    """Blend of Jaccard and overlap coefficient, so 'wallet' ~ 'black leather wallet'."""
    if not a or not b:
        return 0.0
    inter = len(a & b)
    jaccard = inter / len(a | b)
    overlap = inter / min(len(a), len(b))
    return 0.5 * jaccard + 0.5 * overlap

def fuzzy_set_similarity(a: set[str], b: set[str]) -> float:
    """
    Compare words while allowing small spelling mistakes.
    Returns a score between 0 and 1.
    """
    if not a or not b:
        return 0.0

    def best_word_match(word: str, candidates: set[str]) -> float:
        scores = [
            SequenceMatcher(None, word, candidate).ratio()
            for candidate in candidates
        ]

        best = max(scores, default=0.0)

        # Avoid matching completely different words.
        return best if best >= 0.70 else 0.0

    score_ab = sum(
        best_word_match(word, b) for word in a
    ) / len(a)

    score_ba = sum(
        best_word_match(word, a) for word in b
    ) / len(b)

    return (score_ab + score_ba) / 2


def combined_similarity(a: set[str], b: set[str]) -> float:
    """
    Combine exact word overlap and fuzzy spelling similarity.
    """
    if not a or not b:
        return 0.0

    exact_score = set_similarity(a, b)
    fuzzy_score = fuzzy_set_similarity(a, b)

    return max(exact_score, fuzzy_score)


def _optional_equal(a: str | None, b: str | None) -> float:
    ta, tb = tokenize(a), tokenize(b)
    if not ta or not tb:
        return NEUTRAL
    return 1.0 if ta & tb else 0.0


def _category_sim(lost, found) -> float:
    if lost.category_id == found.category_id:
        return 1.0
    if "other" in (lost.category.name.lower(), found.category.name.lower()):
        return 0.4
    return 0.0


def _date_sim(lost, found) -> float:
    delta = (found.event_date - lost.event_date).days
    if delta < -1:  # found before it was lost: implausible
        return 0.0
    if delta <= 0:
        return 1.0
    return max(0.0, 1 - delta / get_settings().match_date_window_days)


@dataclass
class MatchScore:
    total: float
    breakdown: dict

def score_pair(lost, found) -> MatchScore:
    lost_name = tokenize(lost.item_name)
    found_name = tokenize(found.item_name)

    lost_location = tokenize(lost.location)
    found_location = tokenize(found.location)

    lost_description = tokenize(lost.description)
    found_description = tokenize(found.description)

    sims = {
        "item_name": combined_similarity(
            lost_name,
            found_name,
        ),

        "category": _category_sim(
            lost,
            found,
        ),

        "location": combined_similarity(
            lost_location,
            found_location,
        ),

        "color": _optional_equal(
            lost.color,
            found.color,
        ),

        "brand": _optional_equal(
            lost.brand,
            found.brand,
        ),

        # Date does not affect matching.
        "date": 0.0,

        # Different wording is allowed.
        "description": (
            NEUTRAL
            if not lost_description or not found_description
            else combined_similarity(
                lost_description,
                found_description,
            )
        ),
    }

    breakdown = {
        key: {
            "similarity": round(value, 3),
            "weight": WEIGHTS[key],
            "points": round(value * WEIGHTS[key], 2),
        }
        for key, value in sims.items()
    }

    total = round(
        sum(item["points"] for item in breakdown.values()),
        1,
    )

    return MatchScore(
        total=total,
        breakdown=breakdown,
    )


# ---------------------------------------------------------------- DB operations
def _candidates(db: Session, report: Report) -> list[Report]:
    if report.type == ReportType.FOUND:
        q = select(Report).where(Report.type == ReportType.LOST, Report.status == ReportStatus.APPROVED)
    else:
        q = (select(Report).join(Item, Item.report_id == Report.id)
             .where(Report.type == ReportType.FOUND, Report.status == ReportStatus.APPROVED,
                    Item.status.in_(OPEN_STATUSES)))
    return list(db.scalars(q))


def run_matching(db: Session, report: Report) -> list[Match]:
    """Score `report` against every open report of the opposite type; store matches >= threshold."""
    if report.status != ReportStatus.APPROVED:
        return []
    if report.type == ReportType.FOUND and (report.item is None or report.item.status not in OPEN_STATUSES):
        return []

    existing = {(m.lost_report_id, m.found_report_id): m 
                for m in db.scalars(
        select(Match).where((Match.lost_report_id == report.id) | (Match.found_report_id == report.id)))}
    threshold = get_settings().match_threshold
    created: list[Match] = []
    for cand in _candidates(db, report):
        lost, found = (
            (report, cand)
            if report.type == ReportType.LOST
            else (cand, report)
        )

        result = score_pair(lost, found)
        pair = (lost.id, found.id)

        existing_match = existing.get(pair)

        if existing_match:
            if existing_match.status == MatchStatus.SUGGESTED:
                existing_match.score = result.total
                existing_match.breakdown = result.breakdown

            continue

        if result.total >= threshold:
            m = Match(
                lost_report_id=lost.id,
                found_report_id=found.id,
                score=result.total,
                breakdown=result.breakdown,
                status=MatchStatus.SUGGESTED,
            )
            db.add(m)
            created.append(m)

    db.flush()
    return created

def auto_match_after_approval(db: Session, report: Report, admin: Admin) -> int:
    """Runs after the approval is committed, so a matching bug can never undo an approval."""
    try:
        created = run_matching(db, report)
        if created:
            log_action(db, admin.id, "MATCHES_SUGGESTED", "report", report.id, {
                "tracking_code": report.tracking_code,
                "matches": [{"id": m.id, "score": m.score} for m in created]})
        db.commit()
        return len(created)
    except Exception:
        db.rollback()
        logger.exception("Auto-matching failed for report %s", report.id)
        return 0


def rescan_all(db: Session, admin: Admin) -> int:
    lost_reports = db.scalars(select(Report).where(
        Report.type == ReportType.LOST, Report.status == ReportStatus.APPROVED)).all()
    created = sum(len(run_matching(db, r)) for r in lost_reports)
    log_action(db, admin.id, "MATCH_RESCAN", "match", None, {"created": created})
    db.commit()
    return created


# ---------------------------------------------------------------- output
def _brief(r: Report) -> MatchReportBrief:
    return MatchReportBrief(
        id=r.id, tracking_code=r.tracking_code, item_name=r.item_name, category=r.category.name,
        color=r.color, brand=r.brand, location=r.location, event_date=r.event_date,
        description=r.description, image_url=f"/uploads/{r.image_path}" if r.image_path else None)


def to_match_out(m: Match) -> MatchOut:
    return MatchOut(id=m.id, score=m.score, status=m.status, breakdown=m.breakdown,
                    created_at=m.created_at, lost=_brief(m.lost_report), found=_brief(m.found_report))
