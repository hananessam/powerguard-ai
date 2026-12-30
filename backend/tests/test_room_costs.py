from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.services.room_costs import share_cost
from app.services.tariff import Tariff, get_tariff

EXAMPLE = Tariff.model_validate(
    {
        "checked_on": None,
        "tiers": [
            {"up_to_kwh": 100, "egp_per_kwh": 1},
            {"up_to_kwh": None, "egp_per_kwh": 2},
        ],
    }
)


@pytest.mark.parametrize(
    ("kwh", "egp"),
    [("0", "0"), ("99.5", "99.50"), ("100", "100"), ("150", "200"), ("0.005", "0.01")],
)
def test_the_cost_of_the_example_tariff(kwh: str, egp: str) -> None:
    assert EXAMPLE.cost(Decimal(kwh)) == Decimal(egp)


def test_the_tariff_file_is_valid() -> None:
    assert get_tariff().cost(Decimal(1)) > 0


@pytest.mark.parametrize("limits", [[100], [None, None], [200, 100, None], [None, 5]])
def test_a_wrong_tariff_is_refused(limits: list) -> None:
    tiers = [{"up_to_kwh": limit, "egp_per_kwh": 1} for limit in limits]
    with pytest.raises(ValidationError):
        Tariff.model_validate({"checked_on": None, "tiers": tiers})


def test_leftover_piastres_go_to_the_room_with_the_highest_use() -> None:
    # 100 / 3.01 kWh: 33.22, 33.22 and 33.55, which is 1 piastre short.
    used = {1: Decimal("1"), 2: Decimal("1.01"), 3: Decimal("1")}

    assert share_cost(Decimal(100), used) == {
        1: Decimal("33.22"),
        2: Decimal("33.56"),
        3: Decimal("33.22"),
    }


def test_many_small_rooms_still_add_up_and_nobody_pays_less_than_zero() -> None:
    used = {room: Decimal(1) for room in range(100)}
    shares = share_cost(Decimal("0.50"), used)

    assert sum(shares.values()) == Decimal("0.50")
    assert min(shares.values()) == 0


def test_no_use_costs_nothing() -> None:
    assert share_cost(Decimal(0), {1: Decimal(0), 2: Decimal(0)}) == {1: 0, 2: 0}
