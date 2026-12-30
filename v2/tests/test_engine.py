# -*- coding: utf-8 -*-
"""원칙 PDF에 적힌 예시 숫자와 경계값이 그대로 나오는지 확인해요.  실행: python -m pytest v2/tests"""
import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import data as D  # noqa: E402
import engine as E  # noqa: E402


def row(y, **k):
    r = dict(end=dt.date(y, 12, 31), rev=100.0, gross=60.0, op=30.0, ni=20.0, ocf=28.0, capex=5.0, da=4.0, sbc=2.0, tax=5.0,
             pretax=25.0, shares=10.0, bs_equity=80.0, bs_debt=20.0, bs_liquid=10.0)
    r.update(k)
    r.setdefault("fcf", r["ocf"] - r["capex"] if r["capex"] is not None else None)
    return r


ROWS = [row(y) for y in range(2016, 2026)]
BS = dict(debt=20.0, debt_long=20.0, debt_short=0.0, liquid=10.0, ca=60.0, cl=30.0)


def test_pdf_dcf_examples():
    assert E.dcf(10, .08, .03, .10) == pytest.approx(181, abs=1)
    assert E.dcf(10, .08, .03, .09) == pytest.approx(212, abs=1)
    s = E.scenarios(10, .07, .10)
    assert [round(v) for v in s["values"]] == [136, 165, 201]
    assert s["weighted"] == pytest.approx(164, abs=1)


def test_pdf_center_examples():
    assert E.center(252, 184)[0] == pytest.approx(207, abs=1)
    assert E.center(252, 184, monopoly=True)[0] == 252
    assert E.center(110, 100)[0] == 110
    assert E.center(125, 100, explained=True)[0] == 125
    assert E.center(125, 100)[0] == pytest.approx(108.33, abs=.01)


def test_discount_and_margin():
    assert E.discount_rate(.0484) == pytest.approx(.0984)
    assert E.discount_rate(.03) == .09
    v = lambda s: E.value(10, .07, .10, s)  # noqa: E731
    for s, m in ((10, .2), (9, .25), (8, .25), (7, .3)):
        assert v(s)["buy"] == pytest.approx(v(s)["iv"] * (1 - m))
    assert v(6)["buy"] is None


def test_growth_cap_keeps_order():
    g = E.scenarios(10, .30, .10)["growth"]
    assert g == (.075, .15, .15)
    assert not E.value(10, -.01, .10, 9)["ok"] and not E.value(10, None, .10, 9)["ok"]


def test_growth_uses_three_year_ends():
    vals = [1.1 ** i for i in range(10)]
    assert E.growth10(vals) == pytest.approx(.10)
    assert E.growth10([-1] * 3 + [1] * 7) is None
    assert E.growth10(vals[:5] + [None] + vals[6:]) is None


def test_gates():
    assert E.gate_profit(ROWS)["state"] == "통과"
    assert E.gate_profit([row(y, ni=-1.0 if y < 2019 else 5.0) for y in range(2016, 2026)])["state"] == "탈락"
    assert E.gate_profit(ROWS[-4:])["state"] == "확인"
    def cash(**k):
        return E.gate_cash([row(y, **{"rev": 100.0 + y - 2016, **k}) for y in range(2016, 2026)])["state"]
    assert cash(ocf=21.0) == "통과"            # 80%
    assert cash(ocf=19.0) == "통과"            # 70%, 설비투자 ≥ 감가상각, 매출 증가
    assert cash(ocf=19.0, rev=100.0) == "탈락"  # 매출이 안 늘면
    assert cash(ocf=19.0, d_ar=3.0) == "확인"   # 외상에 돈이 묶이면
    assert cash(ocf=16.0) == "탈락"            # 55%
    assert cash(capex=None, fcf=None) == "확인"


def test_inflated_cash_is_normalized():
    rows = [row(y, capex=1.0, da=9.0, ocf=24.0) for y in range(2016, 2026)]
    g = E.gate_cash(rows)
    assert g["inflated"] and g["value"] == "75.0%"
    assert E.gate_cash(rows, normalize=False)["value"] == "115.0%"


def test_debt_scores():
    def f(kind="일반", last=ROWS[-1], **k):
        return E.score_debt({**BS, **k}, last, kind)["state"]
    assert f() == 3 and f(debt=5.0) == 3
    assert f(debt=70.0) == 2 and f(debt=100.0) == 1 and f(debt=120.0) == 0   # EBITDA 34
    assert f("재고·설비", debt_long=31.0) == 0 and f("재고·설비") == 3
    assert f(debt=None) == "확인"          # 빚을 못 찾으면 0으로 치지 않아요
    assert f(debt_long=None) == "확인"     # 단기 빚만 찾았을 때도요
    assert f(ca=20.0, ap=20.0) == 3 and f(ca=20.0) == "확인"
    assert E.score_debt({}, {}, "은행")["state"] == "확인" and E.score_debt({}, {}, "은행", cet1=13)["state"] == 3
    assert E.score_debt({}, {}, "손해보험", combined=100)["state"] == 2


def test_holders():
    def f(now, **k):
        rows = ROWS[:-1] + [row(2025, shares=now, **k)]
        return E.score_holders(rows, rows[-1])["state"]
    assert f(9.0) == 3 and f(10.05) == 2 and f(11.0) == 1 and f(11.0, sbc=6.0) == 0 and f(None) == "확인"


def test_moat():
    assert E.score_moat(ROWS, "일반")["state"] == 1
    assert E.score_moat([row(y, gross=None) for y in range(2016, 2026)], "일반", peer=.2)["state"] == "확인"
    up = [row(y, gross=45.0 + (y - 2016)) for y in range(2016, 2026)]
    t = E.moat_tests(up)
    assert t["a"] is False and t["a_mono"] is True and t["b"] is True
    down = [row(y, gross=60.0 - 2 * (y - 2016)) for y in range(2016, 2026)]
    assert E.moat_tests(down)["a_mono"] is False and E.score_moat(down, "일반")["state"] == 0


def test_verdict():
    g = {"①": E.item("통과", "", "")}
    s = lambda *p: {n: E.item(v, "", "", max=m) for n, v, m in zip("③④⑤해", p, (3, 3, 3, 1))}  # noqa: E731
    assert E.verdict(g, s(3, 2, 1, 1))["state"] == "합격"
    assert E.verdict(g, s(3, 3, 0, 1))["state"] == "탈락"   # PDF의 딜레마 예시
    assert E.verdict(g, s(3, 3, 3, 0))["state"] == "탈락"
    assert E.verdict(g, s(3, 3, 3, "확인"))["state"] == "확인"
    assert E.verdict(g, s(1, 1, "확인", 1))["state"] == "탈락"  # 다 받아도 6점


def test_portfolio_and_sell():
    h = [dict(ticker="A", market="US", group="카드", shares=3, price=100.0), dict(ticker="B", market="KR", group="카드", shares=4, price=100.0)]
    p = E.portfolio(h, 300.0)
    assert p["total"] == 1000 and len(p["alerts"]) == 4
    assert E.can_buy(1100, 0, 1000, 5400)[0] == 0 and E.can_buy(1100, 0, 5500, 5500)[0] == 1
    assert E.can_buy(100, 0, 300, 1000)[0] == 1
    assert not E.portfolio([dict(h[0], price=None)], 1)["ok"]
    assert E.sell_signal(99, 100, 4)[0] == "들고 있기" and E.sell_signal(100, 100, 4)[0] == "절반 팔기"
    assert E.sell_signal(100, 100, 1)[0] == "모두 팔기" and E.sell_signal(121, 100, 4)[0] == "모두 팔기"
    assert E.sell_signal(50, 100, 4, True)[0] == "모두 팔기"


def test_split_adjustment():
    """2020년에 4대1 분할: 옛 보고서의 주식 수가 지금 기준으로 고쳐져야 해요"""
    it = []
    for y in range(2015, 2024):
        for filed in (y + 1, y + 2, y + 3):  # 10-K에는 3년 치가 실려요
            it.append(dict(start=f"{y}-01-01", end=f"{y}-12-31", filed=f"{filed}-02-10", form="10-K",
                           val=100.0 * (4 if filed >= 2021 else 1)))
    facts = {"facts": {"us-gaap": {D.SHARE_TAGS[0]: {"units": {"shares": it}}}}}
    sp = D.find_splits(facts)
    assert sp == [("2021-02-10", 4)]
    assert set(D.diluted_shares(facts, sp).values()) == {400.0}


def test_split_and_shares_from_eps():
    """주식 수가 공시에 없으면(구글의 2021년 이전) 주당순이익으로 분할과 주식 수를 찾아요"""
    ni, eps = [], []
    for y in range(2015, 2024):
        for filed in (y + 1, y + 2, y + 3):
            k = dict(start=f"{y}-01-01", end=f"{y}-12-31", filed=f"{filed}-02-10", form="10-K")
            ni.append(dict(k, val=4000.0))
            eps.append(dict(k, val=40.0 / (20 if filed >= 2022 else 1)))
    facts = {"facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": ni}}, D.EPS_TAG: {"units": {"USD/shares": eps}}}}}
    sp = D.find_splits(facts)
    assert sp == [("2022-02-10", 20)]
    assert {round(v) for v in D.diluted_shares(facts, sp).values()} == {2000}


def test_bank_owner_earnings():
    """은행은 현금흐름이 비어 있어도 보통주 순이익의 80%로 계산해요"""
    r = E.as_bank({"ni": 1000.0, "ni_common": 950.0, "ocf": None, "capex": None, "fcf": None, "sbc": None, "shares": 100.0})
    assert r["ni"] == 950.0 and E.owner_earnings(r) == E.owner_earnings(r, True) == 760.0
    assert E.owner_earnings(E.as_bank({"ni": 1000.0, "ni_common": None})) == 800.0 and E.owner_earnings(E.as_bank({"ni": None})) is None
    rows = [E.as_bank({"ni": 100.0 * 1.1 ** i, "shares": 10.0}) for i in range(10)]
    g = E.base_growth(rows)
    assert abs(g["g"] - 0.10) < 1e-9 and g["eps"] == g["oe"]
