import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from backtest_strategy import StrategyBase  # noqa: E402


class MockBroker:
    def __init__(self):
        self.buys = []
        self.sells = []

    def can_buy(self, portfolio, symbol, quantity, price, limit_up):
        return True, "ok"

    def execute_buy(self, portfolio, symbol, quantity, price, volume, date):
        self.buys.append((symbol, quantity, price, volume, date))
        return True

    def can_sell(self, portfolio, symbol, quantity, price, limit_down):
        return True, "ok"

    def execute_sell(self, portfolio, symbol, quantity, price, volume, date):
        self.sells.append((symbol, quantity, price, volume, date))
        return True


class MockPortfolio:
    cash = 100000

    def __init__(self, available):
        self.available = available

    def get_position(self, symbol):
        return SimpleNamespace(available=self.available)


def make_context(available=100):
    return SimpleNamespace(
        symbol="600519",
        broker=MockBroker(),
        portfolio=MockPortfolio(available=available),
    )


def make_slice():
    return SimpleNamespace(close=100.0, high=101.0, low=99.0, volume=10000, date="2026-06-04")


def test_buy_signal_helper_does_not_raise_attribute_error():
    strategy = StrategyBase()
    context = make_context()

    assert strategy.buy(context, make_slice(), 100) is True
    assert context.broker.buys[0][1] == 100


def test_sell_signal_helper_does_not_raise_attribute_error():
    strategy = StrategyBase()
    context = make_context()

    assert strategy.sell(context, make_slice(), 100) is True
    assert context.broker.sells[0][1] == 100


def test_sell_all_passes_slice_to_sell():
    strategy = StrategyBase()
    context = make_context(available=200)

    assert strategy.sell_all(context, make_slice()) is True
    assert context.broker.sells[0][1] == 200


def test_sell_all_without_position_returns_false():
    strategy = StrategyBase()
    context = make_context(available=0)

    assert strategy.sell_all(context, make_slice()) is False
