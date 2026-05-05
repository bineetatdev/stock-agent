from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def test_alert_agent_sends_telegram_for_alert_verdict():
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        news={"POWERINDIA.NS": ["Hitachi wins large grid order"]},
        analysis={"POWERINDIA.NS": "Strong move on fundamentals. VERDICT: ALERT"},
    )

    with patch("agents.alert.requests.post", return_value=mock_resp) as mock_post, \
         patch("agents.alert.save_alert") as mock_save:
        from agents.alert import alert_node
        result = alert_node(state)

    mock_post.assert_called_once()
    mock_save.assert_called_once()
    assert "POWERINDIA.NS" in result["alerts_sent"]


def test_alert_agent_skips_ignore_verdict():
    state = make_state(
        prices={"INDIGO.NS": {"price": 4210.0, "prev_price": 4190.0, "pct_change": 1.1, "name": "IndiGo"}},
        analysis={"INDIGO.NS": "Minor fluctuation, likely noise. VERDICT: IGNORE"},
    )

    with patch("agents.alert.requests.post") as mock_post:
        from agents.alert import alert_node
        result = alert_node(state)

    mock_post.assert_not_called()
    assert result["alerts_sent"] == []


def test_alert_message_contains_stock_name_and_price():
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        analysis={"POWERINDIA.NS": "Strong move. VERDICT: ALERT"},
    )

    with patch("agents.alert.requests.post", return_value=mock_resp) as mock_post, \
         patch("agents.alert.save_alert"):
        from agents.alert import alert_node
        alert_node(state)

    message_text = mock_post.call_args.kwargs["data"]["text"]
    assert "Hitachi Energy" in message_text
    assert "8,420" in message_text
