# -*- coding: utf-8 -*-
"""내 계좌 흐름 시험: 처음 설정 → 돈 넣기 → 구매 목록에서 산 것 적기 → 취소 → 팔기 (인터넷 없이 화면을 그대로 돌려요)"""
import json
import os
import sys

import pandas as pd
import pytest

V2 = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, V2)
import data as D  # noqa: E402
import engine as E  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

RATE = 1400.0
WAIT = {"V": {"name": "VISA INC.", "date": "2026-12-28", "score": 9, "iv": 400.0, "buy": 300.0}}


@pytest.fixture
def run(monkeypatch):
    D.st.cache_data.clear()
    monkeypatch.setenv("FINAPP_NO_STORE", "1")
    monkeypatch.setattr(D, "usd_krw", lambda day=None: (RATE, "시험", "2026-12-28"))
    monkeypatch.setattr(D, "usd_krw_month", lambda day=None: [])
    monkeypatch.setattr(D, "prices", lambda t, m="US": (pd.Series([250.0], index=pd.to_datetime(["2026-12-24"])), [], "시험"))
    monkeypatch.setattr(D, "_us_row", lambda t: {"ticker": t, "name": "VISA INC.", "cik": 1} if t == "V" else None)

    def start(page, **book):
        monkeypatch.setenv("FINAPP_BOOK", json.dumps({"v": 1, "ans": {}, "list": WAIT, "hold": [], "cash_usd": 0.0, "cash_krw": 0.0, "log": [], **book}))
        a = AppTest.from_file(os.path.join(V2, "app.py"), default_timeout=30)
        a.session_state["now_page"] = page
        return a.run()
    return start


def click(a, label):
    next(b for b in a.button if b.label == label).click()
    a.run()
    assert not a.exception
    return a


def num(a, label, v):
    next(x for x in a.number_input if x.label == label).set_value(v)


def book(a):
    return a.session_state["book"]


def test_pay():
    assert E.pay(100, 0, 60) == (40, 0)
    assert E.pay(100, 140000, 150, 1400) == (0.0, 70000)
    assert E.pay(100, 0, 150, 1400) is None and E.pay(100, 1e9, 150, None) is None


def test_new_account(run):
    a = run("내 계좌")
    num(a, "달러", 5000.0)
    a.run()
    num(a, "주 수 (0이면 지우기)", 4.0)
    num(a, "산 가격 (1주, 미국은 달러·한국은 원)", 200.0)
    next(x for x in a.text_input if x.label.startswith("미국은 티커")).set_value("v")
    click(a, "이 주식 저장")
    click(a, "이대로 시작하기")
    b = book(a)
    assert (b["cash_usd"], b["cash_krw"]) == (4200.0, 0) and b["base"]["usd"] == 5000.0 and b["hold"][0]["shares"] == 4
    num(a, "금액", 700000.0)  # 새로 넣은 돈만 적기
    click(a, "더하기")
    assert book(a)["cash_krw"] == 700000 and book(a)["base"]["usd"] == 5000.0
    assert any("$5,000.00 + 700,000원" in m.value for m in a.markdown)
    click(a, "맨 위 기록 취소하기")
    assert book(a)["cash_krw"] == 0 and book(a)["dep"] == []


def test_old_record_keeps_its_cash(run):
    """예전에 적어 둔 현금과 주식은 '이대로 시작하기'만 누르면 그대로예요"""
    old = {"ticker": "V", "market": "US", "name": "VISA INC.", "shares": 3, "cost": 210.5, "group": "", "broken": False, "iv": None}
    a = click(run("내 계좌", hold=[old], cash_usd=1234.56, cash_krw=500000), "이대로 시작하기")
    b = book(a)
    assert (b["cash_usd"], b["cash_krw"]) == (1234.56, 500000) and b["hold"] == [old]


def test_buy_from_list_then_undo(run):
    a = run("구매 목록", base={"date": "2026-12-01", "usd": 500.0, "krw": 1400000.0}, cash_usd=500.0, cash_krw=1400000.0)
    click(a, "샀어요")
    num(a, "산 주 수", 3.0)
    click(a, "내 계좌에 넣기")  # 250달러 3주 = 750달러 → 달러 500 + 원 35만
    b = book(a)
    assert (b["cash_usd"], b["cash_krw"]) == (0.0, 1050000) and b["hold"][0]["shares"] == 3 and b["hold"][0]["cost"] == 250.0
    assert b["log"][0]["flags"] == [] and any("3주를 산 것" in s.value for s in a.success)
    a.session_state["now_page"] = "기록"
    click(a.run(), "맨 위 기록 취소하기")
    assert (book(a)["cash_usd"], book(a)["cash_krw"]) == (500.0, 1400000) and book(a)["hold"] == [] and book(a)["log"] == []


def test_too_expensive_and_not_enough(run):
    a = click(run("구매 목록", base={"date": "2026-12-01", "usd": 100.0, "krw": 0.0}, cash_usd=100.0), "샀어요")
    click(a, "내 계좌에 넣기")
    assert "뿐이에요" in a.error[0].value and book(a)["hold"] == [] and book(a)["cash_usd"] == 100.0
    num(a, "1주 가격 (달러)", 320.0)
    click(a, "내 계좌에 넣기")
    assert "비싸게" in a.error[0].value
    a = click(run("구매 목록"), "샀어요")
    click(a, "내 계좌에 넣기")
    assert "처음 설정" in a.error[0].value


def test_sell_adds_cash(run):
    have = {"ticker": "V", "market": "US", "name": "VISA INC.", "shares": 3, "cost": 200.0, "group": "", "broken": False, "iv": None}
    a = click(run("내 계좌", base={"date": "2026-12-01", "usd": 600.0, "krw": 0.0}, hold=[have]), "판 것 적기")
    next(x for x in a.pills if "뉴스" in x.label).set_value("아니요")
    next(x for x in a.text_input if x.label == "미국 티커").set_value("V")
    next(x for x in a.text_input if x.label == "이유 한 줄").set_value("내재가치에 닿아서")
    num(a, "주 수", 3.0)
    num(a, "1주 가격 (달러)", 410.0)
    assert a.radio[0].value == "매도"
    click(a, "기록하기")
    assert book(a)["hold"] == [] and book(a)["cash_usd"] == 1230.0
    click(a, "맨 위 기록 취소하기")
    assert book(a)["hold"] == [have] and book(a)["cash_usd"] == 0.0


def test_whole_number_cash_opens(run):
    """소수점 없이 저장된 현금(0, 500)도 열려야 해요"""
    assert not run("내 계좌", cash_usd=0, cash_krw=0).exception and not run("내 계좌", cash_usd=500).exception
    assert not run("내 계좌", cash_usd=500, base={"date": "2026-12-01", "usd": 500, "krw": 0}).exception


def test_reset_asks_first_and_can_be_undone(run):
    have = {"ticker": "V", "market": "US", "name": "VISA INC.", "shares": 3, "cost": 200.0, "group": "", "broken": False, "iv": None}
    log = [{"date": "2026-12-02", "side": "매수", "ticker": "V", "n": 3, "price": 200.0, "why": "싸서 샀어요", "flags": []}]
    dep = [{"date": "2026-12-02", "usd": 0.0, "krw": 5000.0}]
    a = run("내 계좌", base={"date": "2026-12-01", "usd": 900.0, "krw": 0.0}, dep=dep, hold=[have], cash_usd=300.0, cash_krw=5000.0, log=log,
            ans={"V": {"sentence": "카드 결제망"}})
    before = json.loads(json.dumps(book(a)))
    click(a, "계좌 리셋")
    assert book(a) == before  # 한 번 누른 것으로는 지워지지 않아요
    click(a, "취소")
    assert book(a) == before
    click(click(a, "계좌 리셋"), "네, 계좌를 지울게요")
    b = book(a)
    assert (b["base"], b["dep"], b["hold"], b["cash_usd"], b["cash_krw"], b["log"]) == ({}, [], [], 0.0, 0.0, [])
    assert b["list"] == before["list"] and b["ans"] == before["ans"]
    assert next(x for x in a.number_input if x.label == "달러").value == 0
    click(a, "방금 지운 계좌 되돌리기")
    assert book(a) == before
