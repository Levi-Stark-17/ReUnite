from datetime import date, timedelta
from types import SimpleNamespace as NS

import pytest

from app.config import get_settings
from app.services.matching import WEIGHTS, score_pair, tokenize

WALLET = NS(name="Wallets & Purses")
BAGS = NS(name="Bags")
OTHER = NS(name="Other")
ELEC = NS(name="Electronics")


def rep(**kw):
    base = dict(item_name="Black wallet", category=WALLET, category_id=4, color="Black", brand="Wildcraft",
                location="Library", event_date=date(2026, 10, 20), description="metro card inside")
    base.update(kw)
    return NS(**base)


def test_weights_sum_to_100():
    assert sum(WEIGHTS.values()) == 100


def test_tokenize_synonyms_and_plurals():
    assert tokenize("Wallets") == tokenize("purse")
    assert tokenize("Mobile phones") == tokenize("smartphone")
    assert tokenize("The Spectacles") == tokenize("glasses")
    assert tokenize("") == set() and tokenize(None) == set()


def test_strong_match_scores_high():
    found = rep(item_name="Black leather wallet", location="Central Library",
                event_date=date(2026, 10, 21), description="wallet with metro card")
    res = score_pair(rep(), found)
    assert res.total > 80
    assert set(res.breakdown) == set(WEIGHTS)
    assert res.breakdown["category"]["points"] == 20


def test_unrelated_items_score_low():
    lost = rep(item_name="Blue umbrella", category=OTHER, category_id=9, color="Blue", brand=None,
               location="Canteen", description="")
    found = rep(item_name="Laptop charger", category=ELEC, category_id=1, color="Silver", brand="Dell",
                location="Hostel Block C", description="usb c")
    assert score_pair(lost, found).total < 30


def test_found_before_lost_gets_no_date_points():
    res = score_pair(rep(), rep(event_date=date(2026, 10, 10)))
    assert res.breakdown["date"]["points"] == 0


def test_date_points_decay_over_window():
    lost = rep()
    half = score_pair(lost, rep(event_date=lost.event_date + timedelta(days=15)))
    far = score_pair(lost, rep(event_date=lost.event_date + timedelta(days=40)))
    assert half.breakdown["date"]["points"] == pytest.approx(5.0)
    assert far.breakdown["date"]["points"] == 0
    assert get_settings().match_date_window_days == 30


def test_missing_optional_fields_are_neutral_not_mismatch():
    res = score_pair(rep(color=None), rep(color="Black"))
    assert res.breakdown["color"]["points"] == pytest.approx(5.0)
    mismatch = score_pair(rep(color="Red"), rep(color="Black"))
    assert mismatch.breakdown["color"]["points"] == 0


def test_other_category_gets_partial_credit():
    res = score_pair(rep(category=OTHER, category_id=9), rep())
    assert res.breakdown["category"]["points"] == pytest.approx(8.0)
