from datetime import date

import pytest

from croptally.ingest import clean, parse_row


def source_row(**changes):
    return {"district": " District  A ", "market": "Market A", "commodity": "tomato", "variety": "Hybrid",
            "grade": "F.A.Q.", "observed_on": "15/12/2025", "minimum": "1,200",
            "modal": "1300.50", "maximum": 1500, **changes}


def test_normalizes_source_values_preserving_price_grain():
    item = parse_row(source_row())
    assert item[:6] == ("District A", "Market A", "Tomato", "Hybrid", "F.A.Q.", date(2025, 12, 15))
    assert str(item[7]) == "1300.50"


@pytest.mark.parametrize(("changes", "reason"), [
    ({"observed_on": "31/02/2025"}, "invalid_date"),
    ({"minimum": 0}, "invalid_price"),
    ({"modal": "NaN"}, "invalid_price"),
    ({"modal": 1600}, "inconsistent_price_range"),
    ({"district": None}, "missing_or_unknown_market_identity"),
])
def test_invalid_records_are_rejected(changes, reason):
    with pytest.raises(ValueError, match=reason):
        parse_row(source_row(**changes))


def test_duplicates_and_conflicting_records_are_handled_without_merging_grades():
    valid, quarantined, counts = clean([source_row(), source_row(), source_row(modal=1350),
                                        source_row(grade="FAQ")])
    assert counts == {"input": 4, "duplicates": 1, "accepted": 1, "rejected": 2}
    assert valid[0][4] == "FAQ"
    assert {reason for reason, _ in quarantined} == {"conflicting_observation"}
