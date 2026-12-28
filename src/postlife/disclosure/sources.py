"""공시 문서 수집(scripts/fetch_disclosure.py)이 회사 열쇠로 접속 모듈을 찾는 자리.

초기 적재 회사는 여기에 한 줄씩 더한다. 회사마다 접속 모듈의 함수 꼴이 달라서(상품코드로 찾는 곳, 상품명으로 찾는
곳, 목록 한 번에 서류 경로가 다 오는 곳) 여기서 두 함수로 맞춘다.
- find(session, 공시상품코드, 기준일, 공시상품명) → 그날 판매 중인 판매기간의 상품명과 서류 목록(Listed). 판매기간이
  없으면 None. 공시상품명은 대상 설정 종형의 "공시상품명"(없으면 None)이고, 상품을 찾는 데만 쓴다(ID의 재료가 아니다)
- download(session, Listed) → PDF 바이트

회사마다 공시상품코드 자리의 값이 무엇인지(공시실의 상품코드, 게시 번호, 상품명)는 SOURCES의 각 줄 위에 적었다.
상품명으로만 찾을 수 있는 회사는 공시상품명이 있어야 하고, 동양생명은 공시상품명이 없으면 공시상품코드 자리의 값을
상품명으로 본다. 현대해상은 공시상품코드 자리에 목록 행의 대표코드(repInsCd)를 적고, 공시상품명은 목록의 상품명에서
개정 표시("(Hi2610)")만 뗀 이름으로 적는다. DB손해보험은 상품코드로 검색할 수 없어 공시상품명이 있어야 하고, 이름의 가장 긴
낱말로 검색하므로 그 낱말 안의 띄어쓰기가 목록과 다르면 찾지 못한다. 흥국화재는 상품코드가 없어 공시상품명(종까지 적고,
개정 표시 "(26.11)"은 떼도 된다)으로 찾는다. 그 밖의 회사도 상품명을 공시 목록에 적힌 그대로(빈칸, 괄호
포함) 적는다.
한 번의 find가 요청을 두 번 보내는 회사(상품코드로 상품명을 먼저 찾는 곳 등)는 그 사이에도 GAP초 쉰다.

받는 서류는 kinds(기본 사업방법서와 상품요약서)와 optional이다. optional은 받으면 쓰고, 목록에 없거나 받지 못해도
갖추지 못한 상품으로 세지 않는다. KB라이프생명은 약관을 optional로 받는다(입원 특약의 "1일당"이 요약서에 없고 약관의
특약 조항에만 있어, 급부 적재가 판정값의 지급단위근거로 그 쪽을 본다). 상품설명서는 받지 않는다.
그 밖의 회사도 수집 스크립트에 --terms를 주면 약관을 optional처럼 받는다. 종류 이름이 "약관"인 서류를 모두 받으므로 find는
약관을 고르거나 거르지 않고 그대로 넘긴다.
riders와 rider_docs는 특약만 따로 공시하는 목록(제도성특약, 독립특별약관 등)이 있고 접속 모듈에 그 요청이 있는 회사에만 있다
(--riders). 이 목록의 특약이 대상 상품에 부가되는 특약인지는 목록만으로 알 수 없다.
급부 표 조각은 만들지 않는다(삼성화재 경로에만 있다).
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from postlife.disclosure import (dbins, dongyang, heungkukfire, heungkuklife, hyundai, kbinsure, kblife, kyobo, lotteins,
                                 meritz, metlife, miraeasset, nhfire, nhlife, samsunglife, shinhanlife)

KINDS = ("사업방법서", "상품요약서")
GAP = 1.0            # find 안에서 같은 공시실에 요청을 두 번 보낼 때 그 사이에 쉬는 초
pause = time.sleep   # 시험에서 바꿔 끼운다


@dataclass(frozen=True)
class Listed:
    """공시 목록의 서류 한 건. handle은 접속 모듈의 서류 객체이고 download에 그대로 넘긴다."""
    code: str
    name: str
    kind: str
    file_name: str
    start: str
    end: str | None = None
    registered: str | None = None
    handle: Any = field(default=None, compare=False, repr=False)


Found = tuple[str, list[Listed]] | None


@dataclass(frozen=True)
class Rider:
    """특약만 따로 공시하는 목록의 특약 하나. handle은 rider_docs에 그대로 넘긴다."""
    code: str         # 상품코드가 없는 목록이면 빈 글
    name: str
    group: str        # 목록의 구분(제도성특약, 독립특별약관 등)
    handle: Any = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class Source:
    key: str          # --org 값이자 저장 파일 이름의 앞머리
    org: str          # 기관코드 (postlife.config.INSTITUTIONS의 열쇠. 정밀 비교에만 들어가는 회사는 COMPARE_ONLY_LIFE에도 있다)
    label: str        # 실행 요약에 쓰는 회사 이름
    find: Callable[[Any, str, str, str | None], Found]
    download: Callable[[Any, Listed], bytes]
    kinds: tuple[str, ...] = KINDS
    optional: tuple[str, ...] = ()   # 받으면 쓰고 없어도 갖추지 못한 상품으로 세지 않는 서류
    pause: float = 1.0   # 같은 공시실에 보내는 요청(목록 조회, 서류 받기) 사이의 쉬는 초
    lookup: str = ""     # 공시상품코드 자리에 넣는 값(실행 요약과 오류 글에 쓴다)
    riders: Callable[[Any, list[str]], list[Rider]] | None = None               # (session, 특약명 일부들) → 특약 목록
    rider_docs: Callable[[Any, Rider, str], list[Listed]] | None = None         # (session, Rider, 기준일) → 서류. 없으면 빈 목록

    @property
    def targets(self) -> str:
        return f"data/targets/{self.key}.json"


def _rest() -> None:
    if GAP > 0:
        pause(GAP)


def _listed(code: str, name: str, docs: list[Any], file_name: Callable[[Any], str]) -> tuple[str, list[Listed]]:
    """접속 모듈의 서류 객체(kind, start, end를 가진 것)를 Listed로. 받지 않는 서류도 그대로 넘긴다(고르는 것은 수집 쪽)."""
    return name, [Listed(code, name, d.kind, file_name(d), d.start, d.end, d.start, d) for d in docs]


def _one(rows: list[Any], what: str, label: str) -> Any | None:
    """조건에 맞는 행이 하나면 그것, 없으면 None, 둘 이상이면 어느 것인지 모르므로 ValueError."""
    if len(rows) > 1:
        raise ValueError(f"{label}: {what}에 맞는 상품이 {len(rows)}개라 하나로 고를 수 없음. 대상 설정에 공시상품명을 적는다")
    return rows[0] if rows else None


# ---------------------------------------------------------------------------
# 메리츠화재: 공시상품코드 = 판매상품 목록의 상품코드(nwPdCd. 예: 6AFLT)
# ---------------------------------------------------------------------------

def _meritz_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """상품코드(nwPdCd)로 판매상품 탭의 판매기간을 조회해 on이 속한 기간을 고른다(요청 한 번).

    서류의 암호값(token)은 이 session에서만 쓸 수 있으므로, 같은 session으로 download를 불러야 한다.
    """
    period = meritz.pick_period(meritz.list_periods(session, code, selling=True), on)
    if period is None:
        return None
    return period.name, [Listed(code, period.name, d.kind, d.file_name, period.start, period.end,
                                period.posted or period.start, d) for d in meritz.documents_of(period, code)]


# ---------------------------------------------------------------------------
# 삼성생명: 공시상품코드 = 목록의 상품코드(goodsCode. 예: LP0842003AB01V10A01). 개정마다 바뀐다
# ---------------------------------------------------------------------------

def _samsunglife_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """판매상품 탭 전체(요청 한 번, 약 150KB)에서 그 코드의 판매기간을 고른다. 공시상품명이 있으면 그 이름으로 좁혀 받는다.
    법인 상품 행은 서류가 비어 있어 서류 없는 판매기간으로 나온다."""
    period = samsunglife.pick_period(samsunglife.list_products(session, "sales", name or ""), code, on)
    if period is None:
        return None
    return _listed(code, period.name, samsunglife.documents_of(period), lambda d: f"{d.doc_id}.pdf")


# ---------------------------------------------------------------------------
# 교보생명: 공시상품코드 = 목록의 상품코드(dgtPdtCd. 예: 1001031). 세대가 바뀐 상품과 중도부가특약 행이 같은 코드를
# 쓰므로 판매중 목록의 주계약 행으로 좁히고, 그래도 여럿이면 공시상품명으로 고른다
# ---------------------------------------------------------------------------

def _kyobo_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """판매중 목록(요청 한 번, 약 360KB)에서 코드가 같은 주계약 행을 찾고, 그 행의 판매기간 서류를 받는다(요청 한 번)."""
    rows = [p for p in kyobo.search_products(session, name or "", selling=True)
            if p.code == code and not p.rider_addon and (name is None or p.name == name)]
    product = _one(rows, f"상품코드 {code}", "교보생명")
    if product is None:
        return None
    _rest()
    docs = kyobo.list_documents(session, product, on)
    if not docs:
        return None
    return _listed(code, product.name, docs, lambda d: d.real_name)


# ---------------------------------------------------------------------------
# 신한라이프: 공시상품코드 = 목록의 상품코드 칸(meta04. 예: 7000375). 손으로 넣는 값이라 비거나 겹칠 수 있어,
# 공시상품명이 있으면 이름으로 찾고 코드가 맞는지 본다. 상품구분은 '일반'(대면) 행만 본다
# ---------------------------------------------------------------------------

def _shinhanlife_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    products = shinhanlife.list_products(session, True, channel="일반", search=name or "")
    rows = [p for p in products if (name is None or p.name == name) and (p.code == code or (name and not p.code))]
    if name and not rows and any(p.name == name for p in products):
        found = sorted({p.code for p in products if p.name == name})
        raise ValueError(f"신한라이프: {name}의 상품코드 칸이 {found}이고 대상 설정의 {code}와 다름")
    product = _one(rows, f"상품코드 {code}", "신한라이프")
    if product is None:
        return None
    return _shinhanlife_period_docs(session, product, code, on)


def _shinhanlife_period_docs(session: Any, product: shinhanlife.Product, code: str, on: str) -> Found:
    if shinhanlife.pick_period([product], on):
        period = product
    else:
        _rest()
        period = shinhanlife.pick_period(shinhanlife.list_periods(session, product), on)
    if period is None:
        return None
    return _listed(code, period.name, period.documents, lambda d: d.file_name)


def _shinhanlife_riders(session: Any, names: list[str]) -> list[Rider]:
    """판매중 목록 전체(요청 한 번)에서 상품구분이 특약, 중도부가특약이거나 보장구분이 제도성특약인 행."""
    return [Rider(p.code, p.name, f"{p.channel}, {p.kind}", p) for p in shinhanlife.list_products(session, True)
            if p.channel in ("특약", "중도부가특약") or p.kind == "제도성특약"]


def _shinhanlife_rider_docs(session: Any, rider: Rider, on: str) -> list[Listed]:
    found = _shinhanlife_period_docs(session, rider.handle, rider.code, on)
    return found[1] if found else []


# ---------------------------------------------------------------------------
# NH농협생명: 공시상품코드 = 보험상품 메뉴의 상품코드(prodCd. 예: N0001217). 공시실 응답에는 코드가 없어
# 메뉴에서 상품명을 찾은 뒤(요청 한 번) 그 이름으로 서류 목록을 받는다. 공시상품명이 있으면 메뉴를 건너뛴다
# ---------------------------------------------------------------------------

def _nhlife_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    if name is None:
        names = [n for n, (c, _) in nhlife.product_codes(session).items() if c == code]
        name = _one(names, f"상품코드 {code}", "NH농협생명")
        if name is None:
            return None
        _rest()
    period = nhlife.pick_period(nhlife.list_periods(session, name), on)
    if period is None:
        return None
    return _listed(code, period.name, list(period.documents), lambda d: f"{d.file_id}_{d.seq}")


# ---------------------------------------------------------------------------
# 동양생명: 상품코드가 공시실 응답에도 서류에도 없다. 상품명(공시 목록 그대로)으로 찾는다.
# 공시상품명이 없으면 공시상품코드 자리의 값을 상품명으로 본다. 같은 이름이 판매채널마다 있으면 일반보험 행을 쓴다
# ---------------------------------------------------------------------------

def _dongyang_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    name = name or code
    rows = [p for p in dongyang.list_products(session, search=name) if p.name == name]
    if len(rows) > 1:
        rows = [p for p in rows if p.channel == dongyang.CHANNELS["01"]] or rows
    product = _one(rows, f"상품명 {name}", "동양생명")
    if product is None:
        return None
    return _dongyang_docs(session, product, code, on)


def _dongyang_docs(session: Any, product: dongyang.Product, code: str, on: str) -> Found:
    if not (on is None or on >= product.start):
        _rest()
    docs = dongyang.list_documents(session, product, on)
    if not docs:
        return None
    return _listed(code, product.name, docs, lambda d: d.file_name or d.file_id)


def _dongyang_riders(session: Any, names: list[str]) -> list[Rider]:
    """판매상품 목록에서 구분이 제도성특약(08)인 행(10행마다 요청 한 번). 상품코드가 없어 code는 빈 글이다."""
    return [Rider("", p.name, f"{p.kind}, {p.channel}", p)
            for p in dongyang.list_products(session, goods_kind="08", rest=_rest)]


def _dongyang_rider_docs(session: Any, rider: Rider, on: str) -> list[Listed]:
    found = _dongyang_docs(session, rider.handle, rider.code, on)
    return found[1] if found else []


# ---------------------------------------------------------------------------
# KB라이프생명: 공시상품코드 = 목록의 상품코드(P_CODE. 예: 335000106). 판매상품 탭 전체가 요청 한 번(약 380KB)이다.
# 공시상품명이 있으면 그 이름으로 좁혀 받는다
# ---------------------------------------------------------------------------

def _kblife_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    keyword = kblife.keyword_of(name) if name else ""
    periods = [p for p in kblife.list_periods(session, kblife.SELLING, name=keyword)
               if p.code == code and (name is None or p.name == name.strip())]
    period = kblife.pick_period(periods, on)
    if period is None:
        return None
    return _listed(code, period.name, kblife.documents_of(period), lambda d: d.path.rsplit("/", 1)[-1])


# ---------------------------------------------------------------------------
# 미래에셋생명: 공시상품코드 = 누리집 상품안내 메뉴의 상품코드(publicCd. 예: A3729). 사업방법서 표지의 상품코드 표에도
# 같은 값이 있다. 공시실 목록에는 코드가 없어 메뉴에서 상품명을 찾은 뒤(요청 한 번) 그 이름으로 검색한다.
# 공시상품명이 있으면 메뉴를 건너뛴다. 문서가 그림이라 글자가 풀리지 않는다(받기만 한다)
# ---------------------------------------------------------------------------

def _miraeasset_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    if name is None:
        names = [n for n, c in miraeasset.product_codes(session).items() if c == code]
        name = _one(names, f"상품코드 {code}", "미래에셋생명")
        if name is None:
            return None
        _rest()
    wanted = name.strip()
    period = miraeasset.pick_period([p for p in miraeasset.search_products(session, wanted) if p.name == wanted], on)
    if period is None:
        return None
    return _listed(code, period.name, period.documents(), lambda d: d.file_name)


def _miraeasset_riders(session: Any, names: list[str]) -> list[Rider]:
    """판매중인상품 목록을 이름으로 검색한다(이름마다 한 번, 100행이 넘으면 쪽마다 한 번. 이름이 없으면 "특약"으로 검색).

    특약만 따로 두는 상품분류가 있는지는 확인하지 않았다. 이름이 맞으면 주계약 상품도 나오므로 group에 목록의 상품분류를 적는다.
    """
    found: dict[str, list[miraeasset.Period]] = {}
    for i, keyword in enumerate(names or ["특약"]):
        page, pages = 0, 1
        while page < pages:
            if i or page:
                _rest()
            got = miraeasset.list_page(session, True, keyword=keyword.strip(), page=page)
            page, pages = page + 1, got.pages
            for p in got.periods:
                if p not in found.setdefault(p.name, []):
                    found[p.name].append(p)
    return [Rider("", name, periods[0].category, periods) for name, periods in found.items()]


def _miraeasset_rider_docs(session: Any, rider: Rider, on: str) -> list[Listed]:
    period = miraeasset.pick_period(rider.handle, on)
    return _listed(rider.code, rider.name, period.documents(), lambda d: d.file_name)[1] if period else []


# ---------------------------------------------------------------------------
# 메트라이프생명: 공시상품코드 = 공시실의 상품 순번(insProdSeq. 예: 733). 상품코드가 목록에 없고, 이 순번은 개정을
# 넘어 이어진다. 공시상품명이 있으면 그 이름으로 검색하고(약 80KB), 없으면 판매상품 목록 전체(약 1.3MB)에서 찾는다
# ---------------------------------------------------------------------------

def _metlife_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    products = metlife.list_products(session, name or "", selling=True)
    if name:
        product = metlife.find_product(products, name)
        if product is not None and product.ins_prod_seq != code:
            raise ValueError(f"메트라이프생명: {name}의 상품 순번이 {product.ins_prod_seq}이고 대상 설정의 {code}와 다름")
    else:
        product = _one([p for p in products if p.ins_prod_seq == code], f"상품 순번 {code}", "메트라이프생명")
    period = metlife.pick_period(product.periods, on) if product else None
    if period is None:
        return None
    return _listed(code, product.name, list(period.documents), lambda d: d.file_name)


# ---------------------------------------------------------------------------
# 흥국생명: 공시상품코드 = 서류 행의 상품코드 칸에 적힌 코드 하나(범위면 첫 코드. 예: P0001901). 공시실은 상품명으로만
# 서류 행을 주므로 공시상품명이 있어야 한다. 한 판매기간에 상품코드 행이 여럿(갱신형, 비갱신형)이고 서류가 서로 다르다.
# 고른 판매기간에 상품요약서가 없으면 같은 상품코드 행의 앞 판매기간 요약서를 쓴다(heungkuklife.pick_version)
# ---------------------------------------------------------------------------

def _heungkuklife_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    if not name:
        raise ValueError(f"흥국생명: 상품명으로만 서류를 찾을 수 있어 대상 설정의 {code} 종형에 공시상품명이 있어야 함")
    wanted = code.strip().upper()
    docs = [d for d in heungkuklife.documents(session, name) if wanted in d.codes or d.code.upper() == wanted]
    docs = heungkuklife.pick_version(docs, on)
    if not docs:
        return None
    return _listed(code, name, docs, lambda d: d.file_name)


# ---------------------------------------------------------------------------
# 현대해상: 상품코드가 목록 응답에 없다(insCd는 모든 행이 비어 있다). 공시상품코드 = 목록 행의 대표코드(repInsCd. 예: 131A).
# 대표코드는 같은 상품의 다른 종 행(3종, 4종)과 판매채널 상품(하이콜)이 함께 쓰므로, 대상 설정의 종형마다 공시상품명(목록의
# 상품명에서 개정 표시 "(Hi2610)"을 뗀 이름. 지어낸 예: "무배당현대해상가나다라보험(세만기형) 1종(가형), 2종(나형)")을
# 적어 행을 고른다. 상품명 앞부분으로 검색해(요청 한 번) 대표코드가 같고 개정 표시를 뗀 이름이 같은 행(hyundai.same_series.
# 배당 표시, 회사 이름, 빈칸은 비교하지 않음) 가운데 on이 판매기간에 드는 행을 고른다. 종형ID는 "HYUNDAI_131A_…"가 된다.
# 대표코드가 개정 중에 바뀐 판매기간(내삶엔 1종의 2025-09-01~2025-11-13 행은 11F1)은 그 코드로만 찾는다
# ---------------------------------------------------------------------------

def _hyundai_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    if not hyundai.is_rep_code(code):
        raise ValueError(f"현대해상: 공시상품코드에는 목록 행의 대표코드(repInsCd. 예: 131A)를 적는다: {code!r}")
    if not name:
        raise ValueError(f"현대해상: 대표코드 {code}는 여러 상품 행이 함께 써서 대상 설정의 종형에 공시상품명이 있어야 함")
    rows = [p for p in hyundai.search_products(session, hyundai.keyword_of(name))
            if p.rep_code == code.strip() and hyundai.same_series(p.name, name)]
    period = hyundai.pick_period(rows, on)
    if period is None:
        return None
    return _listed(code, period.name, hyundai.documents_of(period), lambda d: f"{d.apnfl_id}.pdf")


def _hyundai_download(session: Any, item: Listed) -> bytes:
    """서류 정보와 파일을 차례로 받는다(요청 두 번. 그 사이에도 GAP초 쉰다)."""
    info = hyundai.file_info(session, item.handle)
    _rest()
    return hyundai.fetch(session, info)


# ---------------------------------------------------------------------------
# KB손해보험: 공시상품코드 = 상품목록(약관) 화면의 상품코드 칸(bojongNo. 다섯 자리 숫자. 예: 25442). 서류 파일 이름의
# 앞머리와 같다. 상품명에 적힌 개정 연월((26.09))이 바뀌면 상품코드도 새로 붙고, 같은 서류를 판매채널마다 다른 상품명과
# 상품코드로 공시한다. 간편심사 상품은 한 판매기간에 비고가 "간편심사형"과 "일반심사형"인 두 행이 있고 서류가 따로인데,
# 수집은 상품코드마다 서류를 한 벌만 저장하므로 간편심사형 행의 서류를 쓴다(고른 행은 파일 이름의 "(간편)"으로 보인다)
# ---------------------------------------------------------------------------

KBINSURE_NOTE = "간편심사형"     # 한 판매기간에 행이 여럿일 때 쓰는 비고 값


def _kbinsure_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """판매 중 목록을 상품코드로 검색해(요청 한 번) 상품을 찾고, 그 상품의 판매기간과 서류를 받는다(요청 한 번).

    공시상품명은 검색에 쓰지 않고, 있으면 찾은 행의 상품명과 같은지만 본다. 목록은 첫 쪽(200행)만 받는다: 상품코드
    검색이 적용되면 한 행이고, 적용되지 않으면 쉬지 않고 여러 쪽을 넘기게 되므로 그때는 알리고 멈춘다.
    """
    code = code.strip()
    listed = kbinsure.list_products(session, selling=True, code=code, max_pages=1)
    rows = [p for p in listed if p.code == code]
    if listed and not rows:
        raise ValueError(f"KB손해보험: 상품코드 {code}로 검색한 응답 {len(listed)}행에 그 코드가 없음(검색 조건이 적용됐는지 확인)")
    if name and rows and all(p.name != name.strip() for p in rows):
        raise ValueError(f"KB손해보험: 상품코드 {code}의 상품명이 {sorted({p.name for p in rows})}이고 대상 설정의 {name}과 다름")
    product = _one([p for p in rows if not name or p.name == name.strip()], f"상품코드 {code}", "KB손해보험")
    if product is None:
        return None
    _rest()
    periods = kbinsure.pick_periods(kbinsure.list_periods(session, product), on)
    if not periods:
        return None
    note = None
    if len(periods) > 1:
        notes = [p.note for p in periods]
        if notes.count(KBINSURE_NOTE) != 1:
            raise ValueError(f"KB손해보험: 상품코드 {code}의 {periods[0].start} 판매기간에 서류 행이 {len(periods)}개이고 비고가 "
                             f"{notes}라 하나로 고를 수 없음")
        note = KBINSURE_NOTE
    return _listed(code, product.name, kbinsure.documents_of(product, periods, note=note), lambda d: d.file_name)


def _kbinsure_riders(session: Any, names: list[str]) -> list[Rider]:
    """판매 중 목록을 보험종류 독립특별약관(i)과 제도성 특별약관(j)으로 한 번씩 조회한다(200행이 넘으면 쪽마다 한 번)."""
    out = []
    for i, gubun in enumerate(("i", "j")):
        if i:
            _rest()
        out += [Rider(p.code, p.name, p.kind or kbinsure.BOJONG_KINDS[gubun], p)
                for p in kbinsure.list_products(session, selling=True, gubun=gubun, rest=_rest)]
    return out


def _kbinsure_rider_docs(session: Any, rider: Rider, on: str) -> list[Listed]:
    docs = kbinsure.list_documents(session, rider.handle, on)
    return _listed(rider.code, rider.name, docs, lambda d: d.file_name)[1]


# ---------------------------------------------------------------------------
# DB손해보험: 공시상품코드 = 서류 파일 이름의 다섯 자리 상품코드(dbins.code_of. 지어낸 예: 요약_90001(25)_20260701.pdf → 90001).
# 목록 응답에는 상품코드가 따로 없고 상품명으로만 검색할 수 있어 대상 설정의 종형에 공시상품명(개정 연월까지. 예: "…종합보험2607")이
# 있어야 한다. 개정이 바뀌어도 상품코드가 같은 상품이 있어(참좋은 훼밀리더블플러스종합보험 2604와 2607이 모두 30636)
# 상품코드는 고른 서류가 그 상품의 것인지 확인하는 데만 쓰고, 개정은 공시상품명과 판매기간으로 고른다
# ---------------------------------------------------------------------------

def _dbins_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """상품명 일부로 검색해(요청 한 번) 판매 중인 상품과 서류 파일 이름을 찾고, 그 상품의 판매기간 목록(요청 한 번)에서 on이
    속한 기간을 고른다. 검색 응답에는 판매 종료일이 없어 판매기간 목록이 따로 필요하다.

    검색 결과가 없으면 검색어와 확인할 것을 화면에 남기고 None을 돌려준다(대상 설정의 띄어쓰기가 목록과 다르면 판매 중인 상품도 0건이다).
    상품명, 판매 중인 기간, 서류 행이 하나로 정해지지 않거나 서류 파일의 상품코드가 다르면 고르지 않고 멈춘다.
    """
    code = code.strip()
    if not name:
        raise ValueError(f"DB손해보험: 상품명으로만 서류를 찾을 수 있어 대상 설정의 {code} 종형에 공시상품명이 있어야 함")
    products = dbins.search_products(session, dbins.keyword_of(name))
    if not products:
        print(f"DB손해보험 {code}: 검색어 '{dbins.keyword_of(name)}'로 찾은 상품이 없음. 대상 설정의 공시상품명({name})을 공시 목록의 "
              "띄어쓰기대로 적었는지 확인하세요")
    listed = [p for p in products if p.selling]
    rows = [p for p in listed if dbins.same_name(p.name, name)]
    if listed and not rows:
        raise ValueError(f"DB손해보험: 판매 중인 상품에 {name}이 없음. 검색된 상품명: {sorted({p.name for p in listed})}")
    found_name = _one(sorted({p.name for p in rows}), f"상품명 {name}", "DB손해보험")
    if found_name is None:
        return None
    _rest()
    # 같은 행이 되풀이되면 한 번만 본다
    periods = list({p.sqno: p for p in dbins.list_periods(session, found_name) if dbins.pick_period([p], on)}.values())
    if not periods:
        return None
    if len(periods) > 1:
        raise ValueError(f"DB손해보험: {found_name}의 판매 중인 기간이 {len(periods)}개라 하나로 고를 수 없음: "
                         f"{[(p.start, p.sqno) for p in periods]}")
    period = periods[0]
    files = {tuple(p.files.items()) for p in rows if p.sqno == period.sqno}
    if len(files) != 1:
        raise ValueError(f"DB손해보험: {found_name}의 {period.start} 판매기간({period.sqno})에 서류 행이 {len(files)}개라 "
                         "하나로 고를 수 없음")
    docs = [dbins.Document(period.sqno, found_name, kind, f, period.start, period.end) for kind, f in files.pop()]
    codes = sorted({d.code for d in docs if d.kind in KINDS})
    if codes and codes != [code]:
        raise ValueError(f"DB손해보험: {found_name}의 서류 파일에 적힌 상품코드가 {codes}이고 대상 설정의 {code}와 다름")
    return _listed(code, found_name, docs, lambda d: d.file_name)


def _dbins_riders(session: Any, names: list[str]) -> list[Rider]:
    """판매상품 탭의 상품군 '제도성 특별약관'의 상품명 목록(요청 한 번). 이 단계에는 상품코드가 없다."""
    groups = tuple(c for c in dbins.LONG_TERM if c[0] == "제도성 특별약관")
    return [Rider("", p.name, p.group, p) for p in dbins.list_products(session, categories=groups)]


def _dbins_rider_docs(session: Any, rider: Rider, on: str) -> list[Listed]:
    """판매기간 목록과 서류 목록을 차례로 받는다(요청 두 번. 그 사이에도 GAP초 쉰다)."""
    period = dbins.pick_period(dbins.list_periods(session, rider.name), on)
    if period is None:
        return []
    _rest()
    return _listed(rider.code, rider.name, dbins.documents_for(session, period.sqno), lambda d: d.file_name)[1]


# ---------------------------------------------------------------------------
# NH농협손해보험: 공시상품코드 = 상품명 목록의 상품코드(pdtCd. 영문과 숫자. 예: D31181I). 종마다, 개정마다 따로 붙는다.
# 한 상품의 여러 종은 요약서와 사업방법서 한 벌에 함께 적혀 있어(2026-11-19 조사) 문서를 받을 때는 한 종의 코드만 적어도 된다.
# 서류 목록에는 종, 심사형, 판매채널을 나누는 항목이 없어, 기준일에 드는 행이 여럿이면 고르지 않고 멈춘다
# 2026-12-28 이 서버에서 공시 화면 요청이 400(Bad Request)으로 거부되어 문서를 받지 못했다(2026-12-27 에는 상품명 목록 요청이 400).
# 원인은 미확인이다. 문서는 사람이 공시실에서 내려받아 대조한다(한화손해보험과 같은 방식). 머리글이나 경로를 바꿔 우회하지 않는다.
# 화면을 먼저 열어 쿠키를 받는 방식도 같은 날 거부되어, 2026-11-19 에 성공한 호출과 같이 목록을 바로 요청하는 형태로 둔다
# ---------------------------------------------------------------------------

def _nhfire_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """판매 중인 장기보험 목록 전체(요청 한 번, 약 30KB)에서 상품코드를 찾고, 그 코드의 판매기간과 서류를 받는다(요청 한 번).

    서류 목록은 판매가 끝난 상품코드에도 응답하므로 판매 중 목록에 있는지 먼저 본다. 공시상품명은 상품을 찾는 데 쓰지 않고,
    있으면 찾은 행의 상품명과 같은지만 본다.
    """
    code = code.strip()
    listed = nhfire.list_products(session)
    if not listed:
        raise ValueError("NH농협손해보험: 판매 중인 장기보험 목록이 비어 있음(공시 화면의 요청 형식이 바뀌었는지 확인)")
    rows = [p for p in listed if p.code == code]
    if name and rows and all(p.name != name.strip() for p in rows):
        raise ValueError(f"NH농협손해보험: 상품코드 {code}의 상품명이 {sorted({p.name for p in rows})}이고 대상 설정의 {name}과 다름")
    product = _one([p for p in rows if not name or p.name == name.strip()], f"상품코드 {code}", "NH농협손해보험")
    if product is None:
        return None
    _rest()
    periods = nhfire.list_periods(session, code)
    if periods and periods[0].code != code:
        raise ValueError(f"NH농협손해보험: 상품코드 {code}로 조회한 서류 목록의 상품코드가 {periods[0].code!r}임")
    periods = [p for p in periods if nhfire.pick_period([p], on)]
    if len(periods) > 1:
        raise ValueError(f"NH농협손해보험: 상품코드 {code}에 {on}이 드는 서류 행이 {len(periods)}개라 하나로 고를 수 없음: "
                         + ", ".join(f"{p.start}부터 {p.file_id}" for p in periods))
    if not periods:
        return None
    return _listed(code, product.name, nhfire.documents_of(periods[0]), lambda d: d.file_name)


# ---------------------------------------------------------------------------
# 흥국화재: 상품코드가 공시 목록에도 서류와 파일 이름에도 없어 상품명으로 찾는다. 공시상품코드 = 회사의 코드가 아니라 대상 설정에서
# 붙인 내부 식별값(동양생명과 같은 방식. 저장 파일 이름과 종형ID에 들어간다)이고, 공시상품명을 함께 적는다. 공시상품명이 없으면
# 공시상품코드 자리의 값을 상품명으로 본다. 목록은 종(1종, 2종)마다 행과 서류가 따로라 공시상품명에 종까지 적는다.
# 개정 표시(지어낸 예: "가나 종합보험(26.11)(1종)"의 "(26.11)")는 적으면 그 개정만 찾고, 떼고 적으면("가나 종합보험(1종)") 지금 판매
# 중인 개정을 찾는다. 공시 목록의 '사업방법서'는 사업방법서 별지다
# ---------------------------------------------------------------------------

_HEUNGKUKFIRE_REVISION = re.compile(r"\(\d{2}\.\d{2}\)(?:_\d{8}이후)?")     # "(26.05)_20260701이후"처럼 적용일이 붙은 행도 있다
HEUNGKUKFIRE_PAGE_ROWS = 10      # 목록 한 쪽의 행 수


def _heungkukfire_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """판매 중인 장기보험 목록을 상품명의 앞부분(괄호 앞)으로 검색해(요청 한 번) 이름이 같은 행의 서류를 고른다.

    판매 탭에는 개시일만 있어 개시일이 on 이전인 행을 판매 중으로 본다. 목록은 첫 쪽만 받고, 다른 쪽에 행이 더 있을 수 있거나
    맞는 행이 하나로 정해지지 않으면 고르지 않고 멈춘다. 검색 결과가 없으면 검색어를 화면에 남기고 None을 돌려준다.
    """
    def squeeze(text: str) -> str:
        return re.sub(r"\s+", "", text)

    wanted = (name or code).strip()
    if not re.search("[가-힣]", wanted):
        raise ValueError(f"흥국화재: 상품명으로만 서류를 찾을 수 있어 대상 설정의 {code} 종형에 공시상품명이 있어야 함")
    keyword = re.match(r"(?:\([^)]*\))?[^(]*", wanted).group().strip()
    listed = heungkukfire.list_products(session, selling=True, keyword=keyword, max_pages=1)
    if not listed:
        print(f"흥국화재 {code}: 검색어 '{keyword}'로 찾은 판매 중인 상품이 없음. 대상 설정의 공시상품명({wanted})을 공시 목록의 "
              "띄어쓰기대로 적었는지 확인하세요")
        return None
    if any(squeeze(keyword).lower() not in squeeze(p.name).lower() for p in listed):
        raise ValueError(f"흥국화재: '{keyword}'로 검색한 응답에 다른 상품이 있음(검색 조건이 적용됐는지 확인): {[p.name for p in listed][:3]}")
    if len(listed) >= HEUNGKUKFIRE_PAGE_ROWS:
        raise ValueError(f"흥국화재: '{keyword}'로 검색한 상품이 {len(listed)}행이라 다음 쪽에 더 있을 수 있음. 공시 목록을 직접 확인한다")
    dated = _HEUNGKUKFIRE_REVISION.search(wanted) is not None
    rows = [p for p in listed
            if squeeze(p.name if dated else _HEUNGKUKFIRE_REVISION.sub("", p.name)) == squeeze(wanted)]
    if not rows:
        raise ValueError(f"흥국화재: 판매 중인 상품에 {wanted}이 없음(종과 개정 표시를 확인). 검색된 상품명: {sorted({p.name for p in listed})}")
    rows = [p for p in rows if p.start <= on and (p.end is None or on <= p.end)]
    if not rows:
        return None
    if len(rows) > 1:
        raise ValueError(f"흥국화재: {wanted}에 맞는 판매 중인 행이 {len(rows)}개라 하나로 고를 수 없음: "
                         f"{[(p.name, p.start) for p in rows]}")
    product = rows[0]
    kinds = [d.kind for d in product.documents]
    doubled = [k for k in KINDS if kinds.count(k) > 1]
    if doubled:
        raise ValueError(f"흥국화재: {product.name} 행에 {', '.join(doubled)}가 둘 이상이라 하나로 고를 수 없음: "
                         f"{[d.file_name for d in product.documents if d.kind in doubled]}")
    return _listed(code, product.name, list(product.documents), lambda d: d.file_name)


# ---------------------------------------------------------------------------
# 롯데손해보험: 공시상품코드 = '보험상품약관' 화면의 상품 순번(scode. 숫자. 예: 1104). 상품코드도 게시 번호도 아니다. 상품코드는 목록에도,
# 서류 파일 이름과 본문에도 없다. 이름의 개정 연월((2604))이 바뀌면 순번도 새로 붙는 것으로 보인다(미확인. 3N5 연만기형은 2609가
# 나오면서 2604가 판매중지 탭으로 옮겨졌다). 판매중지 탭의 상품은 여기서 찾지 않으므로, 개정되면 새 순번을 목록에서 확인해 대상
# 설정을 고친다. 같은 순번이 다른 상품에 다시 쓰이는지도 미확인이라, 대상 설정의 종형에 공시상품명(목록에 적힌 그대로. 개정
# 연월까지)을 적어 대조하는 편이 안전하다.
# 한 상품의 여러 종과 심사형은 서류 한 벌에 함께 적혀 있다(2026-11-19 조사. 3N5 세만기형은 일반심사형 1~4종과 간편심사형 5~28종)
# ---------------------------------------------------------------------------

def _lotteins_find(session: Any, code: str, on: str, name: str | None = None) -> Found:
    """판매상품 탭의 상해,질병 목록(요청 한 번)에서 순번을 찾고, 그 상품의 판매기간 목록과 서류 목록을 받는다(요청 한 번씩).

    건강 보장 상품은 모두 상해,질병에 있어 다른 상품군은 조회하지 않는다. 공시상품명은 상품을 찾는 데 쓰지 않고, 있으면 찾은 행의
    상품명과 같은지만 본다. 기준일이 드는 판매기간이 여럿이거나, 받을 서류가 종류마다 하나로 정해지지 않거나, 서류 목록이 고른
    상품과 판매기간의 것이 아니면 고르지 않고 멈춘다.
    """
    code = code.strip()
    listed = lotteins.list_products(session, selling=True, categories=lotteins.HEALTH)
    if not listed:
        raise ValueError("롯데손해보험: 판매상품 탭의 상해,질병 목록이 비어 있음(공시 화면의 요청 형식이 바뀌었는지 확인)")
    rows = list(dict.fromkeys(p for p in listed if p.scode == code))
    if name:
        name = name.strip()
        if rows and all(p.name != name for p in rows):
            raise ValueError(f"롯데손해보험: 상품 순번 {code}의 상품명이 {sorted({p.name for p in rows})}이고 대상 설정의 {name}과 다름")
        if not rows and (moved := sorted({p.scode for p in listed if p.name == name})):
            raise ValueError(f"롯데손해보험: {name}의 상품 순번이 {moved}이고 대상 설정의 {code}와 다름")
    product = _one([p for p in rows if not name or p.name == name], f"상품 순번 {code}", "롯데손해보험")
    if product is None:
        print(f"롯데손해보험 {code}: 판매상품 탭의 상해,질병 {len(listed)}개에 이 순번이 없음. 개정되거나 판매가 끝나면 순번이 목록에서 "
              "빠지므로 새 순번을 확인하세요")
        return None
    _rest()
    periods = lotteins.list_periods(session, product)
    if any(p.scode != code for p in periods):
        raise ValueError(f"롯데손해보험: 상품 순번 {code}로 조회한 판매기간의 순번이 {sorted({p.scode for p in periods})}임")
    periods = list(dict.fromkeys(p for p in periods if lotteins.pick_period([p], on)))
    if not periods:
        return None
    if len(periods) > 1:
        raise ValueError(f"롯데손해보험: 상품 순번 {code}에 {on}이 드는 판매기간이 {len(periods)}개라 하나로 고를 수 없음: "
                         f"{[(p.start, p.end) for p in periods]}")
    period = periods[0]
    _rest()
    docs = list(dict.fromkeys(lotteins.documents_for(session, product, period.start)))
    wrong = {(d.name, d.start, d.end) for d in docs
             if "".join(d.name.split()) != "".join(product.name.split()) or (d.start, d.end) != (period.start, period.end)}
    if wrong:
        raise ValueError(f"롯데손해보험: 상품 순번 {code}({product.name}, {period.start}부터)로 조회한 서류 목록이 {sorted(wrong, key=str)}의 것임")
    for kind in KINDS:
        same = [d.file_name for d in docs if d.kind == kind]
        if len(same) > 1:
            raise ValueError(f"롯데손해보험: 상품 순번 {code}의 {period.start} 판매기간에 {kind}가 {len(same)}개라 하나로 고를 수 없음: {same}")
    return _listed(code, product.name, docs, lambda d: d.file_name)


SOURCES: dict[str, Source] = {
    "meritz": Source("meritz", "MERITZ", "메리츠화재", _meritz_find, lambda s, item: meritz.download(s, item.handle),
                     lookup="상품코드(nwPdCd)"),
    "samsunglife": Source("samsunglife", "SAMSUNGLIFE", "삼성생명", _samsunglife_find,
                          lambda s, item: samsunglife.download(s, item.handle), lookup="상품코드(goodsCode)"),
    "kyobo": Source("kyobo", "KYOBO", "교보생명", _kyobo_find, lambda s, item: kyobo.download(s, item.handle),
                    lookup="상품코드(dgtPdtCd)"),
    "shinhanlife": Source("shinhanlife", "SHINHANLIFE", "신한라이프", _shinhanlife_find,
                          lambda s, item: shinhanlife.download(s, item.handle), lookup="상품코드 칸(meta04)",
                          riders=_shinhanlife_riders, rider_docs=_shinhanlife_rider_docs),
    "nhlife": Source("nhlife", "NHLIFE", "NH농협생명", _nhlife_find, lambda s, item: nhlife.download(s, item.handle),
                     lookup="보험상품 메뉴의 상품코드(prodCd)"),
    "dongyang": Source("dongyang", "TONGYANG", "동양생명", _dongyang_find,
                       lambda s, item: dongyang.download(s, item.handle), lookup="상품명(코드 없음)",
                       riders=_dongyang_riders, rider_docs=_dongyang_rider_docs),
    "kblife": Source("kblife", "KBLIFE", "KB라이프생명", _kblife_find, lambda s, item: kblife.download(s, item.handle),
                     optional=("약관",), lookup="상품코드(P_CODE)"),
    "miraeasset": Source("miraeasset", "MIRAEASSET", "미래에셋생명", _miraeasset_find,
                         lambda s, item: miraeasset.download(s, item.handle), lookup="상품안내 메뉴의 상품코드(publicCd)",
                         riders=_miraeasset_riders, rider_docs=_miraeasset_rider_docs),
    "metlife": Source("metlife", "METLIFE", "메트라이프생명", _metlife_find,
                      lambda s, item: metlife.download(s, item.handle), lookup="상품 순번(insProdSeq)"),
    "heungkuklife": Source("heungkuklife", "HEUNGKUKLIFE", "흥국생명", _heungkuklife_find,
                           lambda s, item: heungkuklife.download(s, item.handle), lookup="상품코드 칸의 코드(공시상품명 필요)"),
    "hyundai": Source("hyundai", "HYUNDAI", "현대해상", _hyundai_find, _hyundai_download,
                      lookup="대표코드 repInsCd(공시상품명 필요. 목록의 상품명에서 개정 표시를 뗀 이름)"),
    "kbinsure": Source("kbinsure", "KB", "KB손해보험", _kbinsure_find, lambda s, item: kbinsure.download(s, item.handle),
                       lookup="상품코드 칸(bojongNo)",
                       riders=_kbinsure_riders, rider_docs=_kbinsure_rider_docs),
    "dbins": Source("dbins", "DB", "DB손해보험", _dbins_find, lambda s, item: dbins.download(s, item.handle),
                    lookup="서류 파일 이름의 상품코드(공시상품명 필요. 개정 연월까지 적은 목록의 상품명)",
                    riders=_dbins_riders, rider_docs=_dbins_rider_docs),
    "nhfire": Source("nhfire", "NHFIRE", "NH농협손해보험", _nhfire_find, lambda s, item: nhfire.download(s, item.handle),
                     lookup="상품코드(pdtCd)"),
    "heungkukfire": Source("heungkukfire", "HEUNGKUKFIRE", "흥국화재", _heungkukfire_find,
                           lambda s, item: heungkukfire.download(s, item.handle),
                           lookup="내부 식별값(상품코드 없음. 공시상품명 필요. 종까지 적은 목록의 상품명)"),
    "lotteins": Source("lotteins", "LOTTE", "롯데손해보험", _lotteins_find, lambda s, item: lotteins.download(s, item.handle),
                       lookup="상품 순번(scode)"),
}
