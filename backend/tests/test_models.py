from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.enums import ItemStatus, ReportStatus, ReportType
from app.models import Category, Item, Match, Report


def make_report(db, rtype=ReportType.FOUND, name="Black wallet"):
    cat = db.scalar(select(Category).where(Category.name == "Wallets & Purses"))
    r = Report(type=rtype, status=ReportStatus.PENDING_REVIEW, item_name=name,
               category_id=cat.id, location="Library", event_date=date(2026, 10, 1),
               reporter_name="Test", reporter_email="t@example.com")
    db.add(r)
    db.commit()
    return r


def test_categories_seeded(db):
    assert db.scalar(select(Category).where(Category.name == "Keys")) is not None


def test_report_gets_unique_tracking_code(db):
    a, b = make_report(db), make_report(db)
    assert a.tracking_code.startswith("LF-") and a.tracking_code != b.tracking_code


def test_item_defaults_to_in_custody(db):
    r = make_report(db)
    item = Item(report_id=r.id)
    db.add(item)
    db.commit()
    assert item.status == ItemStatus.IN_CUSTODY
    assert r.item.id == item.id


def test_duplicate_match_pair_rejected(db):
    lost = make_report(db, ReportType.LOST)
    found = make_report(db, ReportType.FOUND)
    db.add(Match(lost_report_id=lost.id, found_report_id=found.id, score=0.8))
    db.commit()
    db.add(Match(lost_report_id=lost.id, found_report_id=found.id, score=0.9))
    with pytest.raises(IntegrityError):
        db.commit()
