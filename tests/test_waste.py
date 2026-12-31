from dataclasses import replace

import pytest

from aether.organisms.cell import ProtoCell
from aether.organisms.physiology import allocate_waste


@pytest.mark.parametrize("request_amount,accepted,rejected,retained,displaced", [
    (0, 0, 0, 18, 0), (2, 2, 0, 18, 0), (5, 5, 0, 15, 3), (10, 10, 0, 10, 8),
    (15, 15, 0, 5, 13), (20, 20, 0, 0, 18), (25, 20, 5, 0, 18), (50, 20, 30, 0, 18),
])
def test_reference_table(request_amount, accepted, rejected, retained, displaced):
    cell = ProtoCell(1, 0, 0, 0, nutrients=18)
    original = replace(cell)
    a = allocate_waste(cell, request_amount)
    assert cell == original
    assert (a.accepted_waste, a.rejected_waste, a.resulting_nutrients,
            a.displaced_nutrients) == pytest.approx((accepted, rejected, retained, displaced))


def test_existing_waste_empty_and_full_compartment():
    c = ProtoCell(1, 0, 0, 0, waste=7, nutrients=0)
    assert allocate_waste(c, 17).rejected_waste == pytest.approx(4)
    assert allocate_waste(replace(c, waste=0, nutrients=20), 5).displaced_nutrients == pytest.approx(5)
    assert allocate_waste(replace(c, waste=0), 20).displaced_nutrients == 0


@pytest.mark.parametrize("amount", [-1, float("nan"), float("inf"), True])
def test_invalid_waste(amount):
    with pytest.raises(ValueError):
        allocate_waste(ProtoCell(1, 0, 0, 0), amount)
