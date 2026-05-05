from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def test_news_agent_fetches_headlines_for_significant_movers():
    mock_ticker = MagicMock()
    mock_ticker.news = [
        {"content": {"title": "Hitachi wins large grid order"}},
        {"content": {"title": "Power sector outlook positive"}},
    ]

    state = make_state(prices={
        "POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}
    })

    with patch("agents.news.yf.Ticker", return_value=mock_ticker):
        from agents.news import news_node
        result = news_node(state)

    assert "POWERINDIA.NS" in result["news"]
    assert "Hitachi wins large grid order" in result["news"]["POWERINDIA.NS"]


def test_news_agent_skips_small_movers():
    state = make_state(prices={
        "INDIGO.NS": {"price": 4210.0, "prev_price": 4200.0, "pct_change": 0.2, "name": "IndiGo"}
    })

    from agents.news import news_node
    result = news_node(state)

    assert "INDIGO.NS" not in result["news"]


def test_news_agent_handles_missing_title_field():
    mock_ticker = MagicMock()
    mock_ticker.news = [{"no_content_key": {}}]

    state = make_state(prices={
        "POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.5, "name": "Hitachi Energy"}
    })

    with patch("agents.news.yf.Ticker", return_value=mock_ticker):
        from agents.news import news_node
        result = news_node(state)

    assert result["news"].get("POWERINDIA.NS", []) == []
