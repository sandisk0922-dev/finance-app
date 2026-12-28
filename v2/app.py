# -*- coding: utf-8 -*-
"""
5대원칙 재무 프로그램 (새 판)

실행 방법:
    python -m streamlit run v2/app.py

파일 나눔: data.py = 자료 받기 · engine.py = 원칙 계산 · app.py = 화면 · store/ = 내 기록을 이 폰에 저장
"""
import datetime as dt
import html
import json
import os
import time

import streamlit as st
import streamlit.components.v1 as components

import data as D
import engine as E

st.set_page_config(page_title="5대원칙", page_icon="📏", layout="centered", initial_sidebar_state="collapsed")
OLD_APP = "https://jb-finance.streamlit.app/"
esc = html.escape
ok = E.ok

st.markdown("""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable.min.css');
html, body, .stMarkdown, button, input, textarea, label { font-family: 'Pretendard Variable', Pretendard, 'Malgun Gothic', sans-serif; }
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stHeader"], footer { display: none !important; }
.block-container { padding: .6rem 1.1rem 7rem !important; max-width: 640px; }
.stMarkdown p, .stMarkdown li { word-break: keep-all; }
:root { --good: #1f9d63; --bad: #dc4b50; --wait: #c77700; --main: #3b74e8; --line: rgba(128,128,128,.24); }
.good { color: var(--good); } .bad { color: var(--bad); } .wait { color: var(--wait); } .dim { opacity: .68; }
.stMarkdown p.big { font-size: 1.62rem; line-height: 1.3; font-weight: 750; letter-spacing: -.02em; word-break: keep-all; margin: 0; }
.co { font-size: .92rem; opacity: .72; margin-bottom: .3rem; }
.h { font-size: 1.2rem; font-weight: 700; margin: 1.1rem 0 .15rem; letter-spacing: -.01em; }
.stMarkdown p.p { font-size: .92rem; line-height: 1.55; opacity: .8; word-break: keep-all; margin: .1rem 0 .4rem; }
.rows { margin: .7rem 0 .4rem; border-top: 1px solid var(--line); }
.row { display: flex; justify-content: space-between; gap: 14px; padding: 10px 0; border-bottom: 1px solid var(--line); font-size: .96rem; }
.row .r { font-weight: 650; text-align: right; font-variant-numeric: tabular-nums; }
details.it { border-bottom: 1px solid var(--line); padding: 11px 0; }
details.it summary { list-style: none; cursor: pointer; }
details.it summary::-webkit-details-marker { display: none; }
.it .top { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-weight: 650; }
.it .val { font-size: 1.12rem; font-weight: 700; font-variant-numeric: tabular-nums; margin-top: 1px; }
.it .why { font-size: .88rem; line-height: 1.5; opacity: .8; word-break: keep-all; margin-top: 2px; }
.it .more { font-size: .88rem; line-height: 1.6; background: rgba(128,128,128,.11); border-radius: 10px; padding: 10px 12px; margin-top: 8px; word-break: keep-all; }
.it .hint { font-size: .78rem; opacity: .62; } details.it[open] .hint { display: none; }
.seg { display: inline-flex; gap: 4px; align-items: center; white-space: nowrap; }
.seg i { width: 18px; height: 9px; border-radius: 3px; background: rgba(128,128,128,.28); display: inline-block; }
.seg i.on { background: var(--main); } .seg b { margin-left: 5px; font-variant-numeric: tabular-nums; }
.price { font-size: 2.3rem; font-weight: 780; letter-spacing: -.03em; line-height: 1.15; font-variant-numeric: tabular-nums; }
.st-key-nav { position: fixed !important; left: 0; right: 0; bottom: 0; z-index: 999; padding: 8px 12px calc(10px + env(safe-area-inset-bottom));
  background: #fff; border-top: 1px solid var(--line); width: 100% !important; }
.st-key-nav > div { max-width: 640px; margin: 0 auto; }
.st-key-nav button, .st-key-steps button { padding-left: 2px; padding-right: 2px; min-height: 44px; }
.stElementContainer:has(> .stMarkdown style) { display: none; }
.st-key-store { position: absolute !important; width: 1px !important; height: 1px !important; overflow: hidden; opacity: 0; }
</style>
""", unsafe_allow_html=True)


if st.context.theme.type == "dark":
    st.markdown("<style>.st-key-nav { background: #0e1117 !important; }</style>", unsafe_allow_html=True)


def put(s):
    st.markdown(s, unsafe_allow_html=True)


def usd(v):
    return f"${v:,.2f}" if ok(v) else "모름"


def pc(v, plus=False):
    return (f"{v * 100:+,.1f}%" if plus else f"{v * 100:,.1f}%") if ok(v) else "모름"


def today():
    return D.kst_today().isoformat()


# ─────────────────────────────────────────────
# 내 기록: 이 폰(브라우저) 안에만 저장해요. 서버에는 남지 않아요.
# ─────────────────────────────────────────────
EMPTY = {"v": 1, "ans": {}, "list": {}, "hold": [], "cash_usd": 0.0, "cash_krw": 0.0, "log": []}
_store = components.declare_component("jb_store", path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "store"))


def read_book(text):
    """저장된 글자를 기록으로 바꿔요. 모양이 다르면 None"""
    try:
        b = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(b, dict) or b.get("v") != 1:
        return None
    if any(k in b and not isinstance(b[k], type(v)) and not (isinstance(v, float) and ok(b[k])) for k, v in EMPTY.items()):
        return None
    return {**json.loads(json.dumps(EMPTY)), **b}


if "book" not in st.session_state:
    if os.environ.get("FINAPP_NO_STORE"):  # 자동 시험용
        got = {"ok": True, "text": os.environ.get("FINAPP_BOOK")}
    else:
        with st.container(key="store"):
            got = _store(mode="load", text="", key="store_load", default=None)
    if got is None:
        put("<p class='p'>내 기록을 불러오는 중이에요.</p>")
        if st.button("기록 없이 시작하기"):
            got = {"ok": False, "text": None}
        else:
            st.stop()
    st.session_state["book"] = read_book(got.get("text")) or json.loads(json.dumps(EMPTY))
    st.session_state["can_save"] = bool(got.get("ok"))
    st.session_state["bad_text"] = got.get("text") if got.get("text") and read_book(got["text"]) is None else None
    st.rerun()
B = st.session_state["book"]


def finish():
    """화면 끝: 바뀐 기록을 폰에 저장하고 멈춰요"""
    put("<p class='p dim' style='margin-top:2rem;font-size:.8rem'>공부용 프로그램이에요. 투자 권유나 자문이 아니고, 결정과 결과는 본인 책임이에요. "
        "SEC 자료를 자동으로 읽어서 일부 숫자가 비거나 다를 수 있어요.</p>")
    if st.session_state.get("can_save") and not st.session_state.get("bad_text") and not os.environ.get("FINAPP_NO_STORE"):
        with st.container(key="store"):
            _store(mode="save", text=json.dumps(B, ensure_ascii=False), key="store_save", default=None)
    st.stop()


if st.session_state.get("bad_text"):
    st.error("폰에 저장된 기록을 읽지 못했어요. 덮어쓰지 않으려고 저장을 멈췄어요. 아래 글을 복사해 두세요.")
    st.code(st.session_state["bad_text"])
    if st.button("복사했어요. 새 기록으로 시작할게요"):
        st.session_state["bad_text"] = None
        st.rerun()
elif not st.session_state.get("can_save"):
    st.warning("이 브라우저에는 기록을 저장할 수 없어요. 창을 닫으면 사라지니 '기록' 화면에서 백업해 두세요.")


def widget(kind, label, key, now, save, **kw):
    """입력 칸. 진짜 값은 우리가 따로 갖고(now), 바뀔 때만 save(값)로 받아요.
    session_state로 값을 밀어 넣으면, 불러오는 중에 다른 칸을 눌렀을 때 빈칸으로 덮이는 일이 있어서 처음 값으로만 넘겨요."""
    full = f"{key}#{st.session_state.get('ver_' + key, 0)}"
    if kind == "selectbox":
        kw["index"] = kw["options"].index(now) if now in kw["options"] else 0
    else:
        kw["default" if kind in ("pills", "segmented_control") else "value"] = now
    return getattr(st, kind)(label, key=full, on_change=lambda: save(st.session_state[full]), **kw)


def renew(key):
    """칸의 값을 프로그램이 바꿨을 때: 새 칸으로 다시 그리게 해요"""
    st.session_state["ver_" + key] = st.session_state.get("ver_" + key, 0) + 1


def remember(kind, label, key, first, **kw):
    """화면 상태(검색어·메뉴·단계)를 기억하는 칸"""
    st.session_state.setdefault("now_" + key, first)
    widget(kind, label, key, st.session_state["now_" + key], lambda v: st.session_state.update({"now_" + key: v}), **kw)
    return st.session_state["now_" + key]


def hold(key, v):
    if st.session_state.get("now_" + key) != v:
        st.session_state["now_" + key] = v
        renew(key)


def field(kind, label, t, k, default=None, **kw):
    """답을 적는 칸. 바뀌면 바로 내 기록에 들어가요."""
    return widget(kind, label, f"{t}|{k}", B["ans"].get(t, {}).get(k, default),
                  lambda v: B["ans"].setdefault(t, {}).update({k: v}), **kw)


# ─────────────────────────────────────────────
# 쉬운 설명 (떡볶이 가게)
# ─────────────────────────────────────────────
TERMS = {
    "본업": "떡볶이 가게가 10년 동안 손해 본 해가 몇 번인지 봐요. 2번까지는 괜찮아요. '이익률이 높고 안정적'에는 정해 둔 숫자가 없어서, 이익률은 보여 주기만 하고 판정에는 넣지 않았어요.",
    "현금": "장부에 100만 원 벌었다고 적혀 있는데 금고에 80만 원 넘게 남았나 봐요. 외상만 쌓이면 장부만 부자예요. 잉여현금흐름(영업으로 들어온 현금 − 설비투자) 5년 합 ÷ 순이익 5년 합으로 계산해요.",
    "효율": "가게에 1,000만 원을 넣어 1년에 150만 원을 남기면 15%예요. ROIC = 세금 뺀 영업이익 ÷ (빚 + 주주 돈 − 놀고 있는 현금). 15% 이상을 오래 지키면 남들이 못 따라온다는 흔적이에요.",
    "빚": "지금 버는 돈으로 빚을 다 갚는 데 몇 년 걸리는지예요. 순부채 ÷ EBITDA. 1배 이하 3점, 2배까지 2점, 3배까지 1점, 넘으면 0점이에요. 빚은 이자를 내는 차입금만 세고, 현금에는 단기투자를 더했어요.",
    "주주 몫": "직원에게 월급 대신 가게 지분을 나눠 주면 내 몫이 줄어요. 보상이 매출의 5%, 잉여현금흐름의 20%보다 적으면 1점, 주식 수가 5년 전보다 줄면 2점, ±1% 안이면 1점을 더해요.",
    "해자": "재료값이 올라도, 옆에 새 가게가 생겨도 이익률을 지켰나 봐요. (a) 10년 매출총이익률 폭 5%p 이내 (b) 2021~2023년이 2020년보다 2%p 넘게 안 내려감 (c) 경쟁사보다 높은 5년 영업이익률. 2개 이상이면 1점이고, 꼭 있어야 해요.",
}


def tone(state):
    return "good" if state in ("통과", "합격") else "bad" if state in ("탈락", 0) else "wait" if state == "확인" else ""


def show_item(name, it):
    s = it["state"]
    if ok(s) and s is not True:
        mark = f"<span class='seg'>{''.join('<i class=on></i>' if i < s else '<i></i>' for i in range(it['max']))}<b class='{tone(s)}'>{s}점</b></span>"
    else:
        mark = f"<span class='{tone(s)}'>{'확인 필요' if s == '확인' else s}</span>"
    put(f"<details class='it'><summary><div class='top'><span>{name}</span>{mark}</div><div class='val'>{esc(it['value'])}</div>"
        f"<div class='why'>{esc(it['why'])}</div><div class='hint'>눌러서 쉬운 설명 보기</div></summary>"
        f"<div class='more'>{esc(TERMS[name])}</div></details>")


def rows_html(pairs):
    put("<div class='rows'>" + "".join(f"<div class='row'><span>{a}</span><span class='r {c}'>{b}</span></div>" for a, b, c in pairs) + "</div>")


# ─────────────────────────────────────────────
# 회사 하나를 원칙 1~3에 넣어 보기
# ─────────────────────────────────────────────
def settled(t, name, it):
    """숫자로 판정 못 한 항목에, 사용자가 근거와 함께 적은 답을 넣어요"""
    a = B["ans"].get(t, {})
    v, why = a.get(f"set_{name}"), (a.get(f"why_{name}") or "").strip()
    if it["state"] != "확인" or v is None or not why:
        return it
    return dict(it, state=v, value="직접 확인", why=why, by_me=True)


def settle_form(t, name, it, raw):
    """raw: 자동 판정 결과. '확인'일 때만 답을 받아요"""
    if raw["state"] != "확인":
        return
    opts = list(range(raw["max"] + 1)) if "max" in raw else ["통과", "탈락"]
    with st.expander(f"{name}: 직접 확인하고 적기", expanded=False):
        field("pills", "보고서를 보고 정한 답", t, f"set_{name}", options=opts, format_func=lambda x: f"{x}점" if ok(x) else x)
        field("text_input", "그렇게 정한 근거 한 줄", t, f"why_{name}", placeholder="예: 10-K 45쪽, 장기부채 12억 달러")
        st.caption("근거까지 적어야 판정에 들어가요.")


def later_split(c, splits):
    f = 1.0
    for d, x in splits:
        if c["last_filed"] and d > c["last_filed"]:
            f *= x
    return f


def gate1(t, c):
    a = B["ans"].get(t, {})
    ex = [x.upper() for x in c["exchanges"]]
    us = True if any(x.startswith(("NYSE", "NASDAQ")) for x in ex) else (False if ex else a.get("listed"))
    left = []
    if us is False:
        return "탈락", ["뉴욕증권거래소·나스닥 상장이 아니에요"], us
    if a.get("predict") is False:
        return "탈락", ["이익을 예측하기 어려운 회사라 관찰만 해요"], us
    if us is None:
        left.append("어디에 상장됐는지")
    if len((a.get("sentence") or "").strip()) < 10:
        left.append("이 회사가 하는 일 설명")
    if a.get("predict") is None:
        left.append("이익을 예측할 수 있는지")
    return ("확인" if left else "통과"), left, us


def judge(t, c):
    """원칙 2 전체. 결과: 통과 기준, 점수, 합격 여부 (raw = 자동 판정)"""
    a = B["ans"].get(t, {})
    kind, rows, last = a.get("kind") or c["kind"], c["rows"], c["ttm"] or c["rows"][-1]
    norm = a.get("norm", True)
    cash = E.gate_cash(rows, norm)
    if kind in ("은행", "손해보험"):
        cash = E.ask("금융회사", "예금·보험료 때문에 현금흐름이 크게 흔들려요. 원칙에 금융회사용 기준이 없어서 직접 봐야 해요.", inflated=False)
    raw_g = {"본업": E.gate_profit(rows), "현금": cash}
    raw_s = {
        "효율": E.score_return(rows, kind),
        "빚": E.score_debt(c["bs"], last, kind, c["ever_debt"], a.get("cet1"), a.get("combined"), a.get("good_cl")),
        "주주 몫": E.score_holders(rows, last),
        "해자": E.score_moat(rows, kind, a.get("peer"), {"a": a.get("moat_a"), "b": a.get("moat_b")}),
    }
    g = {k: settled(t, k, v) for k, v in raw_g.items()}
    s = {k: settled(t, k, v) for k, v in raw_s.items()}
    return {"kind": kind, "g": g, "s": s, "raw": {**raw_g, **raw_s}, "v": E.verdict(g, s), "norm": norm and cash["inflated"],
            "inflated": cash["inflated"]}


def get_prices(t, market="US"):
    """주가 받기. 실패하면 2분 동안은 다시 시도하지 않아서, 버튼을 누를 때마다 느려지는 걸 막아요."""
    bad = st.session_state.setdefault("price_fail", {})
    if time.time() - bad.get((t, market), 0) < 120:
        raise RuntimeError("조금 전에 실패했어요")
    try:
        return D.prices(t, market)
    except Exception:
        bad[(t, market)] = time.time()
        raise


def closes_fn(s):
    def f(d):
        w = s[(s.index.date <= d) & (s.index.date >= d - dt.timedelta(days=10))] if s is not None and len(s) else []
        return float(w.iloc[-1]) if len(w) else None
    return f


def price_out(t, c, j, hist, splits, t10):
    """원칙 3 전체"""
    a = B["ans"].get(t, {})
    k = later_split(c, splits)
    rows = [dict(r, shares=r["shares"] * k if ok(r.get("shares")) else None) for r in c["rows"]]
    n = a.get("shares_m") or 0
    shares = n * 1e6 if n else (c["shares_now"] * k if ok(c["shares_now"]) else None)
    last = c["ttm"] or rows[-1]
    oe_all = E.owner_earnings(last, j["norm"])
    per_year = [E.owner_earnings(r, j["norm"]) / r["shares"] if ok(E.owner_earnings(r, j["norm"])) and ok(r["shares"]) else None for r in rows]
    oe = oe_all / shares if ok(oe_all) and ok(shares) and shares > 0 else None
    avg3 = sum(per_year[-3:]) / 3 if len(per_year) >= 3 and all(ok(x) for x in per_year[-3:]) else None
    hot = ok(oe) and ok(avg3) and avg3 > 0 and oe > avg3 * 1.4
    base = avg3 if a.get("avg3") and ok(avg3) else oe
    if a.get("oe_m"):
        base = a["oe_m"]
    gr = E.base_growth(rows, j["norm"])
    g = a["g_m"] / 100 if a.get("g_m") is not None else gr["g"]
    margins = rev_ps = None
    if a.get("cyc"):
        m = [E.owner_earnings(r, j["norm"]) / r["rev"] for r in rows if ok(E.owner_earnings(r, j["norm"])) and ok(r["rev"]) and r["rev"] > 0]
        if len(m) >= E.MIN_YEARS and ok(shares) and ok(last.get("rev")):
            margins, rev_ps = (min(m), sum(m) / len(m), max(m)), last["rev"] / shares
    mt = j["raw"]["해자"]["tests"]
    mono = {"share": (a.get("mshare") or 0) >= 40, "moat": mt["a_mono"] is True and mt["b"] is True, "free": a.get("free") is True}
    past = E.past_per(rows, closes_fn(hist))
    r = E.discount_rate(t10)
    v = E.value(base, g, r, j["v"]["total"], past, a.get("ind_per") or None, len((a.get("gap_why") or "").strip()) >= 5,
                all(mono.values()), margins, rev_ps)
    if a.get("cyc") and margins is None:
        v = {"ok": False, "why": "경기 민감주 방식에 쓸 10년 이익률 자료가 부족해요."}
    if not ok(shares) and not a.get("oe_m"):
        v = {"ok": False, "why": "이 회사는 희석 주식 수를 한 숫자로 공시하지 않아요. 원칙 3의 '숫자 직접 고치기'에 보고서의 희석 주식 수를 넣어 주세요."}
    return dict(v, oe=base, oe_now=oe, avg3=avg3, hot=hot, gr=gr, g=g, shares=shares, mono=mono, t10=t10)


@st.cache_data(ttl=60 * 60 * 24 * 7, show_spinner=False)
def peer_margin(sym):
    """경쟁사 한 곳의 최근 5년 평균 영업이익률"""
    r = D._us_row(sym)
    if r is None:
        return None
    c = D.load_us(int(r["cik"]), sym, str(r["name"]))
    return E.op_margin5(c["rows"]) if c["ok"] else None


def price_now(t, market="US"):
    """(달러 가격, 오류 글). 한국 주식은 오늘 환율로 바꿔요"""
    try:
        s, _, _ = get_prices(t, market)
        p = float(s.iloc[-1])
        return (p / D.usd_krw(today())[0] if market == "KR" else p), None
    except Exception:
        return None, "주가를 받아오지 못했어요"


def my_account():
    """보유 종목에 지금 가격을 붙여 비중까지 계산"""
    hs = []
    for h in B["hold"]:
        p, _ = price_now(h["ticker"], h["market"])
        hs.append(dict(h, price=p))
    cash = B["cash_usd"]
    if B["cash_krw"]:
        try:
            cash += B["cash_krw"] / D.usd_krw(today())[0]
        except Exception:
            return hs, None, {"ok": False, "missing": ["환율"]}
    return hs, cash, E.portfolio(hs, cash)


def iv_of(t):
    return (B["list"].get(t) or {}).get("iv") or next((h.get("iv") for h in B["hold"] if h["ticker"] == t), None)


def go(page, t=None):
    hold("page", page)
    if t:
        hold("q", t)


# ─── 아래쪽 메뉴 ───
PAGES = ["회사 보기", "구매 목록", "내 계좌", "기록"]
with st.container(key="nav"):
    page = remember("segmented_control", "메뉴", "page", PAGES[0], options=PAGES, label_visibility="collapsed", width="stretch") or PAGES[0]


# ═════════════════════════════════════════════
# 회사 보기
# ═════════════════════════════════════════════
def page_company():
    q = (remember("text_input", "회사 검색", "q", st.query_params.get("q", ""), label_visibility="collapsed",
              placeholder="회사 이름이나 티커 (예: 비자, V)") or "").strip()
    if not q:
        put("<p class='big'>어떤 회사를 볼까요?</p><p class='p'>미국 상장 회사 하나를 넣으면 다섯 가지 원칙을 차례로 확인해요. "
            "주가는 매수 가격을 먼저 정한 다음에 보여 드려요.</p>")
        rows_html([("1. 아는 회사인가", "거르기", ""), ("2. 좋은 회사인가", "10점 시험", ""), ("3. 싸게 사는가", "매수 가격", ""),
                   ("4. 얼마나 담나", "비중", ""), ("5. 언제 파나", "매도 신호", "")])
        return
    st.query_params["q"] = q
    try:
        with st.spinner("회사를 찾는 중이에요."):
            row, cands, _ = D.find_us(q)
            if row is None:
                hit = next((D._us_row(y["symbol"].replace(".", "-")) for y in D.yahoo_search(q)
                            if D._us_row(y["symbol"].replace(".", "-")) is not None), None)
                row = hit
    except Exception:
        st.error("SEC 회사 목록을 받아오지 못했어요. 잠시 뒤 다시 해 주세요.")
        return
    if row is None:
        st.warning(f"'{q}'에 맞는 미국 상장 회사를 찾지 못했어요. 티커(예: V)나 영어 이름으로 넣어 보세요.")
        st.caption("한국 회사는 별도 문서의 원칙을 따르기로 되어 있어서 이 시험에 넣지 않았어요. 계좌 비중에는 넣을 수 있어요.")
        return
    t = str(row["ticker"])
    if cands and D.norm(q) != D.norm(t):
        cols = st.columns(len(cands))
        for i, (col, x) in enumerate(zip(cols, cands)):
            col.button(x["label"], key=f"c{i}", on_click=go, args=(PAGES[0], x["pick"]), width="stretch")
    try:
        with st.spinner(f"{t}의 10년 치 공시를 읽는 중이에요."):
            c = D.load_us(int(row["cik"]), t, str(row["name"]))
    except Exception:
        st.error("SEC 자료를 받아오지 못했어요. 잠시 뒤 다시 해 주세요.")
        return
    if not c["ok"]:
        st.warning(f"{t}: {c['msg']}")
        return
    B["ans"].setdefault(t, {})
    a = B["ans"][t]
    g1, g1_left, listed = gate1(t, c)
    j = judge(t, c)
    v2 = j["v"]
    try:
        t10, t_src, t_day = D.treasury10(today())
    except Exception:
        t10, t_src, t_day = (a.get("t10_m") or 4.84) / 100, "직접 입력" if a.get("t10_m") else "원칙 문서의 12월 18일 값", ""
    try:
        hist, splits, p_src = get_prices(t)
    except Exception:
        hist, splits, p_src = None, [], None
    val = price_out(t, c, j, hist, splits, t10)
    rec = B["list"].get(t)
    now = float(hist.iloc[-1]) if hist is not None else None
    held = next((h for h in B["hold"] if h["ticker"] == t), None)
    out = g1 == "탈락" or v2["state"] == "탈락"
    ready = g1 == "통과" and v2["state"] == "합격" and val["ok"] and ok(val.get("buy"))

    # 맨 위: 한 줄 결론
    if out:
        why = g1_left[0] if g1 == "탈락" else f"원칙 2에서 {', '.join(v2['fails'])} 기준을 못 넘었어요"
        head, sub = "사지 않는 회사예요", why + "."
    elif g1 == "확인" or v2["state"] == "확인":
        n = len(g1_left) + len(v2["waits"])
        head, sub = f"아직 {n}가지를 확인해야 해요", "지금 확인할 것: " + ", ".join(g1_left + v2["waits"]) + "."
    elif not val["ok"]:
        head, sub = "좋은 회사지만 가격을 못 정했어요", val["why"]
    elif not rec:
        head, sub = f"좋은 회사예요. {v2['total']}점", "주가를 보기 전에 매수 가격부터 기록해요."
    elif not ok(now):
        head, sub = f"좋은 회사예요. {v2['total']}점", "지금 주가를 받아오지 못했어요."
    elif now <= rec["buy"]:
        head, sub = "사도 되는 가격이에요", f"지금 {usd(now)}, 기록한 매수 가격은 {usd(rec['buy'])}예요."
    else:
        head, sub = "좋은 회사지만 아직 비싸요", f"지금 {usd(now)}, 매수 가격까지 {pc(1 - rec['buy'] / now)} 더 내려와야 해요."
    put(f"<div class='co'>{esc(t)} · {esc(c['name'])}</div><p class='big {'bad' if out else ''}'>{esc(head)}</p><p class='p'>{esc(sub)}</p>")
    if rec and out:
        st.warning("구매 목록에 있던 회사인데 이제 기준을 벗어났어요. 예외 없이 목록에서 빼는 게 원칙이에요.")
        if st.button("구매 목록에서 빼기", type="primary"):
            drop_list(t)
            st.rerun()
    s2 = {"합격": f"{v2['total']}점 합격", "탈락": "탈락", "확인": f"{v2['total']}점 + 확인 {len(v2['waits'])}개"}[v2["state"]]
    sig = E.sell_signal(now, iv_of(t), held["shares"], held.get("broken")) if held else None
    rows_html([("1. 아는 회사인가", "답할 것 " + str(len(g1_left)) + "개" if g1 == "확인" else g1, tone(g1)),
               ("2. 좋은 회사인가", s2, tone(v2["state"])),
               ("3. 싸게 사는가", ("매수 가격 " + usd(rec["buy"])) if rec else ("기록할 차례" if ready else "앞 단계 먼저" if not out else "해당 없음"), ""),
               ("4. 얼마나 담나", f"{held['shares']:g}주 보유" if held else "보유 없음", ""),
               ("5. 언제 파나", sig[0] or "판단 못 함" if sig else "보유 없음", "bad" if sig and "팔기" in str(sig[0]) else "")])

    STEPS = ["1 문", "2 시험", "3 가격", "4 비중", "5 매도"]
    if st.session_state.get("step_for") != t:
        st.session_state["step_for"] = t
        hold("step", STEPS[0] if g1 != "통과" and v2["state"] != "탈락" else STEPS[1] if v2["state"] != "합격" else STEPS[2])
    with st.container(key="steps"):
        step = remember("segmented_control", "단계", "step", STEPS[0], options=STEPS, label_visibility="collapsed", width="stretch") or STEPS[0]
    if step == STEPS[0]:
        step1(t, c, listed)
    elif step == STEPS[1]:
        step2(t, c, j)
    elif step == STEPS[2]:
        step3(t, c, j, val, rec, now, ready, out, t_src, t_day, p_src)
    elif step == STEPS[3]:
        step4(t, rec, now)
    else:
        step5(t, held, now, rec)
    st.link_button("분기 실적·뉴스는 지금 쓰는 앱에서 보기", f"{OLD_APP}?q={t}", width="stretch")


def drop_list(t):
    r = B["list"].pop(t, None)
    for h in B["hold"]:
        if r and h["ticker"] == t:
            h["iv"] = r["iv"]


def yesno(label, t, k, yes, no, **kw):
    return field("pills", label, t, k, options=[True, False], format_func=lambda x: yes if x else no, **kw)


def step1(t, c, listed):
    put("<div class='h'>아는 회사만 본다</div><p class='p'>숫자를 보기 전에 두 가지만 답해 주세요.</p>")
    if c["exchanges"]:
        rows_html([("상장한 곳", esc(", ".join(c["exchanges"])), "good" if listed else "bad"), ("업종", esc(c["industry"] or "모름"), "")])
    else:
        yesno("뉴욕증권거래소나 나스닥에 상장돼 있나요?", t, "listed", "네", "아니요")
    field("text_area", "이 회사는 무엇으로 돈을 버나요? 한두 문장으로 적어 보세요.", t, "sentence", default="", height=90,
          placeholder="적기 어렵다면 아직 살 회사가 아니에요.")
    if c["hint"]:
        st.info(c["hint"])
    yesno("앞으로의 이익을 어느 정도 예측할 수 있나요?", t, "predict", "예측할 수 있어요", "어려워요. 관찰만 할래요")
    st.caption("원자재, 신약 바이오, 적자 기술주, 메모리 반도체, 미래 기대만으로 값이 매겨진 보안주는 관찰만 하기로 정했어요.")


def step2(t, c, j):
    v = j["v"]
    put(f"<div class='h'>좋은 회사만 산다</div><p class='p'>지금까지 {v['total']}점이에요. 7점 이상이고 0점이 하나도 없어야 합격이에요.</p>")
    kinds = ["일반", "재고·설비", "은행", "손해보험"]
    field("selectbox", "회사 종류", t, "kind", default=c["kind"], options=kinds,
          help="재고·설비가 많은 소매·제조업은 그레이엄 기준을 먼저 봐요. 건강보험은 '일반'이에요.")
    put("<div class='h'>먼저 통과할 것</div>")
    for k, it in j["g"].items():
        show_item(k, it)
        settle_form(t, k, it, j["raw"][k])
    if j["inflated"]:
        field("toggle", "설비투자가 적은 만큼 현금을 낮춰 계산하기", t, "norm", default=True)
        st.caption("인수로 생긴 무형자산 상각 때문에 감가상각이 큰 회사라면 끄고 비교해 보세요.")
    put("<div class='h'>10점 시험</div>")
    a = B["ans"][t]
    for k, it in j["s"].items():
        show_item(k, it)
        if k == "빚" and j["kind"] == "은행":
            field("number_input", "CET1 비율 (%)", t, "cet1", min_value=0.0, max_value=60.0, step=0.1, placeholder="예: 13.2")
        elif k == "빚" and j["kind"] == "손해보험":
            field("number_input", "5~10년 평균 합산비율 (%)", t, "combined", min_value=0.0, max_value=200.0, step=0.1, placeholder="예: 96.5")
        elif k == "빚" and (j["raw"][k].get("need") == "good_cl" or a.get("good_cl") is not None):
            yesno("1년 안에 갚을 돈의 대부분은 무엇인가요?", t, "good_cl", "외상값·선수금", "단기 빚")
        elif k == "해자":
            moat_box(t, j)
        settle_form(t, k, it, j["raw"][k])
    r = E.acq_to_fcf(c["rows"])
    put("<div class='h'>참고만 하기</div><p class='p'>" + (f"10년 동안 회사 인수에 쓴 돈은 번 현금(FCF)의 {pc(r)}예요. 크다면 성장을 사 온 것일 수 있어요."
        if ok(r) else "공시에서 회사 인수에 쓴 돈을 찾지 못했어요.") + " 점수에는 넣지 않아요.</p>")
    with st.expander("10년 표 보기"):
        year_table(c, j)


def moat_box(t, j):
    m = j["raw"]["해자"]["tests"]
    mark = {True: ("충족", "good"), False: ("미달", "bad"), None: ("모름", "wait")}
    b_txt = f" ({m['drop'] * 100:+.1f}%p)" if ok(m["drop"]) else ""
    a_txt = f" (폭 {m['width'] * 100:.1f}%p)" if ok(m["width"]) else ""
    c_txt = f" ({pc(m['mine'])} 대 {pc(m['peer'])})" if ok(m["mine"]) and ok(m["peer"]) else ""
    rows_html([("(a) 이익률이 안정적" + a_txt, *mark[m["a"]]), ("(b) 물가가 뛸 때 버팀" + b_txt, *mark[m["b"]]),
               ("(c) 경쟁사보다 높음" + c_txt, *mark[m["c"]])])
    if j["kind"] in ("은행", "손해보험"):
        st.caption("금융회사는 매출총이익률 대신 은행은 순이자마진, 보험사는 합산비율이 안정적인지 보고 답해 주세요.")
    ans = B["ans"][t]
    if m["a"] is None or ans.get("moat_a") is not None:
        yesno("(a) 10년 동안 이익률이 5%p 안에서 움직였나요?", t, "moat_a", "네", "아니요")
    if m["b"] is None or ans.get("moat_b") is not None:
        yesno("(b) 2021~2023년에도 2020년만큼 지켰나요?", t, "moat_b", "네", "아니요")
    group = next((g for g in D.PEER_GROUPS.values() if t in g), [])
    peers = field("text_input", "비교할 경쟁사 티커 (쉼표로)", t, "peers", default=", ".join([x for x in group if x != t][:4]), placeholder="예: MA, AXP")
    if st.button("경쟁사 이익률 가져오기", key="peer_go"):
        syms = [x.strip().upper().replace(".", "-") for x in (peers or "").split(",") if x.strip()][:6]
        got = {}
        with st.spinner("경쟁사 공시를 읽는 중이에요."):
            for s in syms:
                try:
                    got[s] = peer_margin(s)
                except Exception:
                    got[s] = None
        good = {k: v for k, v in got.items() if ok(v) and k != t}
        ans["peer"] = sum(good.values()) / len(good) if good else None
        ans["peer_note"] = ", ".join(f"{k} {pc(v)}" for k, v in good.items()) + \
            (f" (못 읽음: {', '.join(k for k in got if k not in good)})" if len(good) < len(got) else "")
        st.rerun()
    if ans.get("peer_note"):
        st.caption("5년 평균 영업이익률: " + ans["peer_note"])


def year_table(c, j):
    roic = dict(j["raw"]["효율"].get("series") or [])
    f = lambda v: f"{v / 1e8:,.1f}" if ok(v) else "·"  # noqa: E731
    p = lambda a, b: f"{a / b * 100:.0f}%" if ok(a) and ok(b) and b > 0 else "·"  # noqa: E731
    st.dataframe([{"결산": f"{r['end']:%y.%m}", "매출": f(r["rev"]), "순이익": f(r["ni"]), "FCF": f(r["fcf"]), "주식보상": f(r["sbc"]),
                   "매출총이익률": p(r["gross"], r["rev"]), "영업이익률": p(r["op"], r["rev"]),
                   "ROIC·ROE": f"{roic[r['end']] * 100:.0f}%" if r["end"] in roic else "·",
                   "희석주식(백만)": f"{r['shares'] / 1e6:,.0f}" if ok(r["shares"]) else "·"} for r in reversed(c["rows"])],
                 hide_index=True, width="stretch")
    st.caption("금액은 억 달러예요. 주식 수는 분할을 지금 기준으로 맞춘 값이에요."
               + (" 찾은 분할: " + ", ".join(f"{x:g}배" for _, x in c["splits"]) if c["splits"] else ""))


def step3(t, c, j, v, rec, now, ready, out, t_src, t_day, p_src):
    put("<div class='h'>정해 둔 가격 아래에서만 산다</div>")
    if out:
        put("<p class='p'>원칙 1이나 2에서 탈락한 회사라 매수 가격을 정하지 않아요. 계산은 아래에서 참고로만 볼 수 있어요.</p>")
    elif not v["ok"]:
        st.warning(v["why"])
    elif not ready:
        put("<p class='p'>아직 원칙 1과 2를 다 통과하지 않아서 매수 가격은 정하지 않았어요. 내재가치 계산만 먼저 보여 드려요.</p>")
    if v["ok"] and not out:
        big = v["buy"] if ready else v["iv"]
        put(f"<div class='co'>{'매수 가격' if ready else '내재가치'} (1주)</div><div class='price'>{usd(big)}</div>")
        if ready:
            put(f"<p class='p'>내재가치 {usd(v['iv'])}에서 안전마진 {v['mos'] * 100:.0f}%를 뺀 값이에요. "
                f"1주씩 나눠 사고, 두 번째는 {usd(v['buy'] * .90)}~{usd(v['buy'] * .93)}까지 내려오면 사요.</p>")
            changed = rec and abs(rec["iv"] / v["iv"] - 1) > 0.005
            if not rec or changed:
                if changed:
                    st.info(f"{rec['date']}에 기록한 내재가치 {usd(rec['iv'])}와 지금 계산이 달라요. 이유를 확인하고 다시 기록하세요.")
                if st.button("이 가격을 기록하고 주가 보기" if not rec else "지금 계산으로 다시 기록하기", type="primary", width="stretch"):
                    B["list"][t] = {"name": c["name"], "date": today(), "score": j["v"]["total"], "iv": round(v["iv"], 2), "buy": round(v["buy"], 2)}
                    st.rerun()
            if rec:
                if ok(now):
                    y = v["base"] / now
                    rows_html([("지금 주가", usd(now), "good" if now <= rec["buy"] else ""),
                               ("기록한 매수 가격", usd(rec["buy"]), ""),
                               ("오너이익 수익률", pc(y), "bad" if y < v["t10"] else "good"), ("국채 10년물", pc(v["t10"]), "")])
                    if y < v["t10"]:
                        st.caption("오너이익 수익률이 국채보다 낮아요. 성장을 많이 믿는 가격이라는 신호예요.")
                    st.caption(f"주가 출처: {p_src}")
                else:
                    st.warning("지금 주가를 받아오지 못했어요. 잠시 뒤 다시 열어 주세요.")
    a = B["ans"][t]
    with st.expander("어떻게 계산했는지 보기", expanded=False):
        if v["ok"]:
            s = v["scen"]
            rows_html([("주당 오너이익 (최근)", usd(v["oe"]) if not a.get("cyc") else usd(v["base"]) + " (평균 이익률)", ""),
                       ("할인율", pc(v["r"]), ""),
                       *[(f"DCF {n} (성장 {pc(g)})", usd(x), "") for n, g, x in zip(("비관 30%", "기준 50%", "낙관 20%"), s["growth"], s["values"])],
                       ("DCF 평균", usd(v["dcf"]), ""), (f"PER법 ({v['per']:.1f}배, {v['per_from']})", usd(v["per_value"]), ""),
                       ("두 값의 차이", pc(v["diff"]), "wait" if v["diff"] > .15 else ""), ("내재가치", usd(v["iv"]), "")])
            st.caption(v["how"])
        else:
            st.caption(v["why"])
        gr = v["gr"]
        st.caption(f"성장률: 주당순이익 {pc(gr['eps'])}, 주당 오너이익 {pc(gr['oe'])} 중 낮은 값을 써요 ({gr['years']}년 치, 시작·끝은 3년 평균)."
                   + (" 15%를 넘는 성장률은 15%로 낮췄어요." if ok(v["g"]) and v["g"] > E.MAX_GROWTH else ""))
        st.caption(f"국채 10년물 {pc(v['t10'])} ({t_src} {t_day})")
        if gr["total"]:
            st.caption("주식 수를 몰라서 성장률은 주당이 아니라 회사 전체 이익으로 계산했어요. 주식이 줄어온 회사는 실제보다 낮게, 늘어온 회사는 높게 나와요.")
    if v["gr"]["slow"]:
        st.warning(f"최근 3년 성장률({pc(v['gr']['recent'])})이 10년 성장률의 절반도 안 돼요. 느려진 이유를 확인하세요.")
    if v["hot"]:
        st.warning("최근 오너이익이 3년 평균보다 40% 넘게 많아요. 유난히 좋은 해라면 평균으로 바꾸는 게 원칙이에요.")
    if v["ok"] and .15 < v["diff"] <= .30 and not all(v["mono"].values()):
        field("text_input", "DCF와 PER법이 15~30% 차이 나는 이유 한 문장", t, "gap_why", default="", placeholder="예: 앞 5년 성장률 8%를 PER법이 못 담아서")
    with st.expander("독과점 회사인가요?"):
        st.caption("세 가지를 모두 만족하면 DCF와 PER법 중 큰 값을 써요.")
        field("number_input", "회사가 사업보고서에 밝힌 시장 전체 기준 점유율 (%)", t, "mshare", min_value=0.0, max_value=100.0, step=1.0, placeholder="예: 45")
        yesno("정부나 계약이 가격 인상을 직접 막나요?", t, "free", "아니요, 안 막아요", "네, 막아요")
        m = v["mono"]
        w = lambda x: ("충족", "good") if x else ("미충족", "wait")  # noqa: E731
        rows_html([("점유율 40% 이상", *w(m["share"])), ("매출총이익률 (a)(b) 통과", *w(m["moat"])), ("가격 인상 제한 없음", *w(m["free"]))])
    with st.expander("숫자 직접 고치기"):
        field("toggle", "오너이익을 최근 3년 평균으로 쓰기", t, "avg3", default=False)
        field("toggle", "경기 민감주 방식으로 계산하기 (10년 최저·평균·최고 이익률)", t, "cyc", default=False)
        field("number_input", "주당 오너이익 (달러, 비우면 자동)", t, "oe_m", min_value=0.0, step=0.1)
        field("number_input", "기준 성장률 (%, 비우면 자동)", t, "g_m", min_value=-50.0, max_value=50.0, step=0.5)
        field("number_input", "희석 주식 수 (백만 주, 비우면 자동)", t, "shares_m", min_value=0.0, step=1.0)
        field("number_input", "업종 평균 PER (비우면 빼고 계산)", t, "ind_per", min_value=0.0, step=0.5)
        if t_src in ("직접 입력", "원칙 문서의 12월 18일 값"):
            field("number_input", "국채 10년물 금리 (%)", t, "t10_m", min_value=0.1, max_value=20.0, step=0.01, placeholder="4.84")


def step4(t, rec, now):
    put("<div class='h'>나눠 담고 총알을 남긴다</div>")
    if not rec:
        put("<p class='p'>매수 가격을 먼저 기록하면, 몇 주까지 담을 수 있는지 계산해 드려요.</p>")
        return
    hs, cash, p = my_account()
    if not p["ok"]:
        put("<p class='p'>" + (f"{esc(', '.join(p['missing']))}의 값을 받아오지 못해 비중을 계산할 수 없어요." if p["missing"] else
                               "내 계좌에 현금과 보유 종목을 먼저 넣어 주세요.") + "</p>")
        st.button("내 계좌로 가기", on_click=go, args=(PAGES[2],))
        return
    if not ok(now):
        st.warning("지금 주가를 받아오지 못했어요.")
        return
    mine = sum(h["shares"] * h["price"] for h in hs if h["ticker"] == t)
    if p["cash"] < 0.15:
        n, why = 0, "현금이 15%보다 적어서 새로 사지 않고 채울 때예요."
    else:
        n, why = E.can_buy(now, mine, cash, p["total"])
    put(f"<div class='price'>{n}주</div><p class='p'>지금 가격으로 더 담을 수 있는 최대예요. {why}</p>")
    if now > rec["buy"]:
        st.info("아직 매수 가격보다 비싸서 지금은 사지 않아요. 비중만 미리 본 거예요.")
    elif n:
        st.success("매수 가격 아래예요. 한 번에 다 사지 말고 1주씩 2~3번 나눠 사요.")
    group = next((g for g, m in D.PEER_GROUPS.items() if t in m), None)
    same = [h["ticker"] for h in B["hold"] if h["ticker"] != t and (h.get("group") == group if group else False)]
    if same:
        st.warning(f"비슷한 회사 {', '.join(same)}를 이미 갖고 있어요. 비슷한 회사는 하나만 담아요.")
    rows_html([("이 종목 비중", pc(mine / p["total"]), ""), ("현금 비중", pc(p["cash"]), "good" if .15 <= p["cash"] <= .25 else "wait")])


def step5(t, held, now, rec):
    put("<div class='h'>이유가 깨질 때 판다</div>")
    iv = iv_of(t)
    if ok(iv):
        rows_html([("절반 팔기 (내재가치)", usd(iv), ""), ("나머지 팔기 (내재가치 +20%)", usd(iv * 1.2) + " 초과", "")])
    if not held:
        put("<p class='p'>아직 갖고 있지 않은 회사예요. 주가가 내렸다는 이유만으로는 팔지 않고, 산 이유나 해자가 깨지면 팔아요.</p>")
        return
    s, why = E.sell_signal(now, iv, held["shares"], held.get("broken"))
    put(f"<p class='big'>{s or '판단 못 함'}</p><p class='p'>{why}</p>")
    sent = (B["ans"].get(t, {}).get("sentence") or "").strip()
    if sent:
        put(f"<p class='p'>내가 적은 회사 설명: {esc(sent)}</p>")
    held["broken"] = st.toggle("산 이유나 해자가 깨졌어요", value=bool(held.get("broken")), key=f"brk_{t}")
    if held["broken"] != (s == "모두 팔기" and "표시" in why):
        st.rerun()


# ═════════════════════════════════════════════
# 구매 목록
# ═════════════════════════════════════════════
def page_list():
    put("<p class='big'>구매 목록</p><p class='p'>원칙 1~3을 통과하고 매수 가격을 기록한 회사예요.</p>")
    if not B["list"]:
        put("<p class='p'>아직 없어요. 회사 보기에서 한 곳씩 확인해 보세요.</p>")
        return
    xs = []
    with st.spinner("주가를 받는 중이에요."):
        for t, r in B["list"].items():
            p, _ = price_now(t)
            xs.append((p / r["buy"] - 1 if ok(p) else 9e9, t, r, p))
    for gap, t, r, p in sorted(xs, key=lambda x: x[0]):
        state = "주가 모름" if not ok(p) else "사도 되는 가격" if gap <= 0 else f"{pc(1 - r['buy'] / p)} 더 내려와야 해요"
        old = (D.kst_today() - dt.date.fromisoformat(r["date"])).days
        put(f"<div class='h'>{esc(t)} <span class='dim' style='font-size:.85rem;font-weight:500'>{esc(r['name'])}</span></div>")
        rows_html([("상태", state, "good" if gap <= 0 else ""), ("지금 / 매수 가격", f"{usd(p)} / {usd(r['buy'])}", ""),
                   ("점수 · 기록한 날", f"{r['score']}점 · {r['date']}", "wait" if old > 100 else "")])
        if old > 100:
            st.caption("기록한 지 100일이 넘었어요. 새 분기 실적으로 다시 계산해 보세요.")
        c1, c2 = st.columns(2)
        c1.button("다시 보기", key=f"o_{t}", on_click=go, args=(PAGES[0], t), width="stretch")
        c2.button("목록에서 빼기", key=f"d_{t}", on_click=drop_list, args=(t,), width="stretch")


# ═════════════════════════════════════════════
# 내 계좌
# ═════════════════════════════════════════════
def group_of(t):
    return next((g.replace("한국 ", "") for g, m in D.PEER_GROUPS.items() if t in m), "")


def page_account():
    put("<p class='big'>내 계좌</p>")
    hs, cash, p = my_account()
    if p["ok"]:
        put(f"<div class='co'>모두 합쳐서</div><div class='price'>${p['total']:,.0f}</div>")
        band = "good" if .15 <= p["cash"] <= .25 else "wait"
        rows_html([("현금 (목표 15~25%)", pc(p["cash"]), band), ("한국 주식 (30% 이하)", pc(p["kr"]), "good" if p["kr"] <= .3 else "bad")])
        for x in p["alerts"]:
            st.warning(x)
    elif p["missing"]:
        st.warning(f"{', '.join(p['missing'])}의 값을 받아오지 못해서 비중을 계산하지 못했어요.")
    else:
        put("<p class='p'>현금과 갖고 있는 주식을 넣으면 비중을 계산해요. 이 기록은 이 폰에만 저장돼요.</p>")
    for h in hs:
        s, why = E.sell_signal(h["price"], iv_of(h["ticker"]), h["shares"], h.get("broken"))
        if h["market"] == "KR":
            s, why = None, "한국 주식의 매도 기준은 한국판 문서를 따라요."
        put(f"<div class='h'>{esc(h['name'] or h['ticker'])}</div>")
        rows_html([("주 수 · 비중", f"{h['shares']:g}주 · {pc(p['w'][h['ticker']]) if p['ok'] else '모름'}", ""),
                   ("산 가격 → 지금", f"{usd(h['cost'])} → {usd(h['price'])}", ""), ("신호", s or "가격 기준 없음", "bad" if s and "팔기" in s else "")])
        st.caption(why)
    put("<div class='h'>현금</div>")
    c1, c2 = st.columns(2)
    for col, k, lab, step in ((c1, "cash_usd", "달러", 100.0), (c2, "cash_krw", "원", 10000.0)):
        with col:
            widget("number_input", lab, k, float(B[k]), lambda v, k=k: B.update({k: float(v or 0)}), min_value=0.0, step=step,
                   format="%.0f" if k == "cash_krw" else "%.2f")
    with st.expander("이미 갖고 있는 주식 넣기 · 고치기", expanded=not B["hold"]):
        with st.form("hold", clear_on_submit=True):
            mk = st.radio("시장", ["미국", "한국"], horizontal=True)
            code = st.text_input("미국은 티커, 한국은 종목코드 6자리")
            nm = st.text_input("이름 (비워도 돼요)")
            c1, c2 = st.columns(2)
            n = c1.number_input("주 수 (0이면 지우기)", min_value=0.0, step=1.0)
            cost = c2.number_input("산 가격 (1주, 미국은 달러·한국은 원)", min_value=0.0, step=1.0)
            grp = st.text_input("비슷한 회사끼리 묶을 이름 (비우면 자동)", placeholder="예: 카드·결제")
            if st.form_submit_button("저장", type="primary"):
                save_hold("KR" if mk == "한국" else "US", code, nm, n, cost, grp)


def save_hold(market, code, name, n, cost, grp):
    t = code.strip().upper().replace(".", "-")
    if market == "KR":
        if not (len(t) == 6 and t.isdigit()):
            st.error("한국 주식은 종목코드 6자리로 넣어 주세요. 예: 005930")
            return
        try:
            cost = cost / D.usd_krw(today())[0]
        except Exception:
            st.error("환율을 받아오지 못해서 저장하지 않았어요. 잠시 뒤 다시 해 주세요.")
            return
    else:
        try:
            r = D._us_row(t)
        except Exception:
            st.error("SEC 회사 목록을 받아오지 못해서 저장하지 않았어요. 잠시 뒤 다시 해 주세요.")
            return
        if r is None:
            st.error(f"'{t}' 티커를 찾지 못했어요.")
            return
        name = name or str(r["name"])
    old = next((h for h in B["hold"] if h["ticker"] == t), {})
    B["hold"] = [h for h in B["hold"] if h["ticker"] != t]
    if n > 0:
        B["hold"].append({"iv": old.get("iv"), "broken": old.get("broken", False), "ticker": t, "market": market, "name": name or old.get("name", ""),
                          "shares": n, "cost": cost or old.get("cost", 0.0), "group": grp.strip() or old.get("group") or group_of(t)})
    st.rerun()


# ═════════════════════════════════════════════
# 기록 (매매 일지 · 백업)
# ═════════════════════════════════════════════
def trade(side, t, n, price, why):
    """일지에 적고 보유 주식과 달러 현금도 함께 고쳐요. 문제가 있으면 이유를 돌려줘요."""
    h = next((x for x in B["hold"] if x["ticker"] == t), None)
    rec, flags = B["list"].get(t), []
    if side == "매수":
        if n * price > B["cash_usd"] + 1e-6:
            return f"달러 현금이 ${B['cash_usd']:,.2f}뿐이에요. 내 계좌에서 현금을 먼저 맞춰 주세요."
        if not rec:
            flags.append("구매 목록에 없는 회사")
        elif price > rec["buy"]:
            flags.append("매수 가격보다 비싸게 삼")
        if h:
            h["cost"] = (h["cost"] * h["shares"] + price * n) / (h["shares"] + n)
            h["shares"] += n
        else:
            r = D._us_row(t)
            if r is None:
                return f"'{t}' 티커를 찾지 못했어요."
            B["hold"].append({"ticker": t, "market": "US", "name": str(r["name"]), "shares": n, "cost": price, "group": group_of(t),
                              "broken": False, "iv": rec["iv"] if rec else None})
        B["cash_usd"] -= n * price
    else:
        if not h or h["shares"] < n:
            return f"{t}은(는) {h['shares'] if h else 0:g}주만 갖고 있어요."
        if h["market"] == "KR":
            return "한국 주식은 내 계좌에서 주 수와 원화 현금을 직접 고쳐 주세요."
        sig = E.sell_signal(price, iv_of(t), h["shares"], h.get("broken"))[0]
        if sig == "들고 있기":
            flags.append("매도 기준에 닿기 전에 팜")
        elif sig == "절반 팔기" and n > -(-h["shares"] // 2):
            flags.append("절반보다 많이 팜")
        h["shares"] -= n
        B["cash_usd"] += n * price
        if h["shares"] <= 0:
            B["hold"].remove(h)
    renew("cash_usd")
    B["log"].insert(0, {"date": today(), "side": side, "ticker": t, "n": n, "price": price, "why": why, "flags": flags})
    return None


def page_log():
    put("<p class='big'>기록</p><p class='p'>사고판 다음, 이유를 한 줄 적어요. 실제 주문은 증권사 앱에서 해요.</p>")
    saw = st.pills("오늘 이 회사 뉴스나 급등락을 봤나요?", ["아니요", "네, 봤어요"], key="saw")
    if saw == "네, 봤어요":
        st.warning("오늘은 결정하지 않는 날이에요. 최소 하루 지나고 다시 생각해요.")
    with st.form("trade"):
        side = st.radio("무엇을 했나요?", ["매수", "매도"], horizontal=True)
        t = st.text_input("미국 티커", placeholder="예: V")
        c1, c2 = st.columns(2)
        n = c1.number_input("주 수", min_value=0.0, value=1.0, step=1.0)
        price = c2.number_input("1주 가격 (달러)", min_value=0.0, step=1.0)
        why = st.text_input("이유 한 줄")
        if st.form_submit_button("기록하기", type="primary", width="stretch"):
            t = t.strip().upper().replace(".", "-")
            if saw is None:
                st.error("위 질문에 먼저 답해 주세요.")
            elif not t or n <= 0 or price <= 0 or len(why.strip()) < 5:
                st.error("티커, 주 수, 가격, 이유(5글자 이상)를 모두 적어 주세요.")
            else:
                try:
                    err = trade(side, t, n, price, why.strip() + (" (뉴스·급등락을 본 날)" if saw != "아니요" else ""))
                except Exception:
                    err = "회사 목록을 받아오지 못해서 기록하지 않았어요. 잠시 뒤 다시 해 주세요."
                if err:
                    st.error(err)
                else:
                    st.success("기록했어요. 내 계좌에도 반영했어요.")
    for x in B["log"]:
        put(f"<div class='rows' style='margin:.5rem 0'><div class='row'><span>{x['date']} · {esc(x['ticker'])} {x['side']}</span>"
            f"<span class='r'>{x['n']:g}주 · {usd(x['price'])}</span></div></div><p class='p'>{esc(x['why'])}</p>"
            + (f"<p class='p bad'>원칙과 다름: {esc(', '.join(x['flags']))}</p>" if x["flags"] else ""))
    put("<div class='h'>백업</div><p class='p'>기록은 이 폰의 이 브라우저에만 있어요. 폰을 바꾸거나 인터넷 기록을 지우면 사라지니 가끔 백업해 두세요.</p>")
    text = json.dumps(B, ensure_ascii=False)
    st.download_button("백업 파일 받기", text, file_name=f"5대원칙_백업_{today()}.json", mime="application/json", width="stretch")
    with st.expander("백업 되돌리기"):
        up = st.file_uploader("백업 파일", type=["json"])
        typed = st.text_area("또는 백업 글 붙여넣기", height=80)
        if st.button("지금 기록을 지우고 이 백업으로 바꾸기"):
            b = read_book(up.getvalue().decode("utf-8", "replace") if up else typed)
            if b is None:
                st.error("백업 내용을 읽지 못했어요. 지금 기록은 그대로예요.")
            else:
                for k in ["cash_usd", "cash_krw"] + [f"{t}|{k}" for x in (B, b) for t, a in x["ans"].items() for k in a]:
                    renew(k)
                st.session_state["book"] = b
                st.rerun()


{PAGES[0]: page_company, PAGES[1]: page_list, PAGES[2]: page_account, PAGES[3]: page_log}[page]()
finish()
