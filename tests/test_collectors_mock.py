from astock_pipeline.collectors import tencent_quote


class MockResponse:
    content = 'v_sh600519="1~贵州茅台~600519~1688.00~1680.00~1681.00";'.encode("gbk")

    def raise_for_status(self):
        return None


def test_tencent_quote_schema_with_mock_response(monkeypatch):
    def fake_get(url, timeout):
        assert "sh600519" in url
        assert timeout == 10
        return MockResponse()

    monkeypatch.setattr(tencent_quote.requests, "get", fake_get)

    result = tencent_quote.collect("600519", "贵州茅台")

    assert result.meta.status == "success"
    assert result.data["last_price"] == 1688.0
    assert result.data["name"] == "贵州茅台"
