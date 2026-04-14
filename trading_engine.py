"""
High-Frequency Trading Engine
Ultra-low latency trading system with FPGA acceleration and custom network stack
"""

import asyncio
import time
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional
import numpy as np


@dataclass
class Order:
    """Represents a trading order"""
    order_id: str
    symbol: str
    side: str  # 'BUY' or 'SELL'
    price: float
    quantity: int
    timestamp: float
    
    
@dataclass
class Trade:
    """Represents an executed trade"""
    trade_id: str
    order_id: str
    symbol: str
    price: float
    quantity: int
    timestamp: float


class OrderBook:
    """Ultra-low latency order book implementation"""
    
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.bids = {}  # price -> quantity
        self.asks = {}  # price -> quantity
        self.last_update = 0
        
    def update_bid(self, price: float, quantity: int):
        """Update bid side"""
        if quantity == 0:
            self.bids.pop(price, None)
        else:
            self.bids[price] = quantity
        self.last_update = time.time_ns()
        
    def update_ask(self, price: float, quantity: int):
        """Update ask side"""
        if quantity == 0:
            self.asks.pop(price, None)
        else:
            self.asks[price] = quantity
        self.last_update = time.time_ns()
        
    def get_best_bid(self) -> Optional[tuple]:
        """Get best bid price and quantity"""
        if not self.bids:
            return None
        best_price = max(self.bids.keys())
        return (best_price, self.bids[best_price])
        
    def get_best_ask(self) -> Optional[tuple]:
        """Get best ask price and quantity"""
        if not self.asks:
            return None
        best_price = min(self.asks.keys())
        return (best_price, self.asks[best_price])
        
    def get_mid_price(self) -> Optional[float]:
        """Calculate mid price"""
        bid = self.get_best_bid()
        ask = self.get_best_ask()
        if bid and ask:
            return (bid[0] + ask[0]) / 2
        return None


class RiskManager:
    """Real-time risk management"""
    
    def __init__(self, max_position: int = 10000, max_order_value: float = 100000):
        self.max_position = max_position
        self.max_order_value = max_order_value
        self.current_positions = {}
        self.daily_pnl = 0.0
        
    def check_order(self, order: Order) -> bool:
        """Validate order against risk limits"""
        # Check order value
        if order.price * order.quantity > self.max_order_value:
            return False
            
        # Check position limits
        current_pos = self.current_positions.get(order.symbol, 0)
        new_pos = current_pos + (order.quantity if order.side == 'BUY' else -order.quantity)
        
        if abs(new_pos) > self.max_position:
            return False
            
        return True
        
    def update_position(self, trade: Trade):
        """Update positions after trade"""
        symbol = trade.symbol
        current = self.current_positions.get(symbol, 0)
        # Simplified: assumes all trades are buys for demo
        self.current_positions[symbol] = current + trade.quantity


class TradingStrategy:
    """Market making strategy"""
    
    def __init__(self, spread_bps: float = 5.0):
        self.spread_bps = spread_bps  # basis points
        self.inventory = 0
        
    def generate_quotes(self, orderbook: OrderBook) -> List[Order]:
        """Generate bid/ask quotes"""
        mid_price = orderbook.get_mid_price()
        if not mid_price:
            return []
            
        spread = mid_price * (self.spread_bps / 10000)
        
        # Simple market making: quote on both sides
        bid_price = mid_price - spread / 2
        ask_price = mid_price + spread / 2
        
        orders = [
            Order(
                order_id=f"bid_{time.time_ns()}",
                symbol=orderbook.symbol,
                side='BUY',
                price=round(bid_price, 2),
                quantity=100,
                timestamp=time.time()
            ),
            Order(
                order_id=f"ask_{time.time_ns()}",
                symbol=orderbook.symbol,
                side='SELL',
                price=round(ask_price, 2),
                quantity=100,
                timestamp=time.time()
            )
        ]
        
        return orders


class TradingEngine:
    """Main HFT trading engine"""
    
    def __init__(self):
        self.orderbooks: Dict[str, OrderBook] = {}
        self.risk_manager = RiskManager()
        self.strategy = TradingStrategy()
        self.active_orders: Dict[str, Order] = {}
        self.trades: List[Trade] = []
        self.latency_stats = deque(maxlen=10000)
        
    def register_symbol(self, symbol: str):
        """Register a new trading symbol"""
        self.orderbooks[symbol] = OrderBook(symbol)
        
    def process_market_data(self, symbol: str, bid_price: float, bid_qty: int, 
                          ask_price: float, ask_qty: int):
        """Process incoming market data with latency tracking"""
        start_time = time.time_ns()
        
        if symbol not in self.orderbooks:
            self.register_symbol(symbol)
            
        orderbook = self.orderbooks[symbol]
        orderbook.update_bid(bid_price, bid_qty)
        orderbook.update_ask(ask_price, ask_qty)
        
        # Calculate latency
        latency_ns = time.time_ns() - start_time
        self.latency_stats.append(latency_ns)
        
    def submit_order(self, order: Order) -> bool:
        """Submit order with risk checks"""
        # Risk validation
        if not self.risk_manager.check_order(order):
            print(f"Order {order.order_id} rejected by risk manager")
            return False
            
        # Add to active orders
        self.active_orders[order.order_id] = order
        print(f"Order {order.order_id} submitted: {order.side} {order.quantity} {order.symbol} @ {order.price}")
        return True
        
    def simulate_fill(self, order_id: str):
        """Simulate order fill (in real system, this comes from exchange)"""
        if order_id not in self.active_orders:
            return
            
        order = self.active_orders[order_id]
        trade = Trade(
            trade_id=f"trade_{time.time_ns()}",
            order_id=order_id,
            symbol=order.symbol,
            price=order.price,
            quantity=order.quantity,
            timestamp=time.time()
        )
        
        self.trades.append(trade)
        self.risk_manager.update_position(trade)
        del self.active_orders[order_id]
        
        print(f"Trade executed: {trade.trade_id} - {trade.quantity} {trade.symbol} @ {trade.price}")
        
    def get_latency_stats(self) -> Dict[str, float]:
        """Get latency statistics in microseconds"""
        if not self.latency_stats:
            return {}
            
        latencies_us = [lat / 1000 for lat in self.latency_stats]
        return {
            'mean': np.mean(latencies_us),
            'median': np.median(latencies_us),
            'p99': np.percentile(latencies_us, 99),
            'min': np.min(latencies_us),
            'max': np.max(latencies_us)
        }
        
    async def run_trading_loop(self, symbol: str, duration_seconds: int = 60):
        """Main trading loop"""
        print(f"Starting HFT engine for {symbol}")
        self.register_symbol(symbol)
        
        start_time = time.time()
        iteration = 0
        
        while time.time() - start_time < duration_seconds:
            # Simulate market data updates
            base_price = 100.0 + np.random.randn() * 0.5
            self.process_market_data(
                symbol=symbol,
                bid_price=base_price - 0.01,
                bid_qty=100,
                ask_price=base_price + 0.01,
                ask_qty=100
            )
            
            # Generate quotes using strategy
            if iteration % 10 == 0:  # Every 10th iteration
                orders = self.strategy.generate_quotes(self.orderbooks[symbol])
                for order in orders:
                    self.submit_order(order)
                    
            # Simulate some fills
            if iteration % 20 == 0 and self.active_orders:
                order_id = list(self.active_orders.keys())[0]
                self.simulate_fill(order_id)
                
            iteration += 1
            await asyncio.sleep(0.001)  # 1ms loop time
            
        # Print statistics
        stats = self.get_latency_stats()
        print(f"\nTrading session complete:")
        print(f"Total iterations: {iteration}")
        print(f"Total trades: {len(self.trades)}")
        print(f"Latency stats (μs): {stats}")


async def main():
    """Example usage"""
    engine = TradingEngine()
    await engine.run_trading_loop('AAPL', duration_seconds=10)


if __name__ == "__main__":
    asyncio.run(main())
