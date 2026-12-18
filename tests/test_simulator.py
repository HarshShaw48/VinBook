
import pytest
from simulator import simulate_whale_scenario


def test_whale_scenario():

    results = simulate_whale_scenario()

    whale_1 = results["whale_1"]
    whale_2 = results["whale_2"]

    # Whale 1: market sell 1800
    expected_trades_1 = [
        (100.0, 200),
        (100.0, 100),
        (99.5, 250),
        (99.0, 400),
        (98.5, 150),
        (98.0, 500),
        (97.5, 200)
    ]

    actual_trades_1 = [
        (trade.price, trade.quantity)
        for trade in whale_1["trades"]
    ]

    assert actual_trades_1 == expected_trades_1
    assert whale_1["remaining_quantity"] == 0
    assert whale_1["total_quantity_executed"] == 1800
    assert whale_1["total_value"] == 177750
    assert whale_1["average_price"] == 98.75
    assert whale_1["slippage_versus_best_bid"] == 1.25

    assert whale_1["spread_before"] == 0.5
    assert whale_1["spread_after"] == 3.0
    assert whale_1["price_levels_fully_consumed"] == 5

    assert whale_1["snapshot_before"]["best_bid"] == (100.0, 300)
    assert whale_1["snapshot_after"]["best_bid"] == (97.5, 100)

    assert whale_1["snapshot_before"]["best_ask"] == (100.5, 200)
    assert whale_1["snapshot_after"]["best_ask"] == (100.5, 200)

    assert whale_1["order_id"] is not None
    assert "book" not in whale_1

    # Whale 2: market sell 3000
    expected_trades_2 = [
        (100.0, 200),
        (100.0, 100),
        (99.5, 250),
        (99.0, 400),
        (98.5, 150),
        (98.0, 500),
        (97.5, 300),
        (97.0, 600),
        (96.5, 200)
    ]

    actual_trades_2 = [
        (trade.price, trade.quantity)
        for trade in whale_2["trades"]
    ]

    assert actual_trades_2 == expected_trades_2
    assert whale_2["remaining_quantity"] == 300
    assert whale_2["total_quantity_executed"] == 2700
    assert whale_2["total_value"] == 265000
    assert whale_2["average_price"] == pytest.approx(98.14814814814815)
    assert whale_2["slippage_versus_best_bid"] == pytest.approx(1.85185185185185)

    assert whale_2["spread_before"] == 0.5
    assert whale_2["spread_after"] is None
    assert whale_2["price_levels_fully_consumed"] == 8

    assert whale_2["snapshot_before"]["best_bid"] == (100.0, 300)
    assert whale_2["snapshot_after"]["best_bid"] is None

    assert whale_2["snapshot_before"]["best_ask"] == (100.5, 200)
    assert whale_2["snapshot_after"]["best_ask"] == (100.5, 200)

    assert whale_2["order_id"] is not None
    assert "book" not in whale_2


def test_custom_whale_scenarios():

    results = simulate_whale_scenario([
        ("small", 500),
        ("large", 3000)
    ])

    assert list(results.keys()) == ["small", "large"]
    assert results["small"]["total_quantity_executed"] == 500
    assert results["small"]["remaining_quantity"] == 0

    assert results["large"]["total_quantity_executed"] == 2700
    assert results["large"]["remaining_quantity"] == 300


def test_consumed_levels_independent_of_snapshot_depth():

    results = simulate_whale_scenario()

    assert results["whale_1"]["price_levels_fully_consumed"] == 5
    assert results["whale_2"]["price_levels_fully_consumed"] == 8


def test_simulator_rejects_single_integer():

    with pytest.raises(TypeError):
        simulate_whale_scenario(1800)


def test_simulator_rejects_invalid_quantity():

    with pytest.raises(ValueError):
        simulate_whale_scenario([
            ("invalid", 0)
        ])

    with pytest.raises(ValueError):
        simulate_whale_scenario([
            ("invalid", -100)
        ])
