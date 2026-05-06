import pytest
from pathlib import Path


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    import core.database as db_module
    monkeypatch.setattr(db_module, "DB_PATH", tmp_path / "test.db")
    db_module.init_db()
    db_module.init_tracked_stocks(["POWERINDIA.NS", "INDIGO.NS"])
    return db_module


def test_save_and_get_alert(tmp_db):
    tmp_db.save_alert(
        symbol="POWERINDIA.NS",
        name="Hitachi Energy",
        price=8420.0,
        prev_price=8320.0,
        pct_change=1.2,
        analysis="Strong upward move. VERDICT: ALERT",
    )
    alerts = tmp_db.get_recent_alerts(limit=10)
    assert len(alerts) == 1
    assert alerts[0]["symbol"] == "POWERINDIA.NS"
    assert alerts[0]["price"] == 8420.0


def test_upsert_and_get_prices(tmp_db):
    tmp_db.upsert_price(
        symbol="INDIGO.NS",
        price=4210.0,
        prev_price=4190.0,
        open_price=4200.0,
        alert_count=0,
    )
    prices = tmp_db.get_all_prices()
    assert "INDIGO.NS" in prices
    assert prices["INDIGO.NS"]["price"] == 4210.0


def test_upsert_preserves_open_price(tmp_db):
    tmp_db.upsert_price(symbol="NBCC.NS", price=148.0, prev_price=None, open_price=145.0, alert_count=0)
    tmp_db.upsert_price(symbol="NBCC.NS", price=150.0, prev_price=148.0, open_price=999.0, alert_count=1)
    prices = tmp_db.get_all_prices()
    assert prices["NBCC.NS"]["open_price"] == 145.0


def test_reset_daily_stats(tmp_db):
    tmp_db.upsert_price(symbol="GMRINFRA.NS", price=92.0, prev_price=None, open_price=90.0, alert_count=3)
    tmp_db.reset_daily_stats()
    prices = tmp_db.get_all_prices()
    assert prices["GMRINFRA.NS"]["open_price"] is None
    assert prices["GMRINFRA.NS"]["alert_count"] == 0


def test_tracked_stocks_seed_and_add_remove(tmp_db):
    stocks = tmp_db.get_tracked_stocks()
    assert "POWERINDIA.NS" in stocks
    assert "INDIGO.NS" in stocks

    tmp_db.add_tracked_stock("SBIN.NS")
    assert "SBIN.NS" in tmp_db.get_tracked_stocks()

    removed = tmp_db.remove_tracked_stock("SBIN.NS")
    assert removed is True
    assert "SBIN.NS" not in tmp_db.get_tracked_stocks()


def test_remove_nonexistent_stock_returns_false(tmp_db):
    assert tmp_db.remove_tracked_stock("NOTREAL.NS") is False


def test_init_tracked_stocks_does_not_overwrite_on_restart(tmp_db):
    tmp_db.add_tracked_stock("SBIN.NS")
    tmp_db.init_tracked_stocks(["POWERINDIA.NS"])  # re-init with different seed
    stocks = tmp_db.get_tracked_stocks()
    assert "SBIN.NS" in stocks  # user-added stock preserved
