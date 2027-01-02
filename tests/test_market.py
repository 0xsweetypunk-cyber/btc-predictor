import json
from unittest import mock

from src import market


def test_binance_menyaring_stablecoin():
    day = [{"symbol": s, "count": 5} for s in ("BTCUSDT", "USDCUSDT", "ETHBTC")]
    roll = [{"symbol": "BTCUSDT", "count": 5, "priceChangePercent": "1.5"}]
    with mock.patch.object(market, "get", side_effect=[day, roll]) as get:
        assert market.binance_changes("1h") == {"BTC": 1.5}
    assert json.loads(get.call_args.kwargs["symbols"]) == ["BTCUSDT"]


def test_laporan_memisahkan_naik_dan_turun():
    text = market.build_report("1h", {"BTC": 1.0, "ETH": -2.0}, "uji", [])
    assert "Naik 1 (50%), turun 1 (50%)" in text
    assert "CAMPURAN" in text
