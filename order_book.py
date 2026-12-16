from collections import deque
from sortedcontainers import SortedDict
from order import Order, Side, OrderType 
from trade_log import Trade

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

        if order_side == Side.BID:
            best_ask = self.get_best_ask()
            crosses = best_ask is not None and order_price >= best_ask[0]

        else:
            best_bid = self.get_best_bid()
            crosses = best_bid is not None and order_price <= best_bid[0]

        if crosses:
            self._match_aggressive_order(current_order)

        if current_order.remaining_quantity > 0:
            self._insert_resting_order(current_order)

        return current_id

    def get_best_bid(self):
            if not self.bids:
                return None
            price, deque = next(iter(self.bids.items()))
            total_remaining = sum(order.remaining_quantity for order in deque)
            return (price, total_remaining)

    def get_best_ask(self):
        if not self.asks:
            return None
        price, deque = next(iter(self.asks.items()))
        total_remaining = sum(order.remaining_quantity for order in deque)
        return (price, total_remaining)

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
        return(trades, incoming_order.remaining_quantity)
        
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

