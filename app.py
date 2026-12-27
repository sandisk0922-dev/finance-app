# -*- coding: utf-8 -*-
"""
Company Finance comparing (무료 데이터: SEC 공시, 주가, 환율, Google 뉴스)

실행 방법:
    python -m streamlit run app.py
"""
import datetime as dt
import difflib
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
import zipfile
import re
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from types import SimpleNamespace

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components

# ─────────────────────────────────────────────
# 기본 설정
# ─────────────────────────────────────────────
st.set_page_config(page_title="Company Finance comparing", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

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
.sub { opacity: .7; font-size: .9rem; margin: -.4rem 0 1rem; }
.muted { opacity: .7; font-size: .85rem; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin: .4rem 0 1rem; }
.card { border: 1px solid rgba(128,128,128,.28); border-radius: 14px; padding: 14px 16px; background: rgba(128,128,128,.07); color: inherit; }
.card .tk { font-weight: 750; font-size: 1.15rem; }
.card .nm { opacity: .7; font-size: .8rem; margin-bottom: 6px; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px; vertical-align: middle; }
details { border-top: 1px solid rgba(128,128,128,.18); }
details summary { list-style: none; cursor: pointer; display: flex; justify-content: space-between; align-items: baseline; padding: 8px 0; gap: 8px; }
details summary::-webkit-details-marker { display: none; }
details summary .lbl { opacity: .85; font-size: .86rem; }
details summary .lbl::after { content: " ⓘ"; opacity: .6; font-size: .75rem; }
details summary .val { font-weight: 650; font-size: 1.05rem; white-space: nowrap; }
details[open] summary .lbl::after { content: " ✕"; }
.exp { background: rgba(128,128,128,.12); border-radius: 10px; padding: 10px 12px; font-size: .85rem; line-height: 1.55; color: inherit; margin-bottom: 8px; }
.pos { color: #22a559; } .neg { color: #e5484d; }
table.rt { width: 100%; border-collapse: collapse; font-size: .9rem; }
table.rt th { text-align: right; font-weight: 650; padding: 8px 6px; border-bottom: 2px solid rgba(128,128,128,.3); white-space: nowrap; }
table.rt th:first-child { text-align: left; }
table.rt td { padding: 2px 6px; border-bottom: 1px solid rgba(128,128,128,.18); vertical-align: top; }
table.rt td.v { text-align: right; padding-top: 9px; white-space: nowrap; font-variant-numeric: tabular-nums; }
table.rt td details { border-top: none; }
table.rt td details summary { padding: 7px 0; }
table.rt tr.grp td { background: rgba(128,128,128,.1); font-weight: 650; font-size: .8rem; opacity: .85; padding: 6px; }
.news { padding: 10px 0; border-bottom: 1px solid rgba(128,128,128,.18); }
.news a { color: inherit; text-decoration: none; font-weight: 550; }
.news a:hover { text-decoration: underline; }
.tag { display: inline-block; font-size: .72rem; padding: 1px 8px; border-radius: 99px; margin-right: 6px; background: #f1f5f9; color: #475569; }
.tag.pol { background: #eef2ff; color: #4338ca; } .tag.risk { background: #fef2f2; color: #b91c1c; } .tag.biz { background: #ecfdf5; color: #047857; }
.flow { font-size: .9rem; line-height: 1.9; }
.flow b { font-variant-numeric: tabular-nums; }
.block-container { padding-bottom: 5rem !important; }
.st-key-calcjs { position: absolute !important; width: 1px !important; height: 1px !important; overflow: hidden; opacity: 0; pointer-events: none; }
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
    "netdebt_ebitda": ("순부채 ÷ EBITDA", "빌린 돈에서 가진 현금을 뺀 '진짜 빚(순부채)'이 1년 EBITDA(영업이익 + 감가상각비)의 몇 배인지예요. 번 돈을 다 빚 갚는 데 쓰면 몇 년 걸리는지 보는 거예요.",
                       "가게가 은행에 3,000만 원 빚이 있고 금고에 1,000만 원 있으면 진짜 빚은 2,000만 원이에요. 1년에 1,000만 원씩 벌면 2배, 즉 2년이면 다 갚아요.",
                       "3배보다 크면 주의, 5배보다 크면 위험한 편이에요. 현금이 빚보다 많으면 '순현금'으로 보여줘요(아주 좋아요). EBITDA가 적자면 '해당 없음'이에요. "
                       "GM·포드처럼 자동차 할부 금융 회사를 같이 가진 곳은 할부 빌려주려고 빌린 돈까지 합쳐져서 높게 나와요."),
    "price": ("1주 가격", "주식 1주를 사려면 내야 하는 돈이에요. 가장 최근 거래일의 마지막 가격(종가)이에요.",
              "떡볶이 가게를 1,000조각으로 나눴을 때, 그중 1조각의 가격이에요.",
              "1주 가격만으로 비싼지 싼지는 몰라요. 회사가 버는 돈과 같이 봐야 해요 (PER, PBR, PSR 참고)."),
    "mktcap": ("시가총액", "주식 가격 × 주식 수. 시장이 이 회사를 통째로 얼마로 보는지예요.",
               "떡볶이 가게를 통째로 사려면 내야 하는 돈이에요.", "주가가 매일 바뀌어서 시가총액도 매일 바뀌어요."),
    "ps": ("PSR (주가매출비율)", "회사 몸값(시가총액)이 1년 매출의 몇 배인지예요. 시가총액 ÷ 최근 12개월 매출.",
           "1년에 1억 원어치 떡볶이를 파는 가게를 10억 원에 사면 PSR은 10배예요.",
           "아직 이익이 없는 회사도 비교할 수 있어요. 높을수록 '앞으로 크게 클 거야'라는 기대가 많이 붙은 가격이에요. 같은 업종끼리 비교해요."),
    "pb": ("PBR (주가순자산비율)", "회사 몸값이 순자산(가진 것 − 빚)의 몇 배인지예요. 시가총액 ÷ 순자산.",
           "가게를 지금 정리하면 냉장고·튀김기·현금 다 팔고 빚 갚고 1억 원이 남는데, 가게 값이 5억 원이면 PBR은 5배예요.",
           "1배보다 낮으면 '가진 재산보다 싸게' 팔리는 중이에요(이유가 있을 수 있어요). 높을수록 미래 기대가 많이 붙은 가격이에요."),
    "pe": ("PER (주가수익비율)", "회사 몸값이 1년 순이익의 몇 배인지예요. 시가총액 ÷ 최근 12개월 순이익.",
           "1년에 1억 원 남기는 가게를 15억 원에 사면 PER은 15배예요. 지금 이익 그대로라면 본전 찾는 데 15년 걸린다는 뜻이에요.",
           "낮을수록 버는 돈에 비해 싼 편, 높을수록 기대가 큰 편이에요. 적자 회사는 계산할 수 없어서 '적자'로 보여줘요."),
    "ni_growth": ("순이익 성장률", "최근 12개월 순이익이 1년 전(그 전 12개월)보다 몇 % 늘었는지예요.",
                  "작년에 1억 원 남긴 가게가 올해 1억 2,000만 원을 남기면 순이익 성장률은 20%예요.",
                  "1년 전에 적자였으면 '몇 % 늘었다'를 계산할 수 없어서 '—'로 나와요."),
    "peg": ("PEG (성장 고려한 PER)", "PER을 이익 성장률(%)로 나눈 값이에요. PER ÷ 순이익 성장률(%). 비싼 가격이 빠른 성장으로 설명되는지 봐요.",
            "A 가게와 B 가게 모두 PER 20배예요. A는 이익이 매년 40%씩, B는 10%씩 늘어요. A의 PEG는 20÷40=0.5, B는 20÷10=2예요. 값은 같아도 A가 훨씬 빨리 커서 '성장에 비해' 싼 편이에요.",
            "1보다 낮으면 성장에 비해 싼 편, 1 근처면 적당, 2보다 높으면 성장에 비해 비싼 편으로 봐요. "
            "이런 경우엔 '해당 없음'으로 보여줘요: 지금 적자(PER이 없음), 1년 전 적자(성장률 계산 불가), 이익이 줄었음(성장률 0 이하), "
            "성장률이 300% 넘게 너무 큼(1년 전 이익이 아주 작아서 숫자가 부풀려져 믿기 어려움). 과거 1년 성장률로 계산해서, 앞으로도 그만큼 큰다는 보장은 없어요."),
    "ev_ebitda": ("EV/EBITDA", "회사를 빚까지 통째로 사는 값(EV)이 1년 동안 장사로 번 현금성 이익(EBITDA)의 몇 배인지예요. "
                  "EV = 시가총액 + 빌린 돈 − 가진 현금. EBITDA = 영업이익 + 감가상각비.",
                  "가게 값이 10억 원인데 빚이 2억 원 있고 금고에 1억 원이 있으면, 통째로 사는 값(EV)은 11억 원이에요. "
                  "이 가게가 1년에 튀김기 값 나눠 적은 것(감가상각) 빼기 전 기준으로 1억 원을 벌면 EV/EBITDA는 11배예요.",
                  "낮을수록 싼 편이에요. PER과 달리 빚과 현금까지 따져서, 빚이 많은 회사와 적은 회사를 공정하게 비교할 수 있어요. "
                  "EBITDA가 0이거나 마이너스면 '해당 없음'이에요."),
    "rel_val": ("상대가치 평가", "같은 업종 회사들과 PER, PBR, EV/EBITDA를 나란히 놓고, 우리 회사가 업종 '중간값'보다 싼지 비싼지 보는 방법이에요.",
                "같은 동네 떡볶이 가게 5곳의 가게 값이 1년 이익의 10배, 12배, 15배, 18배, 30배예요. 가운데(중간값)는 15배예요. "
                "우리 가게가 9배면 동네 가게들보다 싸게 팔리는 거예요. (예: 포드 PER이 GM보다 많이 낮으면 상대적으로 싸다고 봐요)",
                "간단하지만 약점이 있어요. 동네 전체 떡볶이 가게 값이 다 같이 너무 비싸거나 너무 싸면, 우리 가게가 '상대적으로 싸다'는 판단도 같이 틀려요. "
                "또 싼 데는 이유(성장이 느림, 빚이 많음, 사건·사고)가 있을 수 있어서 뉴스와 같이 봐야 해요."),
    "fmp": ("FMP (Financial Modeling Prep)", "미국 회사 재무·주가·애널리스트 예상치를 모아 주는 회사예요. 무료는 하루 250번, 일부 종목만 돼요.",
            "동네 떡볶이 가게들 장부를 대신 정리해 주는 회계사무소예요. 우리가 직접 장부(SEC)를 보고 계산한 것과 비교해 볼 수 있어요.",
            "우리 계산과 FMP 값이 조금 다를 수 있어요(주가 날짜, 주식 수, 계산 방법 차이). 크게 다르면 둘 다 의심해 봐요. 표에서 '(FMP)'가 붙은 칸은 우리 계산이 비어서 FMP 값으로 채운 거예요."),
    "fmp_peg": ("PEG (FMP 계산)", "FMP가 계산한 PEG예요. 위 PEG(우리 계산)와 같은 뜻이지만, FMP는 주당순이익(EPS) 성장률을 써요.",
                "우리 계산은 가게 전체 이익이 얼마나 늘었나, FMP는 '조각 1개당' 이익이 얼마나 늘었나로 봐요. 조각(주식)을 새로 많이 찍으면 둘이 달라져요.",
                "두 값이 비슷하면 믿을 만해요. 많이 다르면 주식 수가 크게 늘었거나 줄었을 수 있어요. 마이너스면 이익이 줄었다는 뜻이에요."),
    "fmp_fwd_pe": ("예상 PER (FMP)", "지금 주가 ÷ 애널리스트들이 예상한 '올해(아직 안 끝난 회계연도) 주당순이익'이에요.",
                   "작년엔 가게가 1억 원 남겼지만, 전문가들이 올해는 2억 원 남길 거래요. 가게 값이 20억 원이면 지난 이익으로는 PER 20배, 올해 예상으로는 10배예요.",
                   "PER보다 낮으면 이익이 늘 거라는 예상이에요. 예상은 틀릴 수 있어요. 애널리스트가 적을수록 덜 믿을 만해요."),
    "fmp_fwd_peg": ("예상 PEG (FMP)", "예상 PER ÷ 앞으로 예상되는 이익 성장률(%)이에요. 지난 1년이 아니라 앞으로의 성장으로 계산해요.",
                    "전문가들이 우리 가게 이익이 내년에 30% 늘 거라고 해요. 예상 PER이 15배면 예상 PEG는 15÷30=0.5예요.",
                    "보는 법은 PEG와 같아요. 1보다 낮으면 앞으로의 성장에 비해 싼 편, 2보다 높으면 비싼 편이에요. 예상 이익이 줄면 '해당 없음'이에요."),
    "roe": ("ROE (자기자본이익률)", "주인(주주)이 넣은 돈으로 1년에 몇 %를 벌었는지예요. 순이익 ÷ 순자산.",
            "사장님 돈 1억 원으로 가게를 차려서 1년에 2,000만 원을 남기면 ROE는 20%예요.",
            "높을수록 돈을 잘 굴리는 회사예요. 보통 10~15%보다 높으면 좋은 편이에요. 빚이 아주 많으면 ROE가 부풀려질 수 있어요."),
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
    "beta": ("베타(β)", "시장 전체(미국 S&P500, 한국 코스피200)가 1% 오르내릴 때 이 회사 주가가 평균 몇 % 오르내렸는지예요. 최근 2년 동안 주 단위로 계산해요.",
             "동네 전체 손님이 10% 줄 때 우리 떡볶이 가게 손님이 15% 줄면 베타 1.5, 5%만 줄면 베타 0.5예요. 베타가 크면 좋을 때 더 좋고 나쁠 때 더 나빠요.",
             "1보다 크면 시장보다 더 출렁이고, 1보다 작으면 덜 출렁여요. 과거 기록이라 앞으로도 똑같다는 보장은 없어요."),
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


CUR = {"krw": False, "rate": None}  # 원화로 보기 상태 (화면 위쪽 버튼으로 바뀌어요)


def fx():
    """달러 금액에 곱할 숫자 (원화 모드면 환율, 아니면 1)"""
    return CUR["rate"] if CUR["krw"] and CUR["rate"] else 1.0


def cur_word():
    return "원" if fx() != 1.0 else "달러"


def unit_label():
    return f"억 {cur_word()}"


def money(v):
    if not isnum(v):
        return "—"
    v = v * fx()
    w = cur_word()
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e12:
        return f"{sign}{a / 1e12:,.2f}조 {w}"
    if a >= 1e8:
        return f"{sign}{a / 1e8:,.1f}억 {w}"
    if a >= 1e4:
        return f"{sign}{a / 1e4:,.0f}만 {w}"
    return f"{sign}{a:,.0f} {w}"


def price_fmt(p):
    """1주 가격"""
    if not isnum(p):
        return "—"
    return f"{p * fx():,.0f}원" if fx() != 1.0 else f"${p:,.2f}"


def pct(v, plus=False):
    if not isnum(v) or not math.isfinite(v):
        return "—"
    return f"{v * 100:+,.1f}%" if plus else f"{v * 100:,.1f}%"


def times(v):
    return f"{v:,.1f}배" if isnum(v) else "—"


def peg_fmt(v):
    return v if isinstance(v, str) else (f"{v:,.2f}" if isnum(v) else "—")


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
    inst = {k: instant(points(facts, v)) for k, v in STOCK.items()}
    return assemble(fp, inst, shares_outstanding(facts),
                    {"ticker": ticker, "name": name, "cik": cik, "market": "US"})


def assemble(fp, inst, shares, base):
    """(시작일, 종료일)→값 자료를 분기·연간·최근12개월 표로 만들어요. (미국·한국 공통)"""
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

    out = {"ok": True, "q": q, "a": a, "ttm": ttm, "ttm_s": ttm_s, "bs": bs, "bs_date": bs_date, "shares": shares}
    out.update(base)
    return out


@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def load_filings(cik):
    sub = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if not sub:
        return pd.DataFrame()
    r = sub.get("filings", {}).get("recent", {})
    return pd.DataFrame({k: r.get(k, []) for k in ["form", "filingDate", "accessionNumber", "primaryDocument", "items"]})



@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def company_info_us(cik):
    sub = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}
    addr = (sub.get("addresses") or {}).get("business") or {}
    return {"website": (sub.get("website") or "").strip(), "ir": (sub.get("investorWebsite") or "").strip(),
            "industry": sub.get("sicDescription") or "", "place": ", ".join(x for x in [addr.get("city"), addr.get("stateOrCountryDescription")] if x),
            "fy_end": sub.get("fiscalYearEnd") or ""}


# ─────────────────────────────────────────────
# Financial Modeling Prep (FMP, 선택) — 키가 없거나 실패하면 그냥 안 써요
# 무료: 하루 250번, 일부 종목만. 회사 1곳에 3번 쓰고 12시간 저장해요.
# ─────────────────────────────────────────────
def fmp_key():
    k = os.environ.get("FMP_API_KEY")
    if not k:
        try:
            k = st.secrets.get("FMP_API_KEY")
        except Exception:
            k = None
    return (k or "").strip() or None


def fmp_get(path, **params):
    """결과: (자료 목록 또는 None, 안 될 때 이유). 오류 글에 키가 섞이지 않게 이유는 정해진 말로만 돌려줘요."""
    if TEST_DIR:
        p = _test_file(f"fmp_{path}_{params.get('symbol', '')}.json")
        if not p:
            return None, "자료 없음"
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    else:
        key = fmp_key()
        if not key:
            return None, "키 없음"
        try:
            r = requests.get(f"https://financialmodelingprep.com/stable/{path}", params=dict(params, apikey=key),
                             headers=WEB_HEADERS, timeout=15)
        except requests.RequestException:
            return None, "연결 실패"
        if r.status_code in (401, 403):
            return None, "키가 틀렸거나 막힘"
        if r.status_code == 402:
            return None, "무료 범위 밖 종목"
        if r.status_code == 429:
            return None, "오늘 무료 횟수(250번) 다 씀"
        if r.status_code != 200:
            return None, f"오류 {r.status_code}"
        try:
            data = r.json()
        except ValueError:
            return None, "응답 이상"
    if isinstance(data, dict):
        msg = str(data.get("Error Message") or data.get("message") or "")
        if "limit" in msg.lower():
            return None, "오늘 무료 횟수(250번) 다 씀"
        if msg:
            return None, "무료 범위 밖 종목" if "premium" in msg.lower() or "subscription" in msg.lower() else "응답 이상"
        data = [data]
    if not isinstance(data, list) or not data:
        return None, "자료 없음"
    return data, ""


def _fmp_num(d, *names):
    for n in names:
        v = d.get(n)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
            return float(v)
    return None


@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def fmp_data(symbol):
    """FMP에서 비율(최근 12개월)과 애널리스트 예상 EPS를 받아요. 결과: (값 사전, 안 될 때 이유)"""
    out = {}
    sym = symbol.replace(".", "-")
    rt, why = fmp_get("ratios-ttm", symbol=sym)
    if rt is None and why in ("키 없음", "키가 틀렸거나 막힘", "오늘 무료 횟수(250번) 다 씀", "연결 실패"):
        return {}, why
    if rt:
        d = rt[0]
        out["pe"] = _fmp_num(d, "priceToEarningsRatioTTM", "peRatioTTM")
        out["peg"] = _fmp_num(d, "priceToEarningsGrowthRatioTTM", "pegRatioTTM")
        out["fwd_peg"] = _fmp_num(d, "forwardPriceToEarningsGrowthRatioTTM")
        out["pb"] = _fmp_num(d, "priceToBookRatioTTM", "priceBookValueRatioTTM")
        out["ev_ebitda"] = _fmp_num(d, "enterpriseValueMultipleTTM")
    km, _ = fmp_get("key-metrics-ttm", symbol=sym)
    if km:
        d = km[0]
        out["ev_ebitda"] = out.get("ev_ebitda") or _fmp_num(d, "evToEBITDATTM", "enterpriseValueOverEBITDATTM")
        out["roe"] = _fmp_num(d, "returnOnEquityTTM", "roeTTM")
    est, _ = fmp_get("analyst-estimates", symbol=sym, period="annual", page=0, limit=10)
    if est:
        today = dt.date.today()
        rows = []
        for e in est:
            try:
                d = dt.date.fromisoformat(str(e.get("date"))[:10])
            except ValueError:
                continue
            eps = _fmp_num(e, "epsAvg", "estimatedEpsAvg")
            if eps is not None:
                rows.append((d, eps, int(_fmp_num(e, "numAnalystsEps", "numberAnalystsEstimatedEps") or 0)))
        rows.sort()
        nxt = [r for r in rows if r[0] > today]
        if nxt:  # 아직 안 끝난 가장 가까운 회계연도 = '올해 예상', 그다음 해 = '내년 예상'
            out["eps_fy1"], out["eps_fy1_date"], out["eps_n"] = nxt[0][1], nxt[0][0], nxt[0][2]
            if len(nxt) > 1:
                out["eps_fy2"], out["eps_fy2_date"] = nxt[1][1], nxt[1][0]
    out = {k: v for k, v in out.items() if v is not None}
    return out, ("" if out else (why or "자료 없음"))


def fmp_apply(m, f):
    """FMP 값을 지표에 붙여요. ① FMP 전용 줄(fmp_...) ② 우리 계산이 비어 있으면(문자 '적자' 등은 그대로) FMP 값으로 채우고 표시"""
    m["fmp_src"] = set()
    price = m.get("price")
    m["fmp_peg"] = f.get("peg") if not isnum(f.get("peg")) or f["peg"] > 0 else "해당 없음 (이익 감소·적자)"
    fy1, fy2 = f.get("eps_fy1"), f.get("eps_fy2")
    m["fmp_fwd_pe"] = (price / fy1 if isnum(price) and isnum(fy1) and fy1 > 0
                       else ("해당 없음 (예상도 적자)" if isnum(fy1) and fy1 <= 0 else None))
    if isnum(f.get("fwd_peg")) and f["fwd_peg"] > 0:
        m["fmp_fwd_peg"] = f["fwd_peg"]
    elif isinstance(m["fmp_fwd_pe"], float) and isnum(fy2) and fy2 > fy1:
        m["fmp_fwd_peg"] = m["fmp_fwd_pe"] / ((fy2 / fy1 - 1) * 100)
    elif isinstance(m["fmp_fwd_pe"], float) and isnum(fy2):
        m["fmp_fwd_peg"] = "해당 없음 (예상 이익 감소)"
    else:
        m["fmp_fwd_peg"] = None
    m["fmp_n"] = f.get("eps_n")
    for k in ("pe", "pb", "ev_ebitda", "roe", "peg"):
        if m.get(k) is None and isnum(f.get(k)):
            m[k] = f[k]
            m["fmp_src"].add(k)
    return m


# ─────────────────────────────────────────────
# 국내 주식 (금융감독원 DART, 무료 인증키 필요)
# ─────────────────────────────────────────────
def dart_key():
    k = os.environ.get("DART_API_KEY")
    if not k:
        try:
            k = st.secrets.get("DART_API_KEY")
        except Exception:
            k = None
    return (k or "").strip() or None


def dart_get(path, **params):
    if TEST_DIR:
        name = path.replace(".json", "") + "_" + "_".join(str(params.get(x, "")) for x in
                                                         ["corp_code", "bsns_year", "reprt_code"]) + ".json"
        p = _test_file("dart_" + name)
        if not p:
            return {"status": "013"}
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    r = requests.get(f"https://opendart.fss.or.kr/api/{path}", params=dict(params, crtfc_key=dart_key()), timeout=30)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def kr_table():
    """DART에 등록된 상장회사 목록 (회사 고유번호, 이름, 종목코드 6자리)"""
    if TEST_DIR:
        p = _test_file("kr_corps.json")
        return pd.DataFrame(json.load(open(p, encoding="utf-8")) if p else [], columns=["corp_code", "name", "code", "eng"])
    r = requests.get("https://opendart.fss.or.kr/api/corpCode.xml", params={"crtfc_key": dart_key()}, timeout=(8, 25))
    r.raise_for_status()
    if not r.content.startswith(b"PK"):  # 압축파일이 아니면 DART가 보낸 오류 메시지예요 (키 문제 등)
        raise RuntimeError("DART 응답 오류: " + r.text[:120])
    z = zipfile.ZipFile(io.BytesIO(r.content))
    root = ET.fromstring(z.read(z.namelist()[0]))
    rows = []
    for it in root.iter("list"):
        code = (it.findtext("stock_code") or "").strip()
        if code:
            rows.append({"corp_code": it.findtext("corp_code").strip(), "name": it.findtext("corp_name").strip(), "code": code,
                         "eng": (it.findtext("corp_eng_name") or "").strip()})
    return pd.DataFrame(rows)


# DART 계정 → 프로그램 항목 (영문 ID 우선, 없으면 한글 계정 이름으로)
KR_FLOW = {
    "rev": (["ifrs-full_Revenue", "ifrs_Revenue"], ["매출액", "수익(매출액)", "영업수익", "매출", "수익"]),
    "cogs": (["ifrs-full_CostOfSales", "ifrs_CostOfSales"], ["매출원가", "영업비용"]),
    "gross": (["ifrs-full_GrossProfit", "ifrs_GrossProfit"], ["매출총이익", "매출총이익(손실)"]),
    "op": (["dart_OperatingIncomeLoss"], ["영업이익", "영업이익(손실)", "영업손실"]),
    "ni": (["ifrs-full_ProfitLoss", "ifrs_ProfitLoss"], ["당기순이익", "당기순이익(손실)", "분기순이익", "분기순이익(손실)",
                                                       "반기순이익", "반기순이익(손실)", "연결당기순이익"]),
    "interest": (["ifrs-full_FinanceCosts"], ["금융비용", "금융원가"]),
}
KR_CF = {
    "ocf": (["ifrs-full_CashFlowsFromUsedInOperatingActivities"], ["영업활동현금흐름", "영업활동으로인한현금흐름"]),
    "capex": (["ifrs-full_PurchaseOfPropertyPlantAndEquipment"], ["유형자산의취득"]),
    "intang": (["ifrs-full_PurchaseOfIntangibleAssets"], ["무형자산의취득"]),
    "acq": (["ifrs-full_CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities"],
            ["종속기업투자의취득"]),
    "da": (["ifrs-full_AdjustmentsForDepreciationAndAmortisationExpense", "ifrs-full_AdjustmentsForDepreciationExpense"],
           ["감가상각비"]),
    "sbc": (["ifrs-full_AdjustmentsForSharebasedPayments"], ["주식보상비용"]),
    "stock_in": (["ifrs-full_ProceedsFromIssuingShares"], ["유상증자"]),
    "fin_net": (["ifrs-full_CashFlowsFromUsedInFinancingActivities"], ["재무활동현금흐름", "재무활동으로인한현금흐름"]),
}
KR_CF_SUM = {  # 여러 줄을 더해야 하는 항목
    "debt_in": ["ifrs-full_ProceedsFromBorrowingsClassifiedAsFinancingActivities", "ifrs-full_ProceedsFromShorttermBorrowings",
                "ifrs-full_ProceedsFromLongtermBorrowings", "ifrs-full_ProceedsFromIssueOfBondsNotesAndDebentures",
                "ifrs-full_ProceedsFromCurrentBorrowings", "ifrs-full_ProceedsFromNoncurrentBorrowings"],
    "debt_out": ["ifrs-full_RepaymentsOfBorrowingsClassifiedAsFinancingActivities", "ifrs-full_RepaymentsOfShorttermBorrowings",
                 "ifrs-full_RepaymentsOfLongtermBorrowings", "ifrs-full_RepaymentsOfBondsNotesAndDebentures",
                 "ifrs-full_RepaymentsOfCurrentBorrowings", "ifrs-full_RepaymentsOfNoncurrentBorrowings"],
}
KR_BS = {
    "cash": (["ifrs-full_CashAndCashEquivalents"], ["현금및현금성자산"]),
    "sti": (["dart_ShortTermDepositsNotClassifiedAsCashEquivalents", "ifrs-full_ShorttermDepositsNotClassifiedAsCashEquivalents",
             "ifrs-full_CurrentInvestments"], ["단기금융상품", "단기투자자산"]),
    "assets": (["ifrs-full_Assets"], ["자산총계"]),
    "liab": (["ifrs-full_Liabilities"], ["부채총계"]),
    "equity": (["ifrs-full_Equity"], ["자본총계"]),
    "ca": (["ifrs-full_CurrentAssets"], ["유동자산"]),
    "cl": (["ifrs-full_CurrentLiabilities"], ["유동부채"]),
    "ppe": (["ifrs-full_PropertyPlantAndEquipment"], ["유형자산"]),
}
OUTFLOW = {"capex", "intang", "acq", "debt_out"}  # 한국 현금흐름표는 나간 돈을 -로 적어서 +로 바꿔요
KR_REPORTS = [("11013", 3), ("11012", 6), ("11014", 9), ("11011", 12)]  # (보고서 코드, 몇 월 말까지)


def _num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except Exception:
        return None


def _month_end(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))


def _pick(rows, ids, names):
    for r in rows:
        if r.get("account_id") in ids:
            return r
    for r in rows:
        if str(r.get("account_nm", "")).replace(" ", "") in names:
            return r
    return None


def _kr_report(corp_code, year, rcode):
    for fs in ["CFS", "OFS"]:  # 연결재무제표 → 없으면 별도재무제표
        j = dart_get("fnlttSinglAcntAll.json", corp_code=corp_code, bsns_year=year, reprt_code=rcode, fs_div=fs)
        if j.get("status") == "000" and j.get("list"):
            return j["list"]
    return []


@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def load_company_kr(corp_code, name, code):
    """DART 재무제표를 미국 회사와 같은 모양으로 바꿔요. 금액 단위: 원(KRW)"""
    if not dart_key() and not TEST_DIR:
        return {"ok": False, "msg": "DART 인증키가 없어요. Streamlit 설정(Secrets)에 DART_API_KEY를 넣어 주세요."}
    this = dt.date.today().year
    jobs = [(y, rc, m) for y in range(this - 4, this + 1) for rc, m in KR_REPORTS]
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(lambda j: (j, _kr_report(corp_code, j[0], j[1])), jobs))
    fp = {k: {} for k in FLOW}
    inst = {k: {} for k in STOCK}
    for (y, rc, m), rows in results:
        if not rows:
            continue
        end = _month_end(y, m)
        ytd_start = dt.date(y, 1, 1)
        q_start = dt.date(y, m - 2, 1)
        inc = [r for r in rows if r.get("sj_div") in ("IS", "CIS")]
        cf = [r for r in rows if r.get("sj_div") == "CF"]
        bs = [r for r in rows if r.get("sj_div") == "BS"]
        for k, (ids, nms) in KR_FLOW.items():
            r = _pick(inc, ids, nms)
            if not r:
                continue
            v = _num(r.get("thstrm_amount"))
            if m == 12:
                if v is not None:
                    fp[k][(ytd_start, end)] = v
            else:
                if v is not None:
                    fp[k][(q_start, end)] = v
                add = _num(r.get("thstrm_add_amount"))
                if add is not None and m > 3:
                    fp[k][(ytd_start, end)] = add
        for k, (ids, nms) in KR_CF.items():
            r = _pick(cf, ids, nms)
            v = _num(r.get("thstrm_amount")) if r else None
            if v is not None:
                fp[k][(ytd_start, end)] = abs(v) if k in OUTFLOW else v
        for k, ids in KR_CF_SUM.items():
            vals = [_num(r.get("thstrm_amount")) for r in cf if r.get("account_id") in ids]
            vals = [abs(v) for v in vals if v is not None]
            if vals:
                fp[k][(ytd_start, end)] = sum(vals)
        for k, (ids, nms) in KR_BS.items():
            r = _pick(bs, ids, nms)
            v = _num(r.get("thstrm_amount")) if r else None
            if v is not None:
                inst[k][(None, end)] = v
        debt = [_num(r.get("thstrm_amount")) for r in bs
                if ("차입금" in str(r.get("account_nm", "")) or "사채" in str(r.get("account_nm", "")))
                and "할인" not in str(r.get("account_nm", "")) and "충당" not in str(r.get("account_nm", ""))]
        debt = [v for v in debt if v is not None]
        if debt:
            inst["debt_total"][(None, end)] = sum(debt)
    if not any(fp["rev"]) and not any(fp["ni"]):
        return {"ok": False, "msg": "DART에서 재무제표를 찾지 못했어요 (금융회사·신규상장사는 형식이 달라 안 나올 수 있어요)."}
    inst_s = {k: instant(v) for k, v in inst.items()}
    shares = None
    for y in [this, this - 1]:
        for rc, _ in reversed(KR_REPORTS):
            j = dart_get("stockTotqySttus.json", corp_code=corp_code, bsns_year=y, reprt_code=rc)
            for r in j.get("list") or []:
                if str(r.get("se", "")).replace(" ", "") in ("보통주", "합계") and _num(r.get("istc_totqy")):
                    shares = _num(r.get("istc_totqy"))
                    if r.get("se", "").strip() == "보통주":
                        break
            if shares:
                break
        if shares:
            break
    return assemble(fp, inst_s, shares, {"ticker": name, "name": f"{code} · 한국 주식", "corp_code": corp_code,
                                          "code": code, "market": "KR"})


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def company_info_kr(corp_code):
    j = dart_get("company.json", corp_code=corp_code)
    if j.get("status") != "000":
        return {}
    return {"website": (j.get("hm_url") or "").strip(), "ir": (j.get("ir_url") or "").strip(),
            "industry": f"업종코드 {j.get('induty_code')}" if j.get("induty_code") else "",
            "place": (j.get("adres") or "").strip(), "ceo": (j.get("ceo_nm") or "").strip(),
            "fy_end": j.get("acc_mt") or ""}


@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def load_filings_kr(corp_code):
    j = dart_get("list.json", corp_code=corp_code, bgn_de=(dt.date.today() - dt.timedelta(days=365)).strftime("%Y%m%d"),
                 page_count=20)
    return j.get("list") or []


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


@st.cache_data(ttl=60 * 30, show_spinner=False)
def price_history_kr(code):
    """국내 주식 일별 종가(원). 네이버 → Yahoo(코스피 .KS / 코스닥 .KQ) 순서로 시도해요."""
    if TEST_DIR:
        return _fake_prices(code) * 1000, "시험 데이터"
    for name, fn in [("네이버", lambda: _naver(code)), ("Yahoo", lambda: _yahoo(f"{code}.KS")),
                     ("Yahoo", lambda: _yahoo(f"{code}.KQ"))]:
        try:
            s = fn()
            if s is not None and len(s):
                return s[~s.index.duplicated(keep="last")].sort_index(), name
        except Exception:
            pass
    raise RuntimeError("국내 주가를 받아오지 못했어요")


def to_usd(c, rate):
    """한국 회사 금액(원)을 달러로 바꿔요. 화면에서 '원화로 보기'를 켜면 같은 환율로 다시 원으로 보여줘서 원래 숫자가 돼요."""
    f = 1.0 / rate
    c = dict(c)
    c["q"], c["a"], c["ttm"] = c["q"] * f, c["a"] * f, c["ttm"] * f
    c["ttm_s"] = {k: v * f for k, v in c["ttm_s"].items()}
    c["bs"] = {k: (v * f if isnum(v) else v) for k, v in c["bs"].items()}
    return c


# ─── 주가 (무료: Yahoo → 안 되면 Stooq) ───
def _fake_prices(ticker):
    rnd = random.Random(ticker)
    days = pd.bdate_range(end=dt.date.today(), periods=1500)
    p, out = 10 + rnd.random() * 40, []
    for _ in days:
        p *= 1 + rnd.gauss(0.001, 0.035)
        out.append(p)
    return pd.Series(out, index=days)


def _yahoo(sym):
    ses = requests.Session()
    ses.headers.update(WEB_HEADERS)
    crumb = None
    try:  # 요즘 Yahoo는 쿠키+crumb를 요구할 때가 있어요
        ses.get("https://fc.yahoo.com", timeout=10)
        cr = ses.get("https://query2.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        if cr.status_code == 200 and cr.text and "<" not in cr.text:
            crumb = cr.text.strip()
    except Exception:
        pass
    for host in ["query1", "query2"]:
        params = {"range": "max", "interval": "1d"}
        if crumb:
            params["crumb"] = crumb
        r = ses.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}", params=params, timeout=20)
        if r.status_code != 200:
            continue
        res = r.json()["chart"]["result"][0]
        ts = res.get("timestamp") or []
        ind = res["indicators"]
        close = (ind.get("adjclose") or [{}])[0].get("adjclose") or ind["quote"][0]["close"]
        s = pd.Series(close, index=pd.to_datetime(ts, unit="s").normalize(), dtype="float64").dropna()
        if len(s):
            return s
    return None


def _nasdaq(sym):
    h = dict(WEB_HEADERS, **{"Accept": "application/json, text/plain, */*", "Origin": "https://www.nasdaq.com",
                             "Referer": "https://www.nasdaq.com/"})
    today = dt.date.today()
    r = requests.get(f"https://api.nasdaq.com/api/quote/{sym}/historical",
                     params={"assetclass": "stocks", "fromdate": f"{today.year - 10}-01-01",
                             "todate": today.isoformat(), "limit": 9999}, headers=h, timeout=25)
    if r.status_code != 200:
        return None
    rows = (((r.json() or {}).get("data") or {}).get("tradesTable") or {}).get("rows") or []
    if not rows:
        return None
    idx = pd.to_datetime([x["date"] for x in rows], format="%m/%d/%Y")
    val = [float(str(x["close"]).replace("$", "").replace(",", "")) for x in rows]
    return pd.Series(val, index=idx, dtype="float64").sort_index()


def _stooq(sym):
    r = requests.get(f"https://stooq.com/q/d/l/?s={sym.lower()}.us&i=d", headers=WEB_HEADERS, timeout=20)
    if r.status_code == 200 and r.text.startswith("Date"):
        df = pd.read_csv(io.StringIO(r.text), parse_dates=["Date"])
        return pd.Series(df["Close"].values, index=df["Date"], dtype="float64").dropna()
    return None


@st.cache_data(ttl=60 * 30, show_spinner=False)
def price_history(ticker):
    """일별 종가 전체와 출처. 세 곳(Yahoo → Nasdaq → Stooq)을 차례로 시도해요.
    전부 실패하면 오류를 내서, 실패한 결과가 30분 동안 저장되지 않게 해요."""
    if TEST_DIR:
        return _fake_prices(ticker), "시험 데이터"
    sym = ticker.replace(".", "-")
    for name, fn in [("Yahoo", _yahoo), ("Nasdaq", _nasdaq), ("Stooq", _stooq)]:
        try:
            s = fn(sym)
            if s is not None and len(s):
                s = s[~s.index.duplicated(keep="last")].sort_index()
                return s, name
        except Exception:
            pass
    raise RuntimeError("주가를 받아오지 못했어요")


def kst_today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()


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
    s = _yahoo("KRW=X")
    if s is not None and len(s):
        return float(s.iloc[-1]), "Yahoo", f"{s.index[-1]:%Y-%m-%d}"
    raise RuntimeError("환율을 받아오지 못했어요")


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
    if isnum(m["ni"]) and m["ni"] <= 0:
        m["pe"] = "적자" if isnum(m["mktcap"]) else None
    else:
        m["pe"] = div(m["mktcap"], m["ni"])
    m["roe"] = div(m["ni"], bs["equity"]) if isnum(bs["equity"]) and bs["equity"] > 0 else None
    # 순부채 ÷ EBITDA (차입금 − 현금·투자자산)
    m["ebitda"] = m["op"] + (m["da"] if isnum(m["da"]) else 0.0) if isnum(m["op"]) else None
    if not isnum(bs["debt"]) and not isnum(bs["cash_inv"]):
        m["netdebt_ebitda"] = None
    else:
        nd = (bs["debt"] if isnum(bs["debt"]) else 0.0) - (bs["cash_inv"] if isnum(bs["cash_inv"]) else 0.0)
        if nd <= 0:
            m["netdebt_ebitda"] = "순현금"
        elif not isnum(m["ebitda"]):
            m["netdebt_ebitda"] = None
        elif m["ebitda"] <= 0:
            m["netdebt_ebitda"] = "해당 없음 (EBITDA 적자)"
        else:
            m["netdebt_ebitda"] = nd / m["ebitda"]
    # EV/EBITDA
    if isnum(m["mktcap"]) and (isnum(bs["cash_inv"]) or isnum(bs["debt"])):
        m["ev"] = m["mktcap"] + (bs["debt"] if isnum(bs["debt"]) else 0.0) - (bs["cash_inv"] if isnum(bs["cash_inv"]) else 0.0)
    else:
        m["ev"] = None
    if not isnum(m["ev"]) or not isnum(m["ebitda"]):
        m["ev_ebitda"] = None
    elif m["ebitda"] <= 0:
        m["ev_ebitda"] = "해당 없음 (EBITDA 적자)"
    elif m["ev"] <= 0:
        m["ev_ebitda"] = "해당 없음 (현금이 몸값보다 많음)"
    else:
        m["ev_ebitda"] = m["ev"] / m["ebitda"]
    # 순이익 성장률(1년 전 같은 기간 대비)과 PEG
    m["ni_growth"], prev_ni = None, None
    ns = ttm_s.get("ni") if use_ttm else (a["ni"].dropna() if len(a) and "ni" in a else None)
    if d is not None and ns is not None and len(ns) and isnum(m["ni"]):
        prev_ni = val_at(ns, d - dt.timedelta(days=365), tol=25)
        if isnum(prev_ni) and prev_ni > 0:
            m["ni_growth"] = m["ni"] / prev_ni - 1
    pe, g = m["pe"], m["ni_growth"]
    if isinstance(pe, str):
        m["peg"] = "해당 없음 (적자)"
    elif not isnum(pe):
        m["peg"] = None
    elif isnum(prev_ni) and prev_ni <= 0:
        m["peg"] = "해당 없음 (1년 전 적자)"
    elif not isnum(g):
        m["peg"] = None
    elif g <= 0:
        m["peg"] = "해당 없음 (이익 감소)"
    elif g > 3:
        m["peg"] = "해당 없음 (성장 너무 큼)"
    else:
        m["peg"] = pe / (g * 100)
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
PLOT_CFG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False, "showTips": False, "showAxisDragHandles": False}


def lock(fig):
    """그래프 확대·끌기 막기 (폰에서 길게 눌러도 확대 안 되게). 눌러서 숫자 보기는 그대로 돼요."""
    fig.update_layout(dragmode=False)
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def base_layout(fig, unit, height=320):
    fig.update_layout(template="plotly_white", height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=8, r=8, t=10, b=8),
                      font=dict(family="Pretendard, Malgun Gothic, sans-serif", size=12, color="#8b919c"),
                      legend=dict(orientation="h", y=1.08, x=0, title=None), hovermode="x unified",
                      yaxis=dict(title=None, ticksuffix=unit, gridcolor="rgba(128,128,128,.18)", zerolinecolor="rgba(128,128,128,.4)"),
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
        y = (s * fx() / 1e8) if unit == "억" else (s * 100)
        ht = "%{y:,.1f}" + (unit_label() if unit == "억" else "%")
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
    st.plotly_chart(lock(fig), width="stretch", config=PLOT_CFG, key=key)


def ratio_s(df, num, den="rev"):
    if df is None or not len(df) or num not in df or den not in df:
        return pd.Series(dtype=float)
    return df[num] / df[den].where(df[den] > 0)


def nav(label, options, key):
    """화면 위쪽 메뉴 (버튼 모양)"""
    if hasattr(st, "segmented_control"):
        v = st.segmented_control(label, options, default=None if key in st.session_state else options[0], key=key,
                                label_visibility="collapsed")
        return v or options[0]
    return st.radio(label, options, horizontal=True, key=key, label_visibility="collapsed")


# ─────────────────────────────────────────────
# 비슷한 회사 찾기 (같은 사업 + 베타로 하나는 덜 출렁이는 곳, 하나는 더 출렁이는 곳)
# ─────────────────────────────────────────────
# 자주 찾는 업종은 직접 묶어 뒀어요. (미국: 티커, 한국: 종목코드 6자리)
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
PEER_MAX = 10  # 베타를 계산할 후보 수 (많을수록 느려져요)


def _yahoo_recs(sym):
    """Yahoo가 '이 종목 본 사람이 같이 본 종목'으로 추천하는 목록"""
    if TEST_DIR:
        return []
    try:
        r = requests.get(f"https://query2.finance.yahoo.com/v6/finance/recommendationsbysymbol/{sym}",
                         headers=WEB_HEADERS, timeout=10)
        if r.status_code != 200:
            return []
        res = (r.json().get("finance") or {}).get("result") or [{}]
        return [x["symbol"] for x in res[0].get("recommendedSymbols") or [] if x.get("symbol")]
    except Exception:
        return []


@st.cache_data(ttl=60 * 60 * 24 * 7, show_spinner=False)
def sec_sic(cik):
    sub = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}
    return str(sub.get("sic") or ""), sub.get("sicDescription") or ""


@st.cache_data(ttl=60 * 60 * 24 * 7, show_spinner=False)
def sec_sic_ciks(sic):
    """SEC에서 같은 업종 번호(SIC)를 가진 회사들의 번호(CIK)"""
    if TEST_DIR or not sic:
        return []
    out = []
    for start in range(0, 400, 100):
        try:
            r = requests.get("https://www.sec.gov/cgi-bin/browse-edgar", headers=SEC_HEADERS, timeout=20,
                             params={"action": "getcompany", "SIC": sic, "type": "10-K", "owner": "include",
                                     "count": 100, "start": start})
        except requests.RequestException:
            break
        if r.status_code != 200:
            break
        got = [int(x) for x in re.findall(r"CIK=(\d{10})", r.text)]
        new = [x for x in dict.fromkeys(got) if x not in out]
        if not new:
            break
        out += new
    return out


def peer_candidates(row):
    """같은 사업을 하는 회사 후보: ① 직접 묶어 둔 업종 → ② Yahoo 추천 → ③ (미국) SEC 같은 업종 번호"""
    kr = row["market"] == "KR"
    me = str(row["code"] if kr else row["ticker"])
    cands, why = [], ""
    for g, members in PEER_GROUPS.items():
        if me in members:
            cands += [m for m in members if m != me]
            why = why or g
    ysym = f"{me}.KS" if kr else me.replace(".", "-")
    for s in _yahoo_recs(ysym):
        if kr and re.fullmatch(r"\d{6}\.K[SQ]", s):
            cands.append(s[:6])
        elif not kr and "." not in s and "^" not in s and "=" not in s:
            cands.append(s)
    if not kr and len(dict.fromkeys(cands)) < 4:
        try:
            sic, desc = sec_sic(int(row["cik"]))
            ciks = set(sec_sic_ciks(sic))
            if ciks:
                pool = tickers[tickers["cik"].isin(ciks)]
                # SEC 목록은 큰 회사 순서라서, 내 회사와 순위가 가까운 회사 = 덩치가 비슷한 회사
                my_rank = tickers.index[tickers["ticker"] == me]
                my_rank = int(my_rank[0]) if len(my_rank) else 0
                pool = pool.assign(_d=(pool.index - my_rank).map(abs)).sort_values("_d")
                cands += [t for t in pool["ticker"] if t != me]
                why = why or (f"SEC 업종: {desc}" if desc else "SEC 같은 업종")
        except Exception:
            pass
    why = why or "Yahoo 추천(비슷한 종목)"
    out = [c for c in dict.fromkeys(cands) if c != me]
    if kr:
        return out[:PEER_MAX], why
    known = set(tickers["ticker"])
    return [c for c in out if c in known][:PEER_MAX], why


def weekly_returns(s, years=2):
    s = s[s.index >= s.index.max() - pd.Timedelta(days=365 * years)]
    return s.resample("W-FRI").last().pct_change().dropna()


def beta_of(stock, market):
    """베타 = 시장이 1% 움직일 때 이 회사 주가가 평균 몇 % 움직였나 (최근 2년, 주 단위)"""
    a, b = weekly_returns(stock), weekly_returns(market)
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    if len(j) < 40 or j.iloc[:, 1].var() == 0:
        return None
    return float(j.iloc[:, 0].cov(j.iloc[:, 1]) / j.iloc[:, 1].var())


@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def market_prices(kr):
    """시장 전체를 대신하는 가격: 미국 SPY(S&P500 ETF), 한국 KODEX 200(069500)"""
    return price_history_kr("069500")[0] if kr else price_history("SPY")[0]


def _peer_name(sym, kr):
    if kr:
        row, _ = find_kr(sym)
        return (str(row["name"]) if row is not None else sym), sym
    hit = tickers[tickers["ticker"] == sym]
    return (str(hit.iloc[0]["name"]) if len(hit) else sym), sym


@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def find_peers(market, me, cik):
    """결과: (내 베타, 업종 설명, [(코드, 베타)...], 시장 이름). 회사 이름은 화면에서 붙여요."""
    kr = market == "KR"
    row = {"market": market, "code": me, "ticker": me, "cik": cik}
    mkt = market_prices(kr)
    my_hist = (price_history_kr if kr else price_history)(me)[0]
    my_beta = beta_of(my_hist, mkt)
    cands, why = peer_candidates(row)
    rows = []
    for sym in cands:
        try:
            h = (price_history_kr if kr else price_history)(sym)[0]
        except Exception:
            continue
        b = beta_of(h, mkt)
        if b is not None:
            rows.append((sym, b))
    return my_beta, why, rows, ("KODEX 200(코스피200)" if kr else "S&P500(SPY)")


REL_MAX = {"US": 6, "KR": 4}  # 상대가치 비교에 쓸 같은 업종 회사 수 (한국은 받아오는 데 오래 걸려서 적게)
REL_KEYS = [("PER", "pe"), ("PBR", "pb"), ("EV/EBITDA", "ev_ebitda")]


def rel_row(market, sym):
    """같은 업종 회사 하나의 PER·PBR·EV/EBITDA. 못 받으면 None"""
    kr = market == "KR"
    if kr:
        row, _ = find_kr(sym)
        if row is None:
            return None
        c = load_company_kr(str(row["corp_code"]), str(row["name"]), str(row["code"]))
        name = str(row["name"])
    else:
        hit = tickers[tickers["ticker"] == sym]
        if not len(hit):
            return None
        c = load_company(int(hit.iloc[0]["cik"]), sym, str(hit.iloc[0]["name"]))
        name = str(hit.iloc[0]["name"])
    if not c.get("ok"):
        return None
    hist = (price_history_kr if kr else price_history)(sym)[0]
    if not len(hist):
        return None
    m = metrics(c, float(hist.iloc[-1]))  # 비율이라 원화·달러 상관없어요
    return {"sym": sym, "name": name, **{k: m.get(k) for _, k in REL_KEYS}}


def rel_compare(my_val, peer_vals):
    """(업종 중간값, 차이 비율, 판정). 판정: 'cheap' / 'pricey' / 'similar' / None"""
    vals = sorted(v for v in peer_vals if isnum(v) and v > 0)
    if len(vals) < 2:
        return None, None, None
    med = float(pd.Series(vals).median())
    if not isnum(my_val) or my_val <= 0:
        return med, None, None
    gap = my_val / med - 1
    return med, gap, ("cheap" if gap <= -0.15 else "pricey" if gap >= 0.15 else "similar")


def pick_low_high(my_beta, rows):
    """내 베타보다 바로 아래 하나, 바로 위 하나. 한쪽이 없으면 None"""
    lows = sorted([r for r in rows if r[1] < my_beta], key=lambda r: my_beta - r[1])
    highs = sorted([r for r in rows if r[1] >= my_beta], key=lambda r: r[1] - my_beta)
    return (lows[0] if lows else None), (highs[0] if highs else None)


def _compare_with(words):
    st.session_state["tick_in"] = ", ".join(words)


# ─────────────────────────────────────────────
# 화면: 회사 고르기
# ─────────────────────────────────────────────
st.markdown("# 📊 Company Finance comparing")
st.markdown("<div class='sub'>미국·한국 회사를 최대 3개 골라 돈을 얼마나 벌고, 쓰고, 남기는지 비교해요 · 데이터: SEC·DART 공시(무료)</div>",
            unsafe_allow_html=True)

try:
    with st.spinner("회사 목록을 받아오는 중이에요..."):
        tickers = ticker_table()
except Exception as e:
    st.error(f"SEC에서 회사 목록을 못 받아왔어요. 인터넷 연결을 확인하고 새로고침(F5) 해 주세요.\n\n자세한 내용: {e}")
    st.stop()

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


# 영어 별명·줄임말 (회사 공식 이름과 달라서 이름으로는 못 찾던 것들)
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


def find_kr(w):
    """국내 상장사 찾기: 종목코드 6자리, 한글 회사 이름, 영어 회사 이름"""
    if not (dart_key() or TEST_DIR):
        return None, []
    fail = st.session_state.get("_kr_fail")
    if fail and time.time() - fail[0] < 600:  # 10분 안에 실패했으면 다시 기다리지 않아요
        return None, []
    try:
        with st.spinner("한국 회사 목록을 받는 중이에요... (처음 한 번만, 최대 30초)"):
            kr = kr_table()
    except Exception as e:
        st.session_state["_kr_fail"] = (time.time(), str(e)[:150])
        return None, []
    if not len(kr):
        return None, []
    key = w.replace(" ", "")
    if re.fullmatch(r"\d{6}", key):
        hit = kr[kr["code"] == key]
        return (hit.iloc[0], []) if len(hit) else (None, [])
    key = norm(w)
    if not key:
        return None, []
    nm = kr["name"].map(norm)
    eng = kr["eng"].map(norm) if "eng" in kr else pd.Series("", index=kr.index)
    hit = kr[(nm == key) | (eng == key)]
    if len(hit):
        return hit.iloc[0], []
    cand = kr[nm.str.startswith(key) | (eng.str.startswith(key) if len(key) >= 3 else False)]
    if not len(cand) and len(key) >= 2:
        cand = kr[nm.str.contains(key, regex=False) | (eng.str.contains(key, regex=False) if len(key) >= 4 else False)]
    if len(cand):
        cand = cand.assign(_l=cand["name"].str.len()).sort_values("_l")
        return cand.iloc[0], cand.iloc[1:4]["name"].tolist()
    return None, []


def _kr_close(w, n=4):
    """오타 같은 한국 회사 이름 후보 (자동으로 고르지 않고 보여만 줘요)"""
    try:
        kr = kr_table() if (dart_key() or TEST_DIR) and not st.session_state.get("_kr_fail") else None
    except Exception:
        kr = None
    if kr is None or not len(kr):
        return []
    names = kr["name"].tolist()
    return difflib.get_close_matches(w.replace(" ", ""), [x.replace(" ", "") for x in names], n=n, cutoff=0.6)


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


def _us_row(sym):
    hit = tickers[tickers["ticker"] == sym]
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
    core, full = tickers["core"], tickers["n"]
    steps = [core == key, full == key, core.str.startswith(key) if len(key) >= 2 else None,
             full.str.contains(key, regex=False) if len(key) >= 3 else None]
    words = re.findall(r"[0-9a-z]+", w.lower())
    if len(words) >= 2:  # 단어 여러 개: 순서가 달라도 모든 단어가 이름에 들어 있으면
        low = tickers["name"].str.lower()
        m = pd.Series(True, index=tickers.index)
        for wd in words:
            m &= low.str.contains(r"\b" + re.escape(wd), regex=True)
        steps.append(m)
    for m in steps:
        if m is None:
            continue
        cand = tickers[m]
        if len(cand):
            return cand.iloc[0], _us_cands(cand, cand.iloc[0]["ticker"]), "name"
    return None, [], None


def find_company(word):
    """검색어 하나 → (찾은 회사 또는 None, 다른 후보들, 찾은 방법)
    순서: 종목코드 → 티커 → 별명 목록 → 회사 이름(SEC·DART) → Yahoo 검색 → 비슷한 이름 후보(자동 선택 X)
    후보는 {'pick': 검색창에 넣을 글자, 'label': 버튼 글자} 목록이에요."""
    w = word.strip()
    if re.fullmatch(r"\d{6}", w.replace(" ", "")):
        row, others = find_kr(w)
        return (dict(row, market="KR") if row is not None else None), [{"pick": o, "label": o} for o in others], "code"
    key = norm(w)
    if has_hangul(w):
        if key in KO_LOOK and _us_row(KO_LOOK[key]) is not None:  # 미국 회사 한글 이름이 정확히 맞으면 미국 회사
            return dict(_us_row(KO_LOOK[key]), market="US"), [], "alias"
        row, others = find_kr(w)  # 그다음 한국 회사
        if row is not None:
            return dict(row, market="KR"), [{"pick": o, "label": o} for o in others], "name"
        cands = [k for k in KO_LOOK if k.startswith(key)] or [k for k in KO_LOOK if key in k] \
            or ([k for k in KO_LOOK if k in key] if len(key) >= 3 else [])
        for k in cands:
            r = _us_row(KO_LOOK[k])
            if r is not None:
                rest = list(dict.fromkeys(KO_LOOK[x] for x in cands if KO_LOOK[x] != KO_LOOK[k]))[:3]
                return dict(r, market="US"), [{"pick": t, "label": t} for t in rest], "name"
        # 못 찾음 → 비슷한 이름 후보만 보여줘요
        close = difflib.get_close_matches(key, list(KO_LOOK), n=3, cutoff=0.6)
        sug = [{"pick": KO_LOOK[k], "label": f"{k} ({KO_LOOK[k]})"} for k in close]
        sug += [{"pick": n_, "label": n_} for n_ in _kr_close(w)]
        return None, sug[:4], None
    row, cands, how = find_us(w)
    if row is not None:
        return dict(row, market="US"), cands, how
    # Yahoo 검색 (SpaceX처럼 공식 이름과 부르는 이름이 다를 때)
    ys = yahoo_search(w)
    for y in ys:
        s = y["symbol"]
        if re.fullmatch(r"\d{6}\.(KS|KQ)", s):
            r, _ = find_kr(s[:6])
            if r is not None:
                return dict(r, market="KR"), [], "yahoo"
        r = _us_row(s.replace(".", "-"))
        if r is not None:
            rest = [{"pick": z["symbol"], "label": f"{z['symbol']} · {z['name'][:24]}"} for z in ys
                    if z is not y and _us_row(z["symbol"].replace(".", "-")) is not None][:3]
            return dict(r, market="US"), rest, "yahoo"
    row, others = find_kr(w) if len(key) >= 3 else (None, [])  # 한국 회사 영어 이름 (예: samsung electronics)
    if row is not None:
        return dict(row, market="KR"), [{"pick": o, "label": o} for o in others], "name"
    # 오타일 수도 있어요 → 비슷한 이름 후보만
    close = difflib.get_close_matches(key, tickers["core"].tolist(), n=4, cutoff=0.75) if len(key) >= 3 else []
    sug = _us_cands(tickers[tickers["core"].isin(close)], n=4)
    nf = [{"pick": "", "label": "", "info": f"{y['symbol']} ({y['name'][:30]}, {y['type'] or '종류 모름'})"} for y in ys[:2]]
    return None, sug + nf, None


# 직전에 검색한 회사 기억하기: 주소(URL) 끝에 ?q=검색어 를 붙여 두면, 다른 사이트에 갔다가 돌아와도 그대로예요.
if "tick_in" not in st.session_state:
    st.session_state["tick_in"] = st.query_params.get("q", "")
    _sec = st.query_params.get("s")
    if _sec and "section" not in st.session_state:
        st.session_state["section"] = _sec
q_raw = st.text_input("회사 검색", key="tick_in", label_visibility="collapsed",
                      placeholder="🔎 회사 이름·티커·종목코드 (예: 엔비디아, NVDA, 삼성전자, 005930) · 쉼표로 최대 3개")
if q_raw.strip():
    if st.query_params.get("q") != q_raw.strip():
        st.query_params["q"] = q_raw.strip()
elif "q" in st.query_params:
    del st.query_params["q"]
def _swap_word(i, new):
    """후보 버튼을 누르면 검색창의 i번째 검색어를 그 회사로 바꿔요"""
    ws = [x.strip() for x in st.session_state.get("tick_in", "").replace("，", ",").split(",") if x.strip()]
    if i < len(ws):
        ws[i] = new
    st.session_state["tick_in"] = ", ".join(ws)


picked, notes = [], []  # notes: (글자, 검색어 번호, 후보 버튼들)
for wi, word in enumerate([w for w in q_raw.replace("，", ",").split(",") if w.strip()][:3]):
    row, cands, how = find_company(word)
    btns = [c for c in cands if c.get("pick")]
    if row is None:
        wd = word.strip()
        info = [c["info"] for c in cands if c.get("info")]
        if (has_hangul(word) or re.fullmatch(r"\d{6}", wd)) and not (dart_key() or TEST_DIR):
            msg = (f"'{wd}': 한국 회사를 찾으려면 DART 인증키가 필요해요 (Streamlit 설정 → Secrets). "
                   "미국 회사라면 영어 이름이나 티커(예: spacex, SPCX)로 넣어 보세요.")
        elif info:
            msg = (f"'{wd}': Yahoo에서는 {', '.join(info)}로 나오지만, 미국 공시(SEC)나 한국 공시(DART)에 "
                   "재무 자료가 있는 회사가 아니에요. (ETF·펀드, 해외에만 상장된 회사, 아직 상장 전인 회사일 수 있어요)")
        else:
            msg = (f"'{wd}'에 맞는 회사를 못 찾았어요. 미국 주식은 티커(예: NVDA)나 영어 이름(예: nvidia), "
                   "한국 주식은 회사 이름(예: 삼성전자)이나 종목코드 6자리(예: 005930)로 넣어 주세요.")
        if btns:
            msg += " 혹시 아래 회사인가요? 누르면 바로 바꿔요."
        notes.append((msg, wi, btns))
        continue
    label = row["ticker"] if row["market"] == "US" else row["name"]
    if label in [p.get("label") for p in picked]:
        continue
    row["label"] = label
    picked.append(row)
    src = " (Yahoo 검색으로 찾음)" if how == "yahoo" else ""
    if row["market"] == "KR":
        if row["name"].replace(" ", "") != word.strip().replace(" ", ""):
            notes.append((f"'{word.strip()}' → **{row['name']}** ({row['code']}, 한국)로 찾았어요{src}."
                          + (" 다른 회사라면 아래에서 고르세요." if btns else ""), wi, btns))
    elif row["ticker"] != word.strip().upper():
        notes.append((f"'{word.strip()}' → **{row['ticker']}** ({row['name']})로 찾았어요{src}."
                      + (" 다른 회사라면 아래에서 고르세요." if btns else ""), wi, btns))
if st.session_state.get("_kr_fail") and any(has_hangul(w) or re.fullmatch(r"\s*\d{6}\s*", w)
                                            for w in q_raw.split(",") if w.strip()):
    notes.append(("⚠️ 지금 한국 회사 목록(DART)을 받아오지 못해서 한국 회사는 찾을 수 없어요. 미국 회사는 영어 티커(예: AMGN)로 넣으면 바로 찾아요. "
                  f"10분 뒤 다시 시도해요. (이유: {st.session_state['_kr_fail'][1]})", None, []))
for ni, (n, wi, btns) in enumerate(notes):
    st.caption(n)
    if btns:
        bc = st.columns(len(btns))
        for bj, (col, b) in enumerate(zip(bc, btns)):
            col.button(b["label"], key=f"cand_{ni}_{bj}", on_click=_swap_word, args=(wi, b["pick"]),
                       use_container_width=True)

try:
    _rate, _src, _when = usd_krw(kst_today().isoformat())
except Exception:
    _rate, _src, _when = None, None, None
has_kr = any(p["market"] == "KR" for p in picked)
if has_kr and not st.session_state.get("_krw_auto"):  # 한국 회사를 처음 고르면 원화 보기를 자동으로 켜요
    st.session_state["krw"] = True
    st.session_state["_krw_auto"] = True
fx_cols = st.columns([1, 3])
CUR["krw"] = fx_cols[0].toggle("₩ 원화로 보기", key="krw")
KR_RATE = _rate or st.session_state.get("manual_rate") or 1400.0
if CUR["krw"]:
    if _rate:
        CUR["rate"] = _rate
        fx_cols[1].caption(f"오늘({kst_today():%Y-%m-%d}) 환율 1달러 = **{_rate:,.1f}원** · {_src} {_when} 기준 · "
                              "날짜가 바뀌면 자동으로 새 환율로 바꿔요 (주말·휴일엔 마지막 거래일 환율).")
    else:
        CUR["rate"] = fx_cols[1].number_input("환율을 못 받아왔어요. 1달러 = 몇 원? (직접 입력)", min_value=100.0,
                                              value=1400.0, step=1.0, key="manual_rate")
        KR_RATE = CUR["rate"]
elif has_kr:
    fx_cols[1].caption(f"한국 회사 금액은 오늘 환율(1달러 = {KR_RATE:,.0f}원)로 달러로 바꿔 보여줘요.")
with st.expander("⚙️ 설정 · 주가 직접 입력 · 새로 받기"):
    st.caption("주가는 자동으로 받아와요. 안 나오면 직접 입력하세요 (0이면 자동).")
    manual_price = {}
    pcols = st.columns(max(1, len(picked)))
    for col, r in zip(pcols, picked):
        t = r["label"]
        manual_price[t] = col.number_input(f"{t} 1주 가격 ({'원' if r['market'] == 'KR' else '달러'})", min_value=0.0, value=0.0, step=0.1, key=f"p_{t}")
    if st.button("🔄 데이터 새로 받기"):
        st.cache_data.clear()
        st.rerun()
    st.caption("재무 데이터는 12시간, 주가는 30분 동안 저장해 두고 다시 써요.")

# ─────────────────────────────────────────────
# 🧮 공학용 계산기 (오른쪽 아래 동그란 버튼 → 작은 계산기 창. 휴대폰 안에서만 계산해서 아주 빨라요)
# ─────────────────────────────────────────────
CALC_JS = r"""
<script>
(function(){
let P; try { P = window.frameElement ? window.parent : window; P.document.body; } catch (e) { P = window; }
const D = P.document;
if (D.getElementById('jb-calc-fab')) return;
const css = `
#jb-calc-fab{position:fixed;right:16px;bottom:18px;width:54px;height:54px;border-radius:50%;border:none;z-index:100000;
  background:#e0464e;color:#fff;font-size:24px;box-shadow:0 6px 18px rgba(0,0,0,.25);cursor:pointer;-webkit-tap-highlight-color:transparent}
#jb-calc{position:fixed;right:16px;bottom:82px;width:292px;max-width:calc(100vw - 32px);z-index:100000;border-radius:18px;
  padding:12px;box-shadow:0 10px 34px rgba(0,0,0,.28);font-family:'Pretendard Variable',Pretendard,'Malgun Gothic',sans-serif;
  background:#fff;color:#111;border:1px solid rgba(128,128,128,.25);display:none;user-select:none;-webkit-user-select:none}
#jb-calc.open{display:block}
#jb-calc .top{display:flex;gap:6px;margin-bottom:6px}
#jb-calc .top button{flex:0 0 auto;font-size:11px;padding:3px 8px;border-radius:99px;border:1px solid rgba(128,128,128,.35);background:transparent;color:inherit}
#jb-calc .top button.on{background:#e0464e;color:#fff;border-color:#e0464e}
#jb-calc .top .x{margin-left:auto;border:none;font-size:16px;padding:0 4px}
#jb-calc .scr{background:rgba(128,128,128,.10);border-radius:12px;padding:8px 10px;margin-bottom:8px;text-align:right;min-height:56px}
#jb-calc .ex{font-size:13px;opacity:.65;min-height:18px;word-break:break-all}
#jb-calc .rs{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums;word-break:break-all}
#jb-calc .kr{font-size:11px;opacity:.6;min-height:14px}
#jb-calc .g{display:grid;grid-template-columns:repeat(5,1fr);gap:5px}
#jb-calc .g button{height:36px;border-radius:10px;border:none;font-size:14px;background:rgba(128,128,128,.12);color:inherit;
  font-family:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
#jb-calc .g button:active{filter:brightness(.85)}
#jb-calc .g button.fn{font-size:12px;background:rgba(128,128,128,.07)}
#jb-calc .g button.op{background:rgba(224,70,78,.14);color:#e0464e;font-weight:700}
#jb-calc .g button.eq{background:#e0464e;color:#fff;font-weight:700}
#jb-calc .g button.num{font-size:16px;font-weight:600}
@media (prefers-color-scheme: dark){#jb-calc{background:#1c1d22;color:#f2f2f2}}
`;
const st = D.createElement('style'); st.textContent = css; D.head.appendChild(st);
const fab = D.createElement('button'); fab.id = 'jb-calc-fab'; fab.textContent = '🧮'; fab.title = '계산기';
const box = D.createElement('div'); box.id = 'jb-calc';
box.innerHTML = `<div class="top"><button data-m="deg" class="on">DEG</button><button data-m="rad">RAD</button>
<button data-m="inv">INV</button><button class="x" data-m="close">✕</button></div>
<div class="scr"><div class="ex"></div><div class="rs">0</div><div class="kr"></div></div><div class="g"></div>`;
D.body.appendChild(fab); D.body.appendChild(box);
const K = [
 ['sin','fn','SIN('],['cos','fn','COS('],['tan','fn','TAN('],['ln','fn','LN('],['log','fn','LOG('],
 ['√','fn','SQRT('],['x²','fn','**2'],['xʸ','fn','**'],['π','fn','PI'],['e','fn','EE'],
 ['(','fn','('],[')','fn',')'],['n!','fn','!'],['%','fn','/100'],['1/x','fn','1/('],
 ['7','num','7'],['8','num','8'],['9','num','9'],['⌫','op','DEL'],['AC','op','AC'],
 ['4','num','4'],['5','num','5'],['6','num','6'],['×','op','*'],['÷','op','/'],
 ['1','num','1'],['2','num','2'],['3','num','3'],['+','op','+'],['−','op','-'],
 ['0','num','0'],['.','num','.'],['EXP','fn','*10**'],['Ans','fn','ANS'],['=','eq','=']
];
const INV = {'sin':['sin⁻¹','ASIN('],'cos':['cos⁻¹','ACOS('],'tan':['tan⁻¹','ATAN('],'ln':['eˣ','EXPF('],'log':['10ˣ','TEN(']};
const g = box.querySelector('.g'), ex = box.querySelector('.ex'), rs = box.querySelector('.rs'), kr = box.querySelector('.kr');
let toks = [], deg = true, inv = false, ans = 0, justEq = false;
K.forEach(([label, cls, js]) => { const b = D.createElement('button'); b.className = cls; b.textContent = label;
  b.dataset.l = label; b.dataset.j = js; g.appendChild(b); });
function relabel(){ g.querySelectorAll('button').forEach(b => { const i = INV[b.dataset.l];
  if (i) { b.textContent = inv ? i[0] : b.dataset.l; } }); }
function fmt(v){ if (!isFinite(v)) return '오류';
  if (Math.abs(v) >= 1e15 || (Math.abs(v) < 1e-6 && v !== 0)) return v.toExponential(8).replace(/\.?0+e/, 'e');
  return Number(v.toPrecision(12)).toLocaleString('ko-KR', {maximumFractionDigits: 10}); }
function korean(v){ const a = Math.abs(v); if (!isFinite(v) || a < 1e4) return '';
  if (a >= 1e12) return '≈ ' + (v/1e12).toLocaleString('ko-KR',{maximumFractionDigits:2}) + '조';
  if (a >= 1e8) return '≈ ' + (v/1e8).toLocaleString('ko-KR',{maximumFractionDigits:2}) + '억';
  return '≈ ' + (v/1e4).toLocaleString('ko-KR',{maximumFractionDigits:2}) + '만'; }
function fact(n){ if (n < 0 || n > 170 || Math.floor(n) !== n) return NaN; let r = 1; for (let i = 2; i <= n; i++) r *= i; return r; }
function evaluate(){
  let s = toks.map(t => t.j).join('');
  const open = (s.match(/\(/g)||[]).length - (s.match(/\)/g)||[]).length; s += ')'.repeat(Math.max(0, open));
  // 5! 처럼 뒤에 붙는 팩토리얼을 FACT(5)로 바꿔요
  let k; while ((k = s.indexOf('!')) >= 0) { let i = k - 1;
    if (s[i] === ')') { let dep = 0; for (; i >= 0; i--) { if (s[i] === ')') dep++; else if (s[i] === '(') { dep--; if (dep === 0) break; } }
      while (i > 0 && /[A-Z]/.test(s[i-1])) i--; }
    else { while (i > 0 && /[0-9.A-Z]/.test(s[i-1])) i--; }
    if (i < 0 || k === 0) throw 0; s = s.slice(0, i) + 'FACT(' + s.slice(i, k) + ')' + s.slice(k + 1); }
  s = s.replace(/([0-9.)]|PI|EE|ANS)(?=\(|[A-Z])/g, '$1*');
  if (!/^[0-9+\-*/(). A-Z]*$/.test(s)) throw 0;
  const r = deg ? Math.PI/180 : 1;
  const f = new Function('SIN','COS','TAN','ASIN','ACOS','ATAN','LN','LOG','SQRT','FACT','EXPF','TEN','PI','EE','ANS','return (' + s + ');');
  return f(x=>Math.sin(x*r),x=>Math.cos(x*r),x=>Math.tan(x*r),x=>Math.asin(x)/r,x=>Math.acos(x)/r,x=>Math.atan(x)/r,
           Math.log,Math.log10,Math.sqrt,fact,Math.exp,x=>Math.pow(10,x),Math.PI,Math.E,ans);
}
function show(){ ex.textContent = toks.map(t => t.d).join('');
  try { if (toks.length) { const v = evaluate(); if (typeof v === 'number' && !isNaN(v)) { rs.textContent = fmt(v); kr.textContent = korean(v); return; } } } catch(e) {}
  if (!toks.length) { rs.textContent = '0'; kr.textContent = ''; } }
g.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return;
  let j = b.dataset.j, d = b.textContent;
  if (inv && INV[b.dataset.l]) { j = INV[b.dataset.l][1]; }
  if (j === 'AC') { toks = []; ex.textContent=''; rs.textContent='0'; kr.textContent=''; justEq=false; return; }
  if (j === 'DEL') { toks.pop(); justEq=false; show(); return; }
  if (j === '=') { try { const v = evaluate(); if (isNaN(v)) throw 0; ans = v; ex.textContent = toks.map(t=>t.d).join('') + ' ='; 
      rs.textContent = fmt(v); kr.textContent = korean(v); toks = [{d: 'Ans', j: 'ANS'}]; justEq = true; }
    catch(err) { rs.textContent = '식을 확인해 주세요'; kr.textContent=''; } return; }
  if (justEq && /^[0-9.(]|^[A-Z]+\(|^PI$|^EE$/.test(j)) toks = [];
  justEq = false;
  if (j.endsWith('(') && j !== '(' && j !== '1/(') d = d.replace(/[⁻¹]/g, m => m) + '(';
  if (j === '**2') d = '²'; if (j === '**') d = '^'; if (j === '/100') d = '%'; if (j === '*10**') d = '×10^'; if (j === '1/(') d = '1/(';
  if (j === '!') d = '!';
  toks.push({d, j}); show(); });
box.querySelector('.top').addEventListener('click', e => { const m = e.target.dataset.m; if (!m) return;
  if (m === 'close') { box.classList.remove('open'); return; }
  if (m === 'inv') { inv = !inv; e.target.classList.toggle('on', inv); relabel(); return; }
  deg = m === 'deg'; box.querySelector('[data-m=deg]').classList.toggle('on', deg); box.querySelector('[data-m=rad]').classList.toggle('on', !deg); show(); });
fab.addEventListener('click', () => box.classList.toggle('open'));
})();
</script>
"""
with st.container(key="calcjs"):  # 보이지 않는 작은 틀에서 계산기를 화면에 붙여 넣어요
    if hasattr(st, "iframe"):
        st.iframe(CALC_JS, height=1)
    else:
        components.html(CALC_JS, height=0)

if not picked:
    st.info("☝️ 위 검색창에 회사 이름이나 티커를 넣고 엔터를 눌러 주세요. (예: 엔비디아, 삼성전자, NVDA, 005930)")
    st.stop()

companies, mets = [], []
for r in picked:
    kr = r["market"] == "KR"
    label = r["label"]
    with st.spinner(f"{label} 데이터를 받아오는 중이에요..." + (" (한국 회사는 처음에 30초쯤 걸려요)" if kr else "")):
        try:
            if kr:
                c = load_company_kr(str(r["corp_code"]), str(r["name"]), str(r["code"]))
            else:
                c = load_company(int(r["cik"]), str(r["ticker"]), str(r["name"]))
        except Exception as e:
            c = {"ok": False, "msg": f"데이터를 받아오지 못했어요: {e}"}
    if not c["ok"]:
        st.warning(f"**{label}**: {c['msg']}")
        continue
    _nq = len(c["q"]) if isinstance(c.get("q"), pd.DataFrame) else 0
    _na = len(c["a"]) if isinstance(c.get("a"), pd.DataFrame) else 0
    _where = "DART(한국 공시)" if kr else "SEC(미국 공시)"
    if _nq == 0 and _na == 0 and c.get("bs_date") is None:
        st.warning(f"**{label}** ({c['name']}): 아직 {_where}에 실적 숫자가 올라오지 않았어요. "
                   "막 상장한 회사는 첫 분기 보고서가 나온 뒤부터 볼 수 있어요. 보통 상장 후 1~3달 걸려요.")
        continue
    if _na == 0 and _nq < 4:
        st.info(f"🆕 **{label}** ({c['name']}): 최근에 상장해서 {_where}에 올라온 실적이 아직 적어요 "
                f"(분기 {_nq}개). 최근 12개월 합계와 PER·성장률 같은 일부 숫자는 비어 있을 수 있어요. "
                "분기 보고서가 쌓이면 자동으로 채워져요.")
    try:
        hist, c["hist_src"] = price_history_kr(str(r["code"])) if kr else price_history(str(r["ticker"]))
    except Exception:
        hist, c["hist_src"] = pd.Series(dtype="float64"), None
    mp = manual_price.get(label)
    if kr:  # 원 → 달러 (화면에서 원화로 보기를 켜면 다시 원으로 보여요)
        c = to_usd(c, KR_RATE)
        hist = hist / KR_RATE
        mp = mp / KR_RATE if mp else mp
    c["hist"] = hist
    price = mp or (float(hist.iloc[-1]) if len(hist) else None)
    c["color"] = COLORS[len(companies) % 3]
    companies.append(c)
    mm = metrics(c, price)
    c["fmp_why"] = None
    if not kr and (fmp_key() or TEST_DIR):
        try:
            fd, c["fmp_why"] = fmp_data(str(c["ticker"]))
        except Exception:
            fd, c["fmp_why"] = {}, "연결 실패"
        if fd:
            mm = fmp_apply(mm, fd)
    mets.append(mm)

if not companies:
    st.stop()

# ─────────────────────────────────────────────
# 🔍 비슷한 회사 2곳 (회사를 하나만 검색했을 때)
# ─────────────────────────────────────────────
if len(picked) == 1 and len(companies) == 1:
    me_row = picked[0]
    me_kr = me_row["market"] == "KR"
    me_sym = str(me_row["code"] if me_kr else me_row["ticker"])
    with st.expander("🔍 같은 사업을 하는 회사 2곳 보기 (베타 기준: 덜 출렁이는 곳 · 더 출렁이는 곳)"):
        st.markdown(explain_html("beta"), unsafe_allow_html=True)
        if st.button("찾아보기", key="peer_go") or st.session_state.get("peer_done") == me_sym:
            st.session_state["peer_done"] = me_sym
            err = None
            try:
                with st.spinner("같은 업종 회사들의 2년 치 주가로 베타를 계산하는 중이에요... (처음엔 20~40초)"):
                    my_b, why, prow, mname = find_peers(me_row["market"], me_sym, int(me_row.get("cik") or 0))
            except Exception as e:
                my_b, why, prow, mname, err = None, "", [], "", e
                st.warning(f"주가를 받아오지 못해서 베타를 계산하지 못했어요. 잠시 뒤 다시 눌러 주세요. ({str(e)[:80]})")
            if my_b is not None:
                lo, hi = pick_low_high(my_b, prow)
                me_name = me_row["name"] if me_kr else me_row["ticker"]
                st.caption(f"찾은 곳: {why} · 비교 기준: {mname} · 후보 {len(prow)}곳 중에서 골랐어요.")
                cols = st.columns(3)
                cards = [("🟢 덜 출렁이는 곳", lo), ("📍 내가 검색한 회사", (me_sym, my_b)), ("🔴 더 출렁이는 곳", hi)]
                for col, (title, r) in zip(cols, cards):
                    if r is None:
                        col.markdown(f"**{title}**\n\n후보 중에 없어요.")
                        continue
                    nm, code = _peer_name(r[0], me_kr)
                    show = nm if me_kr else f"{code} · {nm}"
                    col.markdown(f"**{title}**\n\n{show}\n\n베타 **{r[1]:.2f}**")
                words = [me_sym] + [r[0] for r in (lo, hi) if r is not None]
                if len(words) > 1:
                    st.button("이 회사들과 나란히 비교하기", key="peer_cmp", on_click=_compare_with, args=(words,))
                if not prow:
                    st.info("같은 사업을 하는 회사를 찾지 못했어요. 비교하고 싶은 회사를 검색창에 쉼표로 직접 넣어 주세요.")
            elif err is None:
                st.info("이 회사는 주가 기록이 2년이 안 돼서 베타를 계산할 수 없어요.")

SECTIONS = ["한눈에", "비율 비교", "상대가치", "추세", "분기", "현금흐름", "주가", "뉴스·공시", "회사·체크"]
if st.session_state.get("section") not in SECTIONS:
    st.session_state["section"] = SECTIONS[0]
section = nav("메뉴", SECTIONS, "section")
if st.query_params.get("s") != section:
    st.query_params["s"] = section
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
            + row_html("1주 가격", price_fmt(m["price"]), "price")
            + row_html("시가총액", money(m["mktcap"]), "mktcap")
            + row_html(f"{m['basis']} 매출", money(m["rev"]), "ttm_rev")
            + row_html("매출 성장률 (1년 전보다)", pct(m["rev_growth"], True), "rev_growth", sign_cls(m["rev_growth"]))
            + row_html("영업이익률", pct(m["op_margin"]), "op_margin", sign_cls(m["op_margin"]))
            + row_html("PER", m["pe"] if isinstance(m["pe"], str) else times(m["pe"]), "pe")
            + row_html("PEG", peg_fmt(m["peg"]), "peg")
            + row_html("ROE", pct(m["roe"]), "roe", sign_cls(m["roe"]))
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
                ys.append(v * fx() / 1e8)
                ms.append("relative")
        xs += ["+ 운전자본·기타", "= 영업현금흐름", "− 설비투자", "= 잉여현금흐름"]
        r8 = fx() / 1e8
        ys += [other * r8, 0, -capex * r8, 0]
        ms += ["relative", "total", "relative", "total"]
        txt = [f"{v:,.1f}" for v in ys[:-4]] + [f"{other * r8:,.1f}", f"{ocf * r8:,.1f}", f"{-capex * r8:,.1f}",
                                                f"{(ocf - capex) * r8:,.1f}"]
        fig = go.Figure(go.Waterfall(x=xs, y=ys, measure=ms, connector=dict(line=dict(color="#d1d5db", width=1)),
                                     increasing=dict(marker=dict(color="#34a37a")),
                                     decreasing=dict(marker=dict(color="#e06363")),
                                     totals=dict(marker=dict(color=c["color"])),
                                     text=txt, textposition="outside",
                                     hovertemplate="%{x}<br>%{text}" + unit_label() + "<extra></extra>"))
        base_layout(fig, "", 340)
        fig.update_layout(showlegend=False, hovermode="closest", yaxis=dict(title=unit_label()))
        st.plotly_chart(lock(fig), width="stretch", config=PLOT_CFG, key=f"wf_{tk}")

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


CHECK_LEVEL = {0: ("위험", "#e5484d"), 1: ("주의", "#f08c00"), 2: ("확인", "#3b82f6"), 3: ("강점", "#22a559"),
               4: ("참고", "#8b919c"), 5: ("참고", "#8b919c")}
CIRCLED = "①②③④⑤⑥⑦⑧⑨"


def check_badge(i, pri):
    col = CHECK_LEVEL[pri][1]
    return (f"<span style='display:inline-block;min-width:1.25em;padding:0 4px;margin-right:4px;border-radius:99px;"
            f"background:{col};color:#fff;font-size:.72rem;font-weight:700;text-align:center;line-height:1.5'>{i}</span>")


def _url(u):
    u = (u or "").strip()
    if not u:
        return ""
    return u if u.startswith(("http://", "https://")) else "https://" + u


def checkpoints(c, m):
    """숫자를 보고 '이 회사는 이걸 중점으로 보세요'를 골라줘요. (정해진 규칙으로 고르는 참고용이에요)"""
    out = []
    add = lambda pri, title, why, where, keys=(): out.append((pri, title, why, where, tuple(keys)))  # noqa: E731
    opm, fcf, rw, g = m.get("op_margin"), m.get("fcf"), m.get("runway"), m.get("rev_growth")
    if isnum(opm) and opm < 0:
        add(1, "적자가 줄어드는 속도", "아직 장사할수록 손해 보는 단계예요. 분기마다 영업손실이 줄어드는지가 제일 중요해요.", "분기", ["op_margin"])
    if isnum(rw) and rw < 24:
        add(0, "현금이 얼마나 버티는지", f"지금 속도면 현금이 약 {rw:,.0f}개월 버텨요. 곧 돈을 빌리거나 주식을 새로 찍을 수 있어요(주식 가치가 묽어져요).", "현금흐름", ["runway"])
    if isnum(g) and g > 0.3:
        add(2, "빠른 성장이 계속되는지", f"매출이 1년 새 {g * 100:,.0f}% 늘었어요. 다음 실적 발표에서도 성장 속도가 유지되는지 봐요.", "추세", ["rev_growth"])
    if isnum(g) and g < 0:
        add(1, "매출이 다시 늘어나는지", "1년 전보다 매출이 줄었어요. 일시적인지, 손님이 떠나는 중인지 뉴스와 같이 봐요.", "추세", ["rev_growth"])
    pe = m.get("pe")
    if isnum(pe) and pe > 40:
        add(2, "높은 기대를 채우는지", f"PER {pe:,.0f}배로 기대가 큰 가격이에요. 실적이 기대에 못 미치면 주가가 크게 흔들릴 수 있어요.", "주가", ["pe"])
    peg = m.get("peg")
    if isnum(peg) and peg > 2:
        add(2, "성장에 비해 비싼지", f"PEG {peg:.1f}로 이익이 크는 속도에 비해 가격이 높은 편이에요. 성장이 더 빨라지는지 봐요.", "비율 비교", ["peg"])
    elif isnum(peg) and peg < 1:
        add(3, "성장에 비해 싼 편인지", f"PEG {peg:.1f}로 이익이 크는 속도에 비해 가격이 낮은 편이에요. 이 성장이 계속될 수 있는지 봐요.", "비율 비교", ["peg", "ni_growth"])
    if isnum(m.get("ps")) and m["ps"] > 20:
        add(2, "몸값에 비해 매출이 충분한지", f"PSR {m['ps']:,.0f}배로 매출에 비해 아주 비싼 편이에요. 매출이 빨리 따라와야 해요.", "비율 비교", ["ps"])
    if isnum(m.get("debt_equity")) and m["debt_equity"] > 2:
        add(1, "빚 부담", "가진 것보다 빚이 꽤 많아요. 이자보상배율(번 돈으로 이자를 낼 수 있는지)을 같이 봐요.", "비율 비교", ["debt_equity", "interest_cov"])
    if m.get("equity_negative"):
        add(0, "자본 마이너스", "빚이 재산보다 많아요. 아주 조심해서 봐야 하는 상태예요.", "비율 비교", ["debt_equity"])
    if isnum(m.get("current_ratio")) and m["current_ratio"] < 1:
        add(1, "1년 안에 갚을 돈", "1년 안에 갚을 빚이 1년 안에 현금이 될 재산보다 많아요.", "비율 비교", ["current_ratio"])
    if isnum(m.get("sbc")) and isnum(m.get("rev")) and m["rev"] > 0 and m["sbc"] / m["rev"] > 0.15:
        add(2, "주식으로 주는 월급", "직원 보상을 주식으로 많이 줘서 기존 주주 몫이 계속 줄어들 수 있어요.", "현금흐름")
    if isnum(m.get("stock_in")) and isnum(m.get("rev")) and m["rev"] > 0 and m["stock_in"] > 0.2 * m["rev"]:
        add(1, "새 주식 발행", "최근 1년 동안 주식을 많이 새로 팔아서 돈을 마련했어요. 내 주식 1주의 몫이 묽어져요.", "현금흐름")
    if isnum(m.get("roe")) and m["roe"] > 0.15 and isnum(opm) and opm > 0:
        add(3, "높은 ROE가 유지되는지", f"ROE {m['roe'] * 100:,.0f}%로 돈을 잘 굴리고 있어요. 이 수준이 계속되는지가 핵심이에요.", "비율 비교", ["roe"])
    if isnum(m.get("pb")) and m["pb"] < 1:
        add(2, "왜 싸게 거래되는지", "PBR이 1배보다 낮아 가진 재산보다 싸게 팔리고 있어요. 시장이 걱정하는 이유를 뉴스에서 찾아봐요.", "뉴스·공시", ["pb"])
    if isnum(fcf) and fcf > 0 and isnum(opm) and opm > 0:
        add(3, "번 현금을 어디에 쓰는지", "돈을 잘 벌고 현금도 남아요. 설비투자·배당·자사주 매입 등 남은 현금을 어떻게 쓰는지 봐요.", "현금흐름", ["fcf_margin"])
    if c.get("market") == "KR":
        add(4, "환율 영향", "수출이 많은 한국 회사는 원·달러 환율이 오르면(원화 약세) 이익이 늘어나는 경우가 많아요.", "뉴스·공시")
    add(5, "정치·안전 뉴스", "규제, 관세, 소송 같은 사건은 숫자보다 먼저 주가를 흔들어요.", "뉴스·공시")
    out.sort(key=lambda x: x[0])
    return out[:5]


# ─────────────────────────────────────────────
# ② 비율 비교
# ─────────────────────────────────────────────
ROWS = [
    ("수익성", "매출총이익률", "gross_margin", pct),
    ("수익성", "영업이익률", "op_margin", pct),
    ("수익성", "순이익률", "net_margin", pct),
    ("수익성", "FCF 마진", "fcf_margin", pct),
    ("수익성", "ROE", "roe", pct),
    ("안정성", "유동비율", "current_ratio", times),
    ("안정성", "부채비율", "debt_equity", pct),
    ("안정성", "현금 ÷ 차입금", "cash_debt", lambda v: v if isinstance(v, str) else times(v)),
    ("안정성", "이자보상배율", "interest_cov", times),
    ("안정성", "순부채 ÷ EBITDA", "netdebt_ebitda", lambda v: v if isinstance(v, str) else times(v)),
    ("성장성", "매출 성장률 (1년)", "rev_growth", lambda v: pct(v, True)),
    ("성장성", "3년 연평균 성장률", "rev_cagr", lambda v: pct(v, True)),
    ("성장성", "순이익 성장률 (1년)", "ni_growth", lambda v: pct(v, True)),
    ("주가", "시가총액", "mktcap", money),
    ("주가", "PER", "pe", lambda v: v if isinstance(v, str) else times(v)),
    ("주가", "PEG", "peg", peg_fmt),
    ("주가", "PEG (FMP 계산)", "fmp_peg", peg_fmt),
    ("주가", "예상 PER (FMP)", "fmp_fwd_pe", lambda v: v if isinstance(v, str) else times(v)),
    ("주가", "예상 PEG (FMP)", "fmp_fwd_peg", peg_fmt),
    ("주가", "PBR", "pb", times),
    ("주가", "EV/EBITDA", "ev_ebitda", lambda v: v if isinstance(v, str) else times(v)),
    ("주가", "PSR", "ps", times),
    ("생존력", "현금 버틸 기간", "runway", runway_text),
]

if section == "비율 비교":
    st.markdown("### 비율 비교표")
    st.markdown("<div class='muted'>항목 이름을 누르면 바로 아래에 설명이 펼쳐져요. '—'는 데이터가 없거나 계산할 수 없는 경우예요.</div>",
                unsafe_allow_html=True)
    chk = [checkpoints(c, m) for c, m in zip(companies, mets)]
    marks = []  # 회사별 {항목: [(순서, 단계, 제목)]}
    for lst in chk:
        mk = defaultdict(list)
        for i, (pri, title, _, _, keys) in enumerate(lst, 1):
            for k in keys:
                mk[k].append((i, pri, title))
        marks.append(mk)
    head = "<tr><th>항목</th>" + "".join(f"<th>{dot(c)}{html.escape(c['ticker'])}</th>" for c in companies) + "</tr>"
    body, cur = "", None
    has_fmp = any("fmp_src" in m for m in mets)
    for group, name, key, fmt in ROWS:
        if key.startswith("fmp_") and not has_fmp:
            continue  # FMP 키가 없으면 예전 표 그대로
        if group != cur:
            body += f"<tr class='grp'><td colspan='{len(companies) + 1}'>{group}</td></tr>"
            cur = group
        cells = ""
        for ci, m in enumerate(mets):
            v = m.get(key)
            txt = "자본 마이너스" if key == "debt_equity" and m.get("equity_negative") else fmt(v)
            if key in m.get("fmp_src", ()):
                txt += " (FMP)"
            cls = sign_cls(v) if key in ("op_margin", "net_margin", "fcf_margin", "rev_growth", "rev_cagr", "roe", "ni_growth") else ""
            mk = marks[ci].get(key)
            if mk:
                pri = min(x[1] for x in mk)
                col = CHECK_LEVEL[pri][1]
                badges = "".join(check_badge(i, p) for i, p, _ in mk)
                tip = html.escape(" / ".join(f"{i}. {t}" for i, _, t in mk))
                cells += (f"<td class='v {cls}' title='{tip}' style='box-shadow:inset 3px 0 0 {col};background:{col}1f'>"
                          f"{badges}{html.escape(txt)}</td>")
            else:
                cells += f"<td class='v {cls}'>{html.escape(txt)}</td>"
        body += (f"<tr><td><details><summary><span class='lbl'>{html.escape(name)}</span></summary>"
                 f"{explain_html(key)}</details></td>{cells}</tr>")
    st.markdown(f"<table class='rt'>{head}{body}</table>", unsafe_allow_html=True)
    pr = " · ".join(f"{c['ticker']} {price_fmt(m['price']) if isnum(m['price']) else '주가 없음'}"
                    for c, m in zip(companies, mets))
    st.caption(f"계산에 쓴 주가: {pr}. 주가가 없으면 맨 위 ⚙️ 설정에서 직접 입력할 수 있어요.")
    fmp_state = [(c["ticker"], c.get("fmp_why")) for c, m in zip(companies, mets) if c.get("market") != "KR"]
    if has_fmp or any(w for _, w in fmp_state):
        parts = []
        for (tk, why), m in zip(fmp_state, [m for c, m in zip(companies, mets) if c.get("market") != "KR"]):
            if "fmp_src" in m:
                n = f", 애널리스트 {m['fmp_n']}명 예상" if m.get("fmp_n") else ""
                parts.append(f"{tk} 받음{n}")
            else:
                parts.append(f"{tk} 못 받음({why or '자료 없음'})")
        st.caption("FMP: " + " · ".join(parts) + ". '(FMP)'가 붙은 칸은 SEC 자료가 비어서 FMP 값으로 채운 거예요. 한국 회사는 FMP를 쓰지 않아요.")
        explain("fmp", "ⓘ FMP란?")

    # 중점 체크 순서대로 보기
    st.markdown("#### 🎯 중점 체크, 순서대로 보기")
    st.markdown("<div class='muted'>'회사·체크'에서 고른 중점 항목이에요. 위 표에서 같은 번호 칸을 차례로 보면 돼요. "
                "색깔: <b style='color:#e5484d'>빨강 위험</b> · <b style='color:#f08c00'>주황 주의</b> · "
                "<b style='color:#3b82f6'>파랑 확인</b> · <b style='color:#22a559'>초록 강점</b> · <b style='color:#8b919c'>회색 참고</b></div>",
                unsafe_allow_html=True)
    cols = st.columns(len(companies))
    for col, c, lst in zip(cols, companies, chk):
        h = f"<div class='card'><div class='tk'>{dot(c)}{html.escape(c['ticker'])}</div><div style='margin-top:6px'>"
        for i, (pri, title, why, where, keys) in enumerate(lst, 1):
            names = [n for _, n, k, _ in ROWS if k in keys]
            loc = f"표의 '{' · '.join(names)}' 칸" if names else f"표에는 없어요 → '{where}' 메뉴"
            h += (f"<details><summary><span class='lbl' style='opacity:1'>{check_badge(i, pri)}{html.escape(title)}</span>"
                  f"<span class='val' style='font-size:.72rem;font-weight:600;color:{CHECK_LEVEL[pri][1]}'>{CHECK_LEVEL[pri][0]}</span></summary>"
                  f"<div class='exp'>{html.escape(why)}<br>👀 <b>어디를 보나</b> {html.escape(loc)}</div></details>")
        col.markdown(h + "</div></div>", unsafe_allow_html=True)

    with st.expander("📎 별첨: 순서는 이렇게 정했어요"):
        st.markdown(
            "회사 숫자를 정해진 규칙에 넣어 보고, 해당되는 점을 **급한 것부터** 최대 5개까지 골랐어요.\n\n"
            "1. **🔴 위험 (가장 먼저)**: 회사가 버티는 것 자체가 걱정되는 경우예요. 현금이 2년 안에 바닥날 속도이거나, 빚이 재산보다 많아요(자본 마이너스).\n"
            "2. **🟠 주의**: 지금 당장 문제는 아니지만 나빠지면 위험해지는 경우예요. 적자, 매출 감소, 빚 부담(부채비율 200% 넘음), 유동비율 1배 미만, 새 주식을 많이 발행한 경우예요.\n"
            "3. **🔵 확인**: 기대가 크거나 특이한 점이라 확인이 필요한 경우예요. 매출 30% 넘게 성장, PER 40배 넘음, PEG 2 넘음, PSR 20배 넘음, PBR 1배 미만, 주식 보상이 매출의 15% 넘음.\n"
            "4. **🟢 강점**: 잘하고 있는 점이 계속되는지 보는 경우예요. ROE 15% 넘음, PEG 1 미만, 이익과 남는 현금이 모두 플러스.\n"
            "5. **⚪ 참고**: 모든 회사에 공통으로 보면 좋은 점이에요. 한국 회사는 환율 영향, 그리고 정치·안전 뉴스를 봐요.\n\n"
            "같은 단계 안에서는 위에 적은 순서대로 놓았어요. 이건 숫자로만 고른 **공부용 참고**이고, 투자 추천이 아니에요. "
            "같은 업종 회사끼리 비교할 때 더 정확해요.")


# ─────────────────────────────────────────────
# ②-2 상대가치 (같은 업종 회사들과 비교)
# ─────────────────────────────────────────────
REL_WORD = {"cheap": ("🟢 업종보다 싼 편", "#22a559"), "pricey": ("🔴 업종보다 비싼 편", "#e5484d"),
            "similar": ("⚪ 업종과 비슷", "#8b919c")}

if section == "상대가치":
    st.markdown("### ⚖️ 상대가치 평가")
    st.markdown("<div class='muted'>같은 업종 회사들과 PER·PBR·EV/EBITDA를 비교해서, 업종 중간값보다 싼지 비싼지 봐요.</div>",
                unsafe_allow_html=True)
    explain("rel_val", "ⓘ 상대가치 평가란? (떡볶이 가게 비유)")
    st.warning("⚠️ **꼭 기억하세요**: 업종 전체가 비싸거나(거품) 싸면, 이 비교도 같이 틀려요. "
               "'업종보다 싸다'는 '절대로 싸다'가 아니에요. 싼 데는 이유가 있을 수도 있어요.")
    tk = nav("회사", [c["ticker"] for c in companies], "rel_pick")
    ci = next(i for i, c in enumerate(companies) if c["ticker"] == tk)
    c, m = companies[ci], mets[ci]
    kr = c.get("market") == "KR"
    me_sym = str(c["code"] if kr else c["ticker"])
    key = f"rel_done_{me_sym}"
    if st.button("같은 업종 회사와 비교하기", key=f"rel_go_{me_sym}", type="primary") or st.session_state.get(key):
        st.session_state[key] = True
        with st.spinner("같은 업종 회사들의 재무와 주가를 받는 중이에요... (처음엔 30초~1분" + (", 한국 회사는 더 걸려요)" if kr else ")")):
            try:
                cands, why = peer_candidates({"market": c.get("market", "US"), "code": me_sym, "ticker": me_sym,
                                              "cik": int(c.get("cik") or 0)})
            except Exception:
                cands, why = [], ""
            peers = []
            for sym in cands:
                if len(peers) >= REL_MAX["KR" if kr else "US"]:
                    break
                try:
                    r = rel_row("KR" if kr else "US", sym)
                except Exception:
                    r = None
                if r and any(isnum(r[k]) for _, k in REL_KEYS):
                    peers.append(r)
        if len(peers) < 2:
            st.info("같은 업종에서 숫자를 비교할 수 있는 회사를 2곳 이상 찾지 못했어요. "
                    "비교하고 싶은 회사를 검색창에 쉼표로 직접 넣고 '비율 비교'에서 봐 주세요.")
        else:
            st.caption(f"찾은 곳: {why} · 비교한 회사 {len(peers)}곳 · 중간값 = 크기 순으로 줄 세웠을 때 가운데 값")
            fmt = lambda v: v if isinstance(v, str) else times(v)  # noqa: E731
            # 판정 카드
            cards, verdicts = [], []
            for label, k in REL_KEYS:
                med, gap, vd = rel_compare(m.get(k), [p[k] for p in peers])
                mine = m.get(k)
                if med is None:
                    body = "비교할 수 있는 회사가 부족해요."
                elif vd is None:
                    body = (f"우리 회사는 {html.escape(fmt(mine) if mine is not None else '—')}라서 비교할 수 없어요. "
                            f"(업종 중간값 {med:,.1f}배)")
                else:
                    verdicts.append(vd)
                    word, col = REL_WORD[vd]
                    diff = f"중간값보다 {abs(gap) * 100:,.0f}% {'낮아요' if gap < 0 else '높아요'}" if vd != "similar" else "중간값과 15% 안쪽 차이예요"
                    body = (f"<b style='color:{col}'>{word}</b><br>우리 {mine:,.1f}배 · 업종 중간값 {med:,.1f}배<br>"
                            f"<span class='muted'>{diff}</span>")
                cards.append(f"<div class='card'><div class='tk'>{label}</div>{body}</div>")
            st.markdown("<div class='cards'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
            if verdicts:
                n_c, n_p = verdicts.count("cheap"), verdicts.count("pricey")
                if n_c > n_p:
                    summ = f"비교한 {len(verdicts)}개 중 {n_c}개에서 같은 업종보다 **싼 편**이에요."
                elif n_p > n_c:
                    summ = f"비교한 {len(verdicts)}개 중 {n_p}개에서 같은 업종보다 **비싼 편**이에요."
                else:
                    summ = "같은 업종과 비교해 **뚜렷하게 싸거나 비싸지 않아요**."
                st.markdown(f"**한 줄 정리**: {c['ticker']}은(는) {summ} 싸면 '왜 싼지'(성장 느림·빚·사건), "
                            "비싸면 '그만큼 더 빨리 크는지'를 추세·뉴스에서 같이 확인해요.")
            # 회사별 표
            head = "<tr><th>회사</th>" + "".join(f"<th>{l}</th>" for l, _ in REL_KEYS) + "</tr>"
            body = (f"<tr style='font-weight:700;background:{c['color']}1f'><td>{dot(c)}{html.escape(c['ticker'])} (우리)</td>"
                    + "".join(f"<td class='v'>{html.escape(fmt(m.get(k)))}</td>" for _, k in REL_KEYS) + "</tr>")
            for p in peers:
                nm = p["name"] if kr else f"{p['sym']} · {p['name']}"
                body += (f"<tr><td>{html.escape(nm[:28])}</td>"
                         + "".join(f"<td class='v'>{html.escape(fmt(p[k]))}</td>" for _, k in REL_KEYS) + "</tr>")
            meds = [rel_compare(None, [p[k] for p in peers])[0] for _, k in REL_KEYS]
            body += ("<tr class='grp'><td>업종 중간값</td>"
                     + "".join(f"<td class='v'>{times(v)}</td>" for v in meds) + "</tr>")
            st.markdown(f"<table class='rt'>{head}{body}</table>", unsafe_allow_html=True)
            for label, k in REL_KEYS:
                explain(k, f"ⓘ {label}란?")
            st.caption("'해당 없음'이나 '적자'인 회사는 중간값 계산에서 빼요. 업종 묶음은 참고용이라 사업이 조금 다른 회사가 섞일 수 있어요. "
                       "공부용 참고이고, 투자 추천이 아니에요.")


# ─────────────────────────────────────────────
# ③ 추세
# ─────────────────────────────────────────────
if section == "추세":
    st.markdown("### 최근 12개월 흐름")
    st.markdown("<div class='muted'>분기마다 '바로 전 1년 합계'를 다시 계산한 값이에요. 선이 올라가면 1년 규모가 커지는 중이에요.</div>",
                unsafe_allow_html=True)
    explain("ttm", "ⓘ 최근 12개월(TTM)이란?")
    sep_toggle()
    st.markdown(f"**매출 ({unit_label()})**")
    chart("line", [(c, c["ttm_s"].get("rev")) for c in companies], "억", key="ttm_rev")
    st.markdown("**순이익률 (%)**")
    chart("line", [(c, ratio_s(c["ttm"], "ni")) for c in companies], "%", key="ttm_nm")
    st.markdown(f"**잉여현금흐름 ({unit_label()})**")
    chart("bar", [(c, c["ttm_s"].get("fcf")) for c in companies], "억", key="ttm_fcf")

    st.markdown("### 해마다 어떻게 변했나")
    st.markdown(f"**연간 매출 ({unit_label()})**")
    chart("bar", [(c, c["a"].get("rev")) for c in companies], "억", xfmt=year_fmt, n=6, key="a_rev")
    st.markdown(f"**연간 순이익 ({unit_label()})**")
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
                "순이익 성장률": [pct(v, True) if isnum(p) and p > 0 else "—" for v, p in zip(a["ni"].pct_change(), a["ni"].shift(1))] if "ni" in a else ["—"] * len(a),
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
    st.markdown(f"**분기 매출 ({unit_label()})**")
    chart("bar", [(c, c["q"].get("rev")) for c in companies], "억", key="q_rev")
    st.markdown("**분기 영업이익률 (%)**")
    chart("line", [(c, ratio_s(c["q"], "op")) for c in companies], "%", key="q_om")
    st.caption("영업이익률이 -100%보다 낮으면 매출보다 비용이 훨씬 큰, 아직 초기인 회사예요.")
    st.markdown(f"**분기 순이익 ({unit_label()})**")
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
    st.markdown(f"**분기별 잉여현금흐름 ({unit_label()})**")
    sep_toggle()
    chart("bar", [(c, c["q"].get("fcf")) for c in companies], "억", key="q_fcf")


# ─────────────────────────────────────────────
# ⑥ 주가
# ─────────────────────────────────────────────
if section == "주가":
    st.markdown("### 주가 흐름")
    mode = nav("기간", ["일별", "주별", "월별", "연별"], "pmode")
    view = nav("보기", ["변화율(%)로 비교", "실제 가격"], "pview")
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
        y = (s / s.iloc[0] - 1) * 100 if view.startswith("변화율") else s * fx()
        fig.add_scatter(x=s.index, y=y, name=c["ticker"], mode="lines", line=dict(color=c["color"], width=2.2),
                        hovertemplate=("%{y:+,.1f}%" if view.startswith("변화율")
                                       else ("%{y:,.0f}원" if fx() != 1.0 else "$%{y:,.2f}")))
        chg = s.pct_change().dropna()
        rows.append({"회사": c["ticker"], "1주 가격": price_fmt(float(s.iloc[-1])),
                     "기간 시작": f"{s.index[0]:%Y-%m-%d}", "기간 수익률": pct(s.iloc[-1] / s.iloc[0] - 1, True),
                     f"가장 많이 오른 {mode[0]}": pct(chg.max(), True) if len(chg) else "—",
                     f"가장 많이 내린 {mode[0]}": pct(chg.min(), True) if len(chg) else "—"})
    if not has:
        st.info("주가를 받아오지 못했어요. 잠시 뒤 ⚙️ 설정 → '데이터 새로 받기'를 눌러 보세요.")
    else:
        base_layout(fig, "%" if view.startswith("변화율") else "", 380)
        fig.update_xaxes(type="date", tickformat=cfg[2])
        st.plotly_chart(lock(fig), width="stretch", config=PLOT_CFG, key=f"px_{mode}_{view}")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        srcs = " · ".join(f"{c['ticker']}: {c.get('hist_src') or '없음'}" for c in companies)
        st.caption(f"주가 출처 → {srcs}" + (" · 원화는 오늘 환율로 바꾼 값이에요." if fx() != 1.0 else ""))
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
    st.markdown("<div class='muted'>회사가 직접 낸 공식 문서예요. 미국은 SEC(영어), 한국은 DART(한글) 원문이 열려요.</div>",
                unsafe_allow_html=True)
    cols = st.columns(len(companies))
    for col, c in zip(cols, companies):
        with col:
            st.markdown(f"**{dot(c)}{html.escape(c['ticker'])}**", unsafe_allow_html=True)
            if c.get("market") == "KR":
                try:
                    lst = load_filings_kr(c["corp_code"])
                except Exception as e:
                    st.write(f"공시 목록을 못 받아왔어요: {e}")
                    continue
                out = ""
                for it in lst[:8]:
                    url = f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={it.get('rcept_no', '')}"
                    d = str(it.get("rcept_dt", ""))
                    out += (f"<div class='news'><a href='{html.escape(url)}' target='_blank'>"
                            f"{html.escape(str(it.get('report_nm', '')).strip())}</a>"
                            f"<div class='muted'>{d[:4]}-{d[4:6]}-{d[6:]} · DART</div></div>")
                st.markdown(out or "최근 1년 공시가 없어요.", unsafe_allow_html=True)
                continue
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

# ─────────────────────────────────────────────
# ⑧ 회사 정보 · 무엇을 중점으로 볼까
# ─────────────────────────────────────────────
if section == "회사·체크":
    st.markdown("### 🏢 회사 정보")
    st.markdown("<div class='muted'>회사 공식 홈페이지와 자료를 볼 수 있는 곳이에요. 누르면 새 창(인터넷 앱)에서 열려요.</div>",
                unsafe_allow_html=True)
    cols = st.columns(len(companies))
    for col, c in zip(cols, companies):
        kr = c.get("market") == "KR"
        try:
            info = company_info_kr(c["corp_code"]) if kr else company_info_us(c["cik"])
        except Exception:
            info = {}
        nm = c["ticker"] if kr else c["name"]
        links = []
        web = _url(info.get("website"))
        if web:
            links.append(("🌐 공식 홈페이지", web))
        else:
            links.append(("🌐 공식 홈페이지 찾기", "https://www.google.com/search?q=" + urllib.parse.quote(f"{nm} 공식 홈페이지" if kr else f"{nm} official website")))
        ir = _url(info.get("ir"))
        if ir:
            links.append(("📑 투자자(IR) 페이지", ir))
        else:
            links.append(("📑 투자자(IR) 페이지 찾기", "https://www.google.com/search?q=" + urllib.parse.quote(f"{nm} IR 투자정보" if kr else f"{nm} investor relations")))
        if kr:
            links.append(("📈 네이버 증권", f"https://finance.naver.com/item/main.naver?code={c['code']}"))
            links.append(("📂 DART 회사 공시", f"https://dart.fss.or.kr/dsab007/main.do?autoSearch=Y&textCrpNm={urllib.parse.quote(str(c['ticker']))}"))
        else:
            links.append(("📈 Yahoo 파이낸스", f"https://finance.yahoo.com/quote/{c['ticker']}"))
            links.append(("📂 SEC 공시 모음", f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={c['cik']}"))
        facts = []
        if info.get("industry"):
            facts.append(("업종", info["industry"]))
        if info.get("place"):
            facts.append(("본사", info["place"]))
        if info.get("ceo"):
            facts.append(("대표", info["ceo"]))
        if info.get("fy_end"):
            fe = str(info["fy_end"])
            facts.append(("회계연도 끝", f"{int(fe[:2])}월" if len(fe) >= 2 and fe[:2].isdigit() else fe))
        with col:
            h = (f"<div class='card'><div class='tk'>{dot(c)}{html.escape(c['ticker'])}</div>"
                 f"<div class='nm'>{html.escape(c['name'])}</div>")
            for k, v in facts:
                h += f"<div class='muted' style='padding:2px 0'>{html.escape(k)} · {html.escape(str(v))}</div>"
            h += "<div style='margin-top:8px'>"
            for t, u in links:
                h += f"<div class='news' style='padding:7px 0'><a href='{html.escape(u)}' target='_blank'>{html.escape(t)}</a></div>"
            h += "</div></div>"
            st.markdown(h, unsafe_allow_html=True)

    st.markdown("### 🎯 무엇을 중점으로 볼까?")
    st.markdown("<div class='muted'>이 회사 숫자를 보고 특히 눈여겨볼 점을 골랐어요. 정해진 규칙으로 고른 참고용이고, 투자 추천은 아니에요.</div>",
                unsafe_allow_html=True)
    cols = st.columns(len(companies))
    for col, c, m in zip(cols, companies, mets):
        h = f"<div class='card'><div class='tk'>{dot(c)}{html.escape(c['ticker'])}</div><div style='margin-top:6px'>"
        for i, (pri, title, why, where, _k) in enumerate(checkpoints(c, m), 1):
            h += (f"<details><summary><span class='lbl' style='opacity:1;font-weight:600'>{check_badge(i, pri)}{html.escape(title)}</span>"
                  f"<span class='val' style='font-size:.75rem;font-weight:500;opacity:.6'>👉 {html.escape(where)}</span></summary>"
                  f"<div class='exp'>{html.escape(why)}<br>👀 <b>어디서 보나</b> 위 메뉴의 '{html.escape(where)}'</div></details>")
        h += "</div></div>"
        col.markdown(h, unsafe_allow_html=True)

st.markdown("<div class='muted' style='margin-top:2rem'>⚠️ 공부용 프로그램이에요. 투자 권유나 투자 자문이 아니며, 특정 종목을 사거나 팔라고 추천하지 않아요. 투자 결정과 그 결과는 본인 책임이에요. "
            "SEC·DART 자료를 자동으로 읽기 때문에 일부 숫자가 비거나 조금 다를 수 있어요. "
            "한국 회사 숫자를 달러로 볼 땐 오늘 환율로 바꾼 값이에요.</div>", unsafe_allow_html=True)
