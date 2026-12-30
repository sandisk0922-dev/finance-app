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
esc = html.escape
ok = E.ok

DARK = st.context.theme.type == "dark"
INK = ("#74cfaa", "#08281d", "#1c3a2f", "#131614", "#f0f3f0", "#abb4ad", "#212622", "#333a35", "#ff9a94", "#f0b45c") if DARK else \
      ("#0b5f45", "#ffffff", "#e3f0ea", "#ffffff", "#181c19", "#59615b", "#f1f4f1", "#dde2dd", "#c2302b", "#9a5b00")
st.markdown("<style>:root { " + " ".join(f"--{k}: {v};" for k, v in zip(
    ("main", "on", "tint", "bg", "ink", "sub", "soft", "line", "bad", "wait"), INK)) + " --good: var(--main); }</style>", unsafe_allow_html=True)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600;700&display=swap');
html, body, .stApp :not([data-testid="stIconMaterial"]) { font-family: 'IBM Plex Sans KR', 'Malgun Gothic', sans-serif; }
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stHeader"], footer { display: none !important; }
.block-container { padding: 1rem 1.25rem 7rem !important; max-width: 640px; }
.stMarkdown p, .stMarkdown li { word-break: keep-all; }
.good { color: var(--good); } .bad { color: var(--bad); } .wait { color: var(--wait); } .dim { color: var(--sub); }
.stMarkdown p.big { font-size: 1.72rem; line-height: 1.35; font-weight: 700; letter-spacing: -.03em; margin: 0; }
.co { font-size: 1rem; color: var(--sub); }
.h { font-size: 1.15rem; font-weight: 700; margin: 1.2rem 0 .15rem; letter-spacing: -.01em; }
.stMarkdown p.p { font-size: 1rem; line-height: 1.55; color: var(--sub); margin: .2rem 0 .4rem; }
.stMarkdown p.p.wait { color: var(--wait); }
.stMarkdown p.p.good { color: var(--good); font-weight: 600; }
.stMarkdown p.won { font-size: 1.05rem; font-weight: 500; margin: 0 0 .6rem; }
.price { font-size: 3rem; font-weight: 700; letter-spacing: -.04em; line-height: 1.2; font-variant-numeric: tabular-nums; }
.price.m { font-size: 2.5rem; }
.rows { margin: .5rem 0; }
.row { display: flex; justify-content: space-between; align-items: center; gap: 14px; min-height: 50px; font-size: 1.05rem; font-weight: 500; }
.row .r { font-weight: 600; text-align: right; flex: none; max-width: 60%; font-variant-numeric: tabular-nums; }
.row small { display: block; font-size: .875rem; font-weight: 400; color: var(--sub); }
.cut { height: 1px; background: var(--line); margin: .7rem 0; }
.box { background: var(--tint); border-radius: 6px; padding: 14px 16px; margin: .6rem 0; }
.box b { display: block; font-size: 1.05rem; font-weight: 700; } .box span { font-size: .95rem; }
.score { display: flex; gap: 4px; margin: 1rem 0 .6rem; }
.score i { flex: 1; height: 12px; border-radius: 2px; background: var(--line); } .score i.on { background: var(--main); }
details.it { padding: 9px 0; }
details.it summary { list-style: none; cursor: pointer; }
details.it summary::-webkit-details-marker { display: none; }
.it .top { display: flex; justify-content: space-between; align-items: center; gap: 12px; font-size: 1.05rem; font-weight: 500; }
.it .top > b { font-weight: 700; white-space: nowrap; }
.it small { display: block; font-size: .9rem; font-weight: 400; color: var(--sub); }
.it .more { font-size: 1rem; line-height: 1.55; background: var(--soft); border-radius: 6px; padding: 13px 16px; margin-top: 8px; word-break: keep-all; }
.bar { height: 8px; border-radius: 4px; background: var(--line); margin-top: 7px; } .bar i { display: block; height: 8px; border-radius: 4px; background: var(--main); }
.gauge { position: relative; height: 96px; margin-top: .6rem; }
.gauge * { position: absolute; }
.gauge .all, .gauge .buy { left: 0; top: 40px; height: 12px; border-radius: 6px; } .gauge .all { right: 0; background: var(--line); } .gauge .buy { background: var(--main); }
.gauge .pin { top: 35px; width: 22px; height: 22px; box-sizing: border-box; border-radius: 50%; border: 6px solid var(--ink); background: var(--bg); transform: translateX(-50%); }
.gauge .now { top: 6px; transform: translateX(-50%); white-space: nowrap; font-size: .95rem; font-weight: 600; }
.gauge .zone { left: 0; top: 62px; font-size: .95rem; font-weight: 600; color: var(--main); }
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] { min-height: 56px; border-radius: 6px; background: var(--main); border-color: var(--main); color: var(--on) !important; }
.stApp button[kind="primary"] p, .stApp button[kind="primaryFormSubmit"] p { font-size: 1.1rem; font-weight: 700; color: var(--on); }
.stApp button[kind="primary"]:disabled { background: var(--soft); border-color: var(--line); } .stApp button[kind="primary"]:disabled p { color: var(--sub); }
.stApp button[kind="secondary"] { min-height: 46px; }
.st-key-reset button p, .st-key-reset_yes button p { color: var(--bad); } .st-key-reset_yes button { border-color: var(--bad) !important; }
.stApp input { min-height: 48px; font-size: 1.05rem !important; }
/* 아래쪽 메뉴 */
.st-key-nav { position: fixed !important; left: 0; right: 0; bottom: 0; z-index: 999; padding: 4px 8px calc(8px + env(safe-area-inset-bottom));
  background: var(--bg); border-top: 1px solid var(--line); width: 100% !important; gap: 0 !important; flex-wrap: nowrap !important; justify-content: center; }
.st-key-nav > div { flex: 1 1 0 !important; min-width: 0 !important; max-width: 128px; width: auto !important; }
.st-key-nav button { width: 100%; min-height: 56px; padding: 0 !important; border: 0; color: var(--sub) !important; background: none !important; }
.st-key-nav button > div, .st-key-nav button > div > span { flex-direction: column; gap: 2px; align-items: center; }
.st-key-nav button p { font-size: .81rem; font-weight: 500; white-space: nowrap; }
.st-key-nav button [data-testid="stIconMaterial"] { font-size: 1.5rem; margin: 0; }
/* 통째로 눌리는 칸: 글 위에 투명한 버튼을 덮어요 */
[class*="st-key-tap_"] { position: relative; gap: 0 !important; }
[class*="st-key-tap_"] > .stElementContainer:has(.stButton) { position: absolute !important; inset: 0; width: 100% !important; height: 100% !important; z-index: 2; }
[class*="st-key-tap_"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-tap_"] .stButton, [class*="st-key-tap_"] .stButton > div, [class*="st-key-tap_"] .stTooltipIcon { width: 100% !important; height: 100% !important; }
[class*="st-key-tap_"] .stButton button { width: 100%; height: 100%; min-height: 0; background: none !important; border-color: transparent !important; }
[class*="st-key-tap_"] .stButton button p { opacity: 0; }
[class*="st-key-tap_"] .stButton button:focus-visible { outline: 3px solid var(--main); outline-offset: -3px; }
/* 네 칸 시작 화면 */
.st-key-home { display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 !important; margin: .4rem -1.25rem 0; width: calc(100% + 2.5rem) !important; max-width: none !important; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.st-key-home > div { width: auto !important; min-width: 0; }
.st-key-home [class*="st-key-tap_"], .st-key-home .stMarkdown, .st-key-home .stElementContainer { height: 100%; }
.tile { box-sizing: border-box; height: max(268px, calc((100dvh - 176px) / 2)); padding: 18px 16px 16px; display: flex; flex-direction: column; color: var(--ink); overflow: hidden; }
.tile.a { background: var(--main); color: var(--on); } .tile.c { border-right: 1px solid var(--line); } .tile.c, .tile.d { border-top: 1px solid var(--line); }
.tile .t { font-size: 1rem; font-weight: 600; } .tile .q { font-size: min(1.6rem, 6.3vw); line-height: 1.35; font-weight: 700; letter-spacing: -.03em; margin-top: 16px; word-break: keep-all; }
.tile .n { font-size: 1.8rem; line-height: 1.3; font-weight: 700; letter-spacing: -.03em; margin-top: 16px; font-variant-numeric: tabular-nums; }
.tile .s { font-size: .92rem; line-height: 1.45; opacity: .82; word-break: keep-all; } .tile .e { margin-top: auto; }
.tile .li { display: flex; justify-content: space-between; gap: 8px; font-size: .94rem; line-height: 1.9; white-space: nowrap; } .tile .li b { font-weight: 600; }
.tile .li span { overflow: hidden; text-overflow: ellipsis; } .tile.a .e { border-top: 1px solid var(--on); padding-top: 10px; }
.tile svg, .fx svg { display: block; width: 100%; overflow: visible; }
/* 다섯 단계 */
.step { display: flex; align-items: center; gap: 14px; min-height: 44px; font-size: 1.05rem; font-weight: 500; }
.step i { flex: none; width: 30px; height: 30px; border-radius: 6px; display: flex; align-items: center; justify-content: center; font-style: normal; font-size: .95rem; font-weight: 700; background: var(--soft); color: var(--sub); }
.step span { flex: 1; } .step b { font-weight: 600; text-align: right; }
.step.done i { background: var(--tint); color: var(--main); } .step.now i { background: var(--main); color: var(--on); } .step.now { font-weight: 700; } .step.later { color: var(--sub); }
table.q4 { width: 100%; border-collapse: collapse; font-size: .9rem; font-variant-numeric: tabular-nums; margin: .4rem 0; }
.stMarkdown table.q4 th, .stMarkdown table.q4 td { border: 0; border-bottom: 1px solid var(--line); padding: 8px 2px; text-align: right; white-space: nowrap; color: var(--ink); }
.stMarkdown table.q4 th { font-weight: 400; font-size: .81rem; color: var(--sub); } .stMarkdown table.q4 :is(th, td):first-child { text-align: left; }
.stMarkdown table.q4 .sum td { font-weight: 700; border-bottom: 0; }
/* 분기 막대와 뉴스 */
.qs { display: block; width: 100%; margin: .3rem 0 .8rem; } .qs text { font-size: 11.5px; fill: var(--sub); text-anchor: middle; font-variant-numeric: tabular-nums; }
.qs text.on { fill: var(--ink); font-weight: 700; } .qs rect { fill: var(--main); opacity: .38; } .qs rect.on { opacity: 1; } .qs rect.neg { fill: var(--bad); }
.qs line { stroke: var(--line); stroke-width: 1; }
.stMarkdown a.news { display: block; padding: 12px 0; border-bottom: 1px solid var(--line); color: var(--ink) !important; text-decoration: none !important;
  font-size: 1.05rem; font-weight: 500; line-height: 1.45; word-break: keep-all; overflow-wrap: anywhere; }
.news small { display: block; font-size: .875rem; font-weight: 400; color: var(--sub); margin-top: 3px; }
.stElementContainer:has(> .stMarkdown style) { display: none; }
.st-key-store { position: absolute !important; width: 1px !important; height: 1px !important; overflow: hidden; opacity: 0; }
</style>
""", unsafe_allow_html=True)


def put(s):
    st.markdown(s, unsafe_allow_html=True)


def usd(v):
    return f"${v:,.2f}" if ok(v) else "모름"


def pc(v, plus=False):
    return (f"{v * 100:+,.1f}%" if plus else f"{v * 100:,.1f}%") if ok(v) else "모름"


def today():
    return D.kst_today().isoformat()


def rate():
    """오늘 1달러 = 몇 원. 못 받으면 None (화면에서 원화 줄만 빼요). 실패하면 2분 동안은 다시 시도하지 않아요."""
    if time.time() - st.session_state.get("fx_fail", 0) < 120:
        return None
    try:
        return D.usd_krw(today())[0]
    except Exception:
        st.session_state["fx_fail"] = time.time()
        return None


def won(v):
    """달러 → '약 37만 7,000원'. 환율을 모르면 빈 글"""
    k = rate() if ok(v) else None
    if not k:
        return ""
    w = v * k
    if w >= 1e8:
        return f"약 {w / 1e8:,.1f}억 원"
    if w >= 1e6:
        return f"약 {round(w / 1e4):,}만 원"
    w = round(w / 100) * 100 if w >= 1e4 else round(w)
    man, rest = divmod(int(w), 10000)
    return "약 " + (f"{man}만 " if man else "") + (f"{rest:,}원" if rest or not man else "원")


KO_OF = {}
for _k, _v in D.KO_NAMES.items():
    KO_OF.setdefault(_v, _k)


def nm(t, name=""):
    """티커 → 부르는 이름 (한글 이름이 없으면 티커)"""
    return KO_OF.get(t) or name or t


# ─────────────────────────────────────────────
# 내 기록: 이 폰(브라우저) 안에만 저장해요. 서버에는 남지 않아요.
# ─────────────────────────────────────────────
EMPTY = {"v": 1, "ans": {}, "list": {}, "hold": [], "cash_usd": 0.0, "cash_krw": 0.0, "log": [],
         "base": {}, "dep": []}  # base = 처음 투자 자본 {date, usd, krw}, dep = 그 뒤에 넣거나 뺀 돈 [{date, usd, krw}] (뺀 돈은 -)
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
    mark = f"{s}점" if ok(s) and s is not True else "확인 필요" if s == "확인" else s
    need = s in ("확인", "탈락", 0)  # 문제가 있을 때는 이유를 접지 않고 바로 보여줘요
    why = esc(it["why"])
    put(f"<details class='it'><summary><div class='top'><span>{name}<small>{esc(it['value'])}</small></span><b class='{tone(s)}'>{mark}</b></div>"
        + (f"<small>{why}</small>" if need else "") + "</summary>"
        + f"<div class='more'>{'' if need else why + '<br><br>'}{esc(TERMS[name])}</div></details>")


def tap(key, body, label, fn, *args):
    """통째로 눌리는 칸. label은 화면을 읽어 주는 기능용 이름이에요."""
    with st.container(key=f"tap_{key}"):
        put(body)
        st.button(label, key=f"b_{key}", on_click=fn, args=args, width="stretch")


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


def tuned(t, c):
    """(10년 표, 최근 1년). 인수 무형자산 상각을 직접 넣었으면, 최근 감가상각에서 차지하는 몫만큼 모든 해에서 빼요"""
    rows, last, m = c["rows"], c["ttm"] or c["rows"][-1], B["ans"].get(t, {}).get("amort_m")
    if m is None or not ok(last.get("da")) or last["da"] <= 0:
        return rows, last
    part = min(m * 1e8 / last["da"], 1.0)

    def cut(r):
        return dict(r, amort_out=r["da"] * part, amort_why="", da_own=r["da"] * (1 - part)) if ok(r.get("da")) else r
    return [cut(r) for r in rows], cut(last)


def judge(t, c):
    """원칙 2 전체. 결과: 통과 기준, 점수, 합격 여부 (raw = 자동 판정)"""
    a = B["ans"].get(t, {})
    kind, (rows, last) = a.get("kind") or c["kind"], tuned(t, c)
    norm = a.get("norm", True)
    cash = E.gate_cash(rows, norm)
    if kind in ("은행", "손해보험"):
        cash = E.ask("금융회사", "예금·보험료 때문에 현금흐름이 크게 흔들려요. 원칙에 금융회사용 기준이 없어서 직접 봐야 해요.", inflated=False)
    raw_g = {"본업": E.gate_profit(rows), "현금": cash}
    raw_s = {
        "효율": E.score_return(rows, kind),
        "빚": E.score_debt(c["bs"], last, kind, c["ever_debt"], a.get("cet1"), a.get("combined"), a.get("good_cl")),
        "주주 몫": E.score_holders(rows, last, *((c["shares_q"] or {}).get(x) for x in ("n", "ago"))),
        "해자": E.score_moat(rows, kind, a.get("peer"), {"a": a.get("moat_a"), "b": a.get("moat_b")}),
    }
    g = {k: settled(t, k, v) for k, v in raw_g.items()}
    s = {k: settled(t, k, v) for k, v in raw_s.items()}
    return {"kind": kind, "g": g, "s": s, "raw": {**raw_g, **raw_s}, "v": E.verdict(g, s), "norm": norm and cash["inflated"],
            "spared": norm and not cash["inflated"] and E.cash_inflated([dict(r, da_own=r.get("da")) for r in rows]),
            "inflated": cash["inflated"]}


def get_prices(t, market="US"):
    """주가 받기. 실패하면 2분 동안은 다시 시도하지 않아서, 버튼을 누를 때마다 느려지는 걸 막아요."""
    bad = st.session_state.setdefault("price_fail", {})
    at, why = bad.get((t, market), (0, ""))
    if time.time() - at < 120:
        raise D.PriceError(why)
    try:
        return D.prices(t, market)
    except Exception as e:
        # PriceError의 글만 화면에 보여도 되는 이유예요
        why = str(e) if isinstance(e, D.PriceError) else NO_PRICE
        bad[(t, market)] = (time.time(), why)
        raise D.PriceError(why) from None


NO_PRICE = "주가를 받아오지 못했어요."


def price_why(t, market="US"):
    """방금 주가를 못 받은 이유"""
    return st.session_state.get("price_fail", {}).get((t, market), (0, NO_PRICE))[1]


def closes_fn(s):
    def f(d):
        w = s[(s.index.date <= d) & (s.index.date >= d - dt.timedelta(days=10))] if s is not None and len(s) else []
        return float(w.iloc[-1]) if len(w) else None
    return f


def price_out(t, c, j, hist, splits, t10):
    """원칙 3 전체"""
    a = B["ans"].get(t, {})
    k = later_split(c, splits)
    rows, last = tuned(t, c)
    bank = j["kind"] == "은행"
    if bank:  # 은행은 FCF 대신 순이익의 80%
        rows, last = [E.as_bank(r) for r in rows], E.as_bank(last)
    rows = [dict(r, shares=r["shares"] * k if ok(r.get("shares")) else None) for r in rows]
    n = a.get("shares_m") or 0
    shares = n * 1e6 if n else (c["shares_now"] * k if ok(c["shares_now"]) else None)
    oe_all = E.owner_earnings(last, j["norm"])
    three = [E.owner_earnings(r, j["norm"]) for r in rows[-3:]]
    oe = oe_all / shares if ok(oe_all) and ok(shares) and shares > 0 else None
    # 3년 평균도 같은 주식 수(가장 최근 분기)로 나눠요
    avg3 = sum(three) / 3 / shares if len(three) == 3 and all(ok(x) for x in three) and ok(shares) and shares > 0 else None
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
        v = {"ok": False, "why": "이 회사는 최근 분기의 희석 주식 수를 한 숫자로 공시하지 않아요. 원칙 3의 '숫자 직접 고치기'에 보고서의 희석 주식 수를 넣어 주세요."}
    return dict(v, oe=base, oe_now=oe, avg3=avg3, hot=hot, gr=gr, g=g, shares=shares, mono=mono, t10=t10, last=last, bank=bank, norm=j["norm"], spared=j["spared"], split=k)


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
    except D.PriceError as e:
        return None, str(e)
    except Exception:
        return None, "환율을 받아오지 못했어요."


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


HOME, COMP, LIST, ACC, LOG, FX = "홈", "회사 보기", "구매 목록", "내 계좌", "기록", "환율"
NAV = [(HOME, "grid_view"), (COMP, "search"), (LIST, "list"), (ACC, "account_balance_wallet"), (LOG, "edit")]


def go(page, t=None):
    st.session_state["now_page"] = page
    st.session_state["now_step"] = None
    st.session_state["ask_reset"] = False
    if t:
        hold("q", t)


def to_step(i):
    st.session_state["now_step"] = i


# ─── 아래쪽 메뉴 ───
page = st.session_state.setdefault("now_page", COMP if st.query_params.get("q") else HOME)
with st.container(key="nav", horizontal=True):
    for _i, (_p, _icon) in enumerate(NAV):
        st.button(_p, key=f"nav_{_i}", icon=f":material/{_icon}:", type="tertiary", on_click=go, args=(_p,), width="stretch")
_on = next((i for i, (p, _) in enumerate(NAV) if p == page), 0)
put(f"<style>.st-key-nav_{_on} button, .st-key-nav_{_on} button p {{ color: var(--ink) !important; font-weight: 700 !important; }}</style>")


def back(label, fn, *args):
    st.button(label, key="back", icon=":material/arrow_back_ios_new:", type="tertiary", on_click=fn, args=args)


# ═════════════════════════════════════════════
# 시작 화면 (네 칸)
# ═════════════════════════════════════════════
def spark(s, h):
    """작은 선 그래프"""
    lo, hi = min(s), max(s)
    xy = [(4 + i * 152 / (len(s) - 1), h - 6 - (v - lo) / ((hi - lo) or 1) * (h - 12)) for i, v in enumerate(s)]
    d = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f} {y:.1f}" for i, (x, y) in enumerate(xy))
    return (f"<svg viewBox='0 0 160 {h}' role='img' aria-label='최근 한 달 환율 흐름'><path d='{d}' fill='none' stroke='var(--main)' stroke-width='2' "
            f"stroke-linejoin='round' stroke-linecap='round'/><circle cx='{xy[-1][0]:.1f}' cy='{xy[-1][1]:.1f}' r='3' fill='var(--main)'/></svg>")


def fx_month():
    try:
        return D.usd_krw_month(today())
    except Exception:
        return []


def fx_change(k, m):
    """직전 거래일과 비교한 글. 두 자료가 안 맞으면(출처가 다르면) 말하지 않아요."""
    if not k or len(m) < 2 or abs(m[-1][1] / k - 1) > 0.002:
        return ""
    d = m[-1][1] - m[-2][1]
    return "직전 거래일과 같아요" if abs(d) < 0.005 else f"직전 거래일보다 {abs(d):,.2f}원 {'올랐어요' if d > 0 else '내렸어요'}"


def tile_list():
    if not B["list"]:
        return "아직<br>비어 있어요", "살 가격을 기록한 회사가 여기 모여요"
    xs = []
    for t, r in B["list"].items():
        p, _ = price_now(t)
        xs.append((p / r["buy"] - 1 if ok(p) else 9e9, t, r, p))
    xs.sort(key=lambda x: x[0])
    n = sum(1 for x in xs if x[0] <= 0)
    if all(not ok(x[3]) for x in xs):
        head = "주가를<br>못 받았어요"
    else:
        head = f"{n}곳이<br>살 가격이에요" if n else f"{len(xs)}곳을<br>기다려요"
    return head, "".join(f"<div class='li'><span>{esc(nm(t, r['name']))}</span><b>{'모름' if not ok(p) else '살 가격' if g <= 0 else pc(1 - r['buy'] / p) + ' 남음'}</b></div>"
                         for g, t, r, p in xs[:3])


def tile_account():
    hs, cash, p = my_account()
    if p["ok"]:
        c = p["cash"]
        say = "목표 15~25% 안이에요" if .15 <= c <= .25 else "목표 15%보다 적어요" if c < .15 else "목표 25%보다 많아요"
        return (f"${p['total']:,.0f}", won(p["total"]), f"<div class='li'><span>현금</span><b>{pc(c)}</b></div><div class='bar'><i style='width:{min(100, c * 100):.0f}%'></i></div>"
                f"<div class='s' style='margin-top:8px'>{say}</div>")
    if p["missing"]:
        return "모름", "", f"<div class='s'>{esc(', '.join(p['missing']))}의 값을 못 받았어요</div>"
    return "$0", "", "<div class='s'>처음 한 번만 투자 자본과 산 주식을 넣어요</div>"


def page_home():
    d = D.kst_today()
    put(f"<p class='big' style='font-size:1.35rem'>{d.month}월 {d.day}일 {'월화수목금토일'[d.weekday()]}요일</p>")
    last = B.get("last") if isinstance(B.get("last"), dict) else None
    with st.spinner("오늘 값을 받는 중이에요."):
        k, m = rate(), fx_month()
        l_head, l_rows = tile_list()
        total, total_won, a_rows = tile_account()
    with st.container(key="home"):
        tap("comp", "<div class='tile a'><div class='t'>회사 보기</div><div class='q'>어떤 회사를<br>볼까요?</div>"
            + (f"<div class='e'><div class='s'>최근에 본 회사</div><div class='t'>{esc(nm(str(last.get('t')), str(last.get('name'))))}</div></div>" if last else
               "<div class='e s'>다섯 가지 원칙으로 하나씩 확인해요</div>") + "</div>", "회사 보기", go, COMP)
        tap("list", f"<div class='tile b'><div class='t'>구매 목록</div><div class='q'>{l_head}</div><div class='e s'>{l_rows}</div></div>", "구매 목록", go, LIST)
        tap("acc", f"<div class='tile c'><div class='t'>내 계좌</div><div class='n'>{total}</div><div class='s'>{total_won}</div><div class='e'>{a_rows}</div></div>",
            "내 계좌", go, ACC)
        tap("fx", f"<div class='tile d'><div class='t'>환율</div><div class='n'>{f'{k:,.2f}원' if k else '모름'}</div><div class='s'>{'1달러 기준' if k else '환율을 못 받았어요'}</div><div class='e'>"
            + (spark([v for _, v in m], 44) if len(m) > 1 else "") + f"<div class='s' style='margin-top:6px'>{fx_change(k, m)}</div></div></div>", "환율", go, FX)


# ═════════════════════════════════════════════
# 환율
# ═════════════════════════════════════════════
def page_fx():
    back("홈", go, HOME)
    with st.spinner("환율을 받는 중이에요."):
        k, m = rate(), fx_month()
    if not k:
        st.warning("환율을 받아오지 못했어요. 잠시 뒤 다시 열어 주세요.")
        return
    _, src, day = D.usd_krw(today())
    put(f"<div class='co'>1달러</div><div class='price m'>{k:,.2f}원</div><p class='p'>{fx_change(k, m)}</p>")
    if len(m) > 1:
        put(f"<div class='fx'>{spark([v for _, v in m], 56)}</div><div class='row dim' style='font-size:.9rem;min-height:30px'><span>{m[0][0]}</span><span>{m[-1][0]}</span></div>")
    put("<div class='h'>바꿔 보기</div>")
    ss = st.session_state
    ss.setdefault("fx_usd", 100.0)

    def from_usd(v):
        ss["fx_usd"] = float(v or 0)
        renew("fxk")

    def from_krw(v):
        ss["fx_usd"] = float(v or 0) / k
        renew("fxu")
    widget("number_input", "달러", "fxu", round(ss["fx_usd"], 2), from_usd, min_value=0.0, step=10.0, format="%.2f")
    widget("number_input", "원", "fxk", float(round(ss["fx_usd"] * k)), from_krw, min_value=0.0, step=10000.0, format="%.0f")
    put(f"<p class='p'>살 가격은 달러로 정하고, 원은 참고로만 보여요. 은행에서 바꿀 때는 수수료 때문에 조금 달라요. 출처: {esc(src)} {esc(day)}</p>")


# ═════════════════════════════════════════════
# 회사 보기
# ═════════════════════════════════════════════
def page_company():
    step = st.session_state.setdefault("now_step", None)
    q = str(st.session_state.get("now_q", st.query_params.get("q", "")) or "").strip()
    if not q:
        put("<p class='big' style='margin:1.6rem 0 .8rem'>어떤 회사를 볼까요?</p>")
    if step is None or not q:
        q = (remember("text_input", "회사 검색", "q", st.query_params.get("q", ""), label_visibility="collapsed",
                      placeholder="회사 이름이나 티커 (예: 비자, V)") or "").strip()
    if not q:
        if "q" in st.query_params:
            del st.query_params["q"]
        seen = [t for t in reversed(list(B["ans"])) if t][:4]
        if seen:
            put("<div class='h' style='margin-top:1.8rem'>전에 본 회사</div>")
            for t in seen:
                r = B["list"].get(t)
                tap(f"seen_{t}", f"<div class='row' style='min-height:62px'><span>{esc(nm(t))}<small>{esc(t)}</small></span>"
                    f"<span class='r good'>{'살 가격 ' + usd(r['buy']) if r else '이어서 보기'}</span></div>", nm(t), go, COMP, t)
        else:
            put("<p class='p'>미국 상장 회사 하나를 넣으면 다섯 가지 원칙을 차례로 확인해요. 주가는 살 가격을 먼저 정한 다음에 보여 드려요.</p>")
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
            col.button(x["label"], key=f"c{i}", on_click=go, args=(COMP, x["pick"]), width="stretch")
    try:
        with st.spinner(f"{t}의 10년 치 공시를 읽는 중이에요."):
            c = D.load_us(int(row["cik"]), t, str(row["name"]))
    except Exception:
        st.error("SEC 자료를 받아오지 못했어요. 잠시 뒤 다시 해 주세요.")
        return
    if not c["ok"]:
        who = {"cik": int(row["cik"]), "name": str(row["name"])}
        if step in EXTRA:
            back(nm(t, who["name"]), to_step, None)
            EXTRA[step][1](t, who)
        else:
            st.warning(f"{t}: {c['msg']}")
            for k in EXTRA:
                tap_extra(k)
        return
    B["ans"].setdefault(t, {})
    a = B["ans"][t]
    B["last"] = {"t": t, "name": c["name"]}
    if st.session_state.get("step_for") != t:
        st.session_state["step_for"] = t
        if step is not None:
            st.session_state["now_step"] = step = None
            st.rerun()
    if step in EXTRA:  # 주가를 쓰지 않는 화면이라, 유료 주가를 묻기 전에 먼저 그려요
        back(nm(t, c["name"]), to_step, None)
        EXTRA[step][1](t, c)
        return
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
        head, sub = "좋은 회사예요.\n이제 살 가격을 정해요", f"10점 만점에 {v2['total']}점이에요."
    elif not ok(now):
        head, sub = "좋은 회사예요", price_why(t)
    elif now <= rec["buy"]:
        head, sub = "사도 되는 가격이에요", f"지금 {usd(now)}, 기록한 살 가격은 {usd(rec['buy'])}예요."
    else:
        head, sub = "좋은 회사지만\n아직 비싸요", f"{pc(1 - rec['buy'] / now)} 더 내려오면 살 수 있어요."
    if step is not None:
        back(nm(t, c["name"]), to_step, None)
        [lambda: step1(t, c, listed), lambda: step2(t, c, j), lambda: step3(t, c, j, val, rec, now, ready, out, t_src, t_day, p_src),
         lambda: step4(t, rec, now), lambda: step5(t, held, now, rec)][step]()
        if (step == 0 and g1 == "통과") or (step == 1 and ready):
            put("<div style='height:.6rem'></div>")
            st.button(("다음: 시험 결과 보기", "다음: 살 가격 정하기")[step], key="next", type="primary", width="stretch", on_click=to_step, args=(step + 1,))
        return
    put(f"<div class='co' style='margin-top:.4rem'>{esc(nm(t))} · {esc(c['name'])}</div><p class='big {'bad' if out else ''}'>{esc(head).replace(chr(10), '<br>')}</p><p class='p'>{esc(sub)}</p>")
    if rec and not out and ok(now):
        gauge(now, rec["buy"])
    if rec and out:
        st.warning("구매 목록에 있던 회사인데 이제 기준을 벗어났어요. 예외 없이 목록에서 빼는 게 원칙이에요.")
        if st.button("구매 목록에서 빼기", type="primary"):
            drop_list(t)
            st.rerun()
    s2 = {"합격": f"{v2['total']}점 합격", "탈락": "탈락", "확인": f"{v2['total']}점 + 확인 {len(v2['waits'])}개"}[v2["state"]]
    sig = E.sell_signal(now, iv_of(t), held["shares"], held.get("broken")) if held else None
    steps = [("아는 회사인가", f"답할 것 {len(g1_left)}개" if g1 == "확인" else g1, g1 == "통과"),
             ("좋은 회사인가", s2, v2["state"] == "합격"),
             ("싸게 사는가", ("살 가격 " + usd(rec["buy"])) if rec else ("할 차례" if ready else "앞 단계 먼저" if not out else "해당 없음"), bool(rec)),
             ("얼마나 담나", f"{held['shares']:g}주 보유" if held else "보유 없음", bool(held)),
             ("언제 파나", (sig[0] or "판단 못 함") if sig else "보유 없음", bool(sig and sig[0] == "들고 있기"))]
    # 지금 할 단계: 앞에서부터 아직 안 끝난 첫 단계 (탈락했으면 탈락한 단계)
    cur = next((i for i, x in enumerate(steps[:4]) if not x[2]), 4)
    if out:
        cur = next((i for i, x in enumerate(steps[:2]) if x[1] == "탈락"), cur)
    waiting = bool(rec) and not held and not out and (not ok(now) or now > rec["buy"])  # 아직 비싸면 사는 단계로 이끌지 않아요
    if waiting and cur == 3:
        cur = 2
    put("<div style='height:.6rem'></div>")
    for i, (name, say, done) in enumerate(steps):
        bad = say == "탈락" or "팔기" in say
        cls = "done" if done else "now" if i == cur and not waiting else "later"
        tap(f"step{i}", f"<div class='step {cls}'><i>{'✓' if done else i + 1}</i><span>{name}</span>"
            f"<b class='{'bad' if bad else 'good' if done or i == cur else ''}'>{say}</b></div>", f"{i + 1}. {name}", to_step, i)
    say = ["두 가지 질문에 답하기", "시험 결과 보기", "살 가격 다시 보기" if rec else "살 가격 정하기", "몇 주 담을지 보기", "언제 팔지 보기"][cur]
    if out:
        say = "탈락한 이유 보기"
    put("<div style='height:.6rem'></div>")
    st.button(say, key="cta", type="primary", width="stretch", on_click=to_step, args=(cur,))
    put("<div class='h' style='margin-top:1.6rem'>더 알아보기</div>")
    for k in EXTRA:
        tap_extra(k)


# ─── 분기 실적 ───
def eok(v):
    """1억 달러 단위 숫자 (단위 글은 따로 붙여요)"""
    if not ok(v):
        return "모름"
    x = v / 1e8
    return f"{x:,.0f}" if abs(x) >= 100 else f"{x:,.1f}" if abs(x) >= 1 else f"{x:,.2f}"


def bars(name, ends, vals, fmt):
    """분기 막대. 마지막 분기만 진하게, 손실은 0 아래로 그려요."""
    got = [v for v in vals if ok(v)]
    if not got:
        put("<p class='p'>공시에 이 숫자가 없어요.</p>")
        return
    hi, lo, w = max(got + [0]), min(got + [0]), 350 / len(vals)
    y = lambda v: 18 + (hi - v) / ((hi - lo) or 1) * 100  # noqa: E731
    out = ""
    for i, (d, v) in enumerate(zip(ends, vals)):
        x, on = i * w + w / 2, "on" if i == len(vals) - 1 else ""
        if ok(v):
            out += (f"<rect class='{on} {'neg' if v < 0 else ''}' x='{x - 13:.1f}' y='{min(y(v), y(0)):.1f}' width='26' height='{max(1, abs(y(v) - y(0))):.1f}' rx='2'/>"
                    f"<text class='{on}' x='{x:.1f}' y='{y(v) - 5 if v >= 0 else y(v) + 13:.1f}'>{fmt(v)}</text>")
        else:
            out += f"<text x='{x:.1f}' y='{y(0) - 5:.1f}'>모름</text>"
        out += f"<text class='{on}' x='{x:.1f}' y='152'>{d:%y}.{d.month}</text>"
    say = ", ".join(f"{d.year}년 {d.month}월 {fmt(v) if ok(v) else '모름'}" for d, v in zip(ends, vals))
    put(f"<svg class='qs' viewBox='0 0 350 156' role='img' aria-label='{name}: {say}'><line x1='0' x2='350' y1='{y(0):.1f}' y2='{y(0):.1f}'/>{out}</svg>")


def versus(now, ago):
    """1년 전 같은 분기와 비교한 글과 색. 적자가 끼면 몇 %인지 말하지 않아요."""
    if not ok(now) or not ok(ago):
        return "1년 전 자료 없음", "dim"
    if ago <= 0 or now <= 0:
        return ("흑자로 바뀜", "good") if now > 0 else ("적자로 바뀜", "bad") if ago > 0 else ("계속 적자", "bad")
    g = now / ago - 1
    return ("1년 전과 비슷", "") if abs(g) < .005 else (f"1년 전보다 {abs(g) * 100:,.0f}% {'늘었어요' if g > 0 else '줄었어요'}", "good" if g > 0 else "bad")


def page_quarter(t, c):
    try:
        with st.spinner("분기 실적을 읽는 중이에요."):
            qs = D.load_quarters(c["cik"])
    except Exception:
        st.error("SEC 자료를 받아오지 못했어요. 잠시 뒤 다시 해 주세요.")
        return
    if not qs:
        put("<p class='big'>분기 실적이 없어요</p><p class='p'>해외 회사는 1년에 한 번만 자세한 숫자를 내기도 해요. '뉴스와 공시'에서 회사가 낸 글을 볼 수 있어요.</p>")
        return
    n, ends = qs[-1], [q["end"] for q in qs]
    say, cls = versus(n["rev"], n["rev_ago"])
    head = {"good": "매출이 늘었어요", "bad": "매출이 줄었어요", "": "매출이 비슷해요"}.get(cls, "최근 분기 실적이에요") if ok(n["rev"]) and n["rev"] > 0 else "최근 분기 실적이에요"
    put(f"<p class='big'>{head}</p><p class='p'>{n['end'].year}년 {n['end'].month}월에 끝난 분기예요. 한 분기는 3개월쯤이에요.</p>")
    ni_say, ni_cls = versus(n["ni"], n["ni_ago"])
    unit = lambda v: f"{eok(v)}억 달러" if ok(v) else "모름"  # noqa: E731
    rows_html([(f"매출<small class='{cls}'>{say}</small>", unit(n["rev"]), ""), (f"순이익<small class='{ni_cls}'>{ni_say}</small>", unit(n["ni"]), "")])
    est = any(q["op_est"] for q in qs)
    margin = [q["op"] / q["rev"] if ok(q["op"]) and ok(q["rev"]) and q["rev"] > 0 else None for q in qs]
    put("<div class='h'>매출</div><p class='p'>단위: 억 달러</p>")
    bars("매출, 억 달러", ends, [q["rev"] for q in qs], eok)
    put(f"<div class='h'>영업이익률{' (어림값)' if est else ''}</div><p class='p'>100원어치 팔아서 본업으로 몇 원을 남겼는지예요.</p>")
    bars("영업이익률", ends, margin, lambda v: f"{v * 100:,.0f}%")
    if est:
        put("<p class='p'>이 회사는 영업이익을 따로 적지 않아서, 세금 내기 전 이익에 이자를 더해 어림했어요. 투자로 번 돈이 섞여 있을 수 있어요.</p>")
    put("<div class='h'>순이익</div><p class='p'>단위: 억 달러</p>")
    bars("순이익, 억 달러", ends, [q["ni"] for q in qs], eok)
    put("<div class='h'>분기마다 자세히</div>")
    for q, m in list(zip(qs, margin))[::-1]:
        v, k = versus(q["rev"], q["rev_ago"])
        inner = "".join(f"<div class='row' style='min-height:36px;font-size:1rem'><span>{a}</span><span class='r'>{b}</span></div>" for a, b in
                        (("매출", unit(q["rev"])), ("영업이익", unit(q["op"])), ("영업이익률", pc(m)), ("순이익", unit(q["ni"])), ("잉여현금흐름", unit(q["fcf"]))))
        put(f"<details class='it'><summary><div class='top'><span>{q['end'].year}년 {q['end'].month}월<small class='{k}'>매출 {v}</small></span><b>{unit(q['rev'])}</b></div></summary>"
            f"<div class='more'>{inner}</div></details>")
    put("<p class='p'>회사는 마지막 분기를 따로 내지 않아서, 1년 값에서 앞의 세 분기를 빼서 구했어요. 선물이 많이 팔리는 연말처럼 계절을 타는 회사가 많으니 "
        "바로 앞 분기보다 1년 전 같은 분기와 비교하는 게 좋아요. 출처: SEC</p>")


# ─── 뉴스와 공시 ───
def news_list(query, lang):
    """뉴스 받기. 실패하면 2분 동안은 다시 묻지 않아요."""
    bad = st.session_state.setdefault("news_fail", {})
    if time.time() - bad.get((query, lang), 0) < 120:
        return None
    try:
        with st.spinner("뉴스를 찾는 중이에요."):
            return D.fetch_news(query, lang)
    except Exception:
        bad[(query, lang)] = time.time()
        return None


def link_html(url, title, small):
    return f"<a class='news' href='{esc(url)}' target='_blank' rel='noopener noreferrer'>{esc(title)}<small>{esc(small)}</small></a>"


def page_news(t, c):
    put("<p class='big'>뉴스와 공시</p>")
    if t not in B["list"]:
        put("<p class='p'>뉴스 제목에 주가가 나올 수 있어요. 살 가격은 뉴스가 아니라 계산으로 정해요.</p>")
    topics, d = [*D.NEWS_TOPICS, "전체"], D.kst_today()
    topic = remember("pills", "주제", "ntopic", topics[0], options=topics) or "전체"
    lang = remember("pills", "언어", "nlang", "한국어", options=["한국어", "영어"]) or "한국어"
    a, b = st.columns(2)
    with a:
        year = remember("selectbox", "기간", "nyear", "최근 30일", options=["최근 30일"] + [f"{y}년" for y in range(d.year, 2009, -1)])
    start = end = None
    if year != "최근 30일":
        y = int(year[:-1])
        with b:
            month = remember("selectbox", "월", "nmonth", "1년 전체", options=["1년 전체"] + [f"{m}월" for m in range(1, 13)])
        m = 0 if month == "1년 전체" else int(month[:-1])
        start, end = dt.date(y, m or 1, 1), dt.date(y + (m in (0, 12)), m % 12 + 1, 1)
    lg = "ko" if lang == "한국어" else "en"
    items = news_list(D.news_query(t, c["name"], KO_OF.get(t), topic, lg, start, end), lg)
    if items is None:
        st.warning("뉴스를 받아오지 못했어요. 2분쯤 뒤에 다시 열어 주세요.")
    elif not items:
        put("<p class='p'>이 조건에 맞는 뉴스가 없어요. 주제를 '전체'로 바꾸거나 기간을 넓혀 보세요.</p>")
    else:
        put("".join(link_html(x["link"], x["title"], " · ".join(z for z in (x["src"], f"{x['when'].astimezone(D.KST):%Y.%m.%d}" if x["when"] else "") if z))
                    for x in items[:20]) + f"<p class='p'>최신순 {min(20, len(items))}개 · Google 뉴스. 이름이 비슷한 다른 뉴스가 섞일 수 있어요.</p>")
    put("<details class='it'><summary><div class='top'><span>왜 정치·안전 뉴스를 봐야 하나요?</span><b>설명</b></div></summary><div class='more'>"
        "정부가 관세나 수출 금지 같은 규칙을 바꾸면 장사 환경이 확 바뀌어요. 떡볶이 가게 앞에 '배달 금지' 규칙이 생기는 것과 같아요.<br><br>"
        "소송이나 해킹 같은 사건은 가게에 위생 점검이 나온 것과 같아요. 주가보다 회사의 이익이나 해자가 정말 달라졌는지를 보세요.</div></details>")
    put("<div class='h'>최근 공시</div><p class='p'>회사가 미국 정부(SEC)에 직접 낸 공식 문서예요. 누르면 영어 원문이 열려요.</p>")
    try:
        fs = D.load_filings(c["cik"])
    except Exception:
        st.warning("공시 목록을 받아오지 못했어요. 잠시 뒤 다시 열어 주세요.")
        return
    put("".join(link_html(f["url"], f["what"] or f["name"], " · ".join(x for x in (f["day"].replace("-", "."), f["form"], f["name"] if f["what"] else "") if x))
                for f in fs) or "<p class='p'>최근 공시가 없어요.</p>")


EXTRA = {"quarter": ("분기 실적", page_quarter, "석 달마다 나오는 매출과 이익"), "news": ("뉴스와 공시", page_news, "최근 뉴스와 회사가 낸 공식 문서")}


def tap_extra(k):
    name, _, say = EXTRA[k]
    tap(k, f"<div class='row' style='min-height:62px'><span>{name}<small>{say}</small></span><span class='r dim'>보기</span></div>", name, to_step, k)


def gauge(now, buy):
    """살 가격과 지금 주가를 한 줄에 놓아요 (왼쪽 끝은 0달러가 아니에요)"""
    lo, hi = min(buy, now) * .7, max(buy, now) * 1.08
    x = lambda v: (v - lo) / (hi - lo) * 100  # noqa: E731
    put(f"<div class='gauge'><div class='all'></div><div class='buy' style='width:{x(buy):.0f}%'></div><div class='pin' style='left:{x(now):.0f}%'></div>"
        f"<div class='now' style='left:{min(84, max(16, x(now))):.0f}%'>지금 {usd(now)}</div><div class='zone'>사는 구간 {usd(buy)}까지</div></div>")


def drop_list(t):
    r = B["list"].pop(t, None)
    for h in B["hold"]:
        if r and h["ticker"] == t:
            h["iv"] = r["iv"]


def yesno(label, t, k, yes, no, **kw):
    return field("pills", label, t, k, options=[True, False], format_func=lambda x: yes if x else no, **kw)


def step1(t, c, listed):
    put("<p class='big'>아는 회사인가요?</p><p class='p'>숫자를 보기 전에 두 가지만 답해 주세요.</p>")
    if c["exchanges"]:
        rows_html([("상장한 곳", esc(", ".join(c["exchanges"])), "good" if listed else "bad"), ("업종", esc(c["industry"] or "모름"), "")])
    else:
        yesno("뉴욕증권거래소나 나스닥에 상장돼 있나요?", t, "listed", "네", "아니요")
    field("text_area", "이 회사는 무엇으로 돈을 버나요? 한두 문장으로 적어 보세요.", t, "sentence", default="", height=90,
          placeholder="적기 어렵다면 아직 살 회사가 아니에요.")
    if 0 < len((B["ans"][t].get("sentence") or "").strip()) < 10:
        put("<p class='p wait'>조금만 더 자세히 적어 주세요. 10글자부터 답으로 쳐요.</p>")
    if c["hint"]:
        st.info(c["hint"])
    yesno("앞으로의 이익을 어느 정도 예측할 수 있나요?", t, "predict", "예측할 수 있어요", "어려워요. 관찰만 할래요")
    st.caption("원자재, 신약 바이오, 적자 기술주, 메모리 반도체, 미래 기대만으로 값이 매겨진 보안주는 관찰만 하기로 정했어요.")


def a_amort(t):
    return B["ans"].get(t, {}).get("amort_m")


def amort_field(t):
    field("number_input", "최근 1년 인수 무형자산 상각 (억 달러, 비우면 자동)", t, "amort_m", min_value=0.0, step=0.1, placeholder="보고서에서 다를 때만")


def amort_say(last, spared):
    """감가상각에서 인수 무형자산 상각을 어떻게 다뤘는지"""
    if ok(last.get("amort_out")):
        return ("설비투자와 비교할 때 감가상각에서 인수로 생긴 무형자산 상각을 뺐어요. 회사를 살 때 이미 낸 돈을 나눠 적는 것이라 다시 쓸 돈이 아니에요."
                + (" 그랬더니 설비투자가 모자라지 않아서 현금을 낮추지 않았어요." if spared else ""))
    return {"dep": "이 회사의 감가상각 숫자에는 무형자산 상각이 들어 있지 않아서 뺄 것이 없어요.",
            "buy": "이 회사는 인수한 흔적(영업권)이 없어서, 무형자산 상각을 감가상각에서 빼지 않았어요."}.get(
        last.get("amort_why"), "인수 무형자산 상각을 공시 자료에서 찾지 못해 빼지 못했어요. 회사를 많이 인수한 곳이라면 실제보다 낮게 나오니, 보고서에서 찾아 넣어 주세요.")


def step2(t, c, j):
    v = j["v"]
    say = {"합격": "7점 이상이고 0점이 없어서 합격이에요.", "탈락": "기준을 못 넘은 항목이 있어요.", "확인": "아직 확인할 항목이 있어요."}[v["state"]]
    put(f"<p class='big'>10점 중 {v['total']}점</p><p class='p'>{say} 항목을 누르면 설명이 열려요.</p>"
        f"<div class='score'>{''.join('<i class=on></i>' if n < v['total'] else '<i></i>' for n in range(10))}</div>")
    kinds = ["일반", "재고·설비", "은행", "손해보험"]
    field("selectbox", "회사 종류", t, "kind", default=c["kind"], options=kinds,
          help="재고·설비가 많은 소매·제조업은 그레이엄 기준을 먼저 봐요. 건강보험은 '일반'이에요.")
    put("<div class='h'>먼저 통과할 것</div>")
    for k, it in j["g"].items():
        show_item(k, it)
        settle_form(t, k, it, j["raw"][k])
    if j["inflated"] or j["spared"] or a_amort(t) is not None:
        field("toggle", "설비투자가 적은 만큼 현금을 낮춰 계산하기", t, "norm", default=True)
        put(f"<p class='p'>{amort_say(tuned(t, c)[1], j['spared'])}</p>")
        amort_field(t)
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


ITEM = {"ocf": "영업으로 번 현금", "capex": "설비투자", "sbc": "주식보상", "ni": "순이익", "ni_common": "순이익", "da": "감가상각", "amort": "무형자산 상각", "amort_acq": "인수 무형자산 상각"}


def span(a, b):
    return f"{a:%Y.%m.%d}~{b:%Y.%m.%d}"


def src_links(c, srcs):
    """보고서 이름과 제출일. 누르면 SEC 원문 목록이 열려요."""
    seen = {x["accn"]: x for x in srcs if x and x["accn"]}
    return ", ".join(f"<a href='https://www.sec.gov/Archives/edgar/data/{int(c['cik'])}/{esc(k.replace('-', ''))}/{esc(k)}-index.htm' target='_blank' rel='noopener noreferrer'>"
                     f"{esc(x['form'])} ({esc(x['filed'].replace('-', '.'))} 제출)</a>" for k, x in sorted(seen.items(), key=lambda z: z[1]["filed"], reverse=True))


def bank_money(c, last, when, src, sub):
    """은행의 오너이익: 최근 1년 순이익 × 80%"""
    y, key = c["year"], "ni_common" if ok(last.get("ni_common")) else "ni"
    put("<div class='h' style='margin-top:.2rem'>1. 은행이 번 돈</div><p class='p'>은행은 예금과 대출이 오가서 현금흐름(FCF)으로는 남긴 돈을 알 수 없어요. "
        "그래서 순이익의 80%를 오너이익으로 봐요. 20%는 대출을 늘릴 때 쌓아야 하는 돈으로 남겨 둬요. "
        + ("순이익은 가장 최근 네 분기를 더했어요." if y else "네 분기 자료가 다 있지 않아서, 마지막 회계연도 1년 값을 썼어요.") + "</p>")
    say = lambda x: f"{eok(x)}억 달러" if ok(x) else "모름"  # noqa: E731
    rows_html([("순이익" + sub((when(key) + "<br>우선주 배당을 뺀 금액") if key == "ni_common" else when(key)), say(last["ni"]), ""),
               ("오너이익" + sub("순이익 × 80%"), say(last["bank_oe"]), "good")])
    if y and key in y["q"]:
        body = "".join(f"<tr><td>{d:%y.%m}</td><td>{eok(x)}</td><td>{eok(x * E.BANK_KEEP)}</td></tr>" for d, x in zip(y["ends"], y["q"][key]))
        put(f"<table class='q4'><tr><th>분기 끝</th><th>순이익</th><th>80%</th></tr>{body}<tr class='sum'><td>합계</td><td>{eok(last['ni'])}</td><td>{eok(last['bank_oe'])}</td></tr></table>"
            "<p class='p'>단위: 억 달러. 회계연도의 마지막 분기는 1년 값에서 앞의 세 분기를 빼서 구했어요.</p>")
    put(f"<p class='p'>출처: SEC {src_links(c, src(key)) or '공시'}</p>")


def how_box(t, c, v, t_src, t_day):
    """살 가격이 어떤 숫자에서 나왔는지: 값, 기준 기간, 출처"""
    a, y, n, sq, last = B["ans"][t], c["year"], v["shares"], c["shares_q"], v["last"]
    eokd = lambda x: f"{eok(x)}억 달러" if ok(x) else "모름"  # noqa: E731
    fy = f"{last['end']:%Y.%m.%d}에 끝난 회계연도"
    when = (lambda k: f"{c['rows'][-1]['end']:%Y.%m.%d}에 끝난 회계연도 (분기마다 발표하지 않아요)" if k in y["annual"] else span(y["start"], y["ends"][-1])) if y else (lambda k: fy)
    src = lambda k: (y["src"].get(k) if y and k not in y["annual"] else [c["fy_src"].get(k)]) or []  # noqa: E731
    sub = lambda s: f"<small>{s}</small>"  # noqa: E731

    if v["bank"]:
        bank_money(c, last, when, src, sub)
    else:
        put("<div class='h' style='margin-top:.2rem'>1. 회사가 남긴 돈</div><p class='p'>" + ("가장 최근 네 분기를 직접 더한 값이에요." if y else
            "네 분기 자료가 다 있지 않아서, 마지막 회계연도 1년 값을 썼어요.") + "</p>")
        pairs = [(ITEM["ocf"] + sub(when("ocf")), eokd(last["ocf"]), ""), ("설비투자 빼기" + sub(when("capex")), eokd(last["capex"]), ""),
                 ("잉여현금흐름 (FCF)" + sub(when("ocf")), eokd(last["fcf"]), "")]
        if v["norm"] and ok(last["fcf"]):
            cut = last["fcf"] - E.norm_fcf(last)
            put_am = f" − 인수 무형자산 상각 {eok(last['amort_out'])}" if ok(last.get("amort_out")) else ""
            pairs.append(("적게 쓴 설비투자만큼 더 빼기" + sub(f"감가상각 {eok(last['da'])}{put_am} − 설비투자 {eok(last['capex'])}" if cut > 0 else "최근 1년은 설비투자가 더 많아요"),
                          eokd(cut), ""))
        pairs += [("주식보상 빼기" + sub(when("sbc")), eokd(last["sbc"]), ""), ("오너이익", eokd(E.owner_earnings(last, v["norm"])), "good")]
        rows_html(pairs)
        if v["norm"] or v["spared"]:
            by_hand, general = a.get("amort_m") is not None, not ok(last.get("amort_acq"))
            put(f"<p class='p'>{amort_say(last, v['spared'])}"
                + (" 상각은 직접 넣은 값이고, 지난 해에도 같은 비율로 뺐어요." if by_hand else
                   (f" 상각 기준: {when('amort' if general else 'amort_acq')}." + (" 직접 만든 소프트웨어 상각이 조금 섞여 있을 수 있어요." if general else "")) if ok(last.get("amort_out")) else "") + "</p>")
        if y and all(k in y["q"] for k in ("ocf", "capex")):
            q, f = y["q"], lambda x: eok(x) if ok(x) else "·"
            sbc = q.get("sbc") or [None] * 4
            body = "".join(f"<tr><td>{d:%y.%m}</td><td>{f(o)}</td><td>{f(x)}</td><td>{f(o - x)}</td><td>{f(s)}</td></tr>" for d, o, x, s in zip(y["ends"], q["ocf"], q["capex"], sbc))
            put(f"<table class='q4'><tr><th>분기 끝</th><th>번 현금</th><th>설비투자</th><th>FCF</th><th>주식보상</th></tr>{body}"
                f"<tr class='sum'><td>합계</td><td>{f(last['ocf'])}</td><td>{f(last['capex'])}</td><td>{f(last['fcf'])}</td><td>{f(y['sum'].get('sbc'))}</td></tr></table>"
                "<p class='p'>단위: 억 달러. 현금흐름은 보고서에 누적으로 적혀 있어서, 앞 기간을 빼서 분기 값을 구했어요.</p>")
        links = src_links(c, [x for k in ("ocf", "capex", "sbc", *(("da", "amort_acq", "amort") if v["norm"] or v["spared"] else ())) for x in src(k)])
        put(f"<p class='p'>출처: SEC {links or '공시'}</p>")

    put("<div class='h'>2. 주식 한 주의 몫</div>")
    if a.get("shares_m"):
        per, note = "직접 넣은 값", ""
    elif sq:
        per = span(sq["start"], sq["end"]) + " 분기" + (f", {sq['src']['how']}(으)로 구함" if sq["src"]["how"] else "")
        note = f"출처: SEC {src_links(c, [sq['src']])}."
        if (last["end"] - sq["end"]).days > 20:
            note += " 연차보고서에는 마지막 분기만의 주식 수가 없어서, 바로 앞 분기 것을 썼어요."
        if sq["src"]["how"] == "기본 주식 수":
            note += " 희석 주식 수가 공시에 없어서 기본 주식 수를 썼어요. 실제보다 적을 수 있어요."
        if abs(v["split"] - 1) > 1e-9:
            note += f" 보고서 뒤에 있었던 주식 분할({v['split']:g}배)을 반영했어요."
    else:
        per, note = "최근 분기 값이 공시에 없어요", ""
    eps = last["ni"] / n if v["bank"] and ok(last["ni"]) and ok(n) and n > 0 else None
    rows_html([("희석 주식 수" + sub(per), f"{n / 1e8:,.2f}억 주" if ok(n) else "모름", ""),
               *([("주당순이익" + sub("순이익 ÷ 희석 주식 수"), usd(eps), "")] if v["bank"] else []),
               ("주당 오너이익" + sub("주당순이익 × 80%" if v["bank"] else "오너이익 ÷ 희석 주식 수"), usd(v['oe_now']), "good" if ok(v['oe_now']) else "")])
    if note:
        put(f"<p class='p'>{note}</p>")
    if a.get("oe_m"):
        put(f"<p class='p wait'>아래 계산에는 직접 넣은 주당 오너이익 {usd(v['oe'])}를 썼어요.</p>")
    elif a.get("cyc"):
        put("<p class='p wait'>아래 계산에는 경기 민감주 방식(10년 이익률)을 썼어요.</p>")
    elif a.get("avg3") and ok(v["avg3"]):
        put(f"<p class='p wait'>아래 계산에는 최근 3개 회계연도의 평균 오너이익을 위의 주식 수로 나눈 {usd(v['avg3'])}를 썼어요.</p>")

    put("<div class='h'>3. 내재가치</div>")
    gr, ends = v["gr"], [r["end"] for r in c["rows"]]
    years = f"{ends[0]:%Y.%m}~{ends[-1]:%Y.%m} 회계연도 {gr['years']}개"
    if a.get("g_m") is not None:
        g_say = "직접 넣은 값"
    else:
        g_say = f"{years}, SEC 연차보고서. " + ("주당순이익이 해마다 자란 비율" if v["bank"] else
                                              f"주당순이익 {pc(gr['eps'])}와 주당 오너이익 {pc(gr['oe'])} 중 낮은 값")
    if ok(v["g"]) and v["g"] > E.MAX_GROWTH:
        g_say += ". 15%를 넘어서 계산에는 15%를 써요"
    rate_say = f"국채 10년물 {pc(v['t10'])} + 5%p, 적어도 9%. {esc(t_src)} {esc(str(t_day))}"
    rows = [("기준 성장률" + sub(g_say), pc(v["g"]), ""), ("할인율" + sub(rate_say), pc(E.discount_rate(v["t10"])), "")]
    if v["ok"]:
        s = v["scen"]
        per_say = {"공식": "1 ÷ (할인율 − 2.5%)", "과거 중간값": f"{years}의 결산일 주가 ÷ 그해 주당순이익, 지난 주가는 Yahoo나 Nasdaq",
                   "업종 평균": "직접 넣은 값", "상한": "30배를 넘기지 않아요"}[v["per_from"]]
        rows += [*[(f"DCF {name}" + sub(f"성장률 {pc(g)}"), usd(x), "") for name, g, x in zip(("비관 30%", "기준 50%", "낙관 20%"), s["growth"], s["values"])],
                 ("DCF 평균", usd(v["dcf"]), ""), (f"PER법 {v['per']:.1f}배" + sub(f"{v['per_from']}: {per_say}"), usd(v["per_value"]), ""),
                 ("두 값의 차이", pc(v["diff"]), "wait" if v["diff"] > .15 else ""), ("내재가치", usd(v["iv"]), "good")]
    rows_html(rows)
    put(f"<p class='p'>{esc(v['how'] if v['ok'] else v['why'])} 성장률과 과거 PER은 해마다 그해의 주식 수로 계산해요. 그래야 주식이 늘거나 줄어온 효과가 보여요.</p>")
    if gr["total"]:
        put("<p class='p'>주식 수를 몰라서 성장률은 주당이 아니라 회사 전체 이익으로 계산했어요. 주식이 줄어온 회사는 실제보다 낮게, 늘어온 회사는 높게 나와요.</p>")


def step3(t, c, j, v, rec, now, ready, out, t_src, t_day, p_src):
    if not (v["ok"] and not out):
        put("<p class='big'>싸게 사는가요?</p>")
    if out:
        put("<p class='p'>원칙 1이나 2에서 탈락한 회사라 살 가격을 정하지 않아요. 계산은 아래에서 참고로만 볼 수 있어요.</p>")
    elif not v["ok"]:
        st.warning(v["why"])
    elif not ready:
        put("<p class='p'>아직 원칙 1과 2를 다 통과하지 않아서 살 가격은 정하지 않았어요. 내재가치 계산만 먼저 보여 드려요.</p>")
    if v["ok"] and not out:
        big = v["buy"] if ready else v["iv"]
        put(f"<div class='co'>{esc(nm(t))} 1주, {'이 가격 아래에서만 사요' if ready else '계산한 내재가치예요'}</div><div class='price'>{usd(big)}</div><p class='won'>{won(big)}</p>")
        if ready:
            put(f"<div class='rows'><div class='row'><span>회사의 제값<small>내재가치</small></span><span class='r'>{usd(v['iv'])}</span></div>"
                f"<div class='row'><span>여유 {v['mos'] * 100:.0f}% 빼기<small>계산이 틀릴 때를 대비해요 (안전마진)</small></span><span class='r'>-{usd(v['iv'] - v['buy'])}</span></div><div class='cut'></div>"
                f"<div class='row'><span>첫 번째 살 가격</span><span class='r good'>{usd(v['buy'])}</span></div>"
                f"<div class='row'><span>두 번째 살 가격<small>1주씩 나눠 사요</small></span><span class='r'>{usd(v['buy'] * .90)}~{v['buy'] * .93:,.2f}</span></div></div>")
            changed = rec and abs(rec["iv"] / v["iv"] - 1) > 0.005
            if not rec or changed:
                if changed:
                    st.info(f"{rec['date']}에 기록한 내재가치 {usd(rec['iv'])}와 지금 계산이 달라요. 이유를 확인하고 다시 기록하세요.")
                if not rec:
                    put("<p class='p' style='text-align:center'>지금 주가는 기록한 다음에 보여요</p>")
                if st.button("이 가격 기록하기" if not rec else "지금 계산으로 다시 기록하기", type="primary", width="stretch"):
                    B["list"][t] = {"name": c["name"], "date": today(), "score": j["v"]["total"], "iv": round(v["iv"], 2), "buy": round(v["buy"], 2)}
                    st.rerun()
            if rec:
                if ok(now):
                    y = v["base"] / now
                    rows_html([("지금 주가", usd(now), "good" if now <= rec["buy"] else ""),
                               ("기록한 살 가격", usd(rec["buy"]), ""),
                               ("오너이익 수익률", pc(y), "bad" if y < v["t10"] else "good"), ("국채 10년물", pc(v["t10"]), "")])
                    if y < v["t10"]:
                        st.caption("오너이익 수익률이 국채보다 낮아요. 성장을 많이 믿는 가격이라는 신호예요.")
                    st.caption(f"주가 출처: {p_src}")
                else:
                    st.warning(price_why(t))
    used = ("ni", "ni_common") if v["bank"] else ("ocf", "capex", "sbc", "da", "amort", "amort_acq")
    odd = list(dict.fromkeys(ITEM[k] for k in (c["year"] or {}).get("odd", []) if k in used))
    if (D.kst_today() - v["last"]["end"]).days > 230:
        st.warning(f"{v['last']['end']:%Y년 %m월}까지의 실적으로 계산했어요. 그 뒤 보고서가 SEC 자료에 아직 없어서, 최근 실적은 반영되지 않았어요.")
    if odd:
        st.warning(f"{', '.join(odd)}: 네 분기를 더한 값이 보고서의 누적 값과 2% 넘게 달라요. 보고서에서 확인하고, 다르면 아래 '숫자 직접 고치기'에 넣어 주세요.")
    with st.expander("어떻게 계산했는지 보기", expanded=False):
        how_box(t, c, v, t_src, t_day)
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
        amort_field(t)
        field("number_input", "희석 주식 수 (백만 주, 비우면 자동)", t, "shares_m", min_value=0.0, step=1.0)
        field("number_input", "업종 평균 PER (비우면 빼고 계산)", t, "ind_per", min_value=0.0, step=0.5)
        if t_src in ("직접 입력", "원칙 문서의 12월 18일 값"):
            field("number_input", "국채 10년물 금리 (%)", t, "t10_m", min_value=0.1, max_value=20.0, step=0.01, placeholder="4.84")


def step4(t, rec, now):
    put("<p class='big'>얼마나 담을까요?</p>")
    if not rec:
        put("<p class='p'>살 가격을 먼저 기록하면, 몇 주까지 담을 수 있는지 계산해 드려요.</p>")
        return
    hs, cash, p = my_account()
    if not p["ok"]:
        put("<p class='p'>" + (f"{esc(', '.join(p['missing']))}의 값을 받아오지 못해 비중을 계산할 수 없어요." if p["missing"] else
                               "내 계좌에 투자 자본과 산 주식을 먼저 넣어 주세요.") + "</p>")
        st.button("내 계좌로 가기", on_click=go, args=(ACC,))
        return
    if not ok(now):
        st.warning(price_why(t))
        return
    mine = sum(h["shares"] * h["price"] for h in hs if h["ticker"] == t)
    if p["cash"] < 0.15:
        n, why = 0, "현금이 15%보다 적어서 새로 사지 않고 채울 때예요."
    else:
        n, why = E.can_buy(now, mine, cash, p["total"])
    put(f"<div class='price'>{n}주</div><p class='p'>지금 가격으로 더 담을 수 있는 최대예요. {why}</p>")
    if now > rec["buy"]:
        st.info("아직 살 가격보다 비싸서 지금은 사지 않아요. 비중만 미리 본 거예요.")
    elif n:
        st.success("살 가격 아래예요. 한 번에 다 사지 말고 1주씩 2~3번 나눠 사요.")
    st.button("샀어요, 기록하기", key="bought4", on_click=open_buy, args=(t,), width="stretch")
    group = next((g for g, m in D.PEER_GROUPS.items() if t in m), None)
    same = [h["ticker"] for h in B["hold"] if h["ticker"] != t and (h.get("group") == group if group else False)]
    if same:
        st.warning(f"비슷한 회사 {', '.join(same)}를 이미 갖고 있어요. 비슷한 회사는 하나만 담아요.")
    rows_html([("이 종목 비중", pc(mine / p["total"]), ""), ("현금 비중", pc(p["cash"]), "good" if .15 <= p["cash"] <= .25 else "wait")])


def step5(t, held, now, rec):
    put("<p class='big'>언제 팔까요?</p>")
    iv = iv_of(t)
    if ok(iv):
        rows_html([("절반 팔기 (내재가치)", usd(iv), ""), ("나머지 팔기 (내재가치 +20%)", usd(iv * 1.2) + " 초과", "")])
    if not held:
        put("<p class='p'>아직 갖고 있지 않은 회사예요. 주가가 내렸다는 이유만으로는 팔지 않고, 산 이유나 해자가 깨지면 팔아요.</p>")
        return
    s, why = E.sell_signal(now, iv, held["shares"], held.get("broken"))
    put(f"<div class='h'>{s or '판단 못 함'}</div><p class='p'>{why}</p>")
    sent = (B["ans"].get(t, {}).get("sentence") or "").strip()
    if sent:
        put(f"<p class='p'>내가 적은 회사 설명: {esc(sent)}</p>")
    held["broken"] = st.toggle("산 이유나 해자가 깨졌어요", value=bool(held.get("broken")), key=f"brk_{t}")
    if held["broken"] != (s == "모두 팔기" and "표시" in why):
        st.rerun()


# ═════════════════════════════════════════════
# 구매 목록
# ═════════════════════════════════════════════
def open_buy(t):
    go(LIST)
    st.session_state["now_buy"] = t


def close_buy():
    st.session_state["now_buy"] = None


def buy_form(t, r, p):
    """구매 목록에서 산 것 적기 → 내 계좌의 주식과 현금이 함께 바뀌어요"""
    with st.form(f"buy_{t}"):
        put(f"<p class='p'>증권사 앱에서 {esc(nm(t, r['name']))}를 산 다음 적어 주세요.</p>")
        c1, c2 = st.columns(2)
        n = c1.number_input("산 주 수", min_value=0.0, value=1.0, step=1.0)
        price = c2.number_input("1주 가격 (달러)", min_value=0.0, value=round(p, 2) if ok(p) else None, step=1.0)
        why = st.text_input("산 이유 한 줄", placeholder=f"비우면 '살 가격 {usd(r['buy'])} 아래에서 삼'")
        saw = st.toggle("오늘 이 회사 뉴스나 급등락을 봤어요")
        if st.form_submit_button("내 계좌에 넣기", type="primary", width="stretch"):
            why = why.strip()
            if not price or n <= 0:
                st.error("주 수와 가격을 넣어 주세요.")
            elif price > r["buy"] and len(why) < 5:
                st.error(f"살 가격 {usd(r['buy'])}보다 비싸게 샀어요. 산 이유를 5글자 이상 적어 주세요.")
            else:
                err = trade("매수", t, n, price, (why or f"살 가격 {usd(r['buy'])} 아래에서 삼") + (" (뉴스·급등락을 본 날)" if saw else ""))
                if err:
                    st.error(err)
                else:
                    close_buy()
                    st.rerun()
    st.button("닫기", key=f"x_{t}", on_click=close_buy, width="stretch")


def flash():
    """방금 바뀐 내용을 한 번만 알려요"""
    say = st.session_state.pop("flash", None)
    if say:
        st.success(say)


def page_list():
    put("<p class='big'>구매 목록</p><p class='p'>살 가격을 기록하고 기다리는 회사예요. 산 다음 '샀어요'를 누르면 내 계좌가 저절로 바뀌어요.</p>")
    flash()
    if not B["list"]:
        put("<p class='p'>아직 없어요. 회사 보기에서 한 곳씩 확인해 보세요.</p>")
        return
    xs = []
    with st.spinner("주가를 받는 중이에요."):
        for t, r in B["list"].items():
            p, _ = price_now(t)
            xs.append((p / r["buy"] - 1 if ok(p) else 9e9, t, r, p))
    for gap, t, r, p in sorted(xs, key=lambda x: x[0]):
        state = "주가 모름" if not ok(p) else "살 가격이에요" if gap <= 0 else f"{pc(1 - r['buy'] / p)} 더 내려오면 살 수 있어요"
        old = (D.kst_today() - dt.date.fromisoformat(r["date"])).days
        put(f"<div class='h'>{esc(nm(t))} <span class='dim' style='font-size:.9rem;font-weight:400'>{esc(t)}</span></div>"
            f"<p class='p {'good' if gap <= 0 else ''}'>{state}</p>")
        if ok(p):
            gauge(p, r["buy"])
        rows_html([("살 가격", f"{usd(r['buy'])}", ""), ("점수 · 기록한 날", f"{r['score']}점 · {r['date']}", "wait" if old > 100 else ""),
                   *[("갖고 있는 주식" + f"<small>평균 산 가격 {usd(h['cost'])}</small>", f"{h['shares']:g}주", "") for h in B["hold"] if h["ticker"] == t]])
        if old > 100:
            st.caption("기록한 지 100일이 넘었어요. 새 분기 실적으로 다시 계산해 보세요.")
        if st.session_state.get("now_buy") == t:
            buy_form(t, r, p)
        else:
            st.button("샀어요", key=f"buy_{t}_open", type="primary" if gap <= 0 else "secondary", on_click=open_buy, args=(t,), width="stretch")
        with st.container(horizontal=True):
            st.button("다시 보기", key=f"o_{t}", on_click=go, args=(COMP, t), width="stretch")
            st.button("목록에서 빼기", key=f"d_{t}", on_click=drop_list, args=(t,), width="stretch")


# ═════════════════════════════════════════════
# 내 계좌
# ═════════════════════════════════════════════
def group_of(t):
    return next((g.replace("한국 ", "") for g, m in D.PEER_GROUPS.items() if t in m), "")


def set_cash(usd_, krw):
    B["cash_usd"], B["cash_krw"] = round(usd_, 2), round(krw)
    renew("cash_usd")
    renew("cash_krw")


def money(u, w):
    """달러와 원을 함께 적은 글. 0인 쪽은 빼요"""
    return " + ".join(x for x in (f"{'-' if u < 0 else ''}${abs(u):,.2f}" if u else "", f"{w:,.0f}원" if w else "") if x) or "$0"


def put_in():
    """지금까지 넣은 돈 (달러, 원)"""
    xs = [B["base"], *B["dep"]]
    return sum(x.get("usd", 0.0) for x in xs), sum(x.get("krw", 0.0) for x in xs)


def hold_form():
    with st.form("hold", clear_on_submit=True):
        mk = st.radio("시장", ["미국", "한국"], horizontal=True)
        code = st.text_input("미국은 티커, 한국은 종목코드 6자리")
        called = st.text_input("이름 (비워도 돼요)")
        c1, c2 = st.columns(2)
        n = c1.number_input("주 수 (0이면 지우기)", min_value=0.0, step=1.0)
        cost = c2.number_input("산 가격 (1주, 미국은 달러·한국은 원)", min_value=0.0, step=1.0)
        grp = st.text_input("비슷한 회사끼리 묶을 이름 (비우면 자동)", placeholder="예: 카드·결제")
        if st.form_submit_button("이 주식 저장", type="primary"):
            save_hold("KR" if mk == "한국" else "US", code, called, n, cost, grp)


def page_setup():
    """처음 한 번: 투자 자본과 산 주식 → 남은 현금은 저절로 계산해요. 예전에 적어 둔 현금과 주식이 있으면 그대로 채워 놓아요."""
    spent = sum(h["shares"] * h["cost"] for h in B["hold"])
    old = st.session_state.setdefault("cap_old", bool(B["hold"] or B["cash_usd"] or B["cash_krw"]))
    put("<p class='big'>처음 한 번만<br>설정해요</p><p class='p'>" + ("전에 적어 둔 현금과 주식을 그대로 채워 놓았어요. 맞는지 보고 시작하면 돼요. " if old else "")
        + "다음부터는 새로 넣은 돈만 적으면 돼요. 이 기록은 이 폰에만 저장돼요.</p>")
    put("<div class='h'>1. 투자 자본</div><p class='p'>지금까지 투자 계좌에 넣은 돈 전부예요. 달러나 원 중 한 칸만 채워도 돼요.</p>")
    c1, c2 = st.columns(2)
    with c1:
        u = remember("number_input", "달러", "cap_usd", float(round(B["cash_usd"] + spent, 2)), min_value=0.0, step=100.0, format="%.2f") or 0.0
    with c2:
        w = remember("number_input", "원", "cap_krw", float(B["cash_krw"]), min_value=0.0, step=100000.0, format="%.0f") or 0.0
    put("<div class='h'>2. 산 주식과 산 가격</div>")
    if B["hold"]:
        rows_html([(esc(nm(h["ticker"], h["name"])) + f"<small>{h['shares']:g}주 × {usd(h['cost'])}</small>", usd(h["shares"] * h["cost"]), "") for h in B["hold"]])
    else:
        put("<p class='p'>갖고 있는 주식이 없으면 건너뛰어요.</p>")
    with st.expander("산 주식 넣기 · 고치기", expanded=not B["hold"]):
        hold_form()
    put("<div class='h'>3. 남은 현금</div>")
    k = rate() if spent > u + 0.005 else None
    left = E.pay(u, w, spent, k)
    if left is None:
        st.warning("환율을 받아오지 못해서 계산하지 못했어요. 잠시 뒤 다시 열어 주세요." if w and not k else
                   f"산 주식 값({usd(spent)})이 투자 자본보다 커요. 투자 자본이나 산 가격을 확인해 주세요.")
        return
    rows_html([("투자 자본", money(u, w), ""), ("산 주식 값 빼기", usd(spent), ""), ("남은 현금" + ("<small>원은 오늘 환율로 바꿔 뺐어요</small>" if k else ""), money(*left), "good")])
    put("<p class='p'>증권사 앱의 현금과 조금 달라도 괜찮아요. 시작한 다음 '실제와 다를 때 고치기'에서 맞출 수 있어요.</p>")
    if st.button("이대로 시작하기", key="start", type="primary", width="stretch", disabled=u + w <= 0):
        B["base"], B["dep"] = {"date": today(), "usd": u, "krw": w}, []
        set_cash(*left)
        for x in ("now_cap_usd", "now_cap_krw", "wiped"):
            st.session_state.pop(x, None)
        st.session_state["flash"] = "시작할 준비가 됐어요. 이제 새로 넣은 돈만 적으면 돼요."
        st.rerun()


def add_money():
    """새로 넣거나 뺀 돈만 적기"""
    put("<div class='h'>새로 넣은 돈</div>")
    with st.form("dep", clear_on_submit=True):
        what = st.radio("넣었나요, 뺐나요?", ["넣었어요", "뺐어요"], horizontal=True)
        cur = st.radio("돈 종류", ["원", "달러"], horizontal=True)
        n = st.number_input("금액", min_value=0.0, step=1.0, value=None, placeholder="예: 500000")
        if st.form_submit_button("더하기", type="primary", width="stretch"):
            v = (n or 0.0) * (1 if what == "넣었어요" else -1)
            d = {"date": today(), "usd": v if cur == "달러" else 0.0, "krw": v if cur == "원" else 0.0}
            if not v:
                st.error("금액을 넣어 주세요.")
            elif B["cash_usd"] + d["usd"] < 0 or B["cash_krw"] + d["krw"] < 0:
                st.error(f"뺄 수 있는 현금보다 많아요. 지금 현금은 {money(B['cash_usd'], B['cash_krw'])}이에요.")
            else:
                B["dep"].insert(0, d)
                set_cash(B["cash_usd"] + d["usd"], B["cash_krw"] + d["krw"])
                st.session_state["flash"] = f"{money(abs(d['usd']), abs(d['krw']))}을 {'더했어요' if v > 0 else '뺐어요'}."
                st.rerun()
    with st.expander(f"넣은 돈 기록 ({len(B['dep']) + 1}번)"):
        rows_html([(d["date"], money(d["usd"], d["krw"]), "") for d in B["dep"]] + [(f"{B['base']['date']} 처음 투자 자본", money(B["base"]["usd"], B["base"]["krw"]), "")])
        if B["dep"] and st.button("맨 위 기록 취소하기"):
            d = B["dep"][0]
            if B["cash_usd"] - d["usd"] < -0.005 or B["cash_krw"] - d["krw"] < -1:
                st.error("이미 그 돈으로 주식을 사서 취소할 수 없어요. 산 기록을 먼저 취소해 주세요.")
            else:
                B["dep"].pop(0)
                set_cash(max(0.0, B["cash_usd"] - d["usd"]), max(0.0, B["cash_krw"] - d["krw"]))
                st.rerun()


def page_account():
    flash()
    if not B["base"]:
        if st.session_state.get("wiped"):
            st.button("방금 지운 계좌 되돌리기", key="unreset", on_click=undo_reset, width="stretch")
        page_setup()
        return
    hs, cash, p = my_account()
    sigs = {h["ticker"]: (None, "한국 주식의 매도 기준은 한국판 문서를 따라요.") if h["market"] == "KR" else
            E.sell_signal(h["price"], iv_of(h["ticker"]), h["shares"], h.get("broken")) for h in hs}
    if p["ok"]:
        put(f"<div class='co' style='margin-top:.6rem'>내 계좌</div><div class='price m'>${p['total']:,.0f}</div><p class='won'>{won(p['total'])}</p>")
    else:
        put("<p class='big'>내 계좌</p>")
        if p["missing"]:
            st.warning(f"{', '.join(p['missing'])}의 값을 받아오지 못해서 비중을 계산하지 못했어요.")
    sell = [nm(h["ticker"], h["name"]) for h in hs if "팔기" in str(sigs[h["ticker"]][0])]
    blind = [nm(h["ticker"], h["name"]) for h in hs if sigs[h["ticker"]][0] is None]
    if sell:
        put(f"<div class='box'><b class='bad'>팔 때가 된 주식이 {len(sell)}곳 있어요</b><span>{esc(', '.join(sell))}</span></div>")
    elif hs:
        rest = f"가격 기준이 없어서 판단하지 못한 주식: {', '.join(blind)}" if blind else "모두 들고 있으면 돼요."
        put(f"<div class='box'><b>{'판단한 주식 중에는 팔 것이 없어요' if blind else '오늘은 팔 주식이 없어요'}</b><span>{esc(rest)}</span></div>"
            if len(blind) < len(hs) else f"<div class='box'><b>아직 팔 때를 판단하지 못해요</b><span>{esc(rest)}</span></div>")
    if p["ok"]:
        for x in p["alerts"]:
            st.warning(x)
        full = max([.25, p["cash"], *p["w"].values()])
        bar = lambda w, c="": f"<div class='bar'><i style='width:{w / full * 100:.0f}%;{c}'></i></div>"  # noqa: E731
        put(f"<div style='margin:14px 0 6px'><div class='row' style='min-height:0'><span>현금 <small style='display:inline'>목표 15~25%</small></span>"
            f"<span class='r {'' if .15 <= p['cash'] <= .25 else 'wait'}'>{pc(p['cash'])}</span></div>{bar(p['cash'], 'background:var(--sub)')}</div>")
    for h in sorted(hs, key=lambda h: -(p["w"][h["ticker"]] if p["ok"] else 0)):
        s, why = sigs[h["ticker"]]
        w = p["w"][h["ticker"]] if p["ok"] else None
        put(f"<details class='it'><summary><div class='row' style='min-height:0'><span>{esc(nm(h['ticker'], h['name']))}</span>"
            f"<span class='r'>{pc(w)} <small style='display:inline'>{usd(h['shares'] * h['price']) if ok(h['price']) else ''}</small></span></div>{bar(w) if ok(w) else ''}</summary>"
            f"<div class='more'>{h['shares']:g}주 · 산 가격 {usd(h['cost'])} · 지금 {usd(h['price'])}<br><b class='{'bad' if s and '팔기' in s else ''}'>{s or '가격 기준 없음'}</b> {esc(why)}</div></details>")
    if p["ok"] and p["kr"] > 0:
        rows_html([("한국 주식 (30% 이하)", pc(p["kr"]), "" if p["kr"] <= .3 else "bad")])
    u, w = put_in()
    k = rate() if w else 1.0
    gain = p["total"] - u - w / k if p["ok"] and k else None
    rows_html([("현금", money(B["cash_usd"], B["cash_krw"]), ""), ("지금까지 넣은 돈", money(u, w), ""),
               *([("번 돈" if gain >= 0 else "잃은 돈", f"{usd(abs(gain))} ({pc(gain / (u + w / k), True)})", "good" if gain >= 0 else "bad")] if ok(gain) and u + w / k > 0 else [])])
    put("<p class='p'>주식을 샀으면 구매 목록에서 '샀어요'를 눌러 주세요. 여기 주식과 현금이 저절로 바뀌어요. 팔았으면 기록 화면에 적어요.</p>")
    c1, c2 = st.columns(2)
    c1.button("구매 목록", key="to_list", on_click=go, args=(LIST,), width="stretch")
    c2.button("판 것 적기", key="to_log", on_click=sell_page, width="stretch")
    add_money()
    with st.expander("실제와 다를 때 고치기"):
        put("<p class='p'>배당, 수수료, 환전 때문에 증권사 앱과 다르면 여기서 맞춰요. 넣은 돈 기록은 바뀌지 않아요.</p>")
        c1, c2 = st.columns(2)
        for col, k, lab, step in ((c1, "cash_usd", "현금 (달러)", 100.0), (c2, "cash_krw", "현금 (원)", 10000.0)):
            with col:
                widget("number_input", lab, k, float(B[k]), lambda v, k=k: B.update({k: float(v or 0)}), min_value=0.0, step=step,
                       format="%.0f" if k == "cash_krw" else "%.2f")
        c1, c2 = st.columns(2)
        for col, k, lab, step in ((c1, "usd", "처음 투자 자본 (달러)", 100.0), (c2, "krw", "처음 투자 자본 (원)", 10000.0)):
            with col:
                widget("number_input", lab, f"base_{k}", float(B["base"][k]), lambda v, k=k: B["base"].update({k: float(v or 0)}), min_value=0.0, step=step,
                       format="%.0f" if k == "krw" else "%.2f")
        put("<p class='p'>주식을 여기서 고치면 현금은 바뀌지 않아요.</p>")
        hold_form()
    reset_box()


ACCOUNT = ("base", "dep", "hold", "cash_usd", "cash_krw", "log")  # 계좌 리셋이 지우는 것. 구매 목록(list)과 회사에 적은 답(ans)은 남겨요


def swap_account(new):
    """계좌 내용만 통째로 바꾸고, 바꾸기 전 내용을 돌려줘요"""
    old = {k: B[k] for k in ACCOUNT}
    B.update(json.loads(json.dumps(new)))
    for k in ("cash_usd", "cash_krw", "base_usd", "base_krw", "cap_usd", "cap_krw"):
        renew(k)
    for k in ("now_cap_usd", "now_cap_krw", "cap_old", "now_buy", "now_side", "ask_reset"):
        st.session_state.pop(k, None)
    return old


def do_reset():
    st.session_state["wiped"] = swap_account({k: EMPTY[k] for k in ACCOUNT})
    st.session_state["flash"] = "계좌를 비웠어요. 처음 설정부터 다시 할 수 있어요."


def undo_reset():
    swap_account(st.session_state.pop("wiped"))
    st.session_state["flash"] = "지우기 전 계좌로 되돌렸어요."


def ask_reset(v):
    st.session_state["ask_reset"] = v


def reset_box():
    """맨 아래 계좌 리셋. 실수로 눌러도 지워지지 않게 한 번 더 물어요"""
    put("<div class='cut' style='margin:2rem 0 1rem'></div>")
    if not st.session_state.get("ask_reset"):
        st.button("계좌 리셋", key="reset", on_click=ask_reset, args=(True,), width="stretch")
        return
    put("<div class='h bad'>정말 지울까요?</div><p class='p'>투자 자본, 넣은 돈, 갖고 있는 주식, 현금, 사고판 기록이 모두 지워지고 처음 설정으로 돌아가요. "
        "구매 목록의 살 가격과 회사 보기에 적은 답은 남아요.</p>")
    st.download_button("지우기 전에 백업 파일 받기", json.dumps(B, ensure_ascii=False), file_name=f"5대원칙_백업_{today()}.json", mime="application/json",
                       key="reset_backup", width="stretch")
    st.button("취소", key="reset_no", on_click=ask_reset, args=(False,), width="stretch")
    st.button("네, 계좌를 지울게요", key="reset_yes", on_click=do_reset, width="stretch")


def sell_page():
    go(LOG)
    st.session_state["now_side"] = "매도"


def save_hold(market, code, name, n, cost, grp):
    t = code.strip().upper().replace(".", "-")
    if n > 0 and not cost and not any(h["ticker"] == t and h["cost"] for h in B["hold"]):
        st.error("산 가격을 넣어 주세요. 남은 현금을 계산하는 데 필요해요.")
        return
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
    before = dict(h) if h else None
    u0, w0 = B["cash_usd"], B["cash_krw"]
    if side == "매수":
        if not B["base"]:
            return "내 계좌에서 처음 설정을 먼저 해 주세요. 투자 자본을 알아야 현금이 저절로 바뀌어요."
        left = E.pay(u0, w0, n * price, rate() if n * price > u0 + 0.005 else None)
        if left is None:
            return f"현금이 {money(u0, w0)}뿐이에요. 새로 넣은 돈이 있으면 내 계좌에 먼저 적어 주세요."
        if not rec:
            flags.append("구매 목록에 없는 회사")
        elif price > rec["buy"]:
            flags.append("살 가격보다 비싸게 삼")
        if h:
            h["cost"] = (h["cost"] * h["shares"] + price * n) / (h["shares"] + n)
            h["shares"] += n
        else:
            try:
                r = D._us_row(t)
            except Exception:
                return "회사 목록을 받아오지 못해서 기록하지 않았어요. 잠시 뒤 다시 해 주세요."
            if r is None:
                return f"'{t}' 티커를 찾지 못했어요."
            B["hold"].append({"ticker": t, "market": "US", "name": str(r["name"]), "shares": n, "cost": price, "group": group_of(t),
                              "broken": False, "iv": rec["iv"] if rec else None})
        set_cash(*left)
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
        set_cash(u0 + n * price, w0)
        if h["shares"] <= 0:
            B["hold"].remove(h)
    B["log"].insert(0, {"date": today(), "side": side, "ticker": t, "n": n, "price": price, "why": why, "flags": flags,
                       "back": {"usd": u0 - B["cash_usd"], "krw": w0 - B["cash_krw"], "hold": before,
                                "now": next((x["shares"] for x in B["hold"] if x["ticker"] == t), 0.0)}})
    st.session_state["flash"] = f"{nm(t)} {n:g}주를 {'산' if side == '매수' else '판'} 것을 내 계좌에 넣었어요. 남은 현금은 {money(B['cash_usd'], B['cash_krw'])}이에요."
    return None


def undo_trade():
    """맨 위 기록을 없던 일로: 주식과 현금을 되돌려요. 그 뒤에 주식을 손으로 고쳤으면 하지 않아요."""
    x = B["log"][0]
    b, t = x["back"], x["ticker"]
    now = next((h["shares"] for h in B["hold"] if h["ticker"] == t), 0.0)
    if abs(now - b["now"]) > 1e-9 or B["cash_usd"] + b["usd"] < -0.005 or B["cash_krw"] + b["krw"] < -1:
        st.session_state["flash_bad"] = "이 기록 뒤에 주식이나 현금이 바뀌어서 취소할 수 없어요. 내 계좌의 '실제와 다를 때 고치기'에서 맞춰 주세요."
        return
    B["hold"] = [h for h in B["hold"] if h["ticker"] != t] + ([b["hold"]] if b["hold"] else [])
    set_cash(max(0.0, B["cash_usd"] + b["usd"]), max(0.0, B["cash_krw"] + b["krw"]))
    B["log"].pop(0)
    st.session_state["flash"] = "기록을 취소하고 주식과 현금을 되돌렸어요."


def page_log():
    put("<p class='big'>기록</p><p class='p'>사고판 다음, 이유를 한 줄 적어요. 실제 주문은 증권사 앱에서 해요.</p>")
    flash()
    if st.session_state.get("flash_bad"):
        st.error(st.session_state.pop("flash_bad"))
    saw = st.pills("오늘 이 회사 뉴스나 급등락을 봤나요?", ["아니요", "네, 봤어요"], key="saw")
    if saw == "네, 봤어요":
        st.warning("오늘은 결정하지 않는 날이에요. 최소 하루 지나고 다시 생각해요.")
    with st.form("trade"):
        side = st.radio("무엇을 했나요?", ["매수", "매도"], index=int(st.session_state.get("now_side") == "매도"), horizontal=True)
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
                    st.session_state["now_side"] = None
                    st.rerun()
    if B["log"] and B["log"][0].get("back"):
        st.button("맨 위 기록 취소하기", on_click=undo_trade, width="stretch")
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
                for k in ["cash_usd", "cash_krw", "base_usd", "base_krw", "cap_usd", "cap_krw"] + [f"{t}|{k}" for x in (B, b) for t, a in x["ans"].items() for k in a]:
                    renew(k)
                for k in ("now_cap_usd", "now_cap_krw", "cap_old", "now_buy", "wiped", "ask_reset"):
                    st.session_state.pop(k, None)
                st.session_state["book"] = b
                st.rerun()


{HOME: page_home, COMP: page_company, LIST: page_list, ACC: page_account, LOG: page_log, FX: page_fx}[page]()
finish()
