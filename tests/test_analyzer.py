from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def test_analyzer_returns_alert_verdict():
    mock_llm = MagicMock()
    mock_llm.invoke.return_value.content = (
        "Hitachi Energy surged on strong order inflow. Move appears fundamental. VERDICT: ALERT"
    )

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        news={"POWERINDIA.NS": ["Hitachi wins large grid order"]},
    )

    with patch("agents.analyzer.ChatGroq", return_value=mock_llm):
        from agents.analyzer import analyzer_node
        result = analyzer_node(state)

    assert "POWERINDIA.NS" in result["analysis"]
    assert "VERDICT: ALERT" in result["analysis"]["POWERINDIA.NS"]


def test_analyzer_skips_symbols_below_threshold():
    mock_llm = MagicMock()

    state = make_state(
        prices={"INDIGO.NS": {"price": 4210.0, "prev_price": 4200.0, "pct_change": 0.2, "name": "IndiGo"}},
        news={},
    )

    with patch("agents.analyzer.ChatGroq", return_value=mock_llm):
        from agents.analyzer import analyzer_node
        result = analyzer_node(state)

    mock_llm.invoke.assert_not_called()
    assert result["analysis"] == {}


def test_analyzer_falls_back_on_groq_error():
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = Exception("rate limit")

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        news={},
    )

    with patch("agents.analyzer.ChatGroq", return_value=mock_llm):
        from agents.analyzer import analyzer_node
        result = analyzer_node(state)

    assert "VERDICT: ALERT" in result["analysis"]["POWERINDIA.NS"]
