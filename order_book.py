from collections import deque
from sortedcontainers import SortedDict
from order import Order, Side, OrderType 
from trade_log import Trade
from itertools import islice

class OrderBook:

    def __init__(self):
        self.bids=SortedDict(lambda price: -price)
        self.asks = SortedDict()

        self.order_map: dict[int, Order] = {}
        self.trade_log = []

        self.next_order_id=1001
        self.next_timestamp=1 
        self.next_trade_id=10001


    def add_limit_order(self, order_side: Side, order_price: float,  order_quantity: int):
        if order_quantity <= 0:
            raise ValueError("Order quantity must be positive.")

        if order_price <= 0:
            raise ValueError("Order price must be positive.")

        if order_side not in (Side.BID, Side.ASK):
            raise ValueError("Invalid order side.")
        
        current_id = self.next_order_id
        current_timestamp = self.next_timestamp

        self.next_order_id +=1
        self.next_timestamp +=1
        
        current_order = Order(
                    order_id=current_id,
                    side=order_side,
                    order_type= OrderType.LIMIT,
                    price=  order_price,
                    quantity=  order_quantity,
                    timestamp= current_timestamp
                )

        trades = self._match_aggressive_order(current_order)
        if current_order.remaining_quantity > 0:
            self._insert_resting_order(current_order)

        return (current_order.order_id, trades, current_order.remaining_quantity)

    def get_best_bid(self):
        if not self.bids:
            return None
        price, price_level = next(iter(self.bids.items()))
        return (price, self._get_level_quantity(price_level))

    def get_best_ask(self):
        if not self.asks:
            return None
        price, price_level = next(iter(self.asks.items()))
        return (price, self._get_level_quantity(price_level))

    def get_spread(self):
        best_bid = self.get_best_bid()
        best_ask = self.get_best_ask()

        if best_bid is None or best_ask is None:
            return None

        return best_ask[0] - best_bid[0]

    def cancel_order(self, order_id):
        if order_id not in self.order_map:
            return False
        order_object=self.order_map[order_id]
        price = order_object.price
        iterable = self.bids if order_object.side == Side.BID else self.asks
        if price in iterable:
            try:
                iterable[price].remove(order_object)
                if not iterable[price]:
                    del iterable[price]
                del self.order_map[order_id] 
                return True
            except ValueError:
                return False
        return False

    def add_market_order(self, order_side: Side, order_quantity: int):
        if order_quantity <= 0:
            raise ValueError("Order quantity must be positive.")
        if order_side not in (Side.BID, Side.ASK):
            raise ValueError("Invalid order side. Expected Side.BID or Side.ASK.")
        
        current_timestamp = self.next_timestamp
        current_order_id=self.next_order_id

        self.next_order_id+=1
        self.next_timestamp+=1

        incoming_order=Order(
            order_id=current_order_id,
            side= order_side,
            price=None,
            order_type=OrderType.MARKET,
            quantity=order_quantity,
            timestamp= current_timestamp
        )
        trades=self._match_aggressive_order(incoming_order)
        return (current_order_id, trades, incoming_order.remaining_quantity)
        
    def _match_aggressive_order(self, incoming_order):
        trades=[]
        consumable = self.asks if incoming_order.side == Side.BID else self.bids
        while(incoming_order.remaining_quantity>0 and consumable):
            best_price, price_deque = next(iter(consumable.items()))

            if incoming_order.order_type == OrderType.LIMIT:
                if incoming_order.side == Side.BID and best_price > incoming_order.price:
                    break

                if incoming_order.side == Side.ASK and best_price < incoming_order.price:
                    break

            while price_deque and incoming_order.remaining_quantity > 0:
                resting_order = price_deque[0]
                trade_qty = min(incoming_order.remaining_quantity, resting_order.remaining_quantity)
                temp_trade = Trade(
                    trade_id=self.next_trade_id, 
                    price=best_price, 
                    quantity=trade_qty, 
                    aggressor_side=incoming_order.side, 
                    resting_order_id=resting_order.order_id,
                    incoming_order_id=incoming_order.order_id, 
                    timestamp=incoming_order.timestamp)
                self.trade_log.append(temp_trade)
                trades.append(temp_trade)
                self.next_trade_id+=1
                resting_order.remaining_quantity -= trade_qty
                incoming_order.remaining_quantity -= trade_qty
                if resting_order.remaining_quantity == 0:
                    price_deque.popleft()
                    if resting_order.order_id in self.order_map:
                        del self.order_map[resting_order.order_id]
            if not price_deque:
                del consumable[best_price]
        return trades

    def _insert_resting_order(self, order):
        target_book= self.asks if order.side == Side.ASK else self.bids

        if order.price not in target_book:
            target_book[order.price] = deque()

        target_book[order.price].append(order)

        self.order_map[order.order_id] = order 

    def get_book_snapshot(self, depth=5):
        if not isinstance(depth, int) or isinstance(depth, bool) or depth<=0:
            raise ValueError("Depth must be a positive integer.")

        snapshot = { "bids": [], "asks": []}

        for side_name, book_side in ( ("bids", self.bids), ("asks", self.asks)):
            for price, price_level in islice(book_side.items(), depth):
                snapshot[side_name].append({"price": price, "quantity": self._get_level_quantity(price_level), "orders": len(price_level)})

        best_bid = snapshot["bids"][0]["price"] if snapshot["bids"] else None
        best_ask = snapshot["asks"][0]["price"] if snapshot["asks"] else None

        snapshot["best_bid"] = best_bid
        snapshot["best_ask"] = best_ask
        snapshot["spread"] = ( best_ask - best_bid if best_bid is not None and best_ask is not None else None)

        return snapshot

    def _get_level_quantity(self, price_level):
        return sum(order.remaining_quantity for order in price_level)

    def format_book(self, depth=5):
        snapshot = self.get_book_snapshot(depth)

        bids = snapshot["bids"]
        asks = snapshot["asks"]

        lines = [ "VINBOOK ORDER BOOK",
            f"{'BID QTY':>12} {'BID PRICE':>12} "
            f"{'ASK PRICE':>12} {'ASK QTY':>12}"]

        rows = max(len(bids), len(asks))

        for i in range(rows):
            if i < len(bids):
                bid_qty = bids[i]["quantity"]
                bid_price = bids[i]["price"]
            else:
                bid_qty = ""
                bid_price = ""

            if i < len(asks):
                ask_price = asks[i]["price"]
                ask_qty = asks[i]["quantity"]
            else:
                ask_price = ""
                ask_qty = ""

            lines.append(f"{bid_qty:>12} {bid_price:>12} "
                f"{ask_price:>12} {ask_qty:>12}")

        return "\n".join(lines)


    def print_book(self, depth=5):
        print(self.format_book(depth))