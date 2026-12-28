# -*- coding: utf-8 -*-
"""분기 실적·뉴스·공시 시험 (인터넷 없이)"""
import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import data as D  # noqa: E402

TAGS = {"rev": "Revenues", "op": "OperatingIncomeLoss", "ni": "NetIncomeLoss", "ocf": "NetCashProvidedByUsedInOperatingActivities",
        "capex": "PaymentsToAcquirePropertyPlantAndEquipment"}


def company(cuts, **per_quarter):
    """cuts: 회계연도마다 [시작, 1분기 끝, 2분기 끝, 3분기 끝, 4분기 끝]. 공시처럼 누적값만 적어요."""
    gaap = {}
    for k, vals in per_quarter.items():
        arr, i = [], 0
        for year in cuts:
            total = 0
            for end in year[1:]:
                total += vals[i]
                i += 1
                arr.append({"start": year[0], "end": end, "val": total, "form": "10-K" if end == year[-1] else "10-Q", "filed": end})
        gaap[TAGS[k]] = {"units": {"USD": arr}}
    return {"facts": {"us-gaap": gaap}}


CAL = [[f"{y}-01-01", f"{y}-03-31", f"{y}-06-30", f"{y}-09-30", f"{y}-12-31"] for y in (2023, 2024, 2025)]


@pytest.fixture
def give(monkeypatch):
    D.st.cache_data.clear()
    return lambda x: monkeypatch.setattr(D, "get_json", lambda url: x)


def test_fourth_quarter_and_year_ago(give):
    give(company(CAL, rev=range(1, 13), op=[-1] * 12, ni=range(12, 0, -1), ocf=[5] * 12, capex=[7] * 12))
    q = D.load_quarters(1)
    assert [r["rev"] for r in q] == list(range(5, 13)) and q[-1]["end"] == dt.date(2025, 12, 31)
    assert q[-1]["rev_ago"] == 8 and q[-1]["ni_ago"] == 5
    assert q[-1]["fcf"] == -2 and q[-1]["op"] == -1 and not q[-1]["op_est"]


def test_sixteen_week_quarter(give):
    """코스트코처럼 마지막 분기가 16주여도 빠지지 않아요"""
    give(company([["2024-09-02", "2024-11-24", "2025-02-16", "2025-05-11", "2025-08-31"]], rev=[10, 11, 12, 16], ni=[1, 1, 1, 2]))
    assert [r["rev"] for r in D.load_quarters(1)] == [10, 11, 12, 16]


def test_nothing(give):
    give(None)
    assert D.load_quarters(1) == [] and D.load_filings(1) == []


def rss(*items):
    return "<rss><channel>" + "".join(
        f"<item><title>{t}</title><link>{link}</link><pubDate>{d}</pubDate><source url='x'>{s}</source></item>" for t, link, d, s in items) + "</channel></rss>"


def test_read_news():
    got = D.read_news(rss(("옛 소식 - 가신문", "https://a.example/1", "Mon, 01 Dec 2025 01:00:00 GMT", "가신문"),
                          ("날짜 없음", "https://a.example/2", "?", ""),
                          ("나쁜 링크", "javascript:alert(1)", "Mon, 01 Dec 2025 01:00:00 GMT", "x"),
                          ("새 소식", "https://a.example/3", "Tue, 02 Dec 2025 01:00:00 -0000", "나신문")))
    assert [x["title"] for x in got] == ["새 소식", "옛 소식", "날짜 없음"]


def test_news_query():
    q = D.news_query("ADBE", "ADOBE INC.", "어도비", "전체", "ko")
    assert q == '("어도비" OR "ADOBE" OR ADBE) when:30d'
    assert '"비자"' not in D.news_query("V", "VISA INC.", "비자", "전체", "ko")
    en = D.news_query("COST", "COSTCO WHOLESALE CORP /NEW", "코스트코", "실적·사업", "en", dt.date(2025, 3, 1), dt.date(2025, 4, 1))
    assert en.startswith('("Costco") (earnings') and en.endswith("after:2025-02-28 before:2025-04-01")
    assert D.news_query("ZZZ", "Foo Bar Holdings, Inc.", None, "전체", "en") == '("Foo Bar" OR ZZZ) when:30d'


def test_filings(give):
    give({"filings": {"recent": {"form": ["4", "8-K", "10-Q"], "filingDate": ["2025-01-03", "2025-01-02", "2025-01-01"],
                                 "accessionNumber": ["0-0-0", "0001-25-000002", "0001-25-000001"], "primaryDocument": ["x", "a.htm", "b.htm"],
                                 "items": ["", "2.02,9.01", ""]}}})
    f = D.load_filings(77)
    assert [x["name"] for x in f] == ["중요 사건 알림", "분기 보고서"] and f[0]["what"] == "실적 발표"
    assert f[0]["url"] == "https://www.sec.gov/Archives/edgar/data/77/000125000002/a.htm"


def test_last_year_adds_four_quarters(give):
    f = company(CAL, rev=[100] * 9 + [110, 120, 130], op=[1] * 12, ni=[5] * 12, ocf=[10, 20, 30, 40] * 3, capex=[1, 2, 3, 4] * 3)
    for tag in f["facts"]["us-gaap"].values():  # 2025년 연차보고서가 아직 안 나온 때
        tag["units"]["USD"] = [x for x in tag["units"]["USD"] if x["end"] != "2025-12-31"]
    t = D.build_table(f)
    assert t["year"]["ends"] == [dt.date(2024, 12, 31), dt.date(2025, 3, 31), dt.date(2025, 6, 30), dt.date(2025, 9, 30)]
    assert t["year"]["start"] == dt.date(2024, 10, 1) and t["year"]["odd"] == []
    assert t["ttm"]["rev"] == 100 + 100 + 110 + 120 and t["ttm"]["fcf"] == 90 and t["year"]["q"]["ocf"] == [40, 10, 20, 30]


def test_missing_quarter_falls_back_to_fiscal_year(give):
    f = company(CAL, rev=[100] * 12, ni=[5] * 12, ocf=[10] * 12, capex=[1] * 12)
    ocf = f["facts"]["us-gaap"][TAGS["ocf"]]["units"]["USD"]
    ocf[:] = [x for x in ocf if x["end"] != "2025-06-30"]
    t = D.build_table(f)
    assert t["ttm"] is None and t["year"] is None


def test_mismatch_is_flagged():
    """3개월 값의 합이 누적 값과 다르면 알려요"""
    d = dt.date
    src = {"form": "10-Q", "filed": "x", "accn": "x"}
    cuts = [d(2025, 1, 1), d(2025, 4, 1), d(2025, 7, 1), d(2025, 10, 1), d(2026, 1, 1)]
    day = dt.timedelta(days=1)
    tr = {(a, b - day): (10.0, src) for a, b in zip(cuts, cuts[1:])}
    tr[(cuts[0], cuts[4] - day)] = (50.0, src)
    assert D.last_year({"ocf": {}, "ni": tr}, d(2025, 12, 31))["odd"] == ["ni"]


def test_latest_quarter_shares():
    d, src = dt.date, {"form": "10-Q", "filed": "x", "accn": "x", "how": ""}
    tr = {(d(2020, 7, 1), d(2020, 9, 30)): (120.0, src), (d(2025, 7, 1), d(2025, 9, 30)): (100.0, src), (d(2025, 1, 1), d(2025, 12, 31)): (105.0, src)}
    q = D.latest_shares(tr, d(2025, 12, 31))
    assert (q["n"], q["ago"], q["end"]) == (100.0, 120.0, d(2025, 9, 30))
    assert D.latest_shares(tr, d(2026, 9, 30)) is None  # 묵은 숫자는 쓰지 않아요


def test_acquired_amortization_is_left_out():
    r = D.own_da({"da": 100.0, "amort": 40.0, "amort_acq": None}, {"DepreciationDepletionAndAmortization"}, True)
    assert (r["da_own"], r["amort_out"], r["da"]) == (60.0, 40.0, 100.0)
    assert D.own_da({"da": 100.0, "amort": 40.0}, {"Depreciation"}, True)["amort_why"] == "dep"  # 이미 빠진 숫자에서 또 빼지 않아요
    assert D.own_da({"da": 100.0, "amort": 40.0}, {"DepreciationAndAmortization"}, False)["da_own"] == 100.0  # 인수한 적 없는 회사
    assert D.own_da({"da": 100.0, "amort": 140.0}, {"DepreciationAndAmortization"}, True)["amort_why"] == "none"


def test_norm_fcf_uses_own_depreciation():
    import engine as E
    r = {"ocf": 200.0, "capex": 50.0, "da": 100.0, "da_own": 60.0}
    assert E.norm_fcf(r) == 140.0 and E.norm_fcf({**r, "da_own": 30.0}) == 150.0
    assert not E.cash_inflated([{**r, "da_own": 30.0}] * 5) and E.cash_inflated([r] * 5)
