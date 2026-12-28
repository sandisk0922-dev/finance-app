# -*- coding: utf-8 -*-
"""주가 받기 시험 (인터넷 없이, 공식 문서에 적힌 응답 모양을 흉내 내요)"""
import datetime as dt
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import data as D  # noqa: E402

KEY = "secret-test-key"
U = dt.timezone.utc


class R:
    def __init__(self, code, body=None):
        self.status_code, self.body = code, body

    def json(self):
        return self.body


@pytest.fixture
def fd(monkeypatch):
    """가짜 서버. calls에 물어본 주소가 쌓여요."""
    D.st.cache_data.clear()
    monkeypatch.setenv("FINANCIAL_DATASETS_API_KEY", KEY)
    monkeypatch.setattr(D, "TEST_DIR", None)
    monkeypatch.setattr(D, "price_slot", lambda now=None: "s1")
    monkeypatch.setattr(D, "_yahoo_chart", lambda *a: (None, [("2024-06-10", 10.0)]))
    x = type("F", (), {})()
    x.calls, x.snap, x.months = [], R(200, {"snapshot": {"price": 120.0, "time_milliseconds": 1798225200000}}), {}

    def get(url, params=None, headers=None, timeout=None, allow_redirects=True):
        assert headers["X-API-KEY"] == KEY and not allow_redirects
        x.calls.append((url, params))
        if "snapshot" in url:
            return x.snap(params) if callable(x.snap) else x.snap
        return x.months.get("p2" if "cursor" in url else "p1", R(200, {"prices": []}))
    monkeypatch.setattr(D.requests, "get", get)
    yield x
    D.st.cache_data.clear()


def bars(rows):
    return [{"time": t, "close": c} for t, c in rows]


def test_price_and_history_and_cache(fd):
    fd.months = {"p1": R(200, {"prices": bars([("2024-04-01", 860.0), ("2024-05-01", 1090.0)]), "next_page_url": D.FD_HOST + "/prices?cursor=a"}),
                 "p2": R(200, {"prices": bars([("2024-06-03", 123.0), ("2024-07-01", 117.0)])})}
    s, sp, src = D.prices("NVDA")
    assert src == "Financial Datasets" and s.iloc[-1] == 120.0 and sp == [("2024-06-10", 10.0)]
    assert s[pd.Timestamp("2024-05-31")] == pytest.approx(109.0)  # 분할 전 가격을 지금 기준으로
    assert s[pd.Timestamp("2024-06-28")] == 123.0                 # 결산일이 월말이 아니어도 가장 가까운 월말
    n = len(fd.calls)
    D.prices("NVDA")
    assert n == 3 and len(fd.calls) == n  # 두 번째는 돈을 쓰지 않아요


def test_adjusted_history_is_left_alone():
    s = pd.Series({dt.date(2024, 5, 31): 109.0, dt.date(2024, 6, 30): 123.0})
    assert D.unsplit(s, [("2024-06-10", 10.0)]).equals(s)


def test_failures_are_not_replaced(fd):
    for code, word in ((402, "잔액"), (401, "키가 틀렸"), (404, "없는 종목"), (500, "500")):
        fd.snap = R(code)
        with pytest.raises(D.PriceError) as e:
            D.prices("V")
        assert word in str(e.value) and KEY not in str(e.value)
    fd.snap = R(200, {"snapshot": {}})
    with pytest.raises(D.PriceError):
        D.prices("V")


def test_history_failure_keeps_price(fd):
    fd.months = {"p1": R(402)}
    s, _, _ = D.prices("V")
    assert list(s) == [120.0]


def test_class_shares_and_foreign_next_page(fd):
    good = fd.snap
    fd.snap = lambda p: good if p["ticker"] == "BRK.B" else R(404)
    fd.months = {"p1": R(200, {"prices": bars([("2026-10-01", 9.0)]), "next_page_url": "https://evil.example/x"})}
    s, _, _ = D.prices("BRK-B")
    assert s.iloc[-1] == 120.0 and not any("evil" in u for u, _ in fd.calls)  # 키를 다른 곳에 보내지 않아요


def test_no_key_and_korea_use_old_sources(fd, monkeypatch):
    day = pd.Series([70000.0], index=[pd.Timestamp("2026-12-28")])
    monkeypatch.setattr(D, "_naver", lambda c: day)
    assert D.prices("005930", "KR")[2] == "네이버"
    monkeypatch.delenv("FINANCIAL_DATASETS_API_KEY")
    monkeypatch.setattr(D, "_yahoo_chart", lambda *a: (day, []))
    assert D.prices("V")[2] == "Yahoo" and not fd.calls


def test_price_slot():
    f = lambda *a: D.price_slot(dt.datetime(*a, tzinfo=U))  # noqa: E731
    assert f(2026, 12, 28, 15, 0) != f(2026, 12, 28, 15, 31)              # 장중에는 30분마다
    assert f(2026, 12, 26, 3, 0) == f(2026, 12, 28, 13, 0) == "2026-12-25 마감"  # 주말 내내 한 번
    assert f(2026, 12, 28, 22, 0) == f(2026, 12, 29, 13, 0) == "2026-12-28 마감"
