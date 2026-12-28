import pytest

from wallex_bot.app import app
from wallex_bot import wallex_client


@pytest.mark.parametrize("endpoint", [
    "analyze", "patterns", "forecast", "lines", "price-action", "advice", "analyze-news",
])
def test_ten_second_requests_fail_before_network_with_specific_message(monkeypatch, endpoint):
    def fail(*args, **kwargs):
        raise AssertionError("No network request for unsupported timeframe")
    monkeypatch.setattr(wallex_client.requests, "get", fail)
    response = app.test_client().get(f"/api/v1/{endpoint}?symbol=BTCUSDT&resolution=10")
    assert response.status_code == 400
    assert "والکس کندل ۱۰ ثانیه ارائه نمی‌کند" in response.get_json()["error"]
