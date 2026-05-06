from unittest.mock import patch
from tests.conftest import make_state


def cmd_state(text: str, **kwargs):
    return make_state(command=text, command_chat_id="123", triggered_by="command", **kwargs)


def test_help_command_lists_all_commands():
    from agents.command import command_node
    result = command_node(cmd_state("/help"))
    assert "/status" in result["response"]
    assert "/summary" in result["response"]
    assert "/check" in result["response"]


def test_status_command_returns_prices():
    state = cmd_state("/status", prices={
        "POWERINDIA.NS": {"price": 8420.0, "pct_change": 1.2, "name": "Hitachi Energy", "prev_price": 8320.0}
    })
    from agents.command import command_node
    result = command_node(state)
    assert "Hitachi Energy" in result["response"]
    assert "8,420" in result["response"]


def test_add_command_writes_to_db_and_confirms():
    from agents.command import command_node
    with patch("agents.command.add_tracked_stock") as mock_add:
        result = command_node(cmd_state("/add SBIN.NS"))
    mock_add.assert_called_once_with("SBIN.NS")
    assert "SBIN.NS" in result["response"]
    assert "✅" in result["response"]


def test_remove_command_writes_to_db_and_confirms():
    from agents.command import command_node
    with patch("agents.command.remove_tracked_stock", return_value=True) as mock_remove:
        result = command_node(cmd_state("/remove INDIGO.NS"))
    mock_remove.assert_called_once_with("INDIGO.NS")
    assert "INDIGO.NS" in result["response"]
    assert "✅" in result["response"]


def test_remove_command_warns_when_symbol_not_tracked():
    from agents.command import command_node
    with patch("agents.command.remove_tracked_stock", return_value=False):
        result = command_node(cmd_state("/remove UNKNOWN.NS"))
    assert "UNKNOWN.NS" in result["response"]
    assert "⚠️" in result["response"]


def test_unknown_command_returns_help_hint():
    from agents.command import command_node
    result = command_node(cmd_state("/unknown"))
    assert "/help" in result["response"]


def test_check_command_returns_response():
    from agents.command import command_node
    result = command_node(cmd_state("/check"))
    assert "check" in result["response"].lower() or "trigger" in result["response"].lower()
