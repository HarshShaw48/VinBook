from order_book import OrderBook
from order import Side
import random
import pytest


# Test 1. Passive limit order
def test_passive_limit_order():
    book = OrderBook()
    orderid, trades, remaining = book.add_limit_order(Side.BID, 100, 500)

    assert orderid==1001
    assert trades==[]
    assert remaining==500
    assert book.get_best_bid()== (100, 500)
    assert orderid in book.order_map

# Test 2. Aggressive limit order with partial fill
def test_aggresive_limit_order():
    book=OrderBook()
    book.add_limit_order(Side.ASK, 101,200)
    book.add_limit_order(Side.ASK, 102,300)
    book.add_limit_order(Side.ASK, 103,500)

    orderid, trades, remaining = book.add_limit_order(Side.BID, 102, 700)

    assert orderid==1004
    assert [i.trade_id for i in trades]==[10001,10002]
    assert remaining==200
    assert book.get_best_bid()== (102, 200)
    assert orderid in book.order_map

# Test 3. Fully filled limit order
def test_fully_filled_limit_order():
    book=OrderBook()
    book.add_limit_order(Side.ASK, 101,200)
    orderid, trades, remaining =book.add_limit_order(Side.BID, 101, 200)
    assert len(trades)==1
    assert trades[0].quantity==200
    assert remaining==0
    assert orderid not in book.order_map

# Test 4. Price improvement
def test_buy_limit_price_improvement():
    book = OrderBook()
    book.add_limit_order(Side.ASK, 100, 300)
    order_id, trades, remaining= book.add_limit_order(Side.BID, 105, 300)

    assert len(trades)==1
    assert trades[0].price==100
    assert trades[0].quantity==300
    assert remaining==0
    assert order_id not in book.order_map

# Test 5. Market order across multiple levels
def test_market_order_multiple_levels():
    book = OrderBook()
    book.add_limit_order(Side.ASK, 100, 10)
    book.add_limit_order(Side.ASK, 101, 20)
    book.add_limit_order(Side.ASK, 102, 30)
    order_id, trades, remaining = book.add_market_order(Side.BID, 25)

    assert len(trades)==2
    assert trades[0].price== 100
    assert trades[0].quantity== 10
    assert trades[1].price== 101
    assert trades[1].quantity== 15
    assert remaining== 0
    assert book.get_best_ask()== (101, 5)
    assert order_id not in book.order_map

# Test 6. Partially filled resting order stays at the front
def test_partial_fill_preserves_fifo_position():
    book = OrderBook()
    order_a, _, _ = book.add_limit_order(Side.ASK, 100, 10)
    order_b, _, _ = book.add_limit_order(Side.ASK, 100, 20)
    book.add_market_order(Side.BID, 4)
    price_level = book.asks[100]

    assert price_level[0].order_id== order_a
    assert price_level[0].remaining_quantity== 6
    assert price_level[1].order_id== order_b
    assert price_level[1].remaining_quantity== 20
    assert order_a in book.order_map
    assert order_b in book.order_map

# Test 7. Market order larger than the book
def test_market_order_insufficient_liquidity():
    book = OrderBook()
    book.add_limit_order(Side.ASK, 100, 10)
    book.add_limit_order(Side.ASK, 101, 20)

    order_id, trades, remaining = book.add_market_order(Side.BID, 50)

    assert len(trades)== 2
    assert sum(trade.quantity for trade in trades)== 30
    assert remaining== 20
    assert book.get_best_ask() is None
    assert order_id not in book.order_map

# Test 8. Cancellation
def test_cancellation():
    book = OrderBook()
    active_id, _, _ = book.add_limit_order(Side.BID, 100, 200)

    assert book.cancel_order(active_id) is True
    assert active_id not in book.order_map
    assert book.cancel_order(99999) is False
    filled_id, _, _ = book.add_limit_order(Side.ASK, 101, 100)
    book.add_market_order(Side.BID, 100)
    assert filled_id not in book.order_map
    assert book.cancel_order(filled_id) is False

# Test 9. Spread when one side is empty
def test_spread_when_book_side_is_empty():
    book = OrderBook()
    assert book.get_spread() is None

    book.add_limit_order(Side.BID, 100, 100)
    assert book.get_spread() is None

    book = OrderBook()
    book.add_limit_order(Side.ASK, 101, 100)
    assert book.get_spread() is None


# Test 10. Returned order ID matches trade records
def test_returned_order_id_matches_trade_records():

    # Market order
    book = OrderBook()
    book.add_limit_order(Side.ASK, 100, 200)
    market_id, market_trades, _ = book.add_market_order(Side.BID, 100)

    assert len(market_trades)== 1
    for trade in market_trades:
        assert trade.incoming_order_id== market_id

    # Limit order
    book = OrderBook()
    book.add_limit_order(Side.ASK, 100, 200)
    limit_id, limit_trades, _ = book.add_limit_order(Side.BID, 105, 100)

    assert len(limit_trades)== 1
    for trade in limit_trades:
        assert trade.incoming_order_id== limit_id

# HELPER: Check order book invariants
def assert_book_invariants(book):

    deque_order_ids = []

    for price, price_level in book.bids.items():
        assert len(price_level) > 0
        for order in price_level:
            assert order.price == price
            assert order.side == Side.BID
            deque_order_ids.append(order.order_id)
    for price, price_level in book.asks.items():
        assert len(price_level) > 0
        for order in price_level:
            assert order.price == price
            assert order.side == Side.ASK
            deque_order_ids.append(order.order_id)

    assert len(deque_order_ids)== len(set(deque_order_ids))
    assert set(deque_order_ids)== set(book.order_map.keys())
    best_bid = book.get_best_bid()
    best_ask = book.get_best_ask()
    if best_bid is not None and best_ask is not None:
        assert best_bid[0] < best_ask[0]


# TEST 11: Randomized operations and invariant checking
def test_randomized_operations():
    rng = random.Random(42)
    book = OrderBook()
    for _ in range(3000):

        operation = rng.choices(["limit", "market", "cancel"],weights=[45, 30, 25])[0]

        side = rng.choice([Side.BID, Side.ASK])

        if operation == "limit":
            price = rng.randint(90, 110)
            quantity = rng.randint(1, 20)

            book.add_limit_order(side, price, quantity)

        elif operation == "market":
            quantity = rng.randint(1, 30)

            book.add_market_order(side, quantity)

        else:
            active_ids = list(book.order_map.keys())
            if active_ids and rng.random() < 0.8:
                order_id = rng.choice(active_ids)
            else:
                order_id = rng.randint(100000, 200000)

            book.cancel_order(order_id)

        assert_book_invariants(book)



# Test 12. Empty book snapshot

def test_empty_book_snapshot():
    book = OrderBook()

    snapshot = book.get_book_snapshot()

    assert snapshot["bids"] == []
    assert snapshot["asks"] == []
    assert snapshot["best_bid"] is None
    assert snapshot["best_ask"] is None
    assert snapshot["spread"] is None


# Test 13. Snapshot with only one side populated

def test_snapshot_one_side_only():
    book = OrderBook()

    book.add_limit_order(Side.BID, 100, 200)
    book.add_limit_order(Side.BID, 99, 300)

    snapshot = book.get_book_snapshot()

    assert len(snapshot["bids"]) == 2
    assert snapshot["asks"] == []
    assert snapshot["best_bid"] == (100, 200)
    assert snapshot["best_ask"] is None
    assert snapshot["spread"] is None

    # Test with only asks
    book = OrderBook()

    book.add_limit_order(Side.ASK, 101, 400)

    snapshot = book.get_book_snapshot()

    assert snapshot["bids"] == []
    assert len(snapshot["asks"]) == 1
    assert snapshot["best_bid"] is None
    assert snapshot["best_ask"] == (101, 400)
    assert snapshot["spread"] is None


# Test 14. Fewer price levels than requested depth

def test_snapshot_fewer_levels_than_depth():
    book = OrderBook()

    book.add_limit_order(Side.BID, 100, 200)
    book.add_limit_order(Side.BID, 99, 300)

    book.add_limit_order(Side.ASK, 101, 400)

    snapshot = book.get_book_snapshot(depth=5)

    assert len(snapshot["bids"])== 2
    assert len(snapshot["asks"])== 1


# Test 15. Snapshot truncates levels and preserves price priority

def test_snapshot_depth_truncation_and_price_order():
    book = OrderBook()

    book.add_limit_order(Side.BID, 100, 100)
    book.add_limit_order(Side.BID, 99, 200)
    book.add_limit_order(Side.BID, 98, 300)
    book.add_limit_order(Side.BID, 97, 400)

    book.add_limit_order(Side.ASK, 101, 150)
    book.add_limit_order(Side.ASK, 102, 250)
    book.add_limit_order(Side.ASK, 103, 350)
    book.add_limit_order(Side.ASK, 104, 450)

    snapshot = book.get_book_snapshot(depth=2)

    bid_prices = [level["price"] for level in snapshot["bids"]]
    ask_prices = [level["price"] for level in snapshot["asks"]]

    assert bid_prices == [100, 99]
    assert ask_prices == [101, 102]

    assert len(snapshot["bids"])== 2
    assert len(snapshot["asks"])== 2


# Test 16. Snapshot counts orders and aggregates quantity at a level

def test_snapshot_order_count_and_aggregate_quantity():
    book = OrderBook()

    book.add_limit_order(Side.BID, 100, 100)
    book.add_limit_order(Side.BID, 100, 200)
    book.add_limit_order(Side.BID, 99, 300)

    snapshot = book.get_book_snapshot()

    best_bid_level = snapshot["bids"][0]

    assert best_bid_level["price"]== 100
    assert best_bid_level["orders"]== 2
    assert best_bid_level["quantity"]== 300


# Test 17. Snapshot quantity reflects remaining quantity after partial fill

def test_snapshot_quantity_after_partial_fill():
    book = OrderBook()

    order_id, _, _ = book.add_limit_order(Side.ASK, 101, 10)

    book.add_market_order(Side.BID, 4)

    snapshot = book.get_book_snapshot()

    best_ask_level = snapshot["asks"][0]

    assert best_ask_level["price"]== 101
    assert best_ask_level["orders"]== 1
    assert best_ask_level["quantity"]== 6
    assert order_id in book.order_map


# Test 18. Invalid snapshot depths raise ValueError

def test_snapshot_invalid_depths():
    book = OrderBook()

    invalid_depths = [0, -1, 1.5]

    for depth in invalid_depths:
        with pytest.raises(ValueError):
            book.get_book_snapshot(depth=depth)


# Test 19. format_book displays prices and quantities

def test_format_book():
    book = OrderBook()

    book.add_limit_order(Side.BID, 100, 300)
    book.add_limit_order(Side.ASK, 101, 200)

    output = book.format_book()

    assert isinstance(output, str)
    assert "100" in output
    assert "300" in output
    assert "101" in output
    assert "200" in output


# Test 20. format_book does not crash on an empty book

def test_format_book_empty():
    book = OrderBook()

    output = book.format_book()

    assert isinstance(output, str)
    assert len(output) > 0
