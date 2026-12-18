from order_book import OrderBook
from order import Side

def create_whale_book():
    book= OrderBook()

    bids= [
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

    asks= [
        (100.5, 200),
        (101.0, 250),
        (101.5, 300),
        (102.0, 400),
        (102.5, 350)
    ]

    for price, quantity in bids:
        book.add_limit_order(Side.BID, price, quantity)

    for price, quantity in asks:
        book.add_limit_order(Side.ASK, price, quantity)

    return book

def simulate_whale_scenario(scenarios=None):

    if scenarios is None:
        scenarios = [("whale_1", 1800), ("whale_2", 3000)]
    if not isinstance(scenarios, list):
        raise TypeError("Scenarios must be a list of (name, quantity) pairs.")

    results = {}

    for whale_name, sell_quantity in scenarios:

        if not isinstance(sell_quantity, int) or isinstance(sell_quantity, bool) or sell_quantity <= 0:
            raise ValueError("Sell quantity must be a positive integer.")
        
        book= create_whale_book()

        snapshot_before = book.get_book_snapshot(depth=10)
        best_bid_before = snapshot_before["best_bid"][0]
        spread_before = snapshot_before["spread"]
        bid_levels_before = len(book.bids)

        order_id, trades, remaining_quantity= book.add_market_order(Side.ASK, sell_quantity)


        snapshot_after = book.get_book_snapshot(depth=10)
        total_value= sum(trade.price * trade.quantity for trade in trades)

        total_quantity_executed= sum(trade.quantity for trade in trades)

        average_price= ((total_value / total_quantity_executed) if total_quantity_executed > 0 else None )

        slippage_versus_best_bid = ((best_bid_before - average_price) if average_price is not None else None)

        spread_after = snapshot_after["spread"]
        price_levels_fully_consumed = bid_levels_before - len(book.bids)

        results[whale_name]= {
            "order_id": order_id,
            "trades": trades,
            "remaining_quantity": remaining_quantity,
            "total_quantity_executed": total_quantity_executed,
            "total_value": total_value,
            "average_price": average_price,
            "slippage_versus_best_bid": slippage_versus_best_bid,
            "spread_before": spread_before,
            "spread_after": spread_after,
            "price_levels_fully_consumed": price_levels_fully_consumed,
            "snapshot_before": snapshot_before,
            "snapshot_after": snapshot_after
        }

    return results