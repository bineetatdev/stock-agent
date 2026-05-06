import pandas as pd
from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def _mock_ticker(price: float) -> MagicMock:
    mock = MagicMock()
    mock.history.return_value = pd.DataFrame({"Close": [price]})
    return mock


def test_fetcher_populates_prices():
    with patch("agents.fetcher.yf.Ticker", return_value=_mock_ticker(8420.0)):
        from agents.fetcher import fetcher_node
        result = fetcher_node(make_state())

    assert "POWERINDIA.NS" in result["prices"]
    assert result["prices"]["POWERINDIA.NS"]["price"] == 8420.0


def test_fetcher_calculates_pct_change():
    state = make_state(prices={
        "POWERINDIA.NS": {"price": 8320.0, "prev_price": None, "pct_change": 0.0, "name": "Hitachi Energy"}
    })

    with patch("agents.fetcher.yf.Ticker", return_value=_mock_ticker(8420.0)):
        from agents.fetcher import fetcher_node
        result = fetcher_node(state)

    pct = result["prices"]["POWERINDIA.NS"]["pct_change"]
    assert abs(pct - 1.2) < 0.01


def test_fetcher_handles_yfinance_error():
    with patch("agents.fetcher.yf.Ticker", side_effect=Exception("network error")):
        from agents.fetcher import fetcher_node
        result = fetcher_node(make_state())

    assert result["prices"] == {}


def test_fetcher_falls_back_to_fast_info_when_history_empty():
    mock = MagicMock()
    mock.history.return_value = pd.DataFrame()  # empty — triggers fallback
    mock.fast_info.last_price = 8420.0

    with patch("agents.fetcher.yf.Ticker", return_value=mock):
        from agents.fetcher import fetcher_node
        result = fetcher_node(make_state())

    assert result["prices"]["POWERINDIA.NS"]["price"] == 8420.0
