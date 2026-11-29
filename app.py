# -*- coding: utf-8 -*-
"""
미국 주식 재무 비교 프로그램 (무료 데이터: SEC 공시, Yahoo 주가, Google 뉴스)

실행 방법:
    python -m streamlit run app.py
"""
import datetime as dt
import email.utils
import html
import io
import json
import math
import os
import random
import time
import urllib.parse
import xml.etree.ElementTree as ET
from collections import defaultdict
from types import SimpleNamespace

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ─────────────────────────────────────────────
# 기본 설정
# ─────────────────────────────────────────────
st.set_page_config(page_title="주식 재무 비교", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

# SEC는 요청할 때 '누가 쓰는 프로그램인지' 이름표를 달라고 해요. (개인정보 아님)
SEC_HEADERS = {"User-Agent": "PersonalFinanceViewer/1.0 contact@example.com", "Accept-Encoding": "gzip, deflate"}
WEB_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
COLORS = ["#2F6FED", "#E8833A", "#2BA672"]
TEST_DIR = os.environ.get("FINAPP_TEST_DIR")  # 개발자 시험용 (평소엔 신경 쓰지 않아도 돼요)

# ─────────────────────────────────────────────
# 미니멀 디자인 (글꼴, 여백, 카드)
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable.min.css');
html, body, [class*="css"], .stMarkdown, button, input, textarea { font-family: 'Pretendard Variable', Pretendard, 'Malgun Gothic', sans-serif; }
[data-testid="stToolbar"], [data-testid="stDecoration"], footer { display: none !important; }
.block-container { padding-top: 1.6rem; max-width: 1150px; }
h1 { font-size: 1.6rem !important; font-weight: 700 !important; letter-spacing: -0.02em; }
h3 { font-size: 1.15rem !important; font-weight: 650 !important; margin-top: .6rem; }
.sub { color: #6b7280; font-size: .9rem; margin: -.4rem 0 1rem; }
.muted { color: #6b7280; font-size: .85rem; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin: .4rem 0 1rem; }
.card { border: 1px solid #e5e7eb; border-radius: 14px; padding: 14px 16px; background: #fff; }
.card .tk { font-weight: 750; font-size: 1.15rem; }
.card .nm { color: #6b7280; font-size: .8rem; margin-bottom: 6px; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px; vertical-align: middle; }
details { border-top: 1px solid #f1f2f4; }
details summary { list-style: none; cursor: pointer; display: flex; justify-content: space-between; align-items: baseline; padding: 8px 0; gap: 8px; }
details summary::-webkit-details-marker { display: none; }
details summary .lbl { color: #4b5563; font-size: .86rem; }
details summary .lbl::after { content: " ⓘ"; color: #b0b6bf; font-size: .75rem; }
details summary .val { font-weight: 650; font-size: 1.05rem; white-space: nowrap; }
details[open] summary .lbl::after { content: " ✕"; }
.exp { background: #f8fafc; border-radius: 10px; padding: 10px 12px; font-size: .85rem; line-height: 1.55; color: #374151; margin-bottom: 8px; }
.pos { color: #16a34a; } .neg { color: #dc2626; }
table.rt { width: 100%; border-collapse: collapse; font-size: .9rem; }
table.rt th { text-align: right; font-weight: 650; padding: 8px 6px; border-bottom: 2px solid #e5e7eb; white-space: nowrap; }
table.rt th:first-child { text-align: left; }
table.rt td { padding: 2px 6px; border-bottom: 1px solid #f1f2f4; vertical-align: top; }
table.rt td.v { text-align: right; padding-top: 9px; white-space: nowrap; font-variant-numeric: tabular-nums; }
table.rt td details { border-top: none; }
table.rt td details summary { padding: 7px 0; }
table.rt tr.grp td { background: #f8fafc; font-weight: 650; font-size: .8rem; color: #6b7280; padding: 6px; }
.news { padding: 10px 0; border-bottom: 1px solid #f1f2f4; }
.news a { color: #111827; text-decoration: none; font-weight: 550; }
.news a:hover { text-decoration: underline; }
.tag { display: inline-block; font-size: .72rem; padding: 1px 8px; border-radius: 99px; margin-right: 6px; background: #f1f5f9; color: #475569; }
.tag.pol { background: #eef2ff; color: #4338ca; } .tag.risk { background: #fef2f2; color: #b91c1c; } .tag.biz { background: #ecfdf5; color: #047857; }
.flow { font-size: .9rem; line-height: 1.9; }
.flow b { font-variant-numeric: tabular-nums; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# 용어 설명 (떡볶이 가게 비유)
# ─────────────────────────────────────────────
TERMS = {
    "ttm_rev": ("최근 12개월 매출", "최근 1년 동안 물건이나 서비스를 팔아서 받은 돈 전체예요. 비용을 빼기 전 금액이에요.",
                "떡볶이 가게가 지난 1년 동안 손님에게 받은 돈을 다 더한 거예요. 떡값, 월세는 아직 안 뺐어요.",
                "클수록 장사 규모가 커요. 많이 팔아도 남는 게 없을 수 있으니 이익률도 같이 봐요."),
    "rev_growth": ("매출 성장률", "최근 12개월 매출이 1년 전보다 몇 % 늘었는지예요.",
                   "작년엔 1년에 1,000만 원 팔았는데 올해 1,500만 원 팔았다면 성장률은 50%예요.",
                   "+면 장사가 커지는 중, -면 줄어드는 중이에요. 작은 회사는 숫자가 크게 튈 수 있어요."),
    "rev_cagr": ("3년 연평균 성장률", "3년 동안 매출이 매년 평균 몇 %씩 늘었는지예요.",
                 "한 해 반짝 잘된 것보다, 3년 동안 꾸준히 손님이 늘었는지 보는 거예요.",
                 "꾸준히 +라면 손님이 계속 늘고 있다는 뜻이에요."),
    "gross_margin": ("매출총이익률", "매출에서 '만드는 데 직접 든 돈'만 빼고 남은 비율이에요.",
                     "떡볶이 1인분 5,000원에 떡·어묵·소스 값이 2,000원이면 3,000원이 남아요. 60%예요.",
                     "높을수록 하나 팔 때 남는 게 많아요. 소프트웨어 회사는 높고, 설비 회사는 낮은 편이에요."),
    "op_margin": ("영업이익률", "매출에서 재료비, 월급, 월세, 광고비 같은 장사 비용을 다 빼고 남은 비율이에요.",
                  "1년 매출 1,000만 원에서 재료비·알바비·월세를 다 내고 100만 원 남으면 10%예요.",
                  "+면 본업으로 돈을 벌고, -면 아직 장사할수록 손해 보는 단계예요."),
    "net_margin": ("순이익률", "이자, 세금까지 모두 빼고 최종적으로 남은 돈의 비율이에요.",
                   "사장님이 대출 이자, 세금까지 다 내고 진짜 주머니에 남은 돈이에요.",
                   "영업이익률과 많이 다르면 이자나 일회성 손익이 크다는 뜻이에요."),
    "fcf": ("잉여현금흐름 (FCF)", "장사로 실제 들어온 현금에서 설비 투자에 쓴 돈을 뺀 금액이에요.",
            "1년 동안 장사로 통장에 들어온 돈에서 새 튀김기, 냉장고 산 돈을 빼고 남은 현금이에요.",
            "+면 회사가 스스로 돈을 만들어요. -면 모자란 돈을 빌리거나 주식을 팔아서 메워야 해요."),
    "fcf_margin": ("FCF 마진", "매출 중에서 잉여현금흐름이 몇 %인지예요.",
                   "1,000만 원 팔아서 통장에 쓸 수 있는 현금이 50만 원 남으면 5%예요.",
                   "+이고 높을수록 현금을 잘 버는 회사예요."),
    "cash_inv": ("현금 + 투자자산", "현금과, 금방 현금으로 바꿀 수 있는 예금·채권 같은 투자자산을 더한 거예요.",
                 "가게 금고 돈 + 은행 적금이에요. 장사가 안 될 때 버틸 비상금이에요.",
                 "적자 회사라면 이 돈으로 얼마나 버틸 수 있는지가 중요해요."),
    "current_ratio": ("유동비율", "1년 안에 현금이 되는 자산 ÷ 1년 안에 갚아야 하는 빚이에요.",
                      "이번 달 낼 월세·재료값이 100만 원인데, 금고와 통장에 200만 원 있으면 2배예요.",
                      "1배보다 크면 당장 갚을 돈은 충분해요. 1배보다 작으면 조심해요."),
    "debt_equity": ("부채비율", "갚아야 할 빚 전체 ÷ 사장님(주주) 돈이에요.",
                    "사장님 돈이 1,000만 원, 빌린 돈이 2,000만 원이면 200%예요.",
                    "낮을수록 안전해요. 200%가 넘으면 빚이 많은 편이에요."),
    "cash_debt": ("현금 ÷ 차입금", "가진 현금+투자자산이 이자 붙는 빚의 몇 배인지예요.",
                  "은행에서 1,000만 원 빌렸는데 금고에 2,000만 원 있으면 2배예요.",
                  "1배보다 크면 빚보다 현금이 많아요. '빚 없음'이면 아주 좋아요."),
    "interest_cov": ("이자보상배율", "영업이익이 1년 이자 비용의 몇 배인지예요.",
                     "1년 이익이 300만 원, 대출 이자가 100만 원이면 3배예요.",
                     "1배보다 작으면 번 돈으로 이자도 못 내는 상태예요. 적자면 '—'로 나와요."),
    "mktcap": ("시가총액", "주식 가격 × 주식 수. 시장이 이 회사를 통째로 얼마로 보는지예요.",
               "떡볶이 가게를 통째로 사려면 내야 하는 돈이에요.", "주가가 매일 바뀌어서 시가총액도 매일 바뀌어요."),
    "ps": ("P/S (주가매출비율)", "시가총액 ÷ 최근 12개월 매출이에요.",
           "1년에 1억 원 파는 가게를 10억 원에 사면 10배예요.",
           "높을수록 '앞으로 크게 클 거야'라는 기대가 많이 붙은 거예요."),
    "pb": ("P/B (주가순자산비율)", "시가총액 ÷ 순자산(자산 − 빚)이에요.",
           "가게를 정리하면 1억 원이 남는데, 가게 값이 5억 원이면 5배예요.",
           "1배 근처면 '가진 것만큼', 높을수록 미래 기대가 많이 붙은 가격이에요."),
    "runway": ("현금 버틸 기간", "지금처럼 현금이 빠져나가면, 가진 현금+투자자산으로 몇 개월 버틸 수 있는지예요.",
               "매달 100만 원씩 적자인데 비상금이 1,200만 원이면 12개월 버텨요.",
               "잉여현금흐름이 +면 '걱정 적음'이에요. 12개월보다 짧으면 곧 돈을 구해야 해요."),
    "ocf": ("영업현금흐름", "장사(본업)로 실제 통장에 들어오고 나간 현금이에요.",
            "장부상 이익 말고, 진짜로 손님한테 받은 현금 − 재료값·월급으로 나간 현금이에요.",
            "순이익보다 크면 이익의 질이 좋은 편이에요."),
    "capex": ("설비투자", "건물, 기계, 컴퓨터처럼 오래 쓰는 물건을 사는 데 쓴 돈이에요.",
              "새 튀김기, 냉장고, 2호점 인테리어에 쓴 돈이에요.",
              "많이 쓰면 당장 현금은 줄지만, 나중에 장사를 키우기 위한 거예요."),
    "sbc": ("주식보상비용", "직원 월급을 현금 대신 회사 주식으로 준 금액이에요.",
            "알바생에게 월급 대신 '가게 지분'을 조금 준 거예요. 현금은 안 나가지만 사장님 몫이 줄어요.",
            "매출 대비 크면 기존 주주 몫이 점점 줄어요."),
    "da": ("감가상각비", "비싼 설비 값을 여러 해에 나눠서 비용으로 잡는 거예요. 실제 현금은 이미 예전에 나갔어요.",
           "500만 원짜리 튀김기를 5년 쓴다면, 매년 100만 원씩 '비용'으로 적어요. 올해 현금이 나간 건 아니에요.",
           "장부상 이익은 줄지만 현금은 안 나가서, 현금흐름 계산할 땐 다시 더해 줘요."),
    "net_income": ("순이익", "모든 비용, 이자, 세금을 다 빼고 남은 최종 이익이에요.",
                   "1년 장사를 마치고 사장님 주머니에 최종으로 남은 돈이에요.", "-면 적자예요."),
    "quarter": ("분기", "1년을 3개월씩 4번으로 나눈 기간이에요.",
                "떡볶이 가게 성적표를 1년에 한 번이 아니라 3개월마다 받는 거예요.",
                "분기별로 보면 최근 흐름이 좋아지는지 나빠지는지 빨리 알 수 있어요."),
    "ttm": ("최근 12개월(TTM)", "분기마다 '바로 전 4개 분기'를 더해서 1년치를 다시 계산한 값이에요.",
            "매달 '지난 1년 동안 판 떡볶이'를 새로 세어 보는 거예요. 계절 영향 없이 흐름이 잘 보여요.",
            "선이 오른쪽 위로 올라가면 1년 규모가 계속 커지고 있다는 뜻이에요."),
}


def explain_html(key):
    name, meaning, ddeok, howto = TERMS[key]
    return (f"<div class='exp'><b>뜻</b> {html.escape(meaning)}<br>🍢 <b>떡볶이 가게로 말하면</b> {html.escape(ddeok)}"
            f"<br>👀 <b>보는 법</b> {html.escape(howto)}</div>")


def row_html(label, value, key=None, cls=""):
    """누르면 설명이 펼쳐지는 한 줄"""
    if key and key in TERMS:
        return (f"<details><summary><span class='lbl'>{html.escape(label)}</span>"
                f"<span class='val {cls}'>{html.escape(value)}</span></summary>{explain_html(key)}</details>")
    return (f"<details><summary><span class='lbl' style='--x:0'>{html.escape(label)}</span>"
            f"<span class='val {cls}'>{html.escape(value)}</span></summary></details>")


def explain(key, label=None):
    name, meaning, ddeok, howto = TERMS[key]
    with st.expander(label or f"ⓘ {name}이란?"):
        st.markdown(f"**뜻**: {meaning}\n\n🍢 **떡볶이 가게로 말하면**: {ddeok}\n\n👀 **보는 법**: {howto}")


# ─────────────────────────────────────────────
# 숫자 보기 좋게
# ─────────────────────────────────────────────
def isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and not (isinstance(v, float) and math.isnan(v))


def money(v):
    if not isnum(v):
        return "—"
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e12:
        return f"{sign}{a / 1e12:,.2f}조 달러"
    if a >= 1e8:
        return f"{sign}{a / 1e8:,.1f}억 달러"
    if a >= 1e4:
        return f"{sign}{a / 1e4:,.0f}만 달러"
    return f"{sign}{a:,.0f} 달러"


def pct(v, plus=False):
    if not isnum(v) or not math.isfinite(v):
        return "—"
    return f"{v * 100:+,.1f}%" if plus else f"{v * 100:,.1f}%"


def times(v):
    return f"{v:,.1f}배" if isnum(v) else "—"


def div(a, b):
    if not isnum(a) or not isnum(b) or b == 0:
        return None
    return a / b


def sign_cls(v):
    return "pos" if isnum(v) and v > 0 else ("neg" if isnum(v) and v < 0 else "")


def qlabel(d):
    return f"{str(d.year)[2:]}년 {(d.month - 1) // 3 + 1}Q"


def year_fmt(d):
    return f"{d.year}년"


# ─────────────────────────────────────────────
# 데이터 받아오기
# ─────────────────────────────────────────────
def _test_file(name):
    p = os.path.join(TEST_DIR, name)
    return p if os.path.exists(p) else None


@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def get_json(url):
    if TEST_DIR:
        name = url.split("/")[-1]
        if "/submissions/" in url:
            name = "sub_" + str(int(name[3:13])) + ".json"
        p = _test_file(name)
        if not p:
            return None
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    last = None
    for i in range(3):
        try:
            r = requests.get(url, headers=SEC_HEADERS, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            last = str(e)
        time.sleep(1 + i)
    raise RuntimeError(last or "알 수 없는 오류")


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def ticker_table():
    data = get_json("https://www.sec.gov/files/company_tickers.json")
    rows = [{"ticker": v["ticker"].upper(), "name": v["title"], "cik": int(v["cik_str"])} for v in data.values()]
    # SEC 목록은 회사 규모(시가총액) 큰 순서라서, 이름으로 찾을 때 큰 회사가 먼저 나오게 순서를 그대로 둬요
    return pd.DataFrame(rows).drop_duplicates("ticker").reset_index(drop=True)


GOOD_FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A", "20-F", "20-F/A", "40-F", "6-K", "8-K", "10-KT"}


def _d(s):
    return dt.date.fromisoformat(s) if s else None


def points(facts, concepts, unit="USD", tax="us-gaap"):
    """여러 이름(개념) 중 '가장 최근까지 쓰인 이름'을 우선해서 (시작일, 종료일) -> 값 사전을 만들어요.
    (회사가 예전에 잘못 쓰다 만 이름 때문에 숫자가 튀는 걸 막아요)"""
    node_all = facts.get("facts", {}).get(tax, {})
    per = []
    for order, c in enumerate(concepts):
        arr = (node_all.get(c) or {}).get("units", {}).get(unit)
        if not arr:
            continue
        best = {}
        for it in arr:
            if it.get("form") and it["form"] not in GOOD_FORMS:
                continue
            key = (_d(it.get("start")), _d(it["end"]))
            if key not in best or it.get("filed", "") >= best[key][1]:
                best[key] = (float(it["val"]), it.get("filed", ""))
        if best:
            latest = max(k[1] for k in best)
            per.append((latest, -order, best))
    per.sort(key=lambda x: (x[0], x[1]), reverse=True)
    out = {}
    for _, _, best in per:
        for k, (v, _) in best.items():
            out.setdefault(k, v)
    return out


def quarterly(pts):
    """3개월 값을 만들어요. 누적값(6·9·12개월)끼리 빼서 빈 분기도 채워요."""
    q, by_start = {}, defaultdict(list)
    for (s, e), v in pts.items():
        if s is None:
            continue
        if 80 <= (e - s).days <= 100:
            q[e] = v
        by_start[s].append((e, v))
    for s, lst in by_start.items():
        lst.sort()
        for (e1, v1), (e2, v2) in zip(lst, lst[1:]):
            if 80 <= (e2 - e1).days <= 100 and e2 not in q:
                q[e2] = v2 - v1
    return pd.Series(q, dtype="float64").sort_index()


def annual(pts):
    return pd.Series({e: v for (s, e), v in pts.items() if s is not None and 350 <= (e - s).days <= 380},
                     dtype="float64").sort_index()


def instant(pts):
    return pd.Series({e: v for (s, e), v in pts.items() if s is None}, dtype="float64").sort_index()


def ttm_of(qser):
    """분기 값 4개를 이어서 더한 '최근 12개월' 값. 분기가 빠져 있으면 건너뛰어요."""
    s = qser.dropna()
    idx, out = list(s.index), {}
    for i in range(3, len(idx)):
        if 250 <= (idx[i] - idx[i - 3]).days <= 300:
            out[idx[i]] = float(s.iloc[i - 3:i + 1].sum())
    return pd.Series(out, dtype="float64")


def align(series_dict, tol_days=10):
    """항목마다 날짜가 하루 이틀 다를 수 있어서 가까운 날짜끼리 묶어 표로 만들어요."""
    allidx = sorted(set(d for s in series_dict.values() for d in s.index))
    canon = []
    for d in allidx:
        if not canon or (d - canon[-1]).days > tol_days:
            canon.append(d)
    cols = {}
    for k, s in series_dict.items():
        cols[k] = pd.Series({min(canon, key=lambda x: abs((x - d).days)): v for d, v in s.items()}, dtype="float64")
    return pd.DataFrame(cols, index=canon).sort_index() if canon else pd.DataFrame(columns=list(series_dict))


def val_at(s, d, tol=20):
    if s is None or d is None or not len(s):
        return None
    near = [x for x in s.index if abs((x - d).days) <= tol]
    if not near:
        return None
    v = s[near[-1]]
    return float(v) if isnum(float(v)) else None


FLOW = {
    "rev": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueServicesNet"],
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfServices", "CostOfGoodsSold"],
    "gross": ["GrossProfit"],
    "op": ["OperatingIncomeLoss"],
    "ni": ["NetIncomeLoss", "ProfitLoss"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "PaymentsForCapitalImprovements"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAndAmortization",
           "Depreciation"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    # 설비투자 자세히
    "software": ["PaymentsToDevelopSoftware", "PaymentsForSoftware"],
    "intang": ["PaymentsToAcquireIntangibleAssets"],
    "acq": ["PaymentsToAcquireBusinessesNetOfCashAcquired", "PaymentsToAcquireBusinessesGross"],
    "finlease": ["FinanceLeasePrincipalPayments", "RepaymentsOfFinanceLeaseObligations"],
    # 모자란 돈은 어디서?
    "debt_in": ["ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfDebt", "ProceedsFromConvertibleDebt",
                "ProceedsFromIssuanceOfSeniorLongTermDebt", "ProceedsFromLinesOfCredit"],
    "debt_out": ["RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfSeniorDebt", "RepaymentsOfLinesOfCredit"],
    "stock_in": ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromIssuanceOrSaleOfEquity",
                 "ProceedsFromIssuanceInitialPublicOffering", "ProceedsFromStockOptionsExercised"],
    "fin_net": ["NetCashProvidedByUsedInFinancingActivities"],
}
STOCK = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"],
    "sti": ["ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "MarketableSecuritiesCurrent"],
    "lti": ["LongTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent", "MarketableSecuritiesNoncurrent"],
    "assets": ["Assets"],
    "liab": ["Liabilities"],
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "ca": ["AssetsCurrent"],
    "cl": ["LiabilitiesCurrent"],
    "debt_total": ["LongTermDebt", "DebtLongtermAndShorttermCombinedAmount"],
    "debt_nc": ["LongTermDebtNoncurrent", "ConvertibleNotesPayableNoncurrent", "ConvertibleLongTermNotesPayable"],
    "debt_c": ["LongTermDebtCurrent", "DebtCurrent", "ConvertibleNotesPayableCurrent"],
    "stb": ["ShortTermBorrowings"],
    "lease_fin": ["FinanceLeaseLiability"],
    "ppe": ["PropertyPlantAndEquipmentNet",
            "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"],
}


def shares_outstanding(facts):
    node = facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding")
    arr = (node or {}).get("units", {}).get("shares") or []
    if arr:
        last_end = max(it["end"] for it in arr)
        latest = [it for it in arr if it["end"] == last_end]
        accn = max(latest, key=lambda it: it.get("filed", ""))["accn"]
        vals = [float(it["val"]) for it in latest if it["accn"] == accn]
        if vals:
            return sum(vals)
    s = instant(points(facts, ["CommonStockSharesOutstanding"], unit="shares"))
    return float(s.iloc[-1]) if len(s) else None


@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def load_company(cik, ticker, name):
    facts = get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    if not facts:
        return {"ok": False, "msg": "SEC 재무 데이터가 없어요 (펀드·ETF·외국 회사일 수 있어요)."}
    fp = {k: points(facts, v) for k, v in FLOW.items()}

    # 분기
    qs = {k: quarterly(v) for k, v in fp.items()}
    q = align(qs)
    if len(q):
        q["gross"] = q["gross"].fillna(q["rev"] - q["cogs"])
        q["capex0"] = q["capex"].where(q["capex"].notna() | q["ocf"].isna(), 0.0)
        q["fcf"] = q["ocf"] - q["capex0"]
    # 연간
    a = align({k: annual(v) for k, v in fp.items()}, tol_days=25)
    if len(a):
        a["gross"] = a["gross"].fillna(a["rev"] - a["cogs"])
        a["capex0"] = a["capex"].where(a["capex"].notna() | a["ocf"].isna(), 0.0)
        a["fcf"] = a["ocf"] - a["capex0"]
    # 최근 12개월: 항목마다 따로 계산해서 빠진 분기 때문에 비는 걸 막아요
    ttm_s = {k: ttm_of(q[k]) for k in q.columns} if len(q) else {}
    ttm = align(ttm_s) if ttm_s else pd.DataFrame()

    # 재무상태표
    inst = {k: instant(points(facts, v)) for k, v in STOCK.items()}
    bs_date = next((inst[k].index[-1] for k in ["assets", "cash", "equity"] if len(inst[k])), None)
    bs = {k: val_at(inst[k], bs_date, tol=7) for k in STOCK}
    if bs["liab"] is None and isnum(bs["assets"]) and isnum(bs["equity"]):
        bs["liab"] = bs["assets"] - bs["equity"]
    parts = [bs[k] for k in ["debt_nc", "debt_c"] if isnum(bs[k])]
    debt = sum(parts) if parts else bs["debt_total"]
    for k in ["stb", "lease_fin"]:
        if isnum(bs[k]):
            debt = (debt or 0) + bs[k]
    bs["debt"] = debt
    bs["cash_inv"] = sum(x for x in [bs["cash"], bs["sti"], bs["lti"]] if isnum(x)) if isnum(bs["cash"]) else None
    bs["ppe_prev"] = val_at(inst["ppe"], bs_date - dt.timedelta(days=365), tol=20) if bs_date else None

    return {"ok": True, "ticker": ticker, "name": name, "cik": cik, "q": q, "a": a, "ttm": ttm, "ttm_s": ttm_s,
            "bs": bs, "bs_date": bs_date, "shares": shares_outstanding(facts)}


@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def load_filings(cik):
    sub = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if not sub:
        return pd.DataFrame()
    r = sub.get("filings", {}).get("recent", {})
    return pd.DataFrame({k: r.get(k, []) for k in ["form", "filingDate", "accessionNumber", "primaryDocument", "items"]})


# ─── 주가 (무료: Yahoo → 안 되면 Stooq) ───
def _fake_prices(ticker):
    rnd = random.Random(ticker)
    days = pd.bdate_range(end=dt.date.today(), periods=1500)
    p, out = 10 + rnd.random() * 40, []
    for _ in days:
        p *= 1 + rnd.gauss(0.001, 0.035)
        out.append(p)
    return pd.Series(out, index=days)


@st.cache_data(ttl=60 * 30, show_spinner=False)
def price_history(ticker):
    """일별 종가 전체 (pandas Series). 못 받으면 빈 Series."""
    if TEST_DIR:
        return _fake_prices(ticker)
    sym = ticker.replace(".", "-")
    for host in ["query1", "query2"]:
        try:
            r = requests.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}",
                             params={"range": "max", "interval": "1d"}, headers=WEB_HEADERS, timeout=20)
            if r.status_code != 200:
                continue
            res = r.json()["chart"]["result"][0]
            ts = res.get("timestamp") or []
            ind = res["indicators"]
            close = (ind.get("adjclose") or [{}])[0].get("adjclose") or ind["quote"][0]["close"]
            s = pd.Series(close, index=pd.to_datetime(ts, unit="s").normalize(), dtype="float64").dropna()
            if len(s):
                return s[~s.index.duplicated(keep="last")]
        except Exception:
            pass
    try:
        r = requests.get(f"https://stooq.com/q/d/l/?s={ticker.lower()}.us&i=d", headers=WEB_HEADERS, timeout=20)
        if r.status_code == 200 and r.text.startswith("Date"):
            df = pd.read_csv(io.StringIO(r.text), parse_dates=["Date"])
            return pd.Series(df["Close"].values, index=df["Date"], dtype="float64").dropna()
    except Exception:
        pass
    return pd.Series(dtype="float64")


# ─── 뉴스 (무료: Google 뉴스 RSS) ───
NEWS_TOPICS = {
    "정치·정책": {"ko": "정부 OR 정책 OR 규제 OR 관세 OR 의회 OR 제재 OR 수출통제 OR 트럼프",
                "en": "government OR policy OR regulation OR tariff OR Congress OR sanctions OR \"export controls\" OR Trump",
                "cls": "pol"},
    "안전·위험": {"ko": "소송 OR 조사 OR 사고 OR 해킹 OR 장애 OR 리콜 OR 공매도 OR 경고 OR 위험",
                "en": "lawsuit OR investigation OR probe OR outage OR breach OR recall OR \"short seller\" OR warning OR risk",
                "cls": "risk"},
    "실적·사업": {"ko": "실적 OR 매출 OR 계약 OR 수주 OR 인수",
                "en": "earnings OR revenue OR contract OR deal OR acquisition", "cls": "biz"},
}
TAG_WORDS = {k: [w.strip('" ').lower() for w in (v["ko"] + " OR " + v["en"]).split(" OR ")] for k, v in NEWS_TOPICS.items()}


@st.cache_data(ttl=60 * 20, show_spinner=False)
def fetch_news(query, lang):
    hl = {"ko": ("ko", "KR", "KR:ko"), "en": ("en-US", "US", "US:en")}[lang]
    if TEST_DIR:
        p = _test_file("news.xml")
        text = open(p, encoding="utf-8").read() if p else ""
    else:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(query)
               + f"&hl={hl[0]}&gl={hl[1]}&ceid={hl[2]}")
        r = requests.get(url, headers=WEB_HEADERS, timeout=20)
        r.raise_for_status()
        text = r.text
    items = []
    if not text:
        return items
    root = ET.fromstring(text)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            when = None
        items.append({"title": title, "link": it.findtext("link") or "", "src": src, "when": when})
    items.sort(key=lambda x: x["when"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc), reverse=True)
    return items


def news_tags(title):
    t = title.lower()
    return [k for k, words in TAG_WORDS.items() if any(w and w in t for w in words)]


# ─────────────────────────────────────────────
# 지표 계산
# ─────────────────────────────────────────────
def metrics(c, price):
    q, a, ttm, ttm_s, bs = c["q"], c["a"], c["ttm"], c["ttm_s"], c["bs"]
    m = {}
    anchor = "rev" if "rev" in ttm_s and len(ttm_s["rev"]) else "ni"
    use_ttm = anchor in ttm_s and len(ttm_s[anchor]) > 0
    if use_ttm:
        d = ttm_s[anchor].index[-1]
        get = lambda k: val_at(ttm_s.get(k), d)  # noqa: E731
        m["basis"] = "최근 12개월"
    else:
        s = a["rev"].dropna() if len(a) and "rev" in a else pd.Series(dtype=float)
        d = s.index[-1] if len(s) else None
        get = lambda k: val_at(a[k].dropna(), d, 25) if len(a) and k in a else None  # noqa: E731
        m["basis"] = "최근 1년"
    m["date"] = d
    for k in ["rev", "gross", "cogs", "op", "ni", "ocf", "capex", "sbc", "da", "interest", "software", "intang", "acq",
              "finlease", "debt_in", "debt_out", "stock_in", "fin_net"]:
        m[k] = get(k)
    if m["gross"] is None and isnum(m["rev"]) and isnum(m["cogs"]):
        m["gross"] = m["rev"] - m["cogs"]
    capex = m["capex"] if isnum(m["capex"]) else (0.0 if isnum(m["ocf"]) else None)
    m["fcf"] = m["ocf"] - capex if isnum(m["ocf"]) else None
    rev = m["rev"]
    pos_rev = rev if isnum(rev) and rev > 0 else None
    m["gross_margin"] = div(m["gross"], pos_rev)
    m["op_margin"] = div(m["op"], pos_rev)
    m["net_margin"] = div(m["ni"], pos_rev)
    m["fcf_margin"] = div(m["fcf"], pos_rev)

    m["rev_growth"] = None
    rs = ttm_s.get("rev") if use_ttm else (a["rev"].dropna() if len(a) and "rev" in a else None)
    if d is not None and rs is not None and isnum(rev):
        prev = val_at(rs, d - dt.timedelta(days=365), tol=25)
        if isnum(prev) and prev > 0:
            m["rev_growth"] = rev / prev - 1
    m["rev_cagr"] = None
    ar = a["rev"].dropna() if len(a) and "rev" in a else pd.Series(dtype=float)
    if len(ar) >= 4 and ar.iloc[-4] > 0 and ar.iloc[-1] > 0:
        m["rev_cagr"] = (ar.iloc[-1] / ar.iloc[-4]) ** (1 / 3) - 1

    m["cash_inv"] = bs["cash_inv"]
    m["current_ratio"] = div(bs["ca"], bs["cl"])
    m["equity_negative"] = isnum(bs["equity"]) and bs["equity"] <= 0
    m["debt_equity"] = div(bs["liab"], bs["equity"]) if not m["equity_negative"] else None
    m["cash_debt"] = (div(bs["cash_inv"], bs["debt"]) if isnum(bs["debt"]) and bs["debt"] > 0
                      else ("빚 없음" if isnum(bs["cash_inv"]) else None))
    m["interest_cov"] = div(m["op"], m["interest"]) if isnum(m["interest"]) and m["interest"] > 0 else None
    m["price"] = price
    m["mktcap"] = price * c["shares"] if isnum(price) and isnum(c["shares"]) else None
    m["ps"] = div(m["mktcap"], pos_rev)
    m["pb"] = div(m["mktcap"], bs["equity"]) if isnum(bs["equity"]) and bs["equity"] > 0 else None
    if isnum(m["fcf"]) and isnum(bs["cash_inv"]):
        m["runway"] = "걱정 적음" if m["fcf"] >= 0 else bs["cash_inv"] / (-m["fcf"] / 12)
    else:
        m["runway"] = None
    return m


def runway_text(v):
    if isinstance(v, str):
        return v
    if not isnum(v):
        return "—"
    return "10년 이상" if v >= 120 else f"약 {v:,.0f}개월"


# ─────────────────────────────────────────────
# 차트 도우미 (미니멀)
# ─────────────────────────────────────────────
PLOT_CFG = {"displayModeBar": False}


def base_layout(fig, unit, height=320):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=8, r=8, t=10, b=8),
                      font=dict(family="Pretendard, Malgun Gothic, sans-serif", size=12, color="#374151"),
                      legend=dict(orientation="h", y=1.08, x=0, title=None), hovermode="x unified",
                      yaxis=dict(title=None, ticksuffix=unit, gridcolor="#f1f2f4", zerolinecolor="#d1d5db"),
                      xaxis=dict(type="category", showgrid=False), bargap=0.25)
    return fig


def chart(kind, series_by_co, unit="억", xfmt=qlabel, key=None, n=8, height=320):
    """kind: 'bar' 또는 'line'. unit: '억'(억 달러) 또는 '%'
    '회사별로 따로 보기'가 켜져 있으면 회사마다 작은 그래프를 따로 그려요 (규모 차이가 클 때)."""
    if st.session_state.get("sep") and len(series_by_co) > 1:
        cols = st.columns(len(series_by_co))
        for col, (c, s) in zip(cols, series_by_co):
            with col:
                st.markdown(f"<div class='muted'>{dot(c)}{html.escape(c['ticker'])}</div>", unsafe_allow_html=True)
                _chart(kind, [(c, s)], unit, xfmt, f"{key}_{c['ticker']}", n, 240, legend=False)
        return
    _chart(kind, series_by_co, unit, xfmt, key, n, height)


def sep_toggle():
    revs = [m["rev"] for m in mets if isnum(m["rev"]) and m["rev"] > 0]
    big_gap = len(revs) > 1 and max(revs) / min(revs) > 20
    if "sep" not in st.session_state:
        st.session_state["sep"] = big_gap
    st.toggle("회사별로 따로 그리기 (회사 크기 차이가 클 때 보기 편해요)", key="sep")


def _chart(kind, series_by_co, unit, xfmt, key, n, height, legend=True):
    fig, has = go.Figure(), False
    allx = sorted(set(d for _, s in series_by_co if s is not None for d in s.dropna().index[-n:]))
    xs = [xfmt(d) for d in allx]
    for c, s in series_by_co:
        if s is None:
            continue
        s = s.dropna().iloc[-n:]
        if not len(s):
            continue
        has = True
        x = [xfmt(d) for d in s.index]
        y = (s / 1e8) if unit == "억" else (s * 100)
        ht = "%{y:,.1f}" + ("억 달러" if unit == "억" else "%")
        if kind == "bar":
            fig.add_bar(x=x, y=y, name=c["ticker"], marker_color=c["color"], hovertemplate=ht)
        else:
            fig.add_scatter(x=x, y=y, name=c["ticker"], mode="lines+markers", line=dict(color=c["color"], width=2.5),
                            marker=dict(size=6), hovertemplate=ht)
    if not has:
        st.info("이 그래프에 쓸 데이터가 아직 없어요. (분기 자료가 4개보다 적거나, 회사가 이 항목을 공시하지 않았어요)")
        return
    base_layout(fig, "" if unit == "억" else "%", height)
    fig.update_layout(showlegend=legend)
    fig.update_xaxes(categoryorder="array", categoryarray=xs)
    st.plotly_chart(fig, width="stretch", config=PLOT_CFG, key=key)


def ratio_s(df, num, den="rev"):
    if df is None or not len(df) or num not in df or den not in df:
        return pd.Series(dtype=float)
    return df[num] / df[den].where(df[den] > 0)


def nav(label, options, key):
    """화면 위쪽 메뉴 (버튼 모양)"""
    if hasattr(st, "segmented_control"):
        v = st.segmented_control(label, options, default=options[0], key=key, label_visibility="collapsed")
        return v or options[0]
    return st.radio(label, options, horizontal=True, key=key, label_visibility="collapsed")


# ─────────────────────────────────────────────
# 화면: 회사 고르기
# ─────────────────────────────────────────────
st.markdown("# 📊 주식 재무 비교")
st.markdown("<div class='sub'>최대 3개 회사를 골라 돈을 얼마나 벌고, 쓰고, 남기는지 비교해요 · 데이터: SEC 공시(무료)</div>",
            unsafe_allow_html=True)

try:
    with st.spinner("회사 목록을 받아오는 중이에요..."):
        tickers = ticker_table()
except Exception as e:
    st.error(f"SEC에서 회사 목록을 못 받아왔어요. 인터넷 연결을 확인하고 새로고침(F5) 해 주세요.\n\n자세한 내용: {e}")
    st.stop()

def find_company(word):
    """티커를 정확히 넣으면 그 회사 하나만. 회사 이름을 넣으면 가장 큰 회사 하나만 골라요."""
    w = word.strip()
    hit = tickers[tickers["ticker"] == w.upper().replace(" ", "")]
    if len(hit):
        return hit.iloc[0], []
    low = tickers["name"].str.lower()
    cand = tickers[low.str.startswith(w.lower())]
    if not len(cand):
        cand = tickers[low.str.contains(w.lower(), regex=False)]
    if len(cand):
        return cand.iloc[0], cand.iloc[1:4]["ticker"].tolist()
    return None, []


q_raw = st.text_input("회사 검색", key="tick_in", label_visibility="collapsed",
                      placeholder="🔎 티커 입력 (예: NVDA) · 비교하려면 쉼표로 최대 3개 (예: NVDA, AMD)")
picked, notes = [], []
for word in [w for w in q_raw.replace("，", ",").split(",") if w.strip()][:3]:
    row, others = find_company(word)
    if row is None:
        notes.append(f"'{word.strip()}'에 맞는 회사를 못 찾았어요. 티커를 확인해 주세요.")
    elif row["ticker"] not in [p["ticker"] for p in picked]:
        picked.append(row)
        if row["ticker"] != word.strip().upper():
            notes.append(f"'{word.strip()}' → **{row['ticker']}** ({row['name']})로 찾았어요."
                         + (f" 다른 회사라면 티커로 넣어 주세요: {', '.join(others)}" if others else ""))
for n in notes:
    st.caption(n)
with st.expander("⚙️ 설정 · 주가 직접 입력 · 새로 받기"):
    st.caption("주가는 자동으로 받아와요. 안 나오면 직접 입력하세요 (0이면 자동).")
    manual_price = {}
    pcols = st.columns(max(1, len(picked)))
    for col, r in zip(pcols, picked):
        t = r["ticker"]
        manual_price[t] = col.number_input(f"{t} 주가 ($)", min_value=0.0, value=0.0, step=0.1, key=f"p_{t}")
    if st.button("🔄 데이터 새로 받기"):
        st.cache_data.clear()
        st.rerun()
    st.caption("재무 데이터는 12시간, 주가는 30분 동안 저장해 두고 다시 써요.")

if not picked:
    st.info("☝️ 위 검색창에 보고 싶은 회사의 티커를 넣고 엔터를 눌러 주세요. (예: NVDA)")
    st.stop()

companies, mets = [], []
for r in picked:
    row = SimpleNamespace(ticker=str(r["ticker"]), name=str(r["name"]), cik=int(r["cik"]))
    with st.spinner(f"{row.ticker} 데이터를 받아오는 중이에요..."):
        try:
            c = load_company(row.cik, row.ticker, row.name)
        except Exception as e:
            c = {"ok": False, "msg": f"데이터를 받아오지 못했어요: {e}"}
    if not c["ok"]:
        st.warning(f"**{row.ticker}**: {c['msg']}")
        continue
    hist = price_history(row.ticker)
    c["hist"] = hist
    price = manual_price.get(row.ticker) or (float(hist.iloc[-1]) if len(hist) else None)
    c["color"] = COLORS[len(companies) % 3]
    companies.append(c)
    mets.append(metrics(c, price))

if not companies:
    st.stop()

SECTIONS = ["한눈에", "비율 비교", "추세", "분기", "현금흐름", "주가", "뉴스·공시"]
section = nav("메뉴", SECTIONS, "section")
st.write("")


def dot(c):
    return f"<span class='dot' style='background:{c['color']}'></span>"


# ─────────────────────────────────────────────
# ① 한눈에
# ─────────────────────────────────────────────
if section == "한눈에":
    st.markdown("### 한눈에 보기")
    st.markdown("<div class='muted'>항목 이름을 누르면 쉬운 설명(떡볶이 가게 비유)이 펼쳐져요.</div>", unsafe_allow_html=True)
    cards = []
    for c, m in zip(companies, mets):
        when = f"{m['date']:%Y.%m}까지 " if m["date"] else ""
        bsd = f"{c['bs_date']:%Y.%m.%d}" if c["bs_date"] else "?"
        cards.append(
            f"<div class='card'><div class='tk'>{dot(c)}{html.escape(c['ticker'])}</div>"
            f"<div class='nm'>{html.escape(c['name'])}</div>"
            + row_html(f"{m['basis']} 매출", money(m["rev"]), "ttm_rev")
            + row_html("매출 성장률 (1년 전보다)", pct(m["rev_growth"], True), "rev_growth", sign_cls(m["rev_growth"]))
            + row_html("영업이익률", pct(m["op_margin"]), "op_margin", sign_cls(m["op_margin"]))
            + row_html("잉여현금흐름", money(m["fcf"]), "fcf", sign_cls(m["fcf"]))
            + row_html("현금 + 투자자산", money(m["cash_inv"]), "cash_inv")
            + f"<div class='muted' style='margin-top:6px'>손익 {when}· 재무상태표 {bsd} 기준</div></div>")
    st.markdown("<div class='cards'>" + "".join(cards) + "</div>", unsafe_allow_html=True)

    # 잉여현금흐름 자세히
    st.markdown("### 💵 잉여현금흐름 자세히")
    st.markdown("<div class='muted'>돈이 어디서 들어와서, 어디에 쓰였고, 모자란 돈은 어떻게 채웠는지 봐요.</div>",
                unsafe_allow_html=True)
    tk = nav("회사", [c["ticker"] for c in companies], "fcf_pick")
    c, m = next((c, m) for c, m in zip(companies, mets) if c["ticker"] == tk)

    ni, da, sbc, ocf, capex = m["ni"], m["da"], m["sbc"], m["ocf"], m["capex"]
    if not isnum(ocf):
        st.info("이 회사는 현금흐름 자료가 부족해서 자세히 볼 수 없어요.")
    else:
        capex = capex if isnum(capex) else 0.0
        parts_known = [x for x in [ni, da, sbc] if isnum(x)]
        other = ocf - sum(parts_known)
        # 폭포 그래프: 순이익 → 영업현금흐름 → 잉여현금흐름
        xs, ys, ms = [], [], []
        for lab, v in [("순이익", ni), ("+ 감가상각", da), ("+ 주식보상", sbc)]:
            if isnum(v):
                xs.append(lab)
                ys.append(v / 1e8)
                ms.append("relative")
        xs += ["+ 운전자본·기타", "= 영업현금흐름", "− 설비투자", "= 잉여현금흐름"]
        ys += [other / 1e8, 0, -capex / 1e8, 0]
        ms += ["relative", "total", "relative", "total"]
        txt = [f"{v:,.1f}" for v in ys[:-4]] + [f"{other / 1e8:,.1f}", f"{ocf / 1e8:,.1f}", f"{-capex / 1e8:,.1f}",
                                                f"{(ocf - capex) / 1e8:,.1f}"]
        fig = go.Figure(go.Waterfall(x=xs, y=ys, measure=ms, connector=dict(line=dict(color="#d1d5db", width=1)),
                                     increasing=dict(marker=dict(color="#34a37a")),
                                     decreasing=dict(marker=dict(color="#e06363")),
                                     totals=dict(marker=dict(color=c["color"])),
                                     text=txt, textposition="outside",
                                     hovertemplate="%{x}<br>%{text}억 달러<extra></extra>"))
        base_layout(fig, "", 340)
        fig.update_layout(showlegend=False, hovermode="closest", yaxis=dict(title="억 달러"))
        st.plotly_chart(fig, width="stretch", config=PLOT_CFG, key=f"wf_{tk}")

        # 쉬운 요약 문장
        fcf = m["fcf"]
        s1 = (f"**{tk}**는 {m['basis']} 동안 장사로 현금 **{money(ocf)}**를 "
              + ("벌었고" if ocf >= 0 else "잃었고")
              + f", 설비에 **{money(capex)}**를 썼어요. ")
        s1 += (f"그래서 **{money(fcf)}**가 남았어요 👍" if fcf >= 0 else f"그래서 **{money(-fcf)}**가 모자랐어요.")
        if isnum(ni) and ocf - ni > abs(ni) * 0.2 and ocf > ni:
            s1 += "\n\n장부상 이익보다 실제 현금이 더 많이 들어왔어요. 감가상각·주식보상처럼 '현금이 안 나간 비용'이 커서 그래요."
        st.markdown(s1)

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**🔧 설비투자는 무엇에 썼나**")
            rows = [("건물·서버·장비 구입", m["capex"]), ("소프트웨어 개발", m["software"]), ("특허 등 무형자산", m["intang"]),
                    ("리스 장비 원금 상환", m["finlease"]), ("다른 회사 인수", m["acq"])]
            txt = "".join(f"{lab}: <b>{money(v)}</b><br>" for lab, v in rows if isnum(v) and v != 0)
            ppe, ppe0 = c["bs"]["ppe"], c["bs"]["ppe_prev"]
            if isnum(ppe):
                txt += f"<br>회사가 가진 설비 가치: <b>{money(ppe)}</b>"
                if isnum(ppe0) and ppe0 > 0:
                    txt += f" (1년 전 {money(ppe0)} → <span class='{sign_cls(ppe - ppe0)}'>{pct(ppe / ppe0 - 1, True)}</span>)"
            if isnum(capex) and isnum(m["rev"]) and m["rev"] > 0:
                txt += f"<br>설비투자 ÷ 매출: <b>{times(capex / m['rev'])}</b>"
            st.markdown(f"<div class='flow'>{txt or '자료 없음'}</div>", unsafe_allow_html=True)
            st.caption("리스 원금 상환·회사 인수는 잉여현금흐름 계산엔 안 들어가지만, 실제로 나간 돈이라 같이 보여줘요.")
        with col2:
            st.markdown("**🏦 모자란 돈은 어디서 왔나**")
            rows = [("새로 빌린 돈(대출·채권)", m["debt_in"]), ("빚 갚은 돈", -m["debt_out"] if isnum(m["debt_out"]) else None),
                    ("주식 새로 팔아 모은 돈", m["stock_in"]), ("재무활동 합계", m["fin_net"])]
            txt = "".join(f"{lab}: <b class='{sign_cls(v)}'>{money(v)}</b><br>" for lab, v in rows if isnum(v) and v != 0)
            st.markdown(f"<div class='flow'>{txt or '자료 없음'}</div>", unsafe_allow_html=True)
            big = max([("빚", m["debt_in"] or 0), ("주식 발행", m["stock_in"] or 0)], key=lambda x: x[1])
            if fcf < 0 and big[1] > 0:
                st.caption(f"모자란 돈은 주로 **{big[0]}**으로 채웠어요.")
        with st.expander("🍢 떡볶이 가게로 이해하기"):
            st.markdown(
                "- **순이익**: 1년 장사 끝나고 장부에 남은 돈이에요.\n"
                "- **+ 감가상각**: 튀김기 값을 몇 년에 나눠 '비용'으로 적었지만, 올해 현금이 나간 건 아니라서 다시 더해요.\n"
                "- **+ 주식보상**: 알바비를 현금 대신 가게 지분으로 줬어요. 현금은 안 나갔으니 더해요.\n"
                "- **+ 운전자본·기타**: 외상값 받을 돈, 미리 사둔 재료 같은 '타이밍 차이'예요.\n"
                "- **= 영업현금흐름**: 장사로 진짜 통장에 들어온 현금이에요.\n"
                "- **− 설비투자**: 새 튀김기, 2호점 인테리어에 쓴 돈이에요.\n"
                "- **= 잉여현금흐름**: 다 쓰고 남은(또는 모자란) 현금이에요. 모자라면 은행에서 빌리거나, 가게 지분을 팔아서 채워요.")


# ─────────────────────────────────────────────
# ② 비율 비교
# ─────────────────────────────────────────────
ROWS = [
    ("수익성", "매출총이익률", "gross_margin", pct),
    ("수익성", "영업이익률", "op_margin", pct),
    ("수익성", "순이익률", "net_margin", pct),
    ("수익성", "FCF 마진", "fcf_margin", pct),
    ("안정성", "유동비율", "current_ratio", times),
    ("안정성", "부채비율", "debt_equity", pct),
    ("안정성", "현금 ÷ 차입금", "cash_debt", lambda v: v if isinstance(v, str) else times(v)),
    ("안정성", "이자보상배율", "interest_cov", times),
    ("성장성", "매출 성장률 (1년)", "rev_growth", lambda v: pct(v, True)),
    ("성장성", "3년 연평균 성장률", "rev_cagr", lambda v: pct(v, True)),
    ("주가", "시가총액", "mktcap", money),
    ("주가", "P/S", "ps", times),
    ("주가", "P/B", "pb", times),
    ("생존력", "현금 버틸 기간", "runway", runway_text),
]

if section == "비율 비교":
    st.markdown("### 비율 비교표")
    st.markdown("<div class='muted'>항목 이름을 누르면 바로 아래에 설명이 펼쳐져요. '—'는 데이터가 없거나 계산할 수 없는 경우예요.</div>",
                unsafe_allow_html=True)
    head = "<tr><th>항목</th>" + "".join(f"<th>{dot(c)}{html.escape(c['ticker'])}</th>" for c in companies) + "</tr>"
    body, cur = "", None
    for group, name, key, fmt in ROWS:
        if group != cur:
            body += f"<tr class='grp'><td colspan='{len(companies) + 1}'>{group}</td></tr>"
            cur = group
        cells = ""
        for m in mets:
            v = m.get(key)
            txt = "자본 마이너스" if key == "debt_equity" and m.get("equity_negative") else fmt(v)
            cls = sign_cls(v) if key in ("op_margin", "net_margin", "fcf_margin", "rev_growth", "rev_cagr") else ""
            cells += f"<td class='v {cls}'>{html.escape(txt)}</td>"
        body += (f"<tr><td><details><summary><span class='lbl'>{html.escape(name)}</span></summary>"
                 f"{explain_html(key)}</details></td>{cells}</tr>")
    st.markdown(f"<table class='rt'>{head}{body}</table>", unsafe_allow_html=True)
    pr = " · ".join(f"{c['ticker']} {('$' + format(m['price'], ',.2f')) if isnum(m['price']) else '주가 없음'}"
                    for c, m in zip(companies, mets))
    st.caption(f"계산에 쓴 주가: {pr}. 주가가 없으면 맨 위 ⚙️ 설정에서 직접 입력할 수 있어요.")


# ─────────────────────────────────────────────
# ③ 추세
# ─────────────────────────────────────────────
if section == "추세":
    st.markdown("### 최근 12개월 흐름")
    st.markdown("<div class='muted'>분기마다 '바로 전 1년 합계'를 다시 계산한 값이에요. 선이 올라가면 1년 규모가 커지는 중이에요.</div>",
                unsafe_allow_html=True)
    explain("ttm", "ⓘ 최근 12개월(TTM)이란?")
    sep_toggle()
    st.markdown("**매출 (억 달러)**")
    chart("line", [(c, c["ttm_s"].get("rev")) for c in companies], "억", key="ttm_rev")
    st.markdown("**순이익률 (%)**")
    chart("line", [(c, ratio_s(c["ttm"], "ni")) for c in companies], "%", key="ttm_nm")
    st.markdown("**잉여현금흐름 (억 달러)**")
    chart("bar", [(c, c["ttm_s"].get("fcf")) for c in companies], "억", key="ttm_fcf")

    st.markdown("### 해마다 어떻게 변했나")
    st.markdown("**연간 매출 (억 달러)**")
    chart("bar", [(c, c["a"].get("rev")) for c in companies], "억", xfmt=year_fmt, n=6, key="a_rev")
    st.markdown("**연간 순이익 (억 달러)**")
    chart("bar", [(c, c["a"].get("ni")) for c in companies], "억", xfmt=year_fmt, n=6, key="a_ni")
    st.markdown("**연간 영업이익률 (%)**")
    chart("line", [(c, ratio_s(c["a"], "op")) for c in companies], "%", xfmt=year_fmt, n=6, key="a_om")

    with st.expander("📋 연도별 표 보기"):
        for c in companies:
            a = c["a"].iloc[-6:] if len(c["a"]) else c["a"]
            st.markdown(f"**{c['ticker']}**")
            if not len(a):
                st.write("연간 데이터가 아직 없어요.")
                continue
            t = pd.DataFrame({
                "연도": [f"{d.year}년" for d in a.index],
                "매출": [money(v) for v in a["rev"]],
                "성장률": [pct(v, True) for v in a["rev"].pct_change()],
                "총이익률": [pct(v) for v in ratio_s(a, "gross")],
                "영업이익률": [pct(v) for v in ratio_s(a, "op")],
                "순이익률": [pct(v) for v in ratio_s(a, "ni")],
                "잉여현금흐름": [money(v) for v in a["fcf"]],
            })
            st.dataframe(t.iloc[::-1], hide_index=True, width="stretch")


# ─────────────────────────────────────────────
# ④ 분기
# ─────────────────────────────────────────────
if section == "분기":
    st.markdown("### 분기 추이 (3개월마다)")
    explain("quarter", "ⓘ 분기란?")
    sep_toggle()
    st.markdown("**분기 매출 (억 달러)**")
    chart("bar", [(c, c["q"].get("rev")) for c in companies], "억", key="q_rev")
    st.markdown("**분기 영업이익률 (%)**")
    chart("line", [(c, ratio_s(c["q"], "op")) for c in companies], "%", key="q_om")
    st.caption("영업이익률이 -100%보다 낮으면 매출보다 비용이 훨씬 큰, 아직 초기인 회사예요.")
    st.markdown("**분기 순이익 (억 달러)**")
    chart("bar", [(c, c["q"].get("ni")) for c in companies], "억", key="q_ni")
    with st.expander("📋 분기 숫자 표 보기"):
        for c in companies:
            q = c["q"].iloc[-8:] if len(c["q"]) else c["q"]
            st.markdown(f"**{c['ticker']}**")
            if not len(q):
                st.write("분기 데이터가 없어요.")
                continue
            t = pd.DataFrame({"분기": [qlabel(d) for d in q.index], "매출": [money(v) for v in q["rev"]],
                              "영업이익": [money(v) for v in q["op"]], "영업이익률": [pct(v) for v in ratio_s(q, "op")],
                              "순이익": [money(v) for v in q["ni"]], "잉여현금흐름": [money(v) for v in q["fcf"]]})
            st.dataframe(t.iloc[::-1], hide_index=True, width="stretch")


# ─────────────────────────────────────────────
# ⑤ 현금흐름 점검
# ─────────────────────────────────────────────
def light(ok):
    return "🟢" if ok is True else ("🔴" if ok is False else "⚪")


if section == "현금흐름":
    st.markdown("### 현금흐름 점검")
    st.markdown("<div class='muted'>🟢 좋음 · 🔴 주의 · ⚪ 데이터 없음</div>", unsafe_allow_html=True)
    cards = []
    for c, m in zip(companies, mets):
        sbc_r = div(m["sbc"], m["rev"]) if isnum(m["rev"]) and m["rev"] > 0 else None
        rw = m["runway"]
        checks = [
            ((m["ocf"] > 0) if isnum(m["ocf"]) else None, "본업으로 현금이 들어오나?"),
            ((m["fcf"] > 0) if isnum(m["fcf"]) else None, "투자하고도 현금이 남나?"),
            ((m["ocf"] >= m["ni"]) if isnum(m["ocf"]) and isnum(m["ni"]) else None, "현금 ≥ 장부상 이익?"),
            ((sbc_r < 0.15) if isnum(sbc_r) else None, f"주식보상 < 매출의 15%? ({pct(sbc_r)})"),
            (True if isinstance(rw, str) else ((rw >= 24) if isnum(rw) else None), f"현금 2년 이상 버티나? ({runway_text(rw)})"),
        ]
        cards.append(
            f"<div class='card'><div class='tk'>{dot(c)}{html.escape(c['ticker'])}</div><div class='nm'>{m['basis']}</div>"
            + row_html("영업현금흐름", money(m["ocf"]), "ocf", sign_cls(m["ocf"]))
            + row_html("설비투자", money(m["capex"]), "capex")
            + row_html("잉여현금흐름", money(m["fcf"]), "fcf", sign_cls(m["fcf"]))
            + row_html("주식보상비용", money(m["sbc"]), "sbc")
            + "<div style='margin-top:8px;font-size:.88rem;line-height:1.8'>"
            + "".join(f"{light(ok)} {html.escape(t)}<br>" for ok, t in checks) + "</div></div>")
    st.markdown("<div class='cards'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
    st.markdown("**분기별 잉여현금흐름 (억 달러)**")
    sep_toggle()
    chart("bar", [(c, c["q"].get("fcf")) for c in companies], "억", key="q_fcf")


# ─────────────────────────────────────────────
# ⑥ 주가
# ─────────────────────────────────────────────
if section == "주가":
    st.markdown("### 주가 흐름")
    mode = nav("기간", ["일별", "주별", "월별", "연별"], "pmode")
    view = nav("보기", ["변화율(%)로 비교", "실제 가격($)"], "pview")
    cfg = {"일별": (None, 130, "%m/%d"), "주별": ("W-FRI", 104, "%y/%m/%d"),
           "월별": ("ME", 120, "%y년 %m월"), "연별": ("YE", 30, "%Y년")}[mode]
    fig, rows, has = go.Figure(), [], False
    for c in companies:
        h = c["hist"]
        if not len(h):
            continue
        s = h if cfg[0] is None else h.resample(cfg[0]).last().dropna()
        s = s.iloc[-cfg[1]:]
        if len(s) < 2:
            continue
        has = True
        y = (s / s.iloc[0] - 1) * 100 if view.startswith("변화율") else s
        fig.add_scatter(x=s.index, y=y, name=c["ticker"], mode="lines", line=dict(color=c["color"], width=2.2),
                        hovertemplate=("%{y:+,.1f}%" if view.startswith("변화율") else "$%{y:,.2f}"))
        chg = s.pct_change().dropna()
        rows.append({"회사": c["ticker"], "지금 가격": f"${s.iloc[-1]:,.2f}",
                     "기간 시작": f"{s.index[0]:%Y-%m-%d}", "기간 수익률": pct(s.iloc[-1] / s.iloc[0] - 1, True),
                     f"가장 많이 오른 {mode[0]}": pct(chg.max(), True) if len(chg) else "—",
                     f"가장 많이 내린 {mode[0]}": pct(chg.min(), True) if len(chg) else "—"})
    if not has:
        st.info("주가를 받아오지 못했어요. 인터넷 연결을 확인하거나 잠시 뒤 다시 시도해 주세요.")
    else:
        base_layout(fig, "%" if view.startswith("변화율") else "", 380)
        fig.update_xaxes(type="date", tickformat=cfg[2])
        st.plotly_chart(fig, width="stretch", config=PLOT_CFG, key=f"px_{mode}_{view}")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption({"일별": "최근 약 6개월, 하루하루 종가예요.", "주별": "최근 약 2년, 매주 금요일 종가예요.",
                    "월별": "최근 약 10년, 매달 마지막 날 종가예요.", "연별": "상장 이후 매년 마지막 날 종가예요."}[mode]
                   + " '변화율'은 기간 첫날을 0%로 놓고 얼마나 오르내렸는지 보여줘서, 가격이 다른 회사끼리 비교하기 좋아요.")
    with st.expander("ⓘ 주가 차트 보는 법"):
        st.markdown("떡볶이 가게 지분 1조각을 사고팔 때 가격이 어떻게 변했는지예요. "
                    "**일별**은 요즘 분위기, **월별·연별**은 긴 흐름을 볼 때 좋아요. "
                    "재무(장사 실력)는 좋아지는데 주가가 떨어졌다면 기대가 너무 컸던 걸 수도 있어요.")


# ─────────────────────────────────────────────
# ⑦ 뉴스·공시
# ─────────────────────────────────────────────
ITEM_KO = {"1.01": "중요한 계약 체결", "1.02": "중요한 계약 종료", "2.01": "인수 완료", "2.02": "실적 발표",
           "2.03": "새 빚 발생", "2.05": "구조조정", "2.06": "자산 가치 하락", "3.02": "새 주식 발행",
           "5.02": "임원 변경", "5.03": "정관 변경", "5.07": "주주총회 결과", "7.01": "발표 자료", "8.01": "기타 중요 소식"}
FORM_KO = {"10-K": "1년 사업보고서", "10-Q": "분기 보고서", "8-K": "중요 사건 알림", "10-K/A": "사업보고서 수정",
           "10-Q/A": "분기보고서 수정", "S-1": "상장 신청서", "S-3": "주식·채권 발행 준비", "424B5": "주식·채권 발행 확정",
           "DEF 14A": "주주총회 안내"}

if section == "뉴스·공시":
    st.markdown("### 뉴스 찾기")
    st.markdown("<div class='muted'>알아보고 싶은 종목을 넣으면, 정치·정책이나 안전·위험 관련 뉴스를 먼저 골라 보여줘요. 기간을 정하면 그때 나온 뉴스도 찾을 수 있어요. (Google 뉴스)</div>",
                unsafe_allow_html=True)
    c1, c2 = st.columns([3, 1])
    q_in = c1.text_input("종목", value=companies[0]["ticker"], placeholder="예: IONQ, 엔비디아, Tesla",
                         label_visibility="collapsed")
    lang = c2.selectbox("언어", ["한국어 뉴스", "영어 뉴스"], label_visibility="collapsed")
    topic = nav("주제", ["정치·정책", "안전·위험", "실적·사업", "전체"], "ntopic")
    period = nav("기간", ["최근 30일", "연도·월 고르기"], "nperiod")
    today = dt.date.today()
    if period == "최근 30일":
        when_q, when_txt = " when:30d", "최근 30일"
    else:
        y1, y2 = st.columns(2)
        year = y1.selectbox("연도", list(range(today.year, 2009, -1)), key="nyear")
        month = y2.selectbox("월", ["1년 전체"] + [f"{m}월" for m in range(1, 13)], key="nmonth")
        if month == "1년 전체":
            start, end = dt.date(year, 1, 1), dt.date(year + 1, 1, 1)
            when_txt = f"{year}년"
        else:
            mm = int(month[:-1])
            start = dt.date(year, mm, 1)
            end = dt.date(year + (mm == 12), mm % 12 + 1, 1)
            when_txt = f"{year}년 {mm}월"
        when_q = f" after:{start - dt.timedelta(days=1):%Y-%m-%d} before:{end:%Y-%m-%d}"
    if q_in.strip():
        term = q_in.strip()
        hit = tickers[tickers["ticker"] == term.upper()]
        if len(hit):  # 티커를 넣으면 회사 이름도 같이 찾아요
            nm = hit.iloc[0]["name"].split(",")[0].replace(" Inc", "").replace(" Corp", "").replace(".", "").strip()
            term = f"\"{nm}\" OR {term.upper()}"
        lg = "ko" if lang.startswith("한국어") else "en"
        query = f"({term})" + (f" ({NEWS_TOPICS[topic][lg]})" if topic in NEWS_TOPICS else "") + when_q
        try:
            with st.spinner("뉴스를 찾는 중이에요..."):
                items = fetch_news(query, lg)
        except Exception as e:
            items = None
            st.warning(f"뉴스를 받아오지 못했어요. 잠시 뒤 다시 시도해 주세요. ({e})")
        if items is not None:
            if not items:
                st.info(f"{when_txt} 동안 이 주제의 뉴스가 없어요. 다른 주제나 '전체'를 눌러 보세요.")
            else:
                st.caption(f"{when_txt} 뉴스 · 최신순 {min(len(items), 20)}개")
            out = ""
            for it in items[:20]:
                tags = news_tags(it["title"]) or ([topic] if topic in NEWS_TOPICS else [])
                tag_html = "".join(f"<span class='tag {NEWS_TOPICS[t]['cls']}'>{t}</span>" for t in tags[:2])
                link = it["link"] if it["link"].startswith(("https://", "http://")) else "#"
                when = f"{it['when']:%Y년 %m월 %d일}" if it["when"] else ""
                out += (f"<div class='news'>{tag_html}<a href='{html.escape(link)}' target='_blank'>"
                        f"{html.escape(it['title'])}</a><div class='muted'>{html.escape(it['src'])} · {when}</div></div>")
            st.markdown(out, unsafe_allow_html=True)
    with st.expander("ⓘ 왜 정치·안전 뉴스를 봐야 해요?"):
        st.markdown("- **정치·정책**: 정부가 규칙(관세, 수출 금지, 보조금)을 바꾸면 장사 환경이 확 바뀌어요. "
                    "떡볶이 가게 옆에 '배달 금지' 규칙이 생기는 것과 같아요.\n"
                    "- **안전·위험**: 소송, 해킹, 서비스 장애, 공매도 보고서 같은 사건은 주가를 갑자기 흔들어요. "
                    "가게에 위생 점검이 나오거나 손님이 소송을 건 것과 같아요.")

    st.markdown("### 최근 공시")
    st.markdown("<div class='muted'>회사가 SEC에 직접 낸 공식 문서예요. 누르면 원문(영어)이 열려요.</div>", unsafe_allow_html=True)
    cols = st.columns(len(companies))
    for col, c in zip(cols, companies):
        with col:
            st.markdown(f"**{dot(c)}{html.escape(c['ticker'])}**", unsafe_allow_html=True)
            try:
                f = load_filings(c["cik"])
            except Exception as e:
                st.write(f"공시 목록을 못 받아왔어요: {e}")
                continue
            if not len(f):
                st.write("공시가 없어요.")
                continue
            f = f[f["form"].isin(list(FORM_KO))]
            out = ""
            for r in f.head(8).itertuples():
                url = (f"https://www.sec.gov/Archives/edgar/data/{c['cik']}/"
                       f"{r.accessionNumber.replace('-', '')}/{r.primaryDocument}")
                items = ""
                if r.form.startswith("8-K") and r.items:
                    items = " · ".join(ITEM_KO.get(i.strip(), i.strip()) for i in str(r.items).split(",")
                                       if i.strip() and i.strip() != "9.01")
                out += (f"<div class='news'><a href='{html.escape(url)}' target='_blank'>{FORM_KO.get(r.form, r.form)}</a>"
                        f"<div class='muted'>{r.filingDate} · {html.escape(r.form)}"
                        + (f" · {html.escape(items)}" if items else "") + "</div></div>")
            st.markdown(out, unsafe_allow_html=True)

st.markdown("<div class='muted' style='margin-top:2rem'>⚠️ 공부용 프로그램이에요. 투자 결정은 본인 판단으로 해 주세요. "
            "SEC 자료를 자동으로 읽기 때문에 일부 숫자가 비거나 조금 다를 수 있어요.</div>", unsafe_allow_html=True)
