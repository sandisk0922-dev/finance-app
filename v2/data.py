# -*- coding: utf-8 -*-
"""
자료 받아오기 (SEC 공시 10년 치, 주가, 환율, 국채 금리)

앞부분은 지금 쓰는 app.py에서 그대로 가져온 함수들이고,
뒷부분(load_us 아래)이 5대원칙 계산에 필요한 '10년 표'를 만드는 새 부분이에요.
"""
import datetime as dt
import email.utils
import io
import json
import math
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from collections import defaultdict
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import streamlit as st


SEC_HEADERS = {"User-Agent": "PersonalFinanceViewer/1.0 contact@example.com", "Accept-Encoding": "gzip, deflate"}

WEB_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

TEST_DIR = os.environ.get("FINAPP_TEST_DIR")  # 개발자 시험용 (평소엔 신경 쓰지 않아도 돼요)


def isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and not (isinstance(v, float) and math.isnan(v))


def div(a, b):
    if not isnum(a) or not isnum(b) or b == 0:
        return None
    return a / b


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


def norm(t):
    """비교용 글자: 소문자로, 띄어쓰기·점·쉼표 같은 기호는 빼요 (예: 'Space X' → 'spacex')"""
    return re.sub(r"[^0-9a-z가-힣]", "", str(t).lower())

_TAIL = r"(\b(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|holdings?|group|sa|nv|ag|se|llc|lp|the|adr|ads)\b|/[a-z]+/|[.,])"


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def ticker_table():
    data = get_json("https://www.sec.gov/files/company_tickers.json")
    rows = [{"ticker": v["ticker"].upper(), "name": v["title"], "cik": int(v["cik_str"])} for v in data.values()]
    # SEC 목록은 회사 규모(시가총액) 큰 순서라서, 이름으로 찾을 때 큰 회사가 먼저 나오게 순서를 그대로 둬요
    df = pd.DataFrame(rows).drop_duplicates("ticker").reset_index(drop=True)
    # 이름 찾기용: n = 기호 뺀 이름, core = 'Inc', 'Corp' 같은 꼬리말까지 뺀 이름 (예: 'spaceexplorationtechnologies')
    df["n"] = df["name"].map(norm)
    df["core"] = df["name"].str.lower().str.replace(_TAIL, "", regex=True).map(norm)
    return df

GOOD_FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A", "20-F", "20-F/A", "40-F", "6-K", "8-K", "10-KT",
              "S-1", "S-1/A", "F-1", "F-1/A", "424B4"}  # 상장 신청서(S-1)의 숫자도 써요: 막 상장한 회사의 지난 실적


LONG_Q = 125  # 코스트코·펩시코처럼 한 분기가 16~17주인 회사도 있어요


def _d(s):
    return dt.date.fromisoformat(s) if s else None


def trace(facts, concepts, unit="USD", tax="us-gaap"):
    """여러 이름(개념) 중 '가장 최근까지 쓰인 이름'을 우선해서 (시작일, 종료일) -> (값, 출처) 사전을 만들어요.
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
            if key not in best or it.get("filed", "") >= best[key][1]["filed"]:
                best[key] = (float(it["val"]), {"form": it.get("form", ""), "filed": it.get("filed", ""), "accn": it.get("accn", ""), "tag": c})
        if best:
            latest = max(k[1] for k in best)
            per.append((latest, -order, best))
    per.sort(key=lambda x: (x[0], x[1]), reverse=True)
    out = {}
    for _, _, best in per:
        for k, v in best.items():
            out.setdefault(k, v)
    return out


def points(facts, concepts, unit="USD", tax="us-gaap"):
    """trace에서 값만: (시작일, 종료일) -> 값"""
    return {k: v for k, (v, _) in trace(facts, concepts, unit, tax).items()}


def quarter_parts(keys, longest=100, cum=False):
    """분기 끝나는 날 → 그 분기를 만드는 기간. 기간이 하나면 보고서에 적힌 3개월 값이고,
    둘이면 누적값끼리 뺀 값이에요 (예: 1년 − 9개월 = 마지막 분기).
    cum=True: 현금흐름표 항목용. 이 표는 누적으로만 나와서 뺀 값을 먼저 써요. 같은 이름의 3개월 값은 손익계산서의
    일부 금액일 때가 있어요 (메타·홈디포의 감가상각)."""
    q, by_start = {}, defaultdict(list)
    for s, e in keys:
        if s is None:
            continue
        if 80 <= (e - s).days <= longest:
            q[e] = ((s, e),)
        by_start[s].append(e)
    for s, ends in by_start.items():
        ends.sort()
        for e1, e2 in zip(ends, ends[1:]):
            if 80 <= (e2 - e1).days <= longest and (cum or e2 not in q):
                q[e2] = ((s, e2), (s, e1))
    return q


def quarterly(pts, longest=100, cum=False):
    """3개월 값을 만들어요. longest = 분기 하나로 볼 가장 긴 날수"""
    q = {e: pts[k[0]] - (pts[k[1]] if len(k) > 1 else 0.0) for e, k in quarter_parts(pts, longest, cum).items()}
    return pd.Series(q, dtype="float64").sort_index()


def instant(pts):
    return pd.Series({e: v for (s, e), v in pts.items() if s is None}, dtype="float64").sort_index()


def last_four(ends):
    """이어진 마지막 분기 4개의 끝나는 날. 분기가 빠져 있으면 None"""
    e = sorted(ends)[-4:]
    return e if len(e) == 4 and 250 <= (e[3] - e[0]).days <= 300 and all(75 <= (b - a).days <= LONG_Q for a, b in zip(e, e[1:])) else None


def val_at(s, d, tol=20):
    if s is None or d is None or not len(s):
        return None
    near = [x for x in s.index if abs((x - d).days) <= tol]
    if not near:
        return None
    v = s[near[-1]]
    return float(v) if isnum(float(v)) else None


def _naver(code):
    r = requests.get("https://fchart.stock.naver.com/sise.nhn",
                     params={"symbol": code, "timeframe": "day", "count": 3000, "requestType": 0},
                     headers=WEB_HEADERS, timeout=20)
    if r.status_code != 200:
        return None
    items = re.findall(r'data="(\d{8})\|[^|]*\|[^|]*\|[^|]*\|([\d.]+)\|', r.text)
    if not items:
        return None
    return pd.Series([float(c) for _, c in items], index=pd.to_datetime([d for d, _ in items], format="%Y%m%d"),
                     dtype="float64").sort_index()


KST = dt.timezone(dt.timedelta(hours=9))


def kst_today():
    return dt.datetime.now(KST).date()


@st.cache_data(ttl=60 * 60 * 3, show_spinner=False)
def usd_krw(day=None):
    """오늘 1달러 = 몇 원인지 (무료 환율 사이트 2곳 → 안 되면 Yahoo).
    day(한국 날짜)가 바뀌면 저장해 둔 값을 버리고 새로 받아와요. 같은 날 안에서도 3시간마다 다시 받아요."""
    if TEST_DIR:
        return 1400.0, "시험 데이터", dt.date.today().isoformat()
    try:
        r = requests.get("https://api.frankfurter.app/latest", params={"from": "USD", "to": "KRW"}, timeout=10)
        if r.status_code == 200:
            j = r.json()
            return float(j["rates"]["KRW"]), "유럽중앙은행(Frankfurter)", j.get("date", "")
    except Exception:
        pass
    try:
        r = requests.get("https://open.er-api.com/v6/latest/USD", timeout=10)
        if r.status_code == 200:
            j = r.json()
            return float(j["rates"]["KRW"]), "ExchangeRate-API", j.get("time_last_update_utc", "")[:16]
    except Exception:
        pass
    s, _ = _yahoo_chart("KRW=X", "1mo")
    if s is not None and len(s):
        return float(s.iloc[-1]), "Yahoo", f"{s.index[-1]:%Y-%m-%d}"
    raise RuntimeError("환율을 받아오지 못했어요")


@st.cache_data(ttl=60 * 60 * 3, show_spinner=False)
def usd_krw_month(day=None):
    """최근 한 달 환율 [('12-01', 1450.2), …] (유럽중앙은행 → 안 되면 Yahoo). 모두 실패하면 오류를 내서 저장되지 않게 해요."""
    if TEST_DIR:
        return [(f"12-{i:02d}", 1380.0 + i) for i in range(1, 21)]
    start = (kst_today() - dt.timedelta(days=31)).isoformat()
    try:
        r = requests.get(f"https://api.frankfurter.app/{start}..", params={"from": "USD", "to": "KRW"}, timeout=10)
        if r.status_code == 200:
            v = sorted((k, float(x["KRW"])) for k, x in r.json()["rates"].items())
            if len(v) > 1:
                return [(k[5:], x) for k, x in v]
    except Exception:
        pass
    s, _ = _yahoo_chart("KRW=X", "1mo")
    if s is not None and len(s) > 1:
        return [(f"{k:%m-%d}", float(x)) for k, x in s.items()]
    raise RuntimeError("환율 흐름을 받아오지 못했어요")

PEER_GROUPS = {
    "반도체": ["NVDA", "AMD", "INTC", "AVGO", "QCOM", "MU", "TXN", "ADI", "MRVL", "ARM", "NXPI", "ON"],
    "반도체 장비": ["AMAT", "LRCX", "KLAC", "ASML", "TER", "ENTG"],
    "소프트웨어": ["MSFT", "ORCL", "ADBE", "CRM", "NOW", "INTU", "PLTR", "SNOW", "WDAY"],
    "인터넷 광고·SNS": ["GOOGL", "META", "PINS", "SNAP", "RDDT", "TTD"],
    "온라인 쇼핑": ["AMZN", "SHOP", "EBAY", "ETSY", "MELI", "PDD", "BABA", "CPNG"],
    "전기차·자동차": ["TSLA", "GM", "F", "RIVN", "LCID", "TM", "STLA"],
    "AI 데이터센터·클라우드": ["CRWV", "NBIS", "IREN", "APLD", "CIFR", "WULF"],
    "양자컴퓨터": ["IONQ", "RGTI", "QBTS", "QUBT", "ARQQ"],
    "바이오": ["AMGN", "VRTX", "MRNA", "GILD", "REGN", "BIIB", "BNTX", "ALNY"],
    "제약": ["LLY", "JNJ", "PFE", "MRK", "ABBV", "BMY", "NVO", "AZN"],
    "헬스케어 보험": ["UNH", "ELV", "CI", "HUM", "CVS", "CNC"],
    "미국 은행": ["JPM", "BAC", "WFC", "C", "GS", "MS", "USB"],
    "카드·결제": ["V", "MA", "PYPL", "AXP", "COF", "FI"],
    "대형 마트·유통": ["WMT", "COST", "TGT", "HD", "LOW", "KR", "DG"],
    "석유·가스": ["XOM", "CVX", "COP", "OXY", "SLB", "EOG"],
    "영상·음악 스트리밍": ["NFLX", "DIS", "WBD", "ROKU", "SPOT"],
    "사이버보안": ["CRWD", "PANW", "FTNT", "ZS", "NET", "OKTA", "S"],
    "항공우주·방산": ["LMT", "RTX", "NOC", "GD", "BA", "LHX"],
    "우주": ["RKLB", "ASTS", "LUNR", "PL", "RDW"],
    "원전·전력": ["CEG", "VST", "OKLO", "SMR", "NEE", "GEV", "TLN"],
    "음료·과자": ["KO", "PEP", "MDLZ", "KHC", "HSY", "MNST"],
    "외식": ["MCD", "SBUX", "CMG", "YUM", "DPZ", "QSR"],
    "통신": ["T", "VZ", "TMUS"],
    "한국 반도체": ["005930", "000660", "042700", "058470", "403870", "240810", "039030", "000990"],
    "한국 2차전지": ["373220", "006400", "096770", "247540", "086520", "003670", "066970"],
    "한국 자동차": ["005380", "000270", "012330", "204320", "011210"],
    "한국 인터넷": ["035420", "035720", "323410", "377300"],
    "한국 게임": ["259960", "036570", "251270", "263750", "293490"],
    "한국 바이오·제약": ["207940", "068270", "196170", "000100", "128940", "326030", "302440"],
    "한국 금융지주": ["105560", "055550", "086790", "316140", "138040", "024110"],
    "한국 증권": ["006800", "005940", "016360", "039490", "071050"],
    "한국 조선": ["009540", "329180", "010140", "042660", "010620"],
    "한국 방산·항공": ["012450", "079550", "064350", "047810"],
    "한국 전력·원전": ["034020", "267260", "298040", "010120", "052690", "015760"],
    "한국 화학": ["051910", "011170", "009830", "011780"],
    "한국 철강": ["005490", "004020", "460860"],
    "한국 통신": ["017670", "030200", "032640"],
    "한국 엔터": ["352820", "041510", "035900", "122870"],
    "한국 화장품": ["090430", "051900", "192820", "161890", "278470"],
    "한국 식품": ["097950", "271560", "004370", "003230", "280360"],
    "한국 전자부품·가전": ["066570", "009150", "011070", "034220"],
    "한국 유통": ["139480", "023530", "069960", "282330", "007070"],
    "한국 항공": ["003490", "272450", "089590"],
}

KO_NAMES = {
    "애플": "AAPL", "마이크로소프트": "MSFT", "마소": "MSFT", "엔비디아": "NVDA", "아마존": "AMZN", "구글": "GOOGL",
    "알파벳": "GOOGL", "메타": "META", "페이스북": "META", "테슬라": "TSLA", "브로드컴": "AVGO", "버크셔해서웨이": "BRK-B",
    "버크셔": "BRK-B", "일라이릴리": "LLY", "릴리": "LLY", "비자": "V", "마스터카드": "MA", "제이피모건": "JPM",
    "JP모건": "JPM", "월마트": "WMT", "엑슨모빌": "XOM", "유나이티드헬스": "UNH", "존슨앤존슨": "JNJ", "프록터앤갬블": "PG",
    "홈디포": "HD", "코스트코": "COST", "넷플릭스": "NFLX", "오라클": "ORCL", "어도비": "ADBE", "세일즈포스": "CRM",
    "에이엠디": "AMD", "인텔": "INTC", "퀄컴": "QCOM", "마이크론": "MU", "텍사스인스트루먼트": "TXN",
    "어플라이드머티리얼즈": "AMAT", "램리서치": "LRCX", "케이엘에이": "KLAC", "팔란티어": "PLTR", "코어위브": "CRWV",
    "아이온큐": "IONQ", "리게티컴퓨팅": "RGTI", "리게티": "RGTI", "디웨이브": "QBTS", "퀀텀컴퓨팅": "QUBT",
    "슈퍼마이크로": "SMCI", "델": "DELL", "아이비엠": "IBM", "시스코": "CSCO", "코카콜라": "KO", "펩시코": "PEP",
    "펩시": "PEP", "맥도날드": "MCD", "스타벅스": "SBUX", "나이키": "NKE", "디즈니": "DIS", "보잉": "BA",
    "록히드마틴": "LMT", "캐터필러": "CAT", "쉐브론": "CVX", "화이자": "PFE", "모더나": "MRNA", "머크": "MRK",
    "애브비": "ABBV", "뱅크오브아메리카": "BAC", "골드만삭스": "GS", "모건스탠리": "MS", "웰스파고": "WFC",
    "페이팔": "PYPL", "우버": "UBER", "에어비앤비": "ABNB", "로블록스": "RBLX", "코인베이스": "COIN", "로빈후드": "HOOD",
    "마이크로스트래티지": "MSTR", "스트래티지": "MSTR", "리비안": "RIVN", "루시드": "LCID", "알리바바": "BABA",
    "쿠팡": "CPNG", "크라우드스트라이크": "CRWD", "팔로알토": "PANW", "스노우플레이크": "SNOW", "데이터독": "DDOG",
    "아리스타": "ANET", "마벨": "MRVL", "버티브": "VRT", "비스트라": "VST", "컨스텔레이션에너지": "CEG", "오클로": "OKLO",
    "뉴스케일": "SMR", "로켓랩": "RKLB", "아처": "ACHR", "조비": "JOBY", "사운드하운드": "SOUN", "빅베어": "BBAI",
    "템퍼스": "TEM", "레딧": "RDDT", "듀오링고": "DUOL", "앱러빈": "APP", "소파이": "SOFI", "어펌": "AFRM",
    "마라톤디지털": "MARA", "라이엇": "RIOT", "서클": "CRCL", "유니티": "U", "제너럴모터스": "GM", "지엠": "GM",
    "포드": "F", "쓰리엠": "MMM", "제너럴일렉트릭": "GE", "아메리칸익스프레스": "AXP", "아멕스": "AXP", "블랙록": "BLK",
    "버라이즌": "VZ", "에이티앤티": "T", "티모바일": "TMUS", "컴캐스트": "CMCSA", "인튜이트": "INTU", "서비스나우": "NOW",
    "워크데이": "WDAY", "줌": "ZM", "도큐사인": "DOCU", "핀터레스트": "PINS", "스냅": "SNAP", "이베이": "EBAY",
    "타깃": "TGT", "룰루레몬": "LULU", "치폴레": "CMG", "버텍스": "VRTX", "인튜이티브서지컬": "ISRG", "에이에스엠엘": "ASML",
    "ASML": "ASML", "아스트라제네카": "AZN", "샤오미": "XIACY", "아마존닷컴": "AMZN", "알파벳A": "GOOGL",
    "구글C": "GOOG", "넥스트에라": "NEE", "듀크에너지": "DUK", "유나이티드파슬": "UPS", "페덱스": "FDX",
    "블록": "XYZ", "스퀘어": "XYZ", "쇼피파이": "SHOP", "몽고디비": "MDB", "클라우드플레어": "NET", "지스케일러": "ZS",
    "옥타": "OKTA", "트윌리오": "TWLO", "엔페이즈": "ENPH", "퍼스트솔라": "FSLR", "아이렌": "IREN", "갤럭시디지털": "GLXY",
    "비트마인": "BMNR", "써클": "CRCL", "엑손모빌": "XOM", "존슨앤드존슨": "JNJ", "피앤지": "PG", "코카": "KO",
    # 바이오·헬스케어
    "암젠": "AMGN", "앰젠": "AMGN", "길리어드": "GILD", "길리어드사이언스": "GILD", "리제네론": "REGN", "바이오젠": "BIIB",
    "버텍스파마": "VRTX", "버텍스파마슈티컬스": "VRTX", "다나허": "DHR", "써모피셔": "TMO", "애보트": "ABT", "애벗": "ABT",
    "메드트로닉": "MDT", "스트라이커": "SYK", "일루미나": "ILMN", "노보노디스크": "NVO", "브리스톨마이어스": "BMY",
    "브리스톨마이어스스퀴브": "BMY", "비엠에스": "BMY", "씨브이에스": "CVS", "시그나": "CI", "휴마나": "HUM", "엘레반스": "ELV",
    "힘스앤허스": "HIMS", "힘스": "HIMS", "바이오엔텍": "BNTX", "노바백스": "NVAX", "리커전": "RXRX", "크리스퍼": "CRSP",
    "인사이트": "INCY", "앨나일람": "ALNY", "에드워즈": "EW", "덱스콤": "DXCM", "보스턴사이언티픽": "BSX", "조에티스": "ZTS",
    "맥케슨": "MCK", "센틴": "CNC", "아이큐비아": "IQV", "인슐렛": "PODD", "레스메드": "RMD", "아이덱스": "IDXX",
    # 반도체·기술
    "티에스엠씨": "TSM", "TSMC": "TSM", "대만반도체": "TSM", "소니": "SONY", "씨게이트": "STX", "웨스턴디지털": "WDC",
    "샌디스크": "SNDK", "시놉시스": "SNPS", "케이던스": "CDNS", "아날로그디바이스": "ADI", "온세미": "ON", "엔엑스피": "NXPI",
    "마이크로칩": "MCHP", "글로벌파운드리스": "GFS", "코히런트": "COHR", "루멘텀": "LITE", "크레도": "CRDO",
    "아스테라랩스": "ALAB", "셀레스티카": "CLS", "네비우스": "NBIS", "테라다인": "TER", "오토데스크": "ADSK",
    "아틀라시안": "TEAM", "허브스팟": "HUBS", "일렉트로닉아츠": "EA", "테이크투": "TTWO", "로쿠": "ROKU", "에이치피": "HPQ",
    "휴렛팩커드": "HPQ", "휴렛팩커드엔터프라이즈": "HPE", "넷앱": "NTAP", "퓨어스토리지": "PSTG", "시에나": "CIEN",
    "노키아": "NOK", "에릭슨": "ERIC", "스포티파이": "SPOT", "메르카도리브레": "MELI", "바이두": "BIDU", "징동": "JD",
    "핀둬둬": "PDD", "테무": "PDD", "니오": "NIO", "샤오펑": "XPEV", "리오토": "LI", "퀀텀스케이프": "QS",
    "플러그파워": "PLUG", "블룸에너지": "BE", "선런": "RUN", "아이온큐": "IONQ",
    # 소비·산업·금융·에너지
    "부킹홀딩스": "BKNG", "익스피디아": "EXPE", "메리어트": "MAR", "힐튼": "HLT", "로우스": "LOW", "티제이맥스": "TJX",
    "필립모리스": "PM", "알트리아": "MO", "몬델리즈": "MDLZ", "허쉬": "HSY", "크래프트하인즈": "KHC", "제너럴밀스": "GIS",
    "콜게이트": "CL", "킴벌리클라크": "KMB", "에스티로더": "EL", "유나이티드항공": "UAL", "델타항공": "DAL",
    "아메리칸항공": "AAL", "사우스웨스트": "LUV", "카니발": "CCL", "노스롭그루먼": "NOC", "레이시온": "RTX", "알티엑스": "RTX",
    "제너럴다이내믹스": "GD", "허니웰": "HON", "디어": "DE", "존디어": "DE", "유니언퍼시픽": "UNP", "웨이스트매니지먼트": "WM",
    "시티그룹": "C", "씨티": "C", "찰스슈왑": "SCHW", "블랙스톤": "BX", "케이케이알": "KKR", "프로그레시브": "PGR", "처브": "CB",
    "에이아이지": "AIG", "메트라이프": "MET", "아메리칸타워": "AMT", "프롤로지스": "PLD", "리얼티인컴": "O", "에퀴닉스": "EQIX",
    "디지털리얼티": "DLR", "코노코필립스": "COP", "옥시덴탈": "OXY", "슐럼버거": "SLB", "뉴몬트": "NEM", "프리포트": "FCX",
    "스페이스x": "SPCX", "스페이스엑스": "SPCX", "스페이스익스플로레이션": "SPCX",
    "린데": "LIN", "셔윈윌리엄스": "SHW", "다우": "DOW", "듀폰": "DD", "도요타": "TM", "토요타": "TM", "혼다": "HMC",
}

KO_LOOK = {norm(k): v for k, v in KO_NAMES.items()}  # 띄어쓰기·대소문자 상관없이 찾기용


def has_hangul(t):
    return any("가" <= ch <= "힣" for ch in t)

EN_NAMES = {
    "spacex": "SPCX", "spaceexploration": "SPCX", "spaceexplorationtechnologies": "SPCX",
    "google": "GOOGL", "facebook": "META", "berkshire": "BRK-B", "berkshirehathaway": "BRK-B", "jpmorgan": "JPM",
    "jpmorganchase": "JPM", "bankofamerica": "BAC", "bofa": "BAC", "goldman": "GS", "goldmansachs": "GS",
    "tsmc": "TSM", "cocacola": "KO", "coke": "KO", "pepsi": "PEP", "exxon": "XOM", "exxonmobil": "XOM",
    "att": "T", "tmobile": "TMUS", "pg": "PG", "procterandgamble": "PG", "procter": "PG", "jnj": "JNJ",
    "johnsonandjohnson": "JNJ", "lilly": "LLY", "elililly": "LLY", "mcdonalds": "MCD", "disney": "DIS",
    "microstrategy": "MSTR", "square": "XYZ", "block": "XYZ", "hp": "HPQ", "hewlettpackard": "HPQ", "3m": "MMM",
    "generalmotors": "GM", "generalelectric": "GE", "amex": "AXP", "americanexpress": "AXP", "nvidia": "NVDA",
    "amazon": "AMZN", "apple": "AAPL", "microsoft": "MSFT", "tesla": "TSLA", "netflix": "NFLX", "intel": "INTC",
    "boeing": "BA", "nike": "NKE", "starbucks": "SBUX", "walmart": "WMT", "costco": "COST", "oracle": "ORCL",
    "salesforce": "CRM", "adobe": "ADBE", "palantir": "PLTR", "coreweave": "CRWV", "ionq": "IONQ", "rigetti": "RGTI",
    "alibaba": "BABA", "coupang": "CPNG", "uber": "UBER", "airbnb": "ABNB", "paypal": "PYPL", "pfizer": "PFE",
    "moderna": "MRNA", "amgen": "AMGN", "vertex": "VRTX", "broadcom": "AVGO", "micron": "MU", "qualcomm": "QCOM",
    "supermicro": "SMCI", "sandisk": "SNDK", "toyota": "TM", "sony": "SONY", "asml": "ASML", "circle": "CRCL",
    "robinhood": "HOOD", "coinbase": "COIN", "rocketlab": "RKLB", "spotify": "SPOT", "shopify": "SHOP",
}


def _us_row(sym):
    hit = ticker_table()[ticker_table()["ticker"] == sym]
    return hit.iloc[0] if len(hit) else None


def _us_cands(df, skip=None, n=3):
    return [{"pick": t, "label": f"{t} · {nm[:24]}"} for t, nm in zip(df["ticker"], df["name"]) if t != skip][:n]


def find_us(w):
    """미국 회사 찾기 → (행 또는 None, 다른 후보, 어떻게 찾았는지)"""
    sym = re.sub(r"^([A-Z]{1,5})[ ./]+([A-Z])$", r"\1-\2", w.strip().upper())  # BRK.B · BRK B → BRK-B
    row = _us_row(sym.replace(" ", ""))
    if row is not None:
        return row, [], "ticker"
    key = norm(w)
    if not key:
        return None, [], None
    alias = EN_NAMES.get(key) or KO_LOOK.get(key)
    if alias and _us_row(alias) is not None:
        return _us_row(alias), [], "alias"
    core, full = ticker_table()["core"], ticker_table()["n"]
    steps = [core == key, full == key, core.str.startswith(key) if len(key) >= 2 else None,
             full.str.contains(key, regex=False) if len(key) >= 3 else None]
    words = re.findall(r"[0-9a-z]+", w.lower())
    if len(words) >= 2:  # 단어 여러 개: 순서가 달라도 모든 단어가 이름에 들어 있으면
        low = ticker_table()["name"].str.lower()
        m = pd.Series(True, index=ticker_table().index)
        for wd in words:
            m &= low.str.contains(r"\b" + re.escape(wd), regex=True)
        steps.append(m)
    for m in steps:
        if m is None:
            continue
        cand = ticker_table()[m]
        if len(cand):
            return cand.iloc[0], _us_cands(cand, cand.iloc[0]["ticker"]), "name"
    return None, [], None


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def _yahoo_search_raw(q):
    r = requests.get("https://query2.finance.yahoo.com/v1/finance/search",
                     params={"q": q, "quotesCount": 8, "newsCount": 0, "listsCount": 0}, headers=WEB_HEADERS, timeout=6)
    r.raise_for_status()  # 실패는 저장하지 않아요 (다음에 다시 시도)
    return [{"symbol": x["symbol"].upper(), "name": x.get("longname") or x.get("shortname") or "",
             "type": x.get("quoteType", "")} for x in r.json().get("quotes", []) if x.get("symbol")]


def yahoo_search(q):
    """Yahoo 검색창과 같은 검색 (별명·줄임말·영어 이름에 강해요). 안 되면 빈 목록."""
    if TEST_DIR:
        p = _test_file("yahoo_search.json")
        return json.load(open(p, encoding="utf-8")).get(norm(q), []) if p else []
    try:
        return _yahoo_search_raw(q.strip())
    except Exception:
        return []


# ─────────────────────────────────────────────
# 여기부터 5대원칙용: 10년 표 만들기
# ─────────────────────────────────────────────
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "20-F", "20-F/A", "40-F"}

FLOW10 = {
    "rev": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet",
            "SalesRevenueServicesNet", "RevenuesNetOfInterestExpense"],
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices"],
    "gross": ["GrossProfit"],
    "op": ["OperatingIncomeLoss"],
    "ni": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
    "ni_common": ["NetIncomeLossAvailableToCommonStockholdersBasic"],  # 우선주 배당을 뺀 순이익 (은행의 주당순이익용)
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsForCapitalImprovements", "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
           "DepreciationAndAmortization", "Depreciation"],
    # 인수로 생긴 무형자산 상각: 앞의 것은 이름에 '인수'가 있고, 뒤의 것은 무형자산 상각 전체예요
    "amort_acq": ["AmortizationOfAcquiredIntangibleAssets"],
    "amort": ["AmortizationOfIntangibleAssets"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "acq": ["PaymentsToAcquireBusinessesNetOfCashAcquired", "PaymentsToAcquireBusinessesGross"],
    "d_ar": ["IncreaseDecreaseInAccountsReceivable", "IncreaseDecreaseInReceivables"],
    "d_inv": ["IncreaseDecreaseInInventories"],
}
CASH_ITEMS = {"ocf", "capex", "sbc", "da", "amort_acq", "amort", "acq", "d_ar", "d_inv"}  # 현금흐름표에 누적으로 적히는 항목
STOCK10 = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"],
    "sti": ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
    "assets": ["Assets"],
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "ca": ["AssetsCurrent"],
    "cl": ["LiabilitiesCurrent"],
    "inv": ["InventoryNet"],
    "ap": ["AccountsPayableCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent", "AccountsPayableTradeCurrent"],
    "defrev": ["ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"],
    "ltd_nc": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "SeniorLongTermNotes",
               "LongTermNotesPayable", "ConvertibleLongTermNotesPayable", "ConvertibleDebtNoncurrent"],
    "ltd_c": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "ConvertibleNotesPayableCurrent",
              "ConvertibleDebtCurrent"],
    "debt_cur": ["DebtCurrent"],
    "stb": ["ShortTermBorrowings", "CommercialPaper", "OtherShortTermBorrowings"],
    "ltd_all": ["LongTermDebt", "DebtLongtermAndShorttermCombinedAmount", "DebtInstrumentCarryingAmount"],
}
DEBT_KEYS = ["ltd_nc", "ltd_c", "debt_cur", "stb", "ltd_all"]
SHARE_TAGS = ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
              "WeightedAverageNumberOfSharesOutstandingBasic"]
EPS_TAG = "EarningsPerShareDiluted"
SPLIT_NICE = [1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50]


def _raw(facts, tag, unit, tax="us-gaap"):
    arr = ((facts.get("facts", {}).get(tax, {}).get(tag) or {}).get("units") or {}).get(unit) or []
    return [it for it in arr if (not it.get("form") or it["form"] in GOOD_FORMS) and it.get("filed")]


def find_splits(facts):
    """주식 분할 찾기. 같은 기간의 주식 수가 나중 보고서에서 2배·10배로 고쳐 적혔으면 그 사이에 분할이 있었던 거예요.
    결과: [(분할 뒤 숫자가 처음 나온 제출일, 배수)]"""
    found = []
    for tag in SHARE_TAGS:
        by = defaultdict(list)
        for it in _raw(facts, tag, "shares"):
            by[(it.get("start"), it["end"])].append((it["filed"], float(it["val"])))
        for lst in by.values():
            lst.sort()
            for (f1, v1), (f2, v2) in zip(lst, lst[1:]):
                if v1 <= 0 or v2 <= 0 or f1 == f2:
                    continue
                r = v2 / v1
                for n in SPLIT_NICE:
                    for x in (n, 1 / n):
                        if abs(r / x - 1) < 0.015:
                            found.append([f1, f2, x])
    # 주식 수를 종류별로만 적던 회사(구글 등)는 주당순이익이 1/20로 고쳐진 것으로 찾아요. 우연을 막으려고 두 기간 이상 같아야 해요.
    by, eps = defaultdict(list), []
    for it in _raw(facts, EPS_TAG, "USD/shares"):
        by[(it.get("start"), it["end"])].append((it["filed"], float(it["val"])))
    for lst in by.values():
        lst.sort()
        for (f1, v1), (f2, v2) in zip(lst, lst[1:]):
            if f1 != f2 and v1 * v2 > 0 and min(abs(v1), abs(v2)) >= 0.2:
                for n in SPLIT_NICE[1:]:
                    for x in (n, 1 / n):
                        if abs(v1 / v2 / x - 1) < 0.02:
                            eps.append([f1, f2, x])
    found += [e for e in eps if sum(o[2] == e[2] and o[0] < e[1] and e[0] < o[1] for o in eps) >= 2]
    # 기간이 겹치고 배수가 같으면 같은 분할이에요
    found.sort()
    merged = []
    for lo, hi, x in found:
        for m in merged:
            if abs(m[2] / x - 1) < 0.02 and lo < m[1] and m[0] < hi:
                m[0], m[1] = max(m[0], lo), min(m[1], hi)
                break
        else:
            merged.append([lo, hi, x])
    return sorted((hi, x) for _, hi, x in merged)


def split_factor(splits, filed):
    f = 1.0
    for first_after, x in splits:
        if filed < first_after:
            f *= x
    return f


def share_trace(facts, splits):
    """(시작일, 종료일) → (희석 주식 수, 출처). 옛날 숫자는 분할에 맞춰 지금 기준으로 고쳐요.
    찾는 순서: 공시된 희석 주식 수 → 순이익 ÷ 희석 주당순이익 → 기본 주식 수 (how에 적어 둬요)"""
    def src(it, how):
        return {"form": it.get("form", ""), "filed": it["filed"], "accn": it.get("accn", ""), "how": how}
    out, basic = {}, {}
    for tag in SHARE_TAGS:
        best = {}
        for it in _raw(facts, tag, "shares"):
            if not it.get("start") or float(it["val"]) <= 0:
                continue
            k = (_d(it["start"]), _d(it["end"]))
            if k not in best or it["filed"] >= best[k][1]:
                best[k] = (float(it["val"]) * split_factor(splits, it["filed"]), it["filed"], it)
        for k, (v, _, it) in best.items():
            if tag == SHARE_TAGS[-1]:
                basic[k] = (v, src(it, "기본 주식 수"))
            else:
                out.setdefault(k, (v, src(it, "")))
    # 희석 주식 수가 비어 있으면: 순이익 ÷ 희석 주당순이익
    ni, best = points(facts, FLOW10["ni"]), {}
    for it in _raw(facts, EPS_TAG, "USD/shares"):
        k = (_d(it.get("start")), _d(it["end"]))
        if k[0] and abs(float(it["val"])) >= 0.2 and (k not in best or it["filed"] >= best[k][1]):
            best[k] = (float(it["val"]) / split_factor(splits, it["filed"]), it["filed"], it)
    for k, (v, _, it) in best.items():
        if k not in out and isnum(ni.get(k)) and ni[k] / v > 0:
            out[k] = (ni[k] / v, src(it, "순이익 ÷ 희석 주당순이익"))
    return {**basic, **out}


def diluted_shares(facts, splits):
    return {k: v for k, (v, _) in share_trace(facts, splits).items()}


def latest_shares(tr, newest):
    """가장 최근 분기(3개월)의 희석 주식 수와, 5년 전 같은 분기의 주식 수.
    연차보고서에는 마지막 분기만의 주식 수가 없어서, 그때는 바로 앞 분기 것이에요. 반년 넘게 묵은 숫자는 쓰지 않아요."""
    q = {e: (s, *tr[(s, e)]) for s, e in sorted(tr) if 80 <= (e - s).days <= LONG_Q}
    if not q or newest is None or (newest - max(q)).days > 200:
        return None
    e = max(q)
    s, v, src = q[e]
    old = next((q[x] for x in q if abs((e - x).days - 1826) <= 20), None)
    return {"n": v, "start": s, "end": e, "src": src, "ago": old[1] if old and old[2]["how"] == src["how"] else None}


def last_year(tr, fy_end):
    """최근 1년 값: 가장 최근 네 분기를 직접 더해요.
    tr: 항목 → trace 결과. 결과: 네 분기의 끝나는 날, 항목마다 합계·분기 값·출처, 다시 맞춰 보니 어긋난 항목"""
    parts = {k: quarter_parts(t, LONG_Q, k in CASH_ITEMS) for k, t in tr.items()}
    ends = next((x for x in (last_four(parts[k]) for k in ("ocf", "ni")) if x), None)
    if not ends or ends[-1] < fy_end:
        return None
    first = next(parts[k][ends[0]] for k in ("ocf", "ni") if ends[0] in parts[k])
    start = first[0][0] if len(first) == 1 else first[1][1] + dt.timedelta(days=1)
    out = {"start": start, "ends": ends, "sum": {}, "q": {}, "src": {}, "odd": []}
    for k, t in tr.items():
        near = [next((e for e in parts[k] if abs((e - d).days) <= 10), None) for d in ends]
        if None in near:
            continue
        keys = [parts[k][e] for e in near]
        out["q"][k] = [t[x[0]][0] - (t[x[1]][0] if len(x) > 1 else 0.0) for x in keys]
        out["sum"][k] = sum(out["q"][k])
        out["src"][k] = [t[y][1] for x in keys for y in x]
        # 맞춰 보기: 지난 회계연도 + 올해 누적 − 작년 같은 누적. 네 분기 합과 2% 넘게 다르면 알려요
        year = next((v for (s, e), (v, _) in t.items() if s and abs((e - fy_end).days) <= 10 and 350 <= (e - s).days <= 380), None)
        if year is None:
            continue
        check = year
        if (ends[-1] - fy_end).days > 20:
            def ytd(a, b):
                return next((v for (s, e), (v, _) in t.items() if s and abs((s - a).days) <= 10 and abs((e - b).days) <= 10), None)
            day, back = dt.timedelta(days=1), dt.timedelta(days=364)
            this, ago = ytd(fy_end + day, ends[-1]), ytd(fy_end + day - back, ends[-1] - back)
            check = year + this - ago if this is not None and ago is not None else None
        if check is not None and abs(check - out["sum"][k]) > 0.02 * max(abs(check), abs(out["sum"][k])):
            out["odd"].append(k)
    return out


def _at(facts, tags, d, tol=10):
    """날짜 d의 재무상태표 숫자. 앞에 적은 이름부터 차례로 찾아요."""
    for tag in tags:
        s = instant(points(facts, [tag]))
        v = val_at(s, d, tol)
        if v is not None:
            return v
    return None


def balance_at(facts, d):
    b = {k: _at(facts, tags, d) for k, tags in STOCK10.items()}
    cur = b["debt_cur"] if isnum(b["debt_cur"]) else (
        sum(x for x in (b["ltd_c"], b["stb"]) if isnum(x)) if isnum(b["ltd_c"]) or isnum(b["stb"]) else None)
    if isnum(b["ltd_nc"]):
        long = b["ltd_nc"]
    elif isnum(b["ltd_all"]):
        long = max(0.0, b["ltd_all"] - (b["ltd_c"] or 0.0))
    else:
        long = None
    b["debt_short"], b["debt_long"] = cur, long
    b["debt"] = (cur or 0.0) + (long or 0.0) if isnum(cur) or isnum(long) else None
    b["liquid"] = b["cash"] + (b["sti"] or 0.0) if isnum(b["cash"]) else None
    return b


def fiscal_ends(facts):
    """연차보고서(10-K·20-F)에 적힌 회계연도 끝나는 날들"""
    ends = {}
    for tag in FLOW10["ni"] + FLOW10["rev"]:
        for it in _raw(facts, tag, "USD"):
            if it.get("form") in ANNUAL_FORMS and it.get("start") and 350 <= (_d(it["end"]) - _d(it["start"])).days <= 380:
                ends[_d(it["end"])] = max(ends.get(_d(it["end"]), ""), it["filed"])
    if not ends:
        return []
    # 가장 최근 결산일에서 1년씩 거슬러 올라가며, 결산일이 아닌 날(분기 말로 끊은 1년)은 버려요
    keep = [max(ends)]
    for e in sorted(ends, reverse=True)[1:]:
        if 350 <= (keep[-1] - e).days <= 385:
            keep.append(e)
    return sorted(keep)


def build_table(facts, years=10):
    """회사 하나의 최근 10년 표 + 최근 12개월 + 최근 재무상태표"""
    ends = fiscal_ends(facts)[-years:]
    if not ends:
        return None
    splits = find_splits(facts)
    traces = {k: trace(facts, tags) for k, tags in FLOW10.items()}
    flows = {k: {x: v for x, (v, _) in t.items()} for k, t in traces.items()}
    shares = share_trace(facts, splits)
    dil = {k: v for k, (v, _) in shares.items()}

    def year_val(pts, e):
        c = [v for (s, x), v in pts.items() if s and abs((x - e).days) <= 10 and 350 <= (x - s).days <= 380]
        return c[0] if c else None

    gw = instant(points(facts, ["Goodwill"]))

    def bought(d):
        """그 무렵 재무상태표에 영업권(인수 때 더 얹어 준 돈)이 있나"""
        return any(v > 0 for x, v in gw.items() if abs((x - d).days) <= 380)

    def fy_src(k, e):
        return next((src for (s, x), (_, src) in traces[k].items() if s and abs((x - e).days) <= 10 and 350 <= (x - s).days <= 380), None)

    rows = []
    for e in ends:
        r = {"end": e, **{k: year_val(p, e) for k, p in flows.items()}, "shares": year_val(dil, e)}
        r.update({f"bs_{k}": v for k, v in balance_at(facts, e).items()})
        rows.append(own_da(finish_row(r), {(fy_src("da", e) or {}).get("tag")}, bought(e) and bought(ends[-1])))

    # 최근 1년: 네 분기를 직접 더해요. 분기가 빠져 있으면 마지막 회계연도를 쓰고, 화면에 그렇게 적어요.
    ttm, year = None, last_year(traces, ends[-1])
    if year:
        have = year["sum"]
        year["annual"] = [k for k in ("sbc", "da", "amort_acq", "amort") if k not in have and isnum(rows[-1][k])]  # 1년에 한 번만 발표하는 항목(월마트의 주식보상)
        if all(k in have or not isnum(rows[-1][k]) for k in ("rev", "ni", "ocf", "capex")):
            ttm = finish_row({"end": year["ends"][-1], **{k: have.get(k) for k in FLOW10}, **{k: rows[-1][k] for k in year["annual"]}})
            own_da(ttm, {x["tag"] for x in year["src"].get("da") or [fy_src("da", ends[-1]) or {"tag": ""}]}, bought(ttm["end"]))
    newest = ttm or rows[-1]
    if newest["amort_why"] == "none":  # 최근 값을 모르면 옛날 해에서만 빼지 않아요 (성장률이 비뚤어져요)
        for r in rows:
            if r["amort_out"]:
                r.update(amort_out=None, amort_why="none", da_own=r["da"])
    fy = {k: fy_src(k, ends[-1]) for k in traces}
    now = latest_shares(shares, max((e for t in traces.values() for s, e in t if s), default=None))
    bs_date = max((s.index[-1] for s in (instant(points(facts, STOCK10[k])) for k in ("assets", "equity")) if len(s)),
                  default=None)
    bs = balance_at(facts, bs_date) if bs_date else {}
    ever_debt = any(_raw(facts, tag, "USD") for k in DEBT_KEYS for tag in STOCK10[k])
    last_filed = max((it["filed"] for tag in SHARE_TAGS + FLOW10["ni"] for it in
                      _raw(facts, tag, "shares" if tag in SHARE_TAGS else "USD")), default="")
    return {"rows": rows, "ttm": ttm, "bs": bs, "bs_date": bs_date, "splits": splits, "ever_debt": ever_debt,
            "year": year if ttm else None, "fy_src": fy, "shares_q": now, "shares_now": now["n"] if now else None, "last_filed": last_filed}


def own_da(r, da_tags, goodwill):
    """설비투자와 비교할 감가상각(da_own) = 감가상각 − 인수로 생긴 무형자산 상각(amort_out).
    인수 때 치른 값을 나눠 적는 것이라, 장사를 이어 가려고 다시 쓸 돈이 아니에요.
    amort_why: 빼지 못했거나 뺄 필요가 없는 까닭 ('dep' 이미 빠져 있음, 'none' 공시에 없음, 'buy' 인수한 흔적 없음)"""
    # 영업권이 없는 회사(애플)의 무형자산은 인수로 생긴 게 아니라 사용권을 산 것이에요
    a = r.get("amort_acq") if isnum(r.get("amort_acq")) else r.get("amort") if goodwill else None
    r["amort_out"], r["amort_why"] = None, ""
    if "Depreciation" in da_tags:  # 설비 감가상각만 적은 회사(구글·브로드컴)는 뺄 것이 없어요
        r["amort_why"] = "dep"
    elif isnum(a) and isnum(r.get("da")) and 0 < a <= r["da"]:
        r["amort_out"] = a
    else:
        r["amort_why"] = "buy" if isnum(r.get("amort")) and not goodwill else "none"
    r["da_own"] = r["da"] - (r["amort_out"] or 0.0) if isnum(r.get("da")) else None
    return r


def finish_row(r):
    if not isnum(r.get("gross")) and isnum(r.get("rev")) and isnum(r.get("cogs")):
        r["gross"] = r["rev"] - r["cogs"]
    r["op_est"] = False
    if not isnum(r.get("op")) and isnum(r.get("pretax")):  # 영업이익을 따로 안 적는 회사: 세전이익 + 이자
        r["op"], r["op_est"] = r["pretax"] + (r.get("interest") or 0.0), True
    r["fcf"] = r["ocf"] - r["capex"] if isnum(r.get("ocf")) and isnum(r.get("capex")) else None
    return r


# 업종 번호(SIC) → 원칙 2에서 쓸 회사 종류 (화면에서 바꿀 수 있어요)
def guess_kind(sic):
    s = int(sic) if str(sic).isdigit() else 0
    if 6020 <= s <= 6099 or s in (6712,):
        return "은행"
    if s == 6331:
        return "손해보험"
    if s == 6324:
        return "일반"  # 건강보험은 일반 회사 기준
    if 1000 <= s <= 3999 or 5000 <= s <= 5999 or 4000 <= s <= 4699 or 4800 <= s <= 4959:
        return "재고·설비"
    return "일반"


def sic_hint(sic, rows):
    """이익을 예측하기 어려운 업종인지 알려 주는 힌트. 결정은 사용자가 해요."""
    s = int(sic) if str(sic).isdigit() else 0
    if 1000 <= s <= 1499 or s in (2911, 3312, 3330, 3334):
        return "원자재 업종이에요. 제품 값이 시장에서 정해져서 이익을 예측하기 어려워요."
    if s in (2834, 2835, 2836, 8731):
        return "제약·바이오 업종이에요. 신약 결과에 이익이 달린 회사인지 확인해 보세요."
    if s == 3674:
        return "반도체 업종이에요. 메모리처럼 값이 크게 출렁이는 제품인지 확인해 보세요."
    last = [r["ni"] for r in rows[-2:] if isnum(r.get("ni"))]
    if last and min(last) < 0:
        return "최근 2년 안에 적자가 있어요."
    return ""


@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def load_us(cik, ticker, name):
    facts = get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    if not facts:
        return {"ok": False, "msg": "SEC에 숫자 자료가 없어요. 펀드이거나 해외에만 상장된 회사일 수 있어요."}
    t = build_table(facts)
    if not t:
        gaap = facts.get("facts", {})
        why = ("이 회사는 국제회계기준(IFRS)이나 달러가 아닌 돈으로 보고해서 아직 자동으로 읽지 못해요."
               if not points(facts, FLOW10["ni"]) and ("ifrs-full" in gaap or "us-gaap" in gaap) else
               "연간 보고서가 아직 없어서 10년 시험을 할 수 없어요. 막 상장한 회사일 수 있어요.")
        return {"ok": False, "msg": why}
    sub = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}
    # 희석 주식 수도 주당순이익도 종류별로만 적는 회사(비자 등)는 shares_now가 비어요.
    # 발행 주식 수는 일부 종류만 잡혀서 크게 틀릴 수 있으니 대신 쓰지 않고, 화면에서 직접 넣게 해요.
    sic = str(sub.get("sic") or "")
    # build_table의 계산을 바꾸면 rules도 올려요. 그래야 올라가 있는 앱이 기억해 둔 옛 계산(12시간)을 버리고 새로 계산해요.
    return dict(t, rules=4, ok=True, ticker=ticker, name=name, cik=cik, sic=sic, industry=sub.get("sicDescription") or "",
                exchanges=list(dict.fromkeys(x for x in (sub.get("exchanges") or []) if x)), kind=guess_kind(sic), hint=sic_hint(sic, t["rows"]))


# ─── 분기 실적 ───
@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def load_quarters(cik, n=8):
    """최근 n분기 (오래된 것부터). 줄마다 매출·영업이익·순이익·잉여현금흐름과 1년 전 같은 분기의 매출·순이익이 있어요.
    코스트코·펩시코처럼 한 분기가 16~17주인 회사도 있어서 125일까지 분기로 봐요."""
    facts = get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    if not facts:
        return []
    q = {k: quarterly(points(facts, FLOW10[k]), LONG_Q, k in CASH_ITEMS) for k in ("rev", "op", "ni", "ocf", "capex", "pretax", "interest")}
    ends = sorted(set(q["rev"].index) | set(q["ni"].index))
    ends = [d for i, d in enumerate(ends) if i == len(ends) - 1 or (ends[i + 1] - d).days > 20]
    if not ends:
        return []
    ends = [d for d in ends if (ends[-1] - d).days <= 95 * n][-n:]
    rows = [{"end": d, **{k: val_at(s, d, 10) for k, s in q.items()}} for d in ends]
    if any(isnum(r["op"]) for r in rows):  # 몇 분기만 빈 회사는 어림값을 섞지 않고 비워 둬요
        for r in rows:
            r["pretax"] = None
    for r in rows:
        finish_row(r)
        ago = r["end"] - dt.timedelta(days=364)
        r["rev_ago"], r["ni_ago"] = val_at(q["rev"], ago, 20), val_at(q["ni"], ago, 20)
    return rows


# ─── 뉴스와 공시 ───
NEWS_TOPICS = {
    "정치·정책": {"ko": "정부 OR 정책 OR 규제 OR 관세 OR 의회 OR 제재 OR 수출통제 OR 트럼프",
                "en": "government OR policy OR regulation OR tariff OR Congress OR sanctions OR \"export controls\" OR Trump"},
    "안전·위험": {"ko": "소송 OR 조사 OR 사고 OR 해킹 OR 장애 OR 리콜 OR 공매도 OR 경고 OR 위험",
                "en": "lawsuit OR investigation OR probe OR outage OR breach OR recall OR \"short seller\" OR warning OR risk"},
    "실적·사업": {"ko": "실적 OR 매출 OR 계약 OR 수주 OR 인수",
                "en": "earnings OR revenue OR contract OR deal OR acquisition"},
}
# 한글 이름이 다른 뜻으로 더 많이 쓰이는 회사 (비자 = 여행 비자, 타깃 = 목표, 블록 = 벽돌)
KO_VAGUE = {"V", "TGT", "XYZ", "ZM", "SNAP", "DE", "DOW", "DELL", "BE", "LI", "LOW", "MET", "C", "CB", "NET", "TEAM"}
# 뉴스에서 부르는 이름이 SEC 이름이나 우리 한글 이름과 다른 회사
KO_NEWS = {"JPM": "JP모건", "BRK-B": "버크셔", "BRK-A": "버크셔", "SPCX": "스페이스X"}
EN_NEWS = {"COST": "Costco", "JPM": "JPMorgan", "GOOGL": "Google", "GOOG": "Google", "AMZN": "Amazon", "DIS": "Disney", "KO": "Coca-Cola",
           "XOM": "Exxon", "LLY": "Eli Lilly", "UNH": "UnitedHealth", "MCD": "McDonald's", "SPCX": "SpaceX", "META": "Meta", "V": "Visa",
           "PG": "Procter & Gamble", "GS": "Goldman Sachs", "TSM": "TSMC", "XYZ": "Block Inc", "JNJ": "Johnson & Johnson", "BAC": "Bank of America"}
# 티커가 흔한 영어 단어라 검색어로 못 쓰는 것 (COST = 비용)
WORD_TICKERS = {"COST", "NOW", "LOW", "ALL", "KEY", "CAT", "CAR", "NET", "TEAM", "SNAP", "OPEN", "BILL", "PLAY", "FAST", "HOOD", "COIN",
                "APP", "ARM", "HAS", "WELL", "POOL", "RUN", "BIG", "REAL", "ROOT", "SPOT", "SHOP", "MET", "PEP", "GAP", "EAT", "PATH", "TAP", "ICE"}
FORM_KO = {"10-K": "1년 사업보고서", "10-Q": "분기 보고서", "8-K": "중요 사건 알림", "10-K/A": "사업보고서 수정",
           "10-Q/A": "분기보고서 수정", "S-1": "상장 신청서", "S-3": "주식·채권 발행 준비", "S-3ASR": "주식·채권 발행 준비",
           "424B5": "주식·채권 발행 확정", "DEF 14A": "주주총회 안내", "20-F": "1년 사업보고서 (해외 회사)",
           "40-F": "1년 사업보고서 (캐나다 회사)", "6-K": "새 소식 알림 (해외 회사)"}
ITEM_KO = {"1.01": "중요한 계약 체결", "1.02": "중요한 계약 종료", "2.01": "인수 완료", "2.02": "실적 발표",
           "2.03": "새 빚 발생", "2.05": "구조조정", "2.06": "자산 가치 하락", "3.02": "새 주식 발행",
           "5.02": "임원 변경", "5.03": "정관 변경", "5.07": "주주총회 결과", "7.01": "발표 자료", "8.01": "기타 중요 소식"}


def news_query(ticker, name, ko, topic, lang, start=None, end=None):
    """구글 뉴스 검색어. start~end(끝 날짜는 빼요)가 없으면 최근 30일이에요."""
    clean = re.sub(r"/[A-Za-z]+/?\s*$", "", name).split(",")[0].replace('"', "").strip()
    while True:
        cut = re.sub(r"[\s.&]+(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|holdings?|group|n\.?v|s\.?a|ag|se)\.?$", "", clean, flags=re.I)
        if cut == clean:
            break
        clean = cut
    clean, ko = EN_NEWS.get(ticker, clean), KO_NEWS.get(ticker, ko)
    words = [f'"{clean}"'] if clean else []
    if lang == "ko" and ko:
        # 뜻이 여럿인 이름은 '비자 주가'처럼 묶어서만 찾아요
        words = [f'"{ko} 주가"', f'"{ko} 실적"'] if ticker in KO_VAGUE else [f'"{ko}"'] + words
    if len(ticker) >= 3 and ticker not in WORD_TICKERS:  # V, T 같은 짧은 티커는 아무 글에나 걸려요
        words.append(ticker.replace("-", "."))
    q = "(" + " OR ".join(words or [ticker]) + ")"
    if topic in NEWS_TOPICS:
        q += f" ({NEWS_TOPICS[topic][lang]})"
    return q + (f" after:{start - dt.timedelta(days=1):%Y-%m-%d} before:{end:%Y-%m-%d}" if start else " when:30d")


def web_link(url):
    """http(s) 주소만 링크로 써요"""
    return url if str(url).startswith(("https://", "http://")) else None


def read_news(text):
    """뉴스 RSS 글 → [{title, link, src, when}] 최신순"""
    items = []
    for it in ET.fromstring(text).iter("item"):
        title, src = (it.findtext("title") or "").strip(), (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
            when = when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc)
        except (TypeError, ValueError):
            when = None
        link = web_link((it.findtext("link") or "").strip())
        if title and link:
            items.append({"title": title, "link": link, "src": src, "when": when})
    return sorted(items, key=lambda x: x["when"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc), reverse=True)


@st.cache_data(ttl=60 * 20, show_spinner=False)
def fetch_news(query, lang):
    if TEST_DIR:
        p = _test_file("news.xml")
        if not p:
            raise RuntimeError("시험용 뉴스가 없어요")
        with open(p, encoding="utf-8") as f:
            return read_news(f.read())
    hl, gl, ceid = {"ko": ("ko", "KR", "KR:ko"), "en": ("en-US", "US", "US:en")}[lang]
    r = requests.get("https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": query, "hl": hl, "gl": gl, "ceid": ceid}),
                     headers=WEB_HEADERS, timeout=12)
    r.raise_for_status()
    return read_news(r.text)


def load_filings(cik, n=10):
    """최근 공시 n개 [{form, name, day, what, url}]"""
    sub = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}
    r = (sub.get("filings") or {}).get("recent") or {}
    keys = ("form", "filingDate", "accessionNumber", "primaryDocument", "items")
    out = []
    for form, day, acc, doc, items in zip(*(r.get(k) or [""] * len(r.get("form") or []) for k in keys)):
        if form not in FORM_KO:
            continue
        what = [ITEM_KO.get(i.strip(), "") for i in str(items or "").split(",")] if form == "8-K" else []
        out.append({"form": form, "name": FORM_KO[form], "day": day, "what": ", ".join(x for x in what if x),
                    "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc or ''}"})
        if len(out) == n:
            break
    return out


# ─── 주가 ───
def _yahoo_chart(sym, rng="max"):
    """(종가, 분할 목록). 배당을 뺀 수정주가가 아니라, 분할만 맞춘 실제 종가예요 (과거 PER 계산용)."""
    ses = requests.Session()
    ses.headers.update(WEB_HEADERS)
    crumb = None
    try:
        ses.get("https://fc.yahoo.com", timeout=10)
        cr = ses.get("https://query2.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        if cr.status_code == 200 and cr.text and "<" not in cr.text:
            crumb = cr.text.strip()
    except requests.RequestException:
        pass
    for host in ("query1", "query2"):
        params = {"range": rng, "interval": "1d", "events": "split"}
        if crumb:
            params["crumb"] = crumb
        r = ses.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}", params=params, timeout=20)
        if r.status_code != 200:
            continue
        res = r.json()["chart"]["result"][0]
        s = pd.Series(res["indicators"]["quote"][0]["close"], dtype="float64",
                      index=pd.to_datetime(res.get("timestamp") or [], unit="s").normalize()).dropna()
        sp = [(dt.datetime.fromtimestamp(x["date"], dt.timezone.utc).date().isoformat(), x["numerator"] / x["denominator"])
              for x in ((res.get("events") or {}).get("splits") or {}).values() if x.get("denominator")]
        if len(s):
            return s, sorted(sp)
    return None, []


def _nasdaq(sym):
    h = dict(WEB_HEADERS, **{"Accept": "application/json, text/plain, */*", "Origin": "https://www.nasdaq.com",
                             "Referer": "https://www.nasdaq.com/"})
    today = dt.date.today()
    r = requests.get(f"https://api.nasdaq.com/api/quote/{sym}/historical", headers=h, timeout=25,
                     params={"assetclass": "stocks", "fromdate": f"{today.year - 10}-01-01", "todate": today.isoformat(),
                             "limit": 9999})
    rows = ((((r.json() or {}).get("data") or {}).get("tradesTable") or {}).get("rows") or []) if r.status_code == 200 else []
    if not rows:
        return None, []
    return pd.Series([float(str(x["close"]).replace("$", "").replace(",", "")) for x in rows], dtype="float64",
                     index=pd.to_datetime([x["date"] for x in rows], format="%m/%d/%Y")).sort_index(), []


# ─── Financial Datasets (미국 주가) ───
# 한 번 물을 때마다 돈이 들어서(20달러에 1,000번) 꼭 필요할 때만 물어요.
#   지금 가격: 장이 열려 있으면 30분에 한 번, 닫혀 있으면 다음 장이 열릴 때까지 한 번
#   지난 가격(과거 PER 계산용)은 여기서 받지 않아요. 4년 치도 안 줘서(2026-12-28 확인) 10년 중간값을 낼 수 없어요.
FD_HOST = "https://api.financialdatasets.ai"


class PriceError(RuntimeError):
    """화면에 그대로 보여 줘도 되는 쉬운 이유가 들어 있어요 (키는 절대 넣지 않아요)"""


def fd_key():
    k = os.environ.get("FINANCIAL_DATASETS_API_KEY")
    if not k:
        try:
            k = st.secrets.get("FINANCIAL_DATASETS_API_KEY")
        except Exception:
            k = None
    return (k or "").strip() or None


def _fd_get(path, params=None):
    try:
        r = requests.get(FD_HOST + path, params=params, headers={"X-API-KEY": fd_key() or ""}, timeout=20, allow_redirects=False)
    except requests.RequestException:
        raise PriceError("Financial Datasets에 연결하지 못했어요.") from None
    why = {401: "Financial Datasets 키가 틀렸어요. Streamlit Secrets를 확인해 주세요.",
           403: "Financial Datasets가 이 키를 막았어요.",
           402: "Financial Datasets 잔액이 없어요. 충전하면 다시 나와요.",
           404: "Financial Datasets에 없는 종목이에요.",
           429: "Financial Datasets에 너무 자주 물었어요. 잠시 뒤 다시 열어 주세요."}
    if r.status_code != 200:
        raise PriceError(why.get(r.status_code, f"Financial Datasets 오류예요 ({r.status_code})."))
    try:
        return r.json()
    except ValueError:
        raise PriceError("Financial Datasets의 응답이 이상해요.") from None


def price_slot(now=None):
    """지금 가격을 다시 물어야 하는지 정하는 이름표. 이름표가 같으면 저장해 둔 값을 써요."""
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo("America/New_York"))
    mins = now.hour * 60 + now.minute
    if now.weekday() < 5 and 570 <= mins < 975:  # 9:30 ~ 16:15 (마감 직후까지)
        return f"{now:%Y-%m-%d} {mins // 30}"
    d = now.date() if mins >= 975 else now.date() - dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return f"{d} 마감"


@st.cache_data(ttl=60 * 60 * 24 * 4, show_spinner=False, max_entries=500)
def _fd_snapshot(sym, slot):
    x = _fd_get("/prices/snapshot", {"ticker": sym}).get("snapshot") or {}
    p = x.get("price")
    if not isnum(p) or p <= 0:
        raise PriceError("Financial Datasets가 가격을 주지 않았어요.")
    ms = x.get("time_milliseconds")
    day = dt.datetime.fromtimestamp(ms / 1000, ZoneInfo("America/New_York")).date() if isnum(ms) else dt.date.today()
    return float(p), day


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def _past(sym, day):
    """지난 종가와 분할 목록 (과거 10년 PER 계산용). Financial Datasets에는 4년 치도 없어서 이것만 Yahoo에서 받아요."""
    s, sp = _yahoo_chart(sym)
    if s is None:
        raise PriceError("지난 주가를 받아오지 못했어요.")
    return s, sp


def _fd_prices(ticker):
    sym, now_p = ticker.replace(".", "-"), None
    for i, name in enumerate(dict.fromkeys([sym, sym.replace("-", ".")])):  # BRK-B를 BRK.B로 적는 곳도 있어요
        try:
            now_p, day = _fd_snapshot(name, price_slot())
            break
        except PriceError as e:
            if "없는 종목" not in str(e) or i or "-" not in sym:
                raise
    now_s = pd.Series([now_p], index=[pd.Timestamp(day)])
    try:
        s, splits = _past(sym, kst_today().isoformat())
    except Exception:
        return now_s, [], "Financial Datasets"  # 지난 가격이 없어도 지금 가격은 보여 줘요
    return pd.concat([s[s.index < pd.Timestamp(day)], now_s]), splits, "Financial Datasets"


@st.cache_data(ttl=60 * 30, show_spinner=False)
def _free_prices(ticker, market):
    if market == "KR":
        tries = [("네이버", lambda: (_naver(ticker), [])), ("Yahoo", lambda: _yahoo_chart(f"{ticker}.KS")),
                 ("Yahoo", lambda: _yahoo_chart(f"{ticker}.KQ"))]
    else:
        sym = ticker.replace(".", "-")
        tries = [("Yahoo", lambda: _yahoo_chart(sym)), ("Nasdaq", lambda: _nasdaq(sym))]
    for name, fn in tries:
        try:
            s, sp = fn()
            if s is not None and len(s):
                return s[~s.index.duplicated(keep="last")].sort_index(), sp, name
        except Exception:
            pass
    raise PriceError("주가를 받아오지 못했어요.")


def prices(ticker, market="US"):
    """(종가들, 분할 목록, 출처). 마지막 값이 지금 가격이에요. 실패하면 이유가 담긴 PriceError를 내요.
    미국: 키가 있으면 Financial Datasets만 써요. 실패해도 다른 곳 값으로 몰래 바꾸지 않아요. 키가 없으면 예전처럼 Yahoo → Nasdaq.
    한국: Financial Datasets에 없어서 네이버 → Yahoo."""
    if TEST_DIR:
        p = _test_file(f"price_{ticker}.json")
        if not p:
            raise PriceError("주가를 받아오지 못했어요.")
        with open(p, encoding="utf-8") as f:
            j = json.load(f)
        return pd.Series(j["close"], index=pd.to_datetime(j["date"]), dtype="float64"), [], "시험 데이터"
    if market == "US" and fd_key():
        return _fd_prices(ticker)
    return _free_prices(ticker, market)


@st.cache_data(ttl=60 * 60 * 3, show_spinner=False)
def treasury10(day=None):
    """미국 국채 10년물 현물 금리 → (0.0484, '출처', '날짜'). 야후 ^TNX → FRED DGS10 순서."""
    if TEST_DIR:
        return 0.0484, "시험 데이터", "2026-12-18"
    try:
        s, _ = _yahoo_chart("%5ETNX", "1mo")
        if s is not None and 0.1 < float(s.iloc[-1]) < 20:
            return float(s.iloc[-1]) / 100, "Yahoo ^TNX", f"{s.index[-1]:%Y-%m-%d}"
    except Exception:
        pass
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": "DGS10", "cosd": (dt.date.today() - dt.timedelta(days=30)).isoformat()},
                     timeout=15)  # FRED는 브라우저인 척하는 이름표를 막아서 기본 이름표로 요청해요
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), na_values=".").dropna()
    return float(df.iloc[-1, 1]) / 100, "FRED DGS10", str(df.iloc[-1, 0])
