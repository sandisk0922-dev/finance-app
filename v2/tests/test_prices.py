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
    x.calls, x.snap = [], R(200, {"snapshot": {"price": 120.0, "time_milliseconds": 1798225200000}})

    def get(url, params=None, headers=None, timeout=None, allow_redirects=True):
        assert headers["X-API-KEY"] == KEY and not allow_redirects
        x.calls.append((url, params))
        return x.snap(params) if callable(x.snap) else x.snap
    monkeypatch.setattr(D.requests, "get", get)
    yield x
    D.st.cache_data.clear()


def past(*rows):
    return pd.Series([c for _, c in rows], index=pd.to_datetime([t for t, _ in rows]))


def test_now_from_fd_past_from_yahoo_and_cache(fd, monkeypatch):
    monkeypatch.setattr(D, "_yahoo_chart", lambda *a: (past(("2024-05-31", 109.6), ("2099-01-01", 1.0)), [("2024-06-10", 10.0)]))
    s, sp, src = D.prices("NVDA")
    assert src == "Financial Datasets" and list(s) == [109.6, 120.0] and sp == [("2024-06-10", 10.0)]
    D.prices("NVDA")
    assert len(fd.calls) == 1  # 한 번만 물어요. 두 번째는 돈을 쓰지 않아요


def test_failures_are_not_replaced(fd):
    for code, word in ((402, "잔액"), (401, "키가 틀렸"), (404, "없는 종목"), (500, "500")):
        fd.snap = R(code)
        with pytest.raises(D.PriceError) as e:
            D.prices("V")
        assert word in str(e.value) and KEY not in str(e.value)
    fd.snap = R(200, {"snapshot": {}})
    with pytest.raises(D.PriceError):
        D.prices("V")


def test_past_failure_keeps_price(fd):
    s, _, _ = D.prices("V")  # 가짜 Yahoo는 지난 가격을 주지 않아요
    assert list(s) == [120.0]


def test_class_shares(fd):
    good = fd.snap
    fd.snap = lambda p: good if p["ticker"] == "BRK.B" else R(404)
    assert D.prices("BRK-B")[0].iloc[-1] == 120.0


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
