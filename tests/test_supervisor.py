from unittest.mock import patch, MagicMock


def _node(return_val: dict):
    mock = MagicMock(side_effect=lambda state: return_val)
    return mock


def test_scheduled_run_routes_through_full_pipeline():
    with patch("agents.supervisor.fetcher_node", _node({"prices": {"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}}})), \
         patch("agents.supervisor.news_node", _node({"news": {"POWERINDIA.NS": ["Grid order win"]}})), \
         patch("agents.supervisor.analyzer_node", _node({"analysis": {"POWERINDIA.NS": "Strong move. VERDICT: ALERT"}})), \
         patch("agents.supervisor.alert_node", _node({"alerts_sent": ["POWERINDIA.NS"]})):
        from agents.supervisor import run_scheduled_check
        result = run_scheduled_check(stocks=["POWERINDIA.NS"], prev_prices={})

    assert result["alerts_sent"] == ["POWERINDIA.NS"]


def test_scheduled_run_stops_after_fetcher_when_no_significant_move():
    with patch("agents.supervisor.fetcher_node", _node({"prices": {"INDIGO.NS": {"price": 4210.0, "prev_price": 4200.0, "pct_change": 0.2, "name": "IndiGo"}}})), \
         patch("agents.supervisor.news_node", _node({"news": {}})) as mock_news, \
         patch("agents.supervisor.alert_node", _node({"alerts_sent": []})) as mock_alert:
        from agents.supervisor import run_scheduled_check
        result = run_scheduled_check(stocks=["INDIGO.NS"], prev_prices={})

    mock_news.assert_not_called()
    mock_alert.assert_not_called()
    assert result["alerts_sent"] == []


def test_command_run_invokes_command_node():
    with patch("agents.supervisor.command_node", _node({"response": "Current prices: ..."})), \
         patch("agents.supervisor.get_tracked_stocks", return_value=["POWERINDIA.NS"]):
        from agents.supervisor import run_command
        result = run_command(command="/status", chat_id="123", current_prices={})

    assert result["response"] == "Current prices: ..."
