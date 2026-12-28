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
