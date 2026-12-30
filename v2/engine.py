# -*- coding: utf-8 -*-
"""
5대원칙 계산 (화면·인터넷과 상관없는 순수 계산)

판정은 네 가지예요: "통과" / "탈락" / "확인"(숫자만으로는 알 수 없어 사람이 답해야 함) / 점수(숫자)
모르는 것을 통과로 치지 않는 게 가장 중요한 약속이에요.
"""
import math
from statistics import mean, median

MOS = {10: 0.20, 9: 0.25, 8: 0.25, 7: 0.30}
MIN_YEARS = 7        # 10년 치가 없을 때, 이보다 짧으면 자동 판정하지 않아요
SAME_SHARES = 0.01   # 주식 수가 ±1% 안이면 '유지'로 봐요
MAX_GROWTH = 0.15


def ok(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def col(rows, k, n=None):
    return [r.get(k) for r in (rows[-n:] if n else rows)]


def ratios(rows, a, b, n=None):
    return [r[a] / r[b] for r in (rows[-n:] if n else rows) if ok(r.get(a)) and ok(r.get(b)) and r[b] > 0]


def P(v):
    return f"{v * 100:,.1f}%"


def item(state, value, why, **more):
    return dict(state=state, value=value, why=why, **more)


def ask(value, why, **more):
    return item("확인", value, why, **more)


# ─── 원칙 2 · 통과 기준 ───
def gate_profit(rows):
    ni = [x for x in col(rows, "ni") if ok(x)]
    loss = sum(x < 0 for x in ni)
    om = ratios(rows, "op", "rev")
    ref = f"영업이익률 평균 {P(mean(om))}, 가장 낮은 해 {P(min(om))}, 높은 해 {P(max(om))}." if om else "영업이익률 자료가 없어요."
    val = f"{len(ni)}년 중 적자 {loss}번"
    if loss > 2:
        return item("탈락", val, f"적자가 2번을 넘었어요. {ref}")
    if len(ni) < MIN_YEARS:
        return ask(val, f"실적이 {len(ni)}년 치뿐이라 10년을 볼 수 없어요. {ref}")
    return item("통과", val, f"적자가 2번 이하예요. {ref}")


def wear(r):
    """설비투자와 비교할 감가상각. 인수로 생긴 무형자산 상각은 뺀 값이 있으면 그걸 써요 (EBITDA에는 원래 감가상각을 써요)"""
    return r.get("da_own", r.get("da"))


def cash_inflated(rows):
    """설비투자 < 감가상각이 최근 5년 중 3년 이상"""
    return sum(ok(r.get("capex")) and ok(wear(r)) and r["capex"] < wear(r) for r in rows[-5:]) >= 3


def norm_fcf(r):
    """정상화한 잉여현금흐름: 설비투자가 감가상각보다 적으면 감가상각만큼 썼다고 봐요"""
    if not ok(r.get("ocf")) or not ok(r.get("capex")):
        return None
    return r["ocf"] - max(r["capex"], wear(r) if ok(wear(r)) else 0.0)


def gate_cash(rows, normalize=True):
    r5 = rows[-5:]
    use = cash_inflated(rows)
    f = [norm_fcf(r) if use and normalize else r.get("fcf") for r in r5]
    ni = col(r5, "ni")
    if len(r5) < 5 or not all(ok(x) for x in f + ni):
        return ask("자료 부족", "최근 5년의 현금흐름이나 순이익이 비어 있어요.", inflated=use)
    if sum(ni) <= 0:
        return item("탈락", "5년 합계 적자", "5년 순이익 합계가 0보다 작아요.", inflated=use)
    x = sum(f) / sum(ni)
    val = P(x)
    warn = " 설비투자가 감가상각보다 적은 해가 3년 이상이라, 그만큼 더 썼다고 보고 낮춰 계산했어요." if use and normalize else ""
    if x >= 0.8:
        return item("통과", val, "5년 동안 순이익의 80% 이상이 현금으로 남았어요." + warn, inflated=use)
    if x < 0.6:
        return item("탈락", val, "순이익의 60%도 현금으로 남지 않았어요." + warn, inflated=use)
    cx, da = col(r5, "capex"), [wear(r) for r in r5]
    rev = col(r5, "rev")
    if not all(ok(v) for v in da) or not ok(rev[0]) or not ok(rev[-1]):
        return ask(val, "60~80% 구간인데, 이유를 볼 자료가 비어 있어요." + warn, inflated=use)
    if sum(cx) < sum(da) or rev[-1] <= rev[0]:
        return item("탈락", val, "60~80% 구간인데, 성장하려고 설비에 투자한 모습이 아니에요." + warn, inflated=use)
    tied = sum(v for v in col(r5, "d_ar") + col(r5, "d_inv") if ok(v))
    if tied > sum(cx) - sum(da):
        return ask(val, "60~80% 구간이에요. 설비투자도 늘었지만 외상·재고에 묶인 돈이 더 커요. 외상·재고 때문이면 탈락이에요.", inflated=use)
    return item("통과", val, "60~80% 구간이지만, 설비투자가 감가상각보다 많고 매출도 늘고 있어요.", inflated=use)


# ─── 원칙 2 · 10점 점수 ───
def roic_series(rows):
    out = []
    for r in rows:
        if not ok(r.get("op")) or not ok(r.get("bs_equity")):
            continue
        t = 0.21
        if ok(r.get("tax")) and ok(r.get("pretax")) and r["pretax"] > 0:
            t = min(max(r["tax"] / r["pretax"], 0.0), 0.35)
        ic = (r["bs_debt"] or 0.0) + r["bs_equity"] - (r["bs_liquid"] or 0.0)
        nopat = r["op"] * (1 - t)
        # 현금을 빼고 나면 들어간 돈이 거의 없는 회사는 비율이 끝없이 커져서 100%로 막아요
        v = (1.0 if nopat > 0 else -1.0) if ic <= 0 else max(min(nopat / ic, 1.0), -1.0)
        out.append((r["end"], v))
    return out


def roe_series(rows):
    return [(r["end"], r["ni"] / r["bs_equity"]) for r in rows if ok(r.get("ni")) and ok(r.get("bs_equity")) and r["bs_equity"] > 0]


def score_return(rows, kind):
    bank = kind in ("은행", "손해보험")
    s = roe_series(rows) if bank else roic_series(rows)
    hi, lo, name = (0.12, 0.10, "ROE") if bank else (0.15, 0.12, "ROIC")
    if len(s) < MIN_YEARS:
        return ask("자료 부족", f"{name}를 계산할 수 있는 해가 {len(s)}년뿐이에요.", max=3, series=s)
    v = [x for _, x in s]
    a, m = mean(v), min(v)
    val = f"평균 {P(a)}, 최저 {P(m)}"
    n = 3 if a >= hi and m >= 0.08 else 2 if a >= hi else 1 if a >= lo else 0
    note = f"{len(v)}년 {name}예요."
    if any(r.get("op_est") for r in rows) and not bank:
        note += " 영업이익을 따로 적지 않은 해는 세전이익에 이자를 더해 대신했어요."
    blank = sum(not ok(r.get("bs_debt")) for r in rows)
    if not bank and blank:
        note += f" 빚 항목이 없는 {blank}개 해는 빚을 0으로 봤어요."
    if not bank and max(v) >= 1.0:
        note += " 사업에 묶인 돈이 거의 없는 해는 100%로 막아 계산했어요."
    return item(n, val, note, max=3, series=s)


def score_debt(bs, last, kind, ever_debt=True, cet1=None, combined=None, good_cl=None):
    """last: 최근 12개월(없으면 마지막 해) 줄"""
    if kind == "은행":
        if not ok(cet1):
            return ask("CET1 필요", "은행 보고서의 보통주자본비율(CET1)을 넣어 주세요.", max=3)
        n = 3 if cet1 >= 13 else 2 if cet1 >= 11 else 1 if cet1 >= 7 else 0
        return item(n, f"CET1 {cet1:g}%", "규제 최소치는 7%로 봤어요. 큰 은행은 최소치가 더 높으니 보고서에서 확인하세요.", max=3)
    if kind == "손해보험":
        if not ok(combined):
            return ask("합산비율 필요", "5~10년 평균 합산비율을 넣어 주세요.", max=3)
        n = 3 if combined < 95 else 2 if combined <= 100 else 1 if combined <= 103 else 0
        return item(n, f"합산비율 {combined:g}%", "보험료 100원을 받아 보상과 운영에 쓴 돈이에요.", max=3)
    debt, liquid = bs.get("debt"), bs.get("liquid")
    if not ok(debt) or not ok(bs.get("debt_long")):
        if ever_debt:
            return ask("차입금 확인 필요", "최근 재무상태표에서 빚 항목을 찾지 못했어요. 0이라고 단정하지 않았어요.", max=3)
        debt = debt or 0.0
    if not ok(liquid):
        return ask("자료 부족", "현금 항목이 비어 있어요.", max=3)
    ca, cl = bs.get("ca"), bs.get("cl")
    if not ok(ca) or not ok(cl):
        return ask("자료 부족", "유동자산·유동부채가 비어 있어 유동비율을 볼 수 없어요.", max=3)
    long = bs.get("debt_long") or 0.0
    if kind == "재고·설비" and long > ca - cl:
        return item(0, "그레이엄 기준 미달", "재고·설비가 많은 업종은 장기부채가 순유동자산(유동자산 − 유동부채) 이하여야 해요.", max=3)
    cr = ca / cl if cl > 0 else 99.0
    if cr < 1:
        soft = sum(x for x in (bs.get("ap"), bs.get("defrev")) if ok(x))
        ocf = last.get("ocf")
        if good_cl is None and ok(ocf):
            if soft >= cl * 0.5 and ocf > 0:
                good_cl = True
            elif (bs.get("debt_short") or 0.0) >= cl * 0.5 and ocf <= 0:
                good_cl = False
        if good_cl is None:
            return ask(f"유동비율 {cr:.2f}배", "1년 안에 갚을 돈이 더 많아요. 그 돈이 외상값·선수금이면 괜찮고, 단기 빚이면 0점이에요.", max=3, need="good_cl")
        if not good_cl:
            return item(0, f"유동비율 {cr:.2f}배", "단기 빚 때문에 유동비율이 1보다 작아요.", max=3)
    nd = debt - liquid
    if nd <= 0:
        return item(3, "순현금", f"가진 현금이 빚보다 많아요. 유동비율 {cr:.2f}배.", max=3)
    if not ok(last.get("op")) or not ok(last.get("da")):
        return ask("자료 부족", "영업이익이나 감가상각이 비어 있어 EBITDA를 계산할 수 없어요.", max=3)
    e = last["op"] + last["da"]
    if e <= 0:
        return item(0, "EBITDA 적자", "빚은 있는데 갚을 돈을 벌지 못하고 있어요.", max=3)
    x = nd / e
    return item(3 if x <= 1 else 2 if x <= 2 else 1 if x <= 3 else 0, f"{x:.1f}배",
                f"버는 돈으로 빚을 갚는 데 약 {x:.1f}년 걸려요. 유동비율 {cr:.2f}배.", max=3)


def score_holders(rows, last, now=None, ago=None):
    """now·ago: 가장 최근 분기와 5년 전 같은 분기의 희석 주식 수. 둘 중 하나라도 없으면 회계연도 평균끼리 비교해요."""
    sbc, rev, fcf = last.get("sbc"), last.get("rev"), last.get("fcf")
    a, b, by = ago, now, "최근 분기"
    if not ok(a) or not ok(b):
        a, b, by = (rows[-6].get("shares") if len(rows) >= 6 else None), rows[-1].get("shares"), "회계연도 평균"
    if not all(ok(x) for x in (sbc, rev, fcf)) or rev <= 0:
        return ask("자료 부족", "주식보상비용이나 현금흐름이 비어 있어요.", max=3)
    p1 = 1 if sbc / rev < 0.05 and fcf > 0 and sbc / fcf < 0.20 else 0
    t = f"주식보상은 매출의 {P(sbc / rev)}" + (f", 잉여현금흐름의 {P(sbc / fcf)}예요." if fcf > 0 else "이고, 잉여현금흐름은 적자예요.")
    if not ok(a) or not ok(b):
        return ask(f"보상 {p1}점, 주식 수 모름", t + " 5년 전과 비교할 희석 주식 수가 없어요.", max=3)
    ch = b / a - 1
    p2 = 2 if ch < -SAME_SHARES else 1 if ch <= SAME_SHARES else 0
    return item(p1 + p2, f"주식 수 5년간 {ch * 100:+.1f}%", t + f" 보상 {p1}점, 주식 수 {p2}점이에요. 주식 수는 {by}끼리 비교했어요.", max=3)


def moat_tests(rows):
    """(a) 10년 매출총이익률 폭 5%p 이내, (b) 2021~2023년이 2020년보다 2%p 넘게 안 내려감.
    a_mono: 독과점용 (a). 올라서 넓어진 폭은 통과로 봐요."""
    g = [(r["end"], r["gross"] / r["rev"]) for r in rows if ok(r.get("gross")) and ok(r.get("rev")) and r["rev"] > 0]
    out = {"a": None, "b": None, "a_mono": None, "width": None, "drop": None, "series": g}
    v = [x for _, x in g]
    if len(v) >= MIN_YEARS:
        out["width"] = max(v) - min(v)
        out["a"] = out["width"] <= 0.05
        out["a_mono"] = out["a"] or (mean(v[-3:]) > mean(v[:3]) and v.index(min(v)) < v.index(max(v)))
    fy = {}
    for e, x in g:  # 1~5월에 끝나는 회계연도는 앞 해의 장사예요
        fy[e.year if e.month >= 6 else e.year - 1] = x
    if 2020 in fy and all(y in fy for y in (2021, 2022, 2023)):
        out["drop"] = min(fy[y] for y in (2021, 2022, 2023)) - fy[2020]
        out["b"] = out["drop"] >= -0.02
    return out


def op_margin5(rows):
    m = ratios(rows, "op", "rev", 5)
    return mean(m) if len(m) >= 3 else None


def score_moat(rows, kind, peer=None, manual=None):
    """peer: 경쟁사 5년 평균 영업이익률의 평균(0.21 꼴). manual: {'a':bool,'b':bool} 직접 확인한 값"""
    t = moat_tests(rows)
    if kind in ("은행", "손해보험"):
        t.update(a=None, b=None, a_mono=None)
    for k in ("a", "b"):
        if t[k] is None and (manual or {}).get(k) is not None:
            t[k] = manual[k]
            if k == "a":
                t["a_mono"] = manual[k]
    mine = op_margin5(rows)
    t["mine"], t["peer"] = mine, peer
    t["c"] = mine > peer if ok(mine) and ok(peer) else None
    yes = sum(t[k] is True for k in "abc")
    no = sum(t[k] is False for k in "abc")
    val = f"3가지 중 {yes}가지 충족"
    if yes >= 2:
        return item(1, val, "경쟁이 있어도 이익률을 지킨 흔적이 있어요.", max=1, tests=t)
    if no >= 2:
        return item(0, val, "이익률을 지킨 흔적이 부족해요. 해자는 꼭 있어야 해요.", max=1, tests=t)
    return ask(val, "아직 모르는 지표가 있어요.", max=1, tests=t)


def verdict(gates, scores):
    """gates·scores: 이름 → item. 합격 = 통과 기준 모두 통과 + 7점 이상 + 0점 없음"""
    pts = [s["state"] for s in scores.values() if ok(s["state"])]
    total, left = sum(pts), sum(s["max"] for s in scores.values() if not ok(s["state"]))
    fails = [k for k, g in gates.items() if g["state"] == "탈락"] + [k for k, s in scores.items() if s["state"] == 0]
    waits = [k for k, x in {**gates, **scores}.items() if x["state"] == "확인"]
    if not fails and total + left < 7:
        fails = ["점수 합계"]
    state = "탈락" if fails else "확인" if waits else "합격"
    return {"state": state, "total": total, "left": left, "fails": fails, "waits": waits}


def acq_to_fcf(rows):
    a, f = [x for x in col(rows, "acq") if ok(x)], [x for x in col(rows, "fcf") if ok(x)]
    return sum(a) / sum(f) if f and sum(f) > 0 else None


# ─── 원칙 3 ───
def discount_rate(t10):
    return max(t10 + 0.05, 0.09)


BANK_KEEP = 0.80


def as_bank(r):
    """은행용 한 해: 순이익은 보통주 몫으로, 오너이익은 그 80%로 봐요.
    예금과 대출이 현금흐름에 섞여서 FCF로는 남긴 돈을 알 수 없고, 20%는 대출을 늘릴 때 쌓아야 하는 자본으로 봐요."""
    ni = r["ni_common"] if ok(r.get("ni_common")) else r.get("ni")
    return dict(r, ni=ni, bank_oe=ni * BANK_KEEP if ok(ni) else None)


def owner_earnings(r, normalize=False):
    if "bank_oe" in r:
        return r["bank_oe"]
    f = norm_fcf(r) if normalize else r.get("fcf")
    return f - r["sbc"] if ok(f) and ok(r.get("sbc")) else None


def growth10(vals):
    """시작 3년 평균 → 끝 3년 평균의 1년 성장률. 빈 해가 있거나 시작이 적자면 계산하지 않아요."""
    if len(vals) < MIN_YEARS or not all(ok(v) for v in vals):
        return None
    a, b = mean(vals[:3]), mean(vals[-3:])
    if a <= 0:
        return None
    if b <= 0:
        return -1.0
    return (b / a) ** (1 / (len(vals) - 3)) - 1


def growth3(vals):
    v = vals[-4:]
    if len(v) < 4 or not all(ok(x) for x in v) or v[0] <= 0 or v[-1] <= 0:
        return None
    return (v[-1] / v[0]) ** (1 / 3) - 1


def base_growth(rows, normalize=False):
    def per(f):
        return [f(r) / r["shares"] if ok(f(r)) and ok(r.get("shares")) else None for r in rows]
    eps, oe = per(lambda r: r.get("ni")), per(lambda r: owner_earnings(r, normalize))
    ge, go = growth10(eps), growth10(oe)
    total = not any(ok(r.get("shares")) for r in rows)
    if total:  # 주식 수를 전혀 모르는 회사는 주당이 아니라 회사 전체 이익으로 (화면에 알려요)
        eps, oe = col(rows, "ni"), [owner_earnings(r, normalize) for r in rows]
        ge, go = growth10(eps), growth10(oe)
    g = min(ge, go) if ok(ge) and ok(go) else None
    recent = [x for x in (growth3(eps), growth3(oe)) if ok(x)]
    return {"eps": ge, "oe": go, "g": g, "recent": min(recent) if recent else None,
            "slow": ok(g) and g > 0 and bool(recent) and min(recent) < g / 2, "years": len(rows), "total": total}


def dcf(oe, g, tg, r, years=5):
    """앞 5년은 g로, 그 뒤는 tg로 영원히 자란다고 보고 오늘 가치로 더해요"""
    pv, e = 0.0, oe
    for i in range(1, years + 1):
        e *= 1 + g
        pv += e / (1 + r) ** i
    return pv + e * (1 + tg) / (r - tg) / (1 + r) ** years


def scenarios(oe, g, r, margins=None, rev_ps=None):
    """비관 30 · 기준 50 · 낙관 20. margins=(최저, 평균, 최고)를 주면 경기 민감주 방식이에요."""
    tg = (0.02, 0.025, 0.03)
    if margins:
        vals = [dcf(rev_ps * m, t, t, r) for m, t in zip(margins, tg)]
        gs = tg
    else:
        g = min(g, MAX_GROWTH)
        gs = (g / 2, g, min(g * 1.5, MAX_GROWTH))
        vals = [dcf(oe, x, t, r) for x, t in zip(gs, tg)]
    w = 0.3 * vals[0] + 0.5 * vals[1] + 0.2 * vals[2]
    return {"growth": gs, "values": vals, "weighted": w}


def fair_per(r, past=None, industry=None):
    """적정 PER = 공식 1÷(r−2.5%), 과거 10년 중간값, 업종 평균 중 가장 낮은 값 (최대 30배)"""
    c = {"공식": 1 / (r - 0.025), "과거 중간값": past, "업종 평균": industry, "상한": 30.0}
    c = {k: v for k, v in c.items() if ok(v) and v > 0}
    k = min(c, key=c.get)
    return c[k], k, c


def past_per(rows, closes):
    """결산일 주가 ÷ 그해 주당순이익의 중간값. closes: 날짜 → 종가 함수"""
    v = []
    for r in rows:
        if ok(r.get("ni")) and ok(r.get("shares")) and r["ni"] > 0:
            p = closes(r["end"])
            if ok(p):
                v.append(p / (r["ni"] / r["shares"]))
    return median(v) if len(v) >= 5 else None


def center(d, p, explained=False, monopoly=False):
    """두 값에서 내재가치 하나 정하기 → (값, 차이, 어떻게 정했는지)"""
    lo, hi = min(d, p), max(d, p)
    diff = (hi - lo) / lo
    mix = (2 * lo + hi) / 3
    if monopoly:
        return hi, diff, "독과점 세 조건을 모두 만족해서 큰 값을 썼어요."
    if diff <= 0.15:
        return d, diff, "차이가 15% 이내라 DCF 값을 썼어요."
    if diff <= 0.30:
        if explained:
            return d, diff, "차이가 15~30%이고 이유를 적어서 DCF 값을 썼어요."
        return mix, diff, "차이가 15~30%인데 아직 이유를 적지 않아 낮은 쪽에 무게를 뒀어요."
    return mix, diff, "차이가 30%를 넘어서 (2 × 낮은 값 + 높은 값) ÷ 3을 썼어요."


def value(oe, g, r, score, past=None, industry=None, explained=False, monopoly=False, margins=None, rev_ps=None):
    """내재가치와 매수 가격. 계산할 수 없으면 {'ok': False, 'why': 이유}"""
    if margins:
        if not ok(rev_ps) or margins[1] <= 0:
            return {"ok": False, "why": "10년 평균 오너이익률이 0보다 작아서 계산할 수 없어요."}
        base, g_next = rev_ps * margins[1], 0.025
    else:
        if not ok(oe):
            return {"ok": False, "why": "주당 오너이익을 계산할 자료가 부족해요."}
        if oe <= 0:
            return {"ok": False, "why": "주당 오너이익이 0보다 작아요. 이런 회사는 가격을 매기지 않아요."}
        if not ok(g):
            return {"ok": False, "why": "10년 성장률을 계산할 자료가 부족해요."}
        if g < 0:
            return {"ok": False, "why": "10년 성장률이 마이너스예요. 원칙 2부터 다시 봐야 해요."}
        base, g_next = oe, min(g, MAX_GROWTH)
    s = scenarios(oe, g, r, margins, rev_ps)
    per, per_from, per_all = fair_per(r, past, industry)
    pv = base * (1 + g_next) * per
    iv, diff, how = center(s["weighted"], pv, explained, monopoly)
    mos = MOS.get(score)
    return {"ok": True, "scen": s, "dcf": s["weighted"], "per_value": pv, "per": per, "per_from": per_from, "per_all": per_all,
            "iv": iv, "diff": diff, "how": how, "mos": mos, "buy": iv * (1 - mos) if mos else None, "base": base, "r": r}


# ─── 원칙 4 ───
def portfolio(holds, cash):
    """holds: [{ticker, market, group, shares, price(달러)}]. 가격을 모르는 종목이 있으면 비중을 계산하지 않아요."""
    if any(not ok(h.get("price")) for h in holds):
        return {"ok": False, "missing": [h["ticker"] for h in holds if not ok(h.get("price"))]}
    val = {h["ticker"]: h["shares"] * h["price"] for h in holds}
    total = sum(val.values()) + cash
    if total <= 0:
        return {"ok": False, "missing": []}
    w = {k: v / total for k, v in val.items()}
    kr = sum(w[h["ticker"]] for h in holds if h["market"] == "KR")
    cw = cash / total
    al = []
    for h in holds:
        if h["market"] == "US" and w[h["ticker"]] > 0.20:
            al.append(f"{h['ticker']} 비중이 {P(w[h['ticker']])}예요. 상한 20%를 넘었으니 더 사지 않아요.")
    if cw < 0.15:
        al.append(f"현금이 {P(cw)}예요. 15%가 될 때까지 새로 사지 않고 채워요.")
    elif cw > 0.25:
        al.append(f"현금이 {P(cw)}예요. 살 가격에 온 회사가 있을 때만 사서 낮춰요. 억지로 사지는 않아요.")
    if kr > 0.30:
        al.append(f"한국 주식이 {P(kr)}예요. 30% 이하로 둬야 해요.")
    seen = {}
    for h in holds:
        k = (h.get("group") or "").strip()
        if k:
            seen.setdefault(k, []).append(h["ticker"])
    al += [f"{', '.join(v)}: 비슷한 회사({k})를 둘 이상 갖고 있어요. 하나만 담는 게 원칙이에요." for k, v in seen.items() if len(v) > 1]
    return {"ok": True, "total": total, "w": w, "cash": cw, "kr": kr, "alerts": al}


def pay(usd, krw, need, rate=None):
    """달러 need만큼 내고 남는 (달러, 원). 달러를 먼저 쓰고, 모자라면 원을 오늘 환율(rate)로 바꿔 써요. 그래도 모자라면 None"""
    if need <= usd + 0.005:
        return max(usd - need, 0.0), krw
    left = krw - (need - usd) * rate if ok(rate) else -1.0
    return (0.0, max(left, 0.0)) if left >= -1 and ok(rate) else None


def can_buy(price, held_value, cash, total, cap=0.20):
    """지금 몇 주까지 살 수 있나 → (주 수, 이유). 종목 상한 20%와 현금 15%를 함께 지켜요."""
    if total <= 0:
        return 0, "내 계좌에 현금과 보유 종목을 먼저 넣어 주세요."
    if price > total * cap:
        return 0, f"1주가 종목 상한보다 비싸요. 계좌가 {price / cap:,.0f}달러가 될 때까지 기다려요."
    by_cap = math.floor((total * cap - held_value) / price + 1e-9)
    by_cash = math.floor((cash - total * 0.15) / price + 1e-9)
    n = max(0, min(by_cap, by_cash))
    if n == 0:
        return 0, "이미 종목 상한 20%에 닿았어요." if by_cap <= 0 else "사고 나면 현금이 15% 아래로 내려가요."
    return n, "종목 상한 20%와 현금 15%를 지키는 범위예요."


# ─── 원칙 5 ───
def sell_signal(price, iv, shares, broken=False):
    if broken:
        return "모두 팔기", "산 이유나 해자가 깨졌다고 표시했어요."
    if not ok(price) or not ok(iv) or iv <= 0:
        return None, "기록한 내재가치가 없어서 가격으로는 판단하지 못해요."
    if price > iv * 1.2:
        return "모두 팔기", "주가가 내재가치보다 20% 넘게 비싸요."
    if price >= iv:
        return ("모두 팔기", "1주뿐이라 내재가치에 닿으면 팔아요.") if shares <= 1 else ("절반 팔기", "주가가 내재가치에 닿았어요.")
    return "들고 있기", f"내재가치까지 {P(iv / price - 1)} 남았어요."
