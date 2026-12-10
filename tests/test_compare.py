from decimal import Decimal

from fastapi.testclient import TestClient

from croptally.api import Comparison, app, calculate_comparison


def scenario():
    return Comparison.model_validate({"crop": "Tomato", "variety": "Hybrid", "grade": "FAQ",
        "observed_on": "2025-12-15", "quantity": "50", "origin": "Market A",
        "destinations": [{"market": market, "costs": [
            {"category": "transport", "basis": "per_quintal", "amount": amount},
        ]} for market, amount in (("Market A", "40"), ("Market B", "300"), ("Market C", "80"))]})


def test_brief_example_ranks_net_proceeds_above_headline_price():
    observations = {market: {"modal": Decimal(price), "source": "archive"} for market, price in (
        ("Market A", 2400), ("Market B", 2650), ("Market C", 2500),
    )}
    result = calculate_comparison(scenario(), observations)
    assert [row["market"] for row in result["ranked"]] == ["Market C", "Market A", "Market B"]
    assert result["ranked"][0]["net"] == Decimal("121000.00")
    assert result["ranked"][0]["difference_vs_origin"] == Decimal("3000.00")


def test_missing_comparable_markets_are_reported_and_excluded():
    result = calculate_comparison(scenario(), {"Market C": {"modal": Decimal(2500), "source": "archive"}})
    assert result["ranked"][0]["difference_vs_origin"] is None
    assert [row["market"] for row in result["unavailable"]] == ["Market A", "Market B"]


def test_admin_requires_a_session():
    assert TestClient(app).get("/api/v1/admin/health").status_code == 401
