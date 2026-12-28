"""초기 적재의 두 판독(교차 확인)이 낸 값을 검사하고, 견주고, sys_특약과 sys_급부 행으로 옮긴다.

초기 적재(2026-11-20 결정)는 Gemini API와 판정 모델을 쓰지 않는다. 두 판독자(sonnet, opus)가 표 읽기
(extract/tables.py)가 낸 조각의 세부보장 한 줄마다 값을 따로 내고, 코드가 둘을 견주고 원문 글자와 대조한다.
두 판독이 같고 기계 검사를 통과하면 확정이고, 다르거나 기계 검사에 걸리면 메인 세션이 원문 쪽을 보고 판정한다.

판독 단위와 번호
    세부보장 한 줄. 번호는 조각 파일의 조각 순번(3자리, 1부터)과 세부보장 순번이다: "R012-3".
    scripts/compare_table_rules.py, table_rules.Outcome.numbers와 같은 번호다.
    판독자는 이름을 고치거나 새로 짓지 않는다. 특약ID와 급부ID는 조각에 적힌 이름으로 만든다.

판독 값(FORMAT "판독값/1")의 칸. 설명은 docs/backfill_reader_guide.md
    번호, 쪽               세부보장 번호와 값을 읽은 PDF 쪽
    꼴                     가입금액비율 | 금액 | 행없음 | 모름
    행없음사유             꼴이 행없음일 때 NO_ROW_KINDS 가운데 하나
    대상                   한 조각 안에 이름이 같은 세부보장이 여럿일 때만: 그 줄의 지급사유에 적힌 대상 낱말(30자 이하).
                           급부명은 table_rules.Reading.label처럼 "세부보장명(대상)"이 된다
    지급률                 가입금액비율: 감액이 끝난 뒤 가입금액의 몇 %인가(숫자)
    기준가입금액만원, 지급액만원   금액: 표에 적힌 기준 가입금액과 지급액(만 원)
    지급률곱               가입금액에 (장해)지급률을 곱해 지급하는가
    지급단위               "" | 1일당 | 1회당 | 1사고당
    감액                   [{기간, 단위(일|개월|년), 값, 값기준(가입금액|보험금|만원)}] 많아야 둘
    감액대상               감액이 일부 경우에만 걸리면 그 경우를 가리키는 낱말. 모두에 걸리면 ""
    감액예외               [{대상, 자리(지급사유|지급금액|주석)}] 감액하지 않는 경우
    면책일수, 보장개시일   보장개시일까지의 날수와 그 보장개시일 이름. 계약일부터 보장하면 0과 ""
    한도                   [{앞말, 수, 단위(회|일)}] 지급 횟수나 일수 한도
    주의                   NOTICE_KINDS. 행은 만들지만 스키마가 담지 못하는 정보
    모름                   [{칸, 이유}] 읽지 못한 칸
    지급단위근거           {문서(상품요약서|사업방법서|약관), 쪽}. 판정값에만 쓴다. 그 줄의 칸에 지급단위 구절이 없고 같은
                           상품의 다른 문서 쪽(약관의 그 특약 조항 따위)에 있을 때, 코드가 그 쪽의 글자에서 구절을 찾는다
    행없음 판독도 면책일수, 보장개시일, 한도, 감액(감액대상, 감액예외 포함)을 채우고 비교한다. 행없음사유가 "그밖"이 아니면 이
    값으로 금액 없는 급부 행(지급기준구분 차등지급, 실손보상, 분할지급, 현물급부)을 만들고, "그밖"이면 행은 만들지 않고 정보만
    남긴다. 감액은 2026-12-14 부터 금액 행과 같은 규칙으로 채운다(그 전에는 행없음 판독의 감액을 지웠다). 다만 감액 때문에 행을
    빼지는 않는다: 두 판독의 감액이 다르거나, 숫자 검사에 걸리거나, 값기준이 가입금액이나 만원이라 비율을 계산할 수 없으면 그 행의
    감액만 비운다(no_row_cut).

원문 구절이 들어가는 시트 열(지급횟수제한, 감액예외)은 판독 값이 아니라 조각 글자에서 코드가 잘라 쓴다.
판독 값은 앞말, 횟수, 단위, 낱말만 주고, 코드는 그 구조에 맞는 구절을 그 세부보장의 글자(지급사유, 지급금액,
보장명)와 그 특약의 주석에서 찾는다. 찾지 못하면 기계 검사에 걸린다.

쓰는 법
    pieces = load_pieces(json.load(...))             # 조각 파일(급부표조각/1)이나 묶음 파일(판독묶음/1)
    a, errs = parse_readings(json.load(...))         # 판독 파일 하나
    states = compare(a, b)                           # 번호 → {칸: 같음 | 다름 | 한쪽모름 | 둘다모름}
    problems = machine_checks(cover, reading)        # 한 판독의 기계 검사
    built = build_rows(variant_id, pieces, finals, renewal_years={"갱신형 가나": 20})
"""
from __future__ import annotations

import os.path
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Mapping, Sequence

from .. import ids
from . import benefits as B
from . import shinhanlife as SH
from . import table_rules as T
from .tables import WAIT_CUT_WORD, NotedPage, split_renewal

FORMAT = "판독값/1"
BUNDLE_FORMAT = "판독묶음/1"
PIECES_FORMAT = "급부표조각/1"

RATIO, AMOUNT, NO_ROW, UNKNOWN = "가입금액비율", "금액", "행없음", "모름"
FORMS = (RATIO, AMOUNT, NO_ROW, UNKNOWN)
# 스키마의 급부 행(지급률 하나, 감액 둘, 면책 하나)으로 담을 수 없는 꼴. "그밖"을 뺀 사유는 금액 없는 급부 행
# (NO_AMOUNT_BASIS의 지급기준구분, 두 금액과 감액은 비움)이 되고, "그밖"은 행을 만들지 않고 사유를 남긴다
NO_ROW_KINDS = (
    "가입금액구간별금액표",   # 칸 안의 표가 가입금액 구간마다 다른 금액을 적는다(항목 행과 구간 열이 겹친 표도)
    "항목별금액표",           # 치료 항목마다 금액이나 지급률이 다르다(통합치료비, 통합일당)
    "회차별지급률",           # 1회차 100%, 2회차 125% …
    "경과기간별지급률",       # 진단 후 경과 연도별, 계약일부터 경과시점별(1년 전과 후 열)로 달라지는 지급률
    "단위당단가",             # 흉터 1cm당 금액처럼 길이, 면적 같은 단위마다 금액이 붙는다
    "조문별한도",             # 벌금처럼 법 조문이나 위반 종류마다 한도 금액이 다르다
    "등급별지급률",           # 손상중증도점수, 부상등급, 중증도별
    "조건별지급률",           # 간병인 사용금액 7만원 미만과 이상처럼 조건마다 지급률이 다르다
    "치료차수별지급률",       # 최초 치료와 두 번째 치료부터의 지급률이 다르다
    "약물종류개수별",         # 연간 약물종류 개수에 따라 세부보장이 갈린다
    "종구분별가입금액",       # 1-7종 수술처럼 종마다 가입금액이 따로 있다
    "실제손해액",             # 실제 비용, 손해액, 합의금을 한도 안에서 지급
    "정기분할지급",           # 매월 N년간 확정지급
    "현물급부",               # 간병인 지원, 변호사 선임처럼 돈이 아닌 급부
    "그밖",
)
# 행없음사유 → sys_급부 지급기준구분(금액 하나로 담기지 않는 꼴 넷. validate.NO_AMOUNT_BASES). 2026-11-23 사용자 승인.
# 세부 사유는 값으로 쓰지 않고 작업 로그의 사유(scripts/load_reader_product.py)에 남긴다. "그밖"은 넣지 않는다
NO_AMOUNT_BASIS: dict[str, str] = {
    "가입금액구간별금액표": "차등지급",
    "항목별금액표": "차등지급",
    "회차별지급률": "차등지급",
    "경과기간별지급률": "차등지급",
    "단위당단가": "차등지급",
    "등급별지급률": "차등지급",
    "조건별지급률": "차등지급",
    "치료차수별지급률": "차등지급",
    "약물종류개수별": "차등지급",
    "종구분별가입금액": "차등지급",
    "실제손해액": "실손보상",
    "조문별한도": "실손보상",
    "정기분할지급": "분할지급",
    "현물급부": "현물급부",
}
UNITS = ("", "1일당", "1회당", "1사고당")
DOC_KINDS = ("상품요약서", "사업방법서", "약관")      # 지급단위근거의 문서
CUT_UNITS = ("일", "개월", "년")
CUT_BASES = ("가입금액", "보험금", "만원")
PLACES = ("지급사유", "지급금액", "주석")
LEADS = ("없음", "최초", "연간", "월간", "1회입원당", "1사고당", "보험기간")
LIMIT_UNITS = ("회", "일")
NOTICE_KINDS = (
    "나이별보장개시일",       # 15세 미만은 계약일부터 보장하는 것처럼 나이에 따라 보장개시일이 다르다
    "면책예외",               # 한 줄에 면책이 있는 대상과 없는 대상이 함께 나온다(상해는 면책기간이 없는 것처럼)
    "세부보장여럿묶임",       # 서로 다른 급부가 한 줄에 묶여 값이 대상별로 달라진다. 본형과 갱신형 특약 이름을 "/"로
                              # 이은 줄(값이 한 벌)은 넣지 않는다
    "현물선택",               # 돈 대신 현물(간병인 지원)을 고를 수 있다
    "지급기간중감액",         # 감액이 보험금 지급기간 동안 걸린다
    "그밖",
)
# 두 판독이 같아도 자동 확정하지 않는 주의와 행없음사유. 묶인 세부보장은 삼성화재 규칙(table_rules.D_BUNDLE)도 검토로 둔다
REVIEW_NOTICES = ("세부보장여럿묶임", "그밖")


def needs_review(v: Mapping[str, Any] | None) -> bool:
    return bool(v) and (any(n in REVIEW_NOTICES for n in v.get("주의") or []) or v.get("행없음사유") == "그밖")


FIELDS = ("꼴", "행없음사유", "대상", "지급률", "기준가입금액만원", "지급액만원", "지급률곱", "지급단위", "감액",
          "감액대상", "감액예외", "면책일수", "보장개시일", "한도", "주의")
_KEYS = set(FIELDS) | {"번호", "쪽", "모름", "면책근거쪽", "지급단위근거"}
_NUMBER = re.compile(r"^R\d{3}-\d+$")
_SHORT = 30                 # 낱말 칸의 길이 한도. 원문 문장을 옮겨 적지 못하게 한다
_REASON = 80                # 모름 이유의 길이 한도

SAME, DIFF, ONE_UNKNOWN, BOTH_UNKNOWN = "같음", "다름", "한쪽모름", "둘다모름"
CONFIRMED, NEEDS_JUDGE = "확정", "판정필요"


def number(piece_index: int, cover_index: int) -> str:
    return f"R{piece_index:03d}-{cover_index}"


# ---------------------------------------------------------------------------
# 조각과 묶음 읽기
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CoverView:
    number: str
    name: str
    reason: str
    amount: str
    page: int
    only: str = ""


@dataclass(frozen=True)
class PieceView:
    index: int                      # 조각 파일의 순번(1부터)
    title: str
    names: tuple[str, ...]          # 특약명들. 비어 있으면 title 하나
    label: str                      # 구분(기본계약, 선택계약)
    segment: str                    # 형. 형 구간이 없는 문서는 ""
    first_page: int
    last_page: int
    covers: tuple[CoverView, ...]
    notes: tuple[str, ...] = ()     # 그 특약에 걸린 주석의 글
    only: str = ""                  # 조각(특약)의 적용범위. 생명보험사 요약서의 특약명 끝 종 표시("1,2,3종")
    main: bool | None = None        # 조각 파일의 "주계약" 표시. 묶음 파일과 표시가 없는 회사(삼성화재)는 None. 지문에 넣지 않는다
    guide_days: int = 0             # 요약서가 아닌 문서의 특약별 안내에 적힌 면책 날수(wait_guide.attach). 없으면 0. 지문에 넣지 않는다
    # 이름 칸과 내용 칸 둘뿐인 표의 추출 단위(tables.Layout.content_heads. DB손해보험. for_layout이 켠다). 지급사유 글에 금액, 감액, 한도가 함께
    # 있어 면책 날수를 좁게 읽고(wait_days_in), 이름의 지급 조건 괄호를 문장으로 보지 않는다(name_problem). 지문에 넣지 않는다
    content: bool = False
    # 아래 둘은 NH농협생명 형식에서만 채운다(nhlife.py). None이면 이 값이 생기기 전과 같게 다룬다. 지문에 넣지 않는다
    renewal: bool | None = None     # 이름만으로 갱신형인지 알 수 없는 특약의 갱신 여부(nhlife.with_renewal). None이면 이름으로 정한다
    starts: tuple[tuple[str, int], ...] | None = None      # 풀이 문단이 정한 보장개시일 이름과 날수(nhlife.with_starts)
    # 아래 셋은 동양생명 형식에서만 채운다(dongyang.attach). note_cuts가 None이면 이 값이 생기기 전과 같게 다룬다. 지문에 넣지 않는다
    item_starts: tuple[tuple[str, str, int], ...] = ()     # 치료항목 표의 (세부보장 번호, 보장개시일 이름, 날수). 그 줄의 글자에는 이름이 없다
    mixed: tuple[str, ...] = ()     # 면책이 걸리는 대상과 계약일부터 보장하는 대상이 함께 있는 세부보장 번호
    note_cuts: tuple[tuple[int, str, float], ...] | None = None    # 풀이 문단에만 있는 감액(기간, 단위, 받는 비율 %)
    # 메트라이프생명 형식에서만 채운다(metlife.with_rules가 붙이는 metlife.HouseRules). None이면 기계 검사가 이 값이 생기기 전과 같다. 지문에 넣지 않는다
    # 흥국생명 형식도 같은 자리에 heungkuklife.HeungkukRules를 붙인다. base_ok는 흥국생명에만 있다
    # 흥국화재 형식은 heungkukfire.with_rules가 heungkukfire.HouseRules를 붙인다
    # 롯데손해보험 형식은 lotteins.with_rules가 lotteins.LotteRules를 붙인다
    # 한화손해보험 형식은 hanwhafire.with_rules가 hanwhafire.HouseRules를 붙인다
    house: Any = None
    # 미래에셋생명 형식에서만 켠다(miraeasset.attach). 재해가 원인이면 감액 없이 가입금액의 100%를 준다는 풀이 문장과, 감액이 일부 경우에만
    # 걸린다는 지급금액 칸의 단서, "1회를 한도로"로 적은 한도를 읽고, 대상 뒤의 제외 단서를 낱말 단위로 보고, 두 대상을 함께 적은
    # 지급사유에서 그 행의 대상 쪽만 면책 대조에 쓴다(own_subject). 지문에 넣지 않는다
    accident_full: bool = False
    shinhan: bool = False           # 신한라이프 형식의 추출 단위인가(nhlife.with_starts가 켠다). 기계 검사가 그 회사의 표기를 읽는다(shinhanlife.py)

    @property
    def number(self) -> str:
        return f"R{self.index:03d}"


def note_owners(piece: Mapping[str, Any], notes: Sequence[Mapping[str, Any]]) -> list[str]:
    """조각 파일의 "주석" 가운데 이 조각에 걸린 것의 글.

    주석에는 쪽, 형, 특약 머리가 적혀 있다. 형이 같고, 특약 머리가 적혀 있으면 그 이름이 조각의 특별약관과 같은 것,
    특약 머리가 비어 있으면 그 쪽이 조각의 쪽 범위 안에 드는 것이 그 조각의 주석이다. 그렇게 걸린 주석이 없는데
    조각의 글에 "주1)", "주)" 같은 표시가 있으면, 같은 형에서 조각의 끝쪽이나 그 뒤에 나오는 첫 주석(특약 머리 없음)을
    건다. 메리츠화재 통합간편 요약서는 형 구간의 표가 끝나는 쪽에 그 구간의 주석을 모아 적는다(예: 120쪽 표의 "주1)"을
    138쪽 주석이 푼다).
    """
    same = [n for n in notes if (n.get("형") or "") == (piece.get("형") or "")]
    out = []
    for note in same:
        head = note.get("특약머리") or ""
        if head:
            if head == piece["특별약관"]:
                out.append(note["글"])
        elif int(piece["첫쪽"]) <= int(note["쪽"]) <= int(piece["끝쪽"]):
            out.append(note["글"])
    text = "\n".join((c.get("지급사유") or "") + "\n" + (c.get("지급금액") or "") for c in piece.get("세부보장") or [])
    if not out and _NOTE_MARK.search(text):
        later = sorted((n for n in same if not n.get("특약머리") and int(n["쪽"]) >= int(piece["끝쪽"])),
                       key=lambda n: int(n["쪽"]))
        if later:
            out.append(later[0]["글"])
    return out


_NOTE_MARK = re.compile(r"주\d*\)")


def load_pieces(data: Mapping[str, Any]) -> list[PieceView]:
    """조각 파일(급부표조각/1)이나 묶음 파일(판독묶음/1)을 읽는다. 번호는 원래 조각 파일의 순번을 지킨다."""
    kind = data.get("형식") if isinstance(data, Mapping) else None
    if kind == PIECES_FORMAT:
        notes = data.get("주석") or []
        out = []
        for i, p in enumerate(data["조각"], 1):
            covers = tuple(CoverView(number(i, j), c["보장명"], c["지급사유"] or "", c["지급금액"] or "", int(c["쪽"]),
                                     c.get("적용범위") or "") for j, c in enumerate(p["세부보장"], 1))
            out.append(PieceView(i, p["특별약관"], tuple(p.get("특약명들") or ()), p.get("구분") or "", p.get("형") or "",
                                 int(p["첫쪽"]), int(p["끝쪽"]), covers, tuple(note_owners(p, notes)),
                                 p.get("적용범위") or "", p.get("주계약")))
        return out
    if kind == BUNDLE_FORMAT:
        out = []
        for p in data["조각"]:
            index = int(p["조각번호"][1:])
            covers = tuple(CoverView(c["번호"], c["세부보장명"], c["지급사유"] or "", c["지급금액"] or "", int(c["쪽"]),
                                     c.get("적용범위") or "") for c in p["세부보장"])
            out.append(PieceView(index, p["특약명"], tuple(p.get("특약명들") or ()), p.get("구분") or "", p.get("형") or "",
                                 int(p["쪽"][0]), int(p["쪽"][1]), covers, tuple(p.get("주석") or ()),
                                 p.get("적용범위") or ""))
        return out
    raise ValueError("조각 파일이나 묶음 파일이 아닙니다")


def covers_by_number(pieces: Iterable[PieceView]) -> dict[str, tuple[PieceView, CoverView]]:
    return {c.number: (p, c) for p in pieces for c in p.covers}


FINGERPRINT_LENGTH = 12


def cover_fingerprint(piece: PieceView, cover: CoverView) -> str:
    """세부보장 한 줄의 조각 지문. 판독자가 읽은 조각과 다시 읽은 조각이 같은지 확인하는 짧은 해시다.

    그 줄의 글자(세부보장명, 지급사유, 지급금액, 쪽, 적용범위)와 그 조각의 머리(특약명, 특약명들, 구분, 형)와 그 조각에
    걸린 주석을 빈칸을 떼고 이어 해시한다. 원문 글자는 남기지 않는다. 조각 파일(급부표조각/1)로 읽은 조각에서 만든다.
    묶음 파일에는 구분이 없어 같은 값이 나오지 않는다. 특약명들은 둘 이상일 때만 넣는다(하나뿐이면 특약명과 같다).
    조각의 적용범위(생명보험사 요약서의 특약명 끝 종 표시)는 있을 때만 넣는다. 그래서 적용범위가 없는 회사(메리츠화재)의
    지문은 이 칸이 생기기 전과 같다.
    """
    names = piece.names if len(piece.names) > 1 else ()
    parts = (piece.title, "/".join(names), piece.label, piece.segment, cover.name, cover.reason, cover.amount,
             str(cover.page), cover.only, "\n".join(piece.notes)) + ((piece.only,) if piece.only else ())
    return ids.short_hash(*(_squash(p) for p in parts), length=FINGERPRINT_LENGTH)


def content_fingerprint(cover: CoverView) -> str:
    """세부보장 한 줄의 내용 지문. 세부보장명, 지급사유, 지급금액만 빈칸을 떼고 해시한다(원문 글자는 남기지 않는다).

    cover_fingerprint와 달리 쪽과 형 이름을 넣지 않아, 개정 때 쪽만 옮겨도 같다. 금액 없는 급부(지급기준구분이 차등지급
    따위)는 개정 전후에 값이 같아 보여도 지급률 표가 바뀌었을 수 있어, 그 확인에 쓰려고 작업 로그의 사유에 남긴다.
    """
    return ids.short_hash(*(_squash(p) for p in (cover.name, cover.reason, cover.amount)), length=FINGERPRINT_LENGTH)


# ---------------------------------------------------------------------------
# 판독 값의 꼴 검사
# ---------------------------------------------------------------------------

DEFAULTS: dict[str, Any] = {
    "행없음사유": "", "대상": "", "지급률": None, "기준가입금액만원": None, "지급액만원": None, "지급률곱": False, "지급단위": "",
    "감액": [], "감액대상": "", "감액예외": [], "면책일수": 0, "보장개시일": "", "면책근거쪽": None, "한도": [],
    "주의": [], "모름": [],
}


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def check_format(item: Any) -> list[str]:
    """판독 값 한 줄의 꼴 문제. 비어 있으면 통과."""
    if not isinstance(item, Mapping):
        return ["줄이 객체가 아님"]
    out: list[str] = []
    for extra in sorted(set(item) - _KEYS):
        out.append(f"정의되지 않은 칸: {extra}")
    if not isinstance(item.get("번호"), str) or not _NUMBER.match(item["번호"]):
        out.append("번호가 R000-0 꼴이 아님")
    if not _int(item.get("쪽")):
        out.append("쪽이 정수가 아님")
    v = {**DEFAULTS, **item}
    form = v.get("꼴")
    if form not in FORMS:
        out.append(f"꼴이 허용값이 아님: {form!r}")
    if form == NO_ROW and v["행없음사유"] not in NO_ROW_KINDS:
        out.append(f"행없음사유가 허용값이 아님: {v['행없음사유']!r}")
    if form != NO_ROW and v["행없음사유"]:
        out.append("행없음이 아닌데 행없음사유가 있음")
    if not isinstance(v["대상"], str) or len(v["대상"]) > _SHORT:
        out.append(f"대상이 {_SHORT}자 이하의 글이 아님")
    unknown = _unknown_fields(v)
    if form == RATIO and "지급률" not in unknown and not (_num(v["지급률"]) and v["지급률"] > 0):
        out.append("가입금액비율인데 지급률이 양수가 아님")
    if form == AMOUNT:
        for name in ("기준가입금액만원", "지급액만원"):
            if name not in unknown and not (_num(v[name]) and v[name] > 0):
                out.append(f"금액인데 {name}이 양수가 아님")
    for name in ("지급률", "기준가입금액만원", "지급액만원"):
        if v[name] is not None and not _num(v[name]):
            out.append(f"{name}이 숫자가 아님")
    if not isinstance(v["지급률곱"], bool):
        out.append("지급률곱이 참거짓이 아님")
    if v["지급단위"] not in UNITS:
        out.append(f"지급단위가 허용값이 아님: {v['지급단위']!r}")
    cuts = v["감액"]
    if not isinstance(cuts, list) or len(cuts) > 2:
        out.append("감액이 둘 이하의 목록이 아님")
    else:
        for c in cuts:
            if not isinstance(c, Mapping) or set(c) - {"기간", "단위", "값", "값기준"}:
                out.append("감액 항목의 칸이 다름")
                continue
            if not (_int(c.get("기간")) and c["기간"] > 0) or c.get("단위") not in CUT_UNITS:
                out.append("감액 기간이 양의 정수와 일, 개월, 년이 아님")
            if not (_num(c.get("값")) and c["값"] > 0) or c.get("값기준") not in CUT_BASES:
                out.append("감액 값이 양수와 가입금액, 보험금, 만원이 아님")
            elif form == RATIO and c["값기준"] == "만원":
                out.append("가입금액비율인데 감액 값기준이 만원")
            elif form == AMOUNT and c["값기준"] == "가입금액":
                out.append("금액인데 감액 값기준이 가입금액")
    if not isinstance(v["감액대상"], str) or len(v["감액대상"]) > _SHORT:
        out.append(f"감액대상이 {_SHORT}자 이하의 글이 아님")
    excepts = v["감액예외"]
    if not isinstance(excepts, list):
        out.append("감액예외가 목록이 아님")
    else:
        for e in excepts:
            if not isinstance(e, Mapping) or set(e) - {"대상", "자리"} or not isinstance(e.get("대상"), str) \
                    or not e["대상"].strip() or len(e["대상"]) > _SHORT or e.get("자리") not in PLACES:
                out.append("감액예외 항목이 {대상(짧은 낱말), 자리(지급사유, 지급금액, 주석)}가 아님")
    if not (_int(v["면책일수"]) and v["면책일수"] >= 0):
        out.append("면책일수가 0 이상의 정수가 아님")
    if not isinstance(v["보장개시일"], str) or len(v["보장개시일"]) > _SHORT:
        out.append("보장개시일이 짧은 글이 아님")
    elif _int(v["면책일수"]) and v["면책일수"] > 0 and not v["보장개시일"].strip() and "면책일수" not in unknown:
        out.append("면책일수가 있는데 보장개시일 이름이 비어 있음")
    if v["면책근거쪽"] is not None and not _int(v["면책근거쪽"]):
        out.append("면책근거쪽이 정수가 아님")
    basis = item.get("지급단위근거")
    if basis is not None and not (isinstance(basis, Mapping) and set(basis) == {"문서", "쪽"}
                                  and basis["문서"] in DOC_KINDS and _int(basis["쪽"]) and basis["쪽"] > 0):
        out.append("지급단위근거가 {문서(상품요약서, 사업방법서, 약관), 쪽(양의 정수)}가 아님")
    limits = v["한도"]
    if not isinstance(limits, list):
        out.append("한도가 목록이 아님")
    else:
        for x in limits:
            if not isinstance(x, Mapping) or set(x) - {"앞말", "수", "단위"} or x.get("앞말") not in LEADS \
                    or not (_int(x.get("수")) and x["수"] > 0) or x.get("단위") not in LIMIT_UNITS:
                out.append("한도 항목이 {앞말, 수(양의 정수), 단위(회, 일)}가 아님")
    notices = v["주의"]
    if not isinstance(notices, list) or any(n not in NOTICE_KINDS for n in notices):
        out.append("주의에 허용값이 아닌 것이 있음")
    blanks = v["모름"]
    if not isinstance(blanks, list):
        out.append("모름이 목록이 아님")
    else:
        for b in blanks:
            if not isinstance(b, Mapping) or b.get("칸") not in FIELDS or not isinstance(b.get("이유"), str) \
                    or not b["이유"].strip() or len(b["이유"]) > _REASON:
                out.append(f"모름 항목이 {{칸, 이유({_REASON}자 이하)}}가 아님")
    if form == UNKNOWN and not blanks:
        out.append("꼴이 모름인데 모름 이유가 없음")
    return out


def _unknown_fields(v: Mapping[str, Any]) -> set[str]:
    if v.get("꼴") == UNKNOWN:
        return set(FIELDS)
    return {b.get("칸") for b in (v.get("모름") or []) if isinstance(b, Mapping)}


def parse_readings(data: Any) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """판독 파일 하나를 {번호: 판독 값}으로 읽는다. 꼴이 틀린 줄은 빼고 문제로 돌려준다."""
    if not isinstance(data, Mapping) or data.get("형식") != FORMAT or not isinstance(data.get("값"), list):
        return {}, [f"판독 파일의 형식이 {FORMAT}이 아니거나 값 목록이 없음"]
    out: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for item in data["값"]:
        errs = check_format(item)
        key = item.get("번호") if isinstance(item, Mapping) else None
        if errs:
            problems.append(f"{key}: {'; '.join(errs)}")
            continue
        if key in out:
            problems.append(f"{key}: 번호가 두 번 나옴")
            continue
        out[key] = {**DEFAULTS, **item}
    return out, problems


# ---------------------------------------------------------------------------
# 값 맞추기와 두 판독 견주기
# ---------------------------------------------------------------------------

def _squash(text: str) -> str:
    return re.sub(r"\s", "", text or "")


def cut_steps(v: Mapping[str, Any]) -> tuple[tuple[int, float], ...] | None:
    """감액을 (개월, 그 기간에 받는 비율 0~1)로 바꾼다. 짧은 기간부터. 바꿀 수 없으면 None."""
    out = []
    for c in v.get("감액") or []:
        months, _ = T._months(int(c["기간"]), c["단위"])
        value = float(c["값"])
        if c["값기준"] == "보험금":
            rate = value / 100
        elif c["값기준"] == "가입금액":
            if not _num(v.get("지급률")) or not v["지급률"]:
                return None
            rate = value / float(v["지급률"])
        else:
            if not _num(v.get("지급액만원")) or not v["지급액만원"]:
                return None
            rate = value / float(v["지급액만원"])
        out.append((months, round(rate, 4)))
    return tuple(sorted(out))


def _word(text: str) -> str:
    return re.sub(r"[\s「」『』\"'“”‘’]", "", text or "")


_QUOTES = re.compile(r"[「」『』\"'“”‘’]")


def target_text(text: str) -> str:
    """대상 낱말을 급부명에 붙일 꼴로 다듬는다. 따옴표와 낫표를 떼고 빈칸을 하나로 줄인다."""
    return " ".join(_QUOTES.sub(" ", text or "").split())


def target_key(text: str) -> str:
    """대상을 견주는 열쇠. 급부ID를 만드는 다듬기(ids.benefit_id: 빈칸, 가운뎃점, 쉼표, 괄호, "또는", "및"을 뗀다)와 같다.

    두 판독의 대상이 이 열쇠로 같으면 같은 대상이고, 그 줄의 급부ID도 같다.
    """
    return ids._LOOSE.sub("", ids.normalize(target_text(text)))


def normalized(v: Mapping[str, Any]) -> dict[str, Any]:
    """칸마다 견줄 수 있는 값. 모름인 칸은 UNKNOWN."""
    unknown = _unknown_fields(v)
    out: dict[str, Any] = {
        "꼴": v.get("꼴"),
        "행없음사유": v.get("행없음사유") or "",
        "대상": target_key(v.get("대상") or ""),
        "지급률": float(v["지급률"]) if _num(v.get("지급률")) else None,
        "기준가입금액만원": float(v["기준가입금액만원"]) if _num(v.get("기준가입금액만원")) else None,
        "지급액만원": float(v["지급액만원"]) if _num(v.get("지급액만원")) else None,
        "지급률곱": bool(v.get("지급률곱")),
        "지급단위": v.get("지급단위") or "",
        "감액": cut_steps(v),
        "감액대상": _word(v.get("감액대상", "")),
        "감액예외": tuple(sorted({_word(e["대상"]) for e in v.get("감액예외") or []})),
        "면책일수": v.get("면책일수", 0),
        "보장개시일": _word(v.get("보장개시일", "")),
        "한도": tuple(sorted({(x["앞말"], x["수"], x["단위"]) for x in v.get("한도") or []})),
        "주의": tuple(sorted(set(v.get("주의") or []))),
    }
    for name in unknown:
        out[name] = UNKNOWN
    return out


CUT_FIELDS = ("감액", "감액대상", "감액예외")
# 2026-12-14 에 감액 세 항목을 더했다(실무자 답 "금액 없는 급부도 감액을 적는다"). 그 전에 만든 값 파일의 행없음 판독은 감액을
# 비교하지 않았으므로, 행을 만들 때 두 판독의 감액을 다시 비교한다(final_readings)
NO_ROW_FIELDS = ("꼴", "행없음사유", "면책일수", "보장개시일", "한도", *CUT_FIELDS)


def relevant(form: str) -> tuple[str, ...]:
    """꼴에 따라 비교할 항목. 행없음이면 사유와, 행을 만들지 않아도 남기는 면책일수, 보장개시일, 한도, 금액 없는 급부 행에 적는 감액을 본다."""
    if form == NO_ROW:
        return NO_ROW_FIELDS
    if form == RATIO:
        return tuple(f for f in FIELDS if f not in ("행없음사유", "기준가입금액만원", "지급액만원"))
    if form == AMOUNT:
        return tuple(f for f in FIELDS if f not in ("행없음사유", "지급률"))
    return FIELDS


def compare_one(a: Mapping[str, Any] | None, b: Mapping[str, Any] | None) -> dict[str, str]:
    """두 판독의 칸별 상태. 한쪽에 줄이 없으면 그쪽은 모든 칸이 모름이다."""
    na = normalized(a) if a else {f: UNKNOWN for f in FIELDS}
    nb = normalized(b) if b else {f: UNKNOWN for f in FIELDS}
    forms = {na["꼴"], nb["꼴"]} - {UNKNOWN}
    names = relevant(forms.pop()) if len(forms) == 1 else FIELDS
    out = {}
    for name in names:
        x, y = na[name], nb[name]
        if x == UNKNOWN and y == UNKNOWN:
            out[name] = BOTH_UNKNOWN
        elif UNKNOWN in (x, y):
            out[name] = ONE_UNKNOWN
        else:
            out[name] = SAME if x == y else DIFF
    return out


def compare(a: Mapping[str, Mapping[str, Any]], b: Mapping[str, Mapping[str, Any]],
            numbers: Iterable[str] | None = None) -> dict[str, dict[str, str]]:
    """번호 → 칸별 상태. numbers를 주면 그 번호만, 차례대로 본다."""
    keys = list(numbers) if numbers is not None else sorted(set(a) | set(b), key=_order)
    return {k: compare_one(a.get(k), b.get(k)) for k in keys}


def _order(key: str) -> tuple[int, int]:
    head, tail = key[1:].split("-")
    return int(head), int(tail)


def agreed(states: Mapping[str, str]) -> bool:
    return all(s == SAME for s in states.values())


# ---------------------------------------------------------------------------
# 원문에서 구절 잘라 쓰기
# ---------------------------------------------------------------------------

_LEAD_RE = {
    "없음": "",
    "최초": r"최초\s*",
    # "연간 1회", "연1회한", "연 1회". "연간" 없이 "연"만 쓴 꼴은 앞에 한글이 붙지 않은 자리("각각 연"은 된다)만 본다("전연"이 아니다).
    # "보험연도 기준연1회"처럼 "기준" 뒤에 빈칸 없이 붙은 "연"도 본다
    "연간": r"(?:연간|(?:(?<![가-힣])|(?<=각)|(?<=기준))연)\s*(?:최대\s*)?",
    "월간": r"월간\s*(?:최대\s*)?",
    # "1회 입원당 180일", "1회 입원당 사용일수(는) 180일"(간병인, 간호간병 입원), "1회 입원당 지급일수 180일"
    # "입원 1회당 1회 한도"처럼 "입원"을 앞에 쓴 어순도 받는다("재입원 1회당"처럼 다른 낱말의 꼬리는 받지 않는다)
    "1회입원당": r"(?:1\s*회\s*입원|(?<![가-힣])입원\s*1\s*회)\s*당\s*(?:(?:사용|입원|지급)\s*일수\s*[은는]?\s*)?",
    # "1사고당 1회", 주석의 "동일한 (재해)사고를 … 경우에도 1회에 한하여"(한 문장 안, 80자까지)
    # 주석의 "재해발생 1회당 1회의 가나보험금만"(교보생명 1001000). 앞에 "동일한 재해로 … 경우에도"가 있으면 함께 자른다
    "1사고당": r"(?:(?:1\s*)?사고\s*당\s*|동일한\s*(?:재해\s*)?사고[^\n.]{0,80}?경우에도\s*"
               r"|(?:동일한\s*재해[^\n.]{0,80}?경우에도\s*)?(?<![가-힣])재해\s*발생\s*1\s*회\s*당\s*)",
    "보험기간": r"보험기간\s*(?:중\s*)?",
}
_LIMIT_TAIL = r"(?:\s*(?:에\s*)?(?:한하여|한함|한정|한도|한))"
# "월간" 없이 "월"만 쓴 월간 한도("월 1회 한도". 우체국 치매요양간병보험). "월"은 한도가 아닌 글에도 쓰이므로 앞에 한글이나 숫자가
# 붙지 않고("개월", "매월", "익월", "3월", "3 월"이 아니다) 횟수 바로 뒤에 한도를 뜻하는 꼬리말이 있는 자리만 본다("월 1회 지급"이 아니다)
_MONTH_LEAD = r"(?<![가-힣\d])(?<!\d\s)월\s*(?:최대\s*)?"
_MONTH_TAIL = r"(?:\s*(?:에\s*)?(?:한하여|한함|한정|한도|한(?![가-힣])))"
# 앞말이 없는 한도의 꼬리말. "각각 1회의 진단에 한함"처럼 "의" 뒤 열 자 안에서 한도를 뜻하는 말이 와도 된다
# 앞말 없는 한도의 꼬리말. "1회의 … 에 한함"처럼 사이에 말이 끼면 끝이 한도를 뜻하는 낱말(한하여, 한함, 한정)이어야 한다.
# "1회의 입원을 한 경우", "1회의 보험금을 지급한 경우" 같은 문장에 걸리지 않게 한 글자 "한"은 사이에 말이 없을 때만 받는다.
# "15회 최고한도"처럼 "최고", "최대"가 붙은 한도도 받는다.
# "첫입원일부터 95일 이내에 한함"처럼 "이내에" 뒤에 한도를 뜻하는 낱말이 오는 꼴도 받는다(메리츠화재 6AFMU의 입원일당).
# "90일 이내 사망"처럼 "이내"만 있는 기간은 한도가 아니므로 받지 않는다
_BARE_TAIL = (r"(?:\s*의\s*[가-힣 ]{1,10}?\s*에\s*(?:한하여|한함|한정)"
              r"|\s*이내\s*에\s*(?:한하여|한함|한정)"
              r"|\s*(?:최고|최대)\s*한도"
              r"|\s*(?:에\s*)?(?:한하여|한함|한정|한도|한(?![가-힣])))")
# 앞말 없는 한도가 기간 뒤 괄호 안에 든 꼴: "15년(15회) 최고한도". 기간과 괄호까지 함께 자른다
_BARE_PAREN = r"(?<![\d.])\d+\s*(?:년|개월)\s*\(\s*{n}\s*{unit}\s*\)\s*(?:최고|최대)?\s*한도"
_UNIT_RE = {
    "1일당": r"(?:(?:입원|통원|사용|간병인\s*사용|간호·?\s*간병통합서비스\s*사용)\s*)?1\s*일\s*당",
    # "수술 1회당", "1회 입원당", 숫자 없는 "회당 1만원". 숫자 없는 "회"는 앞에 숫자나 한글이 붙지 않은 자리만 본다("2회당", "사회당"이 아니다)
    # "(입원 또는 통원) 치료당 1회", "입원 또는 통원당 1회"처럼 치료, 통원, 입원 한 번마다 한 번 준다는 말도 1회당이다.
    # 횟수는 1회만 받고, 뒤에 한도를 뜻하는 말(한도, 한함, 최고, 까지)이 붙으면 한도 구절이라 받지 않는다
    "1회당": r"(?:(?:수술|통원|입원)\s*)?(?:1\s*|(?<=수술|통원|입원)|(?<![\d가-힣]))회\s*(?:[가-힣]{1,8}\s*)?당"
             r"|(?<![가-힣])(?:입원\s*또는\s*통원\s*치료|입원\s*또는\s*통원|치료|통원|입원)\s*당\s*1\s*회"
             r"(?!\s*(?:에\s*)?(?:한|최고|최대|까지))",
    # "1사고당", "사고 1회당"
    "1사고당": r"1\s*사고\s*당|사고\s*1\s*회\s*당",
}
# "1일당" 대신 "(간병인 사용 1일 기준)"처럼 지급 단위를 적은 표기(우체국 간병비보험). 간병인이나 간호·간병통합서비스의 사용, 미사용
# 하루를 가리키고 "기준"에서 글이나 괄호가 끝나는 자리만 본다("입원 1일 기준 금액은 …", "사용 1일 기준 2회"가 아니다).
# _UNIT_RE의 표기가 어디에도 없을 때만 쓴다(_unit_patterns)
_UNIT_BASIS_RE = {
    "1일당": r"(?<![가-힣])(?:간병인|간호\s*[·ㆍ・]?\s*간병\s*통합\s*서비스)\s*(?:미\s*)?사용\s*1\s*일\s*기준(?=\s*(?:[)\]]|\Z))",
}
# "× 장해지급률", "× 해당 장해지급률", "× 후유장해지급률"
_TIMES_RE = re.compile(r"[×✕xX]\s*(?:해당\s*)?(?:(?:후유\s*)?장해\s*)?지급률")
# 내용 칸 하나인 표(PieceView.content. DB손해보험)의 표기. 곱하기 표시 대신 "가입금액에 후유장해지급률을 곱한 금액"이나 지급률의 범위
# "가입금액의 3% ~ 100% 지급"으로 적고, 통원 한 번마다 주는 금액을 "통원당 1일 1회한"으로, 수술마다 주는 금액을 "매 수술시", "매수술시마다",
# "(매회지급)"으로 적는다. 사고 한 번에 한 번 준다는 말과 하루마다 준다는 말이 이름에만 있는 줄("(동일사고당 1회지급)", "…입원일당(…)")이 있다
_CONTENT_TIMES_RE = re.compile(r"가입금액에\s*((?:후유\s*)?장해\s*지급률)을?\s*곱한\s*금액|(가입금액의\s*\d+\s*%\s*[~∼-]\s*100\s*%)(?=\s*지급)")
_CONTENT_UNIT_RE = {"1회당": re.compile(r"통원\s*당\s*1\s*일\s*1\s*회|매\s*수술\s*시(?:\s*마다)?|매회\s*지급"),
                    "1사고당": re.compile(r"동일\s*사고\s*당\s*1\s*회\s*지급"), "1일당": re.compile(r"입원\s*일당(?=\s*\()")}


def _texts(cover: CoverView, piece: PieceView | None, with_name: bool = True) -> list[str]:
    out = [cover.reason, cover.amount]
    if with_name:
        out.append(cover.name)
    if piece is not None:
        out += list(piece.notes)
    return [t for t in out if t]


def _tidy(text: str) -> str:
    return " ".join(text.split())


# 한도 구절 바로 앞(빈칸만 사이에 둔 자리)에 붙은 한정어. 지급 한도를 세는 단위나 대상을 가리킨다("동일한 가나병당 1회에
# 한함"의 "동일한 가나병당"). 추출 모델은 한도를 {앞말, 수, 단위}로만 적으므로 코드가 원문에서 한도 구절과 함께 자른다.
# 보기의 이름(가나병, 다라코드 따위)은 지어낸 것이다.
_Q_START = r"(?<![가-힣A-Za-z0-9])"                       # 낱말 첫머리(앞 글자가 낱말 글자가 아님)
_Q_NOUN = r"[가-힣A-Za-z0-9]{1,10}"
_Q_QUOTED = r"[“\"「][^”\"」\n]{1,20}[”\"」]"
_Q_NAME = rf"(?:{_Q_QUOTED}|{_Q_START}{_Q_NOUN})"          # 대상 이름 하나: 따옴표로 묶은 이름이나 낱말 하나
# "가나암 또는 다라암", "“가나질환” 및 “다라질환”". 쉼표는 따옴표로 묶은 이름 사이만 받는다("다만, “가나”"를 잡지 않게)
_Q_LIST = rf"{_Q_NAME}(?:\s*(?:및|또는)\s*{_Q_NAME}|(?<=[”\"」])\s*,\s*{_Q_QUOTED})+"
_QUALIFIER = re.compile(
    "(?:"
    # 동일한 가나병으로 인한 “다라보험금”은
    rf"{_Q_START}동일(?:한)?\s*{_Q_NOUN}\s*(?:으로|로)\s*인한\s*{_Q_NAME}\s*[은는]"
    # 동일한 가나병당, 하나의 다라코드당, 각각의 질환(2종)당, 각 세부보장당
    rf"|{_Q_START}(?:동일(?:한)?|같은|하나의|각각의|각)\s*{_Q_NOUN}(?:\([^()\n]{{1,10}}\))?\s*당"
    # 신체부위별, 치료구분별, 해당 가나구분별, 종별. "특별", "개별", "구별" 같은 낱말은 뺀다
    rf"|{_Q_START}(?:(?:해당|각)\s+)?(?!(?:특|개|구|차|분|식|판|선|감|작)별){_Q_NOUN}별"
    # (가나병 및 다라상해) 각각에 대하여
    rf"|{_Q_START}각각에\s*대(?:해|하여)"
    # 각 1회한, 각 연간 1회한
    rf"|{_Q_START}각"
    r")\s*(?:보험연도\s*기준\s*)?\Z")                         # 한정어와 한도 구절 사이에 낀 "보험연도 기준"
# 앞말 1사고당의 "사고당"이 "동일한 재해사고당"의 가운데에서 시작할 때 그 앞말
_SAME_ACCIDENT = re.compile(rf"{_Q_START}동일(?:한)?\s*(?:재해|상해)?\s*\Z")
# "각각"이 가리키는 대상 이름의 열거("“가나암” 또는 “다라암” 각각", "… 에 대해 각각")
_EACH_TARGETS = re.compile(rf"{_Q_LIST}\s*(?:에\s*대(?:해|하여)\s*)?\Z")
_QUALIFIER_MAX = 40         # 한도 구절 앞에 함께 자르는 한정어의 길이 한도(빈칸 정리 뒤 글자 수). 넘으면 붙이지 않는다
_UNIT_ANY = re.compile("|".join(f"(?:{p})" for p in (*_UNIT_RE.values(), *_UNIT_BASIS_RE.values())))
_CLOSE_QUOTES = "”\"」"


def _clause_head(text: str, at: int) -> bool:
    """at이 문장 조각의 첫머리인가: 글의 처음이거나, 바로 앞(빈칸 무시)이 여는 괄호, 줄바꿈, 쌍점, 쉼표다.
    쉼표 앞이 따옴표로 묶은 이름이면 열거의 가운데라 첫머리가 아니다."""
    before = text[:at].rstrip(" \t")
    if not before or before[-1] in "([\n:":
        return True
    return before[-1] == "," and not before[:-1].rstrip().endswith(tuple(_CLOSE_QUOTES))


def _qualifier_start(text: str, start: int) -> int:
    """text[start:]에서 시작하는 한도 구절 앞에 붙은 한정어의 시작 자리. 한정어가 없으면 start.

    한정어는 구절 바로 앞(빈칸만 사이에 둠)에 붙은 _QUALIFIER의 말이다. 한정어와 구절 사이의 "보험연도 기준"도 함께 자른다.
    구절이나 한정어가 "각각"으로 시작하면 그 앞의 대상 이름 열거(_EACH_TARGETS)도 함께 자른다. 열거는 문장 조각의
    첫머리(_clause_head)에서 시작해야 한다(열거의 가운데부터 자르지 않는다).
    지급단위 구절(1일당, 수술 1회당 따위, _UNIT_RE)이 든 말은 한정어로 보지 않는다. 지급단위 칸에 따로 담기기 때문이다.
    길이가 _QUALIFIER_MAX를 넘으면 열거를 빼고, 그래도 넘으면 붙이지 않는다.
    """
    found = _QUALIFIER.search(text, 0, start)
    if found is None and text.startswith("사고", start):
        found = _SAME_ACCIDENT.search(text, 0, start)
    at = start
    if found is not None and not _UNIT_ANY.search(text[found.start():start]):
        at = found.start()
    if text.startswith("각각", at):
        listed = _EACH_TARGETS.search(text, 0, at)
        if (listed is not None and _clause_head(text, listed.start())
                and len(_tidy(text[listed.start():start])) <= _QUALIFIER_MAX):
            return listed.start()
    return at if len(_tidy(text[at:start])) <= _QUALIFIER_MAX else start


def limit_phrase(x: Mapping[str, Any], cover: CoverView, piece: PieceView | None = None) -> str | None:
    """한도 구조({앞말, 수, 단위})에 맞는 원문 구절. 지급사유, 지급금액, 보장명, 주석의 차례로 찾는다. 없으면 None.

    앞말이 "없음"이면 뒤에 한도를 뜻하는 말(한도, 한, 에 한하여)이 붙은 자리만 본다. 그러지 않으면
    "90일이 지난 다음날" 같은 다른 숫자에 걸린다. 앞에 "각각"이 붙어 있으면 함께 자른다.
    구절 앞에 붙은 한정어("동일한 가나병당", "신체부위별", "치료구분별 각각" 따위, _qualifier_start)도 함께 자른다.
    앞말이 "월간"이면 "월간"으로 적은 구절을 먼저 찾고, 없을 때만 "월 N회 한도"로 적은 구절을 찾는다.
    """
    lead = _LEAD_RE[x["앞말"]]
    tail = _BARE_TAIL if x["앞말"] == "없음" else _LIMIT_TAIL + "?"
    patterns = [re.compile(rf"(?:각각\s*)?{lead}(?<![\d.]){x['수']}\s*{x['단위']}{tail}")]
    if x["앞말"] == "없음":
        patterns.append(re.compile(_BARE_PAREN.format(n=x["수"], unit=x["단위"])))
        if piece is not None and piece.accident_full:
            patterns.append(re.compile(rf"(?<!연간 )(?<!최초 )(?<![\d.]){x['수']}\s*{x['단위']}를 한도로(?: 함)?"))   # "동일한 가나병당 1회를 한도로 함"
    if x["앞말"] == "월간":
        patterns.append(re.compile(rf"(?:각각\s*)?{_MONTH_LEAD}(?<![\d.]){x['수']}\s*{x['단위']}{_MONTH_TAIL}"))
    if x["앞말"] == "1회입원당" and piece is not None and piece.starts is not None:
        # 입원 1회마다 간병인을 쓴 날수의 한도(NH농협생명 건강플러스 상품요약서 PDF 90쪽). 먼저 찾지 않으면 풀이 문단의 문장을 "한도" 없이 중간까지만 자른다
        patterns.insert(0, re.compile(rf"1\s*회\s*입원당\s*간병인\s*사용\s*일수\s*(?<![\d.]){x['수']}\s*{x['단위']}{_LIMIT_TAIL}"))
    if piece is not None and piece.house is not None:
        patterns += piece.house.limit_patterns(x)
    if piece is not None and hasattr(piece.house, "limit_first"):
        patterns[:0] = piece.house.limit_first(x)           # 흥국화재: 한도 앞에 붙은 "하나의 「…」당"을 함께 자른다(heungkukfire.py)
    for pattern in patterns:
        for text in _texts(cover, piece):
            m = pattern.search(text)
            if m:
                end = m.end()
                if piece is not None and piece.starts is not None and text[m.start():end].endswith("한") and text.startswith("하며", end):
                    end += len("하며")          # "최초 1회에 한하며, …"(NH농협생명)
                if piece is not None and piece.accident_full and text[m.start():end].endswith("한") and text.startswith("해서", end):
                    end += len("해서")          # "최초 1회에 한해서 지급"(미래에셋생명)
                return _tidy(text[_qualifier_start(text, m.start()):end])
    return None


def _unit_patterns(unit: str) -> list[re.Pattern[str]]:
    """지급단위 구절을 찾는 정규식을 찾는 순서대로. 앞의 정규식으로 어디에서도 찾지 못했을 때만 다음 것을 쓴다."""
    return [re.compile(p[unit]) for p in (_UNIT_RE, _UNIT_BASIS_RE) if unit in p]


def unit_phrase(unit: str, cover: CoverView, piece: PieceView | None = None) -> str | None:
    """지급단위(1일당 따위)의 원문 구절. 지급금액, 지급사유, 세부보장명의 차례로 찾는다.

    세부보장명에만 단위가 적힌 줄이 있다("… 중증외상치료(권역외상센터) (사고 1회당)").
    piece가 내용 칸 하나인 표의 추출 단위면 그 회사의 표기(_CONTENT_UNIT_RE)도 본다.
    """
    if not unit:
        return ""
    more = [_CONTENT_UNIT_RE[unit]] if piece is not None and piece.content and unit in _CONTENT_UNIT_RE else []
    if piece is not None and hasattr(piece.house, "unit_patterns"):
        more = more + piece.house.unit_patterns(unit)       # 흥국화재의 표기(heungkukfire.py)
    for pattern in _unit_patterns(unit) + more:
        for text in (cover.amount, cover.reason, cover.name):
            m = pattern.search(text or "")
            if m:
                return _tidy(m.group(0))
    return None


_TITLE_TAG = re.compile(r"^\([가-힣]{1,4}\)")          # "(간편)" 같은 이름 앞 꼬리표
_TITLE_TAIL = re.compile(r"(?:특별약관|특약)$")


def _title_key(name: str) -> str:
    """특약 이름에서 조항 제목과 견줄 열쇠: 빈칸을 떼고, 앞의 "(간편)" 같은 꼬리표와 끝의 "특약", "특별약관"을 뗀다."""
    return _TITLE_TAIL.sub("", _TITLE_TAG.sub("", _squash(name)))


def unit_on_page(unit: str, names: Sequence[str], page_text: str) -> str | None:
    """다른 문서 쪽(약관의 특약 조항 따위)에서 그 특약의 지급단위 구절. 없으면 None.

    그 쪽에서 특약 이름(names 가운데 하나, _title_key)에 "특약"이나 "특별약관"이 붙은 조항 제목이 줄 첫머리에 나오고,
    그 제목 뒤에 지급단위 구절(_UNIT_RE)이 있어야 한다. 줄 가운데의 이름("상급종합병원입원(…)" 속의 "입원(…)" 따위)이나
    제목 앞의 구절(앞 특약 조항의 표)은 세지 않는다.
    """
    if not unit:
        return ""
    text = page_text or ""
    flat, pos = _flat_map(text)
    pattern = re.compile(_UNIT_RE[unit])
    for name in names:
        key = _title_key(name)
        if len(key) < 4:
            continue
        for m in re.finditer(re.escape(key) + r"(?:특별약관|특약)", flat):
            if text[:pos[m.start()]].rsplit("\n", 1)[-1].strip():
                continue                                    # 줄 첫머리가 아니면 조항 제목이 아니다
            found = pattern.search(text, pos[m.end() - 1] + 1)
            if found:
                return _tidy(found.group(0))
    return None


_EITHER_STAY = re.compile(r"(?<![가-힣])입원\s*또는\s*통원\s*1\s*회\s*당")
# 입원 한 번이나 통원 한 번에 수술 한 번만 준다는 말(동양생명 1-7종 수술). "입원당 1회"만 자르면 통원이 빠진다. note_cuts가 있는 추출 단위만 본다
_STAY_AND_VISIT = re.compile(r"「?1\s*회의\s*입원당\s*1\s*회의\s*수술」?\s*또는\s*「?1\s*회의\s*통원\s*(?:\([^()\n]*\)\s*)?당\s*1\s*회의\s*수술」?\s*에\s*한함")


def unit_basis(v: Mapping[str, Any], cover: CoverView, piece: PieceView | None,
               docs: Mapping[str, Mapping[int, str]] | None = None) -> str | None:
    """지급단위의 원문 구절. 그 줄의 칸(unit_phrase)에 없으면 지급단위근거(문서와 쪽)의 글자에서 찾는다(unit_on_page).

    docs: {문서: {쪽: 글자}}. 문서는 DOC_KINDS. 그 쪽의 글자가 없으면 None.
    """
    unit = v.get("지급단위", "")
    found = unit_phrase(unit, cover, piece)
    if found and piece is not None and piece.starts is not None:
        # "입원 또는 통원 1회당"(NH농협생명)에서 뒷말만 자르지 않는다
        both = [m for m in (_EITHER_STAY.search(t or "") for t in (cover.amount, cover.reason)) if m]
        if both and _tidy(both[0].group(0)).endswith(found):
            return _tidy(both[0].group(0))
    if unit == "1회당" and piece is not None and piece.note_cuts is not None and (stay := _STAY_AND_VISIT.search(cover.reason or "")):
        return _tidy(stay.group(0))
    basis = v.get("지급단위근거")
    if found is not None or not basis:
        return found
    page = ((docs or {}).get(basis["문서"]) or {}).get(basis["쪽"])
    if page is None:
        return None
    names = [cover.name] + ([piece.title, *piece.names] if piece is not None else [])
    return unit_on_page(unit, [n for n in names if n], page)


def _with_summary(pages: Mapping[int, str] | None,
                  docs: Mapping[str, Mapping[int, str]] | None) -> Mapping[str, Mapping[int, str]] | None:
    """문서별 쪽 글자에 요약서 쪽 글자(pages)를 더한다."""
    if not pages:
        return docs
    return {"상품요약서": pages, **(docs or {})}


def times_phrase(cover: CoverView, piece: PieceView | None = None) -> str | None:
    """가입금액에 곱하는 지급률의 원문 구절. 곱하기 표시는 ×로 맞춘다(기존 행과 같게). 내용 칸 하나인 표는 _CONTENT_TIMES_RE의 표기도 본다."""
    for text in (cover.amount, cover.reason):
        m = _TIMES_RE.search(text or "")
        if m:
            return "× " + _tidy(m.group(0)[1:])
    if piece is not None and hasattr(piece.house, "times"):         # 롯데손해보험(lotteins.LotteRules)
        return piece.house.times(cover)
    if piece is not None and piece.content:
        m = _CONTENT_TIMES_RE.search(cover.reason or "")
        if m:
            return "× " + _tidy(m.group(1)) if m.group(1) else _tidy(m.group(2))
    return None


_CLAUSE_CUT = re.compile(r"\n|※|(?:,\s*)?단\s*,")
# 풀이 문단이 감액과 갱신계약의 예외를 한 항목에 "다만,"으로 이어 적는 형식(PieceView.starts가 있는 추출 단위)은
# "다만,"에서도 가른다. 가르지 않으면 이름이 비슷한 다른 급부의 항목이 통째로 옮겨 온다
_CLAUSE_CUT_BUT = re.compile(_CLAUSE_CUT.pattern + r"|다만\s*,")
# 풀이 한 항목에 용어의 뜻과 재해 예외를 이어 적는 형식(PieceView.accident_full. 미래에셋생명)은 항목 번호, 문장 끝, "…을 말하며,"에서도 가른다
_CLAUSE_CUT_ITEM = re.compile(r"(?m)^\s*(?:\((?:주)\)|㈜)?\s*\d+\.\s|(?<=다)\.\s|말하며\s*,|" + _CLAUSE_CUT_BUT.pattern)
_LINE_CUT = re.compile(r"\n|※")
_DAN_CUT = re.compile(r"(?:,\s*)?단\s*,")


def _clean_clause(piece: str) -> str:
    piece = re.sub(r"^\s*주\d*\)\s*", "", piece).strip(" ,.")
    # 짝이 맞지 않는 바깥 괄호를 뗀다
    while piece.endswith(")") and piece.count(")") > piece.count("("):
        piece = piece[:-1].rstrip()
    while piece.startswith("(") and piece.count("(") > piece.count(")"):
        piece = piece[1:].lstrip()
    return piece


def _parts(text: str) -> list[str]:
    """글 전체와 괄호 안의 글들."""
    return [text] + [text[a + 1:b - 1] for a, b in T._groups(text)]


def _clauses(text: str, cut: re.Pattern = _CLAUSE_CUT) -> list[str]:
    """글을 문장 조각으로 나눈다. 줄, "※", "단,"에서 가르고, 괄호 안의 글도 따로 한 조각으로 본다."""
    out = []
    for part in _parts(text):
        for piece in cut.split(part):
            piece = _clean_clause(piece)
            if piece:
                out.append(piece)
    return out


def _dan_pairs(text: str) -> list[tuple[str, str]]:
    """"단,"으로 이어진 단서 문장과 그 바로 앞 문장을 이은 글. (이은 글, 단서 문장)의 목록.

    "첫해 50% 감액 지급. 단, 재해가 원인이면 100% 지급"처럼 단서 문장에는 감액이라는 말이 없고 앞 문장에만 있는 형식을
    읽으려는 것이다. 줄바꿈과 "※"는 넘지 않는다(_clauses와 같은 자리에서 가른다).
    """
    out = []
    for part in _parts(text):
        for line in _LINE_CUT.split(part):
            cuts = list(_DAN_CUT.finditer(line))
            bounds = [0] + [m.end() for m in cuts]
            for i, m in enumerate(cuts):
                end = cuts[i + 1].start() if i + 1 < len(cuts) else len(line)
                joined = _clean_clause(line[bounds[i]:end])
                tail = _clean_clause(line[m.end():end])
                if joined and tail:
                    out.append((joined, tail))
    return out


def clause_with(word: str, places: Sequence[str], cover: CoverView, piece: PieceView | None,
                needs: re.Pattern) -> str | None:
    """word(빈칸 무시)와 needs가 함께 든 가장 짧은 문장 조각. places는 찾을 자리(지급사유, 지급금액, 주석).

    그런 문장이 없으면, word가 든 "단," 단서 문장과 그 바로 앞 문장을 이은 글에 needs가 있을 때 그 글을 쓴다(_dan_pairs).
    내용 칸 하나인 표(PieceView.content)는 대상과 비율이 한 줄의 앞뒤에 나뉘어 있으므로("● 5종 : … 지급(단, … 10% 지급)") 그래도 없으면 줄 전체를 본다.
    그 표에서 고른 조각이 "대상 - 100% 지급(단, 기간별 비율)"의 "(단," 앞에서 잘려 여는 괄호가 닫히지 않았을 때도 그 조각이 든 줄 전체를 쓴다.
    """
    texts = {"지급사유": [cover.reason], "지급금액": [cover.amount], "주석": list(piece.notes) if piece else []}
    key = _word(word)
    if not key:
        return None
    cut = _CLAUSE_CUT_BUT if piece is not None and piece.starts is not None else _CLAUSE_CUT
    if piece is not None and piece.accident_full:
        cut = _CLAUSE_CUT_ITEM
    found = [c for place in places for text in texts[place] for c in _clauses(text, cut)
             if key in _word(c) and needs.search(_squash(c))]
    if not found:
        found = [joined for place in places for text in texts[place] for joined, tail in _dan_pairs(text)
                 if key in _word(tail) and needs.search(_squash(joined))]
    best = min(found, key=len) if found else None
    if piece is not None and piece.content and (best is None or best.count("(") > best.count(")")):
        lines = [_clean_clause(line.lstrip(" ●▶")) for place in places for text in texts[place] for line in text.split("\n")
                 if key in _word(line) and needs.search(_squash(line)) and (best is None or best in line)]
        best = min(lines, key=len) if lines else best
    return _tidy(best) if best else None


# 감액하지 않는다는 문장의 표시(빈칸을 뗀 글에서). "감액", "삭감", "면책"이나, 감액 기간에도 "1년 초과시에 지급하는 보험금과
# 동일한 보험금을 지급"처럼 감액 없는 금액을 준다는 말
_EXCEPT_NEED = re.compile(r"감액|삭감|면책|동일한보험금을?지급")
_TARGET_NEED = re.compile(r"\d+(?:\.\d+)?%|감액")
_TARGET_NEED_WON = re.compile(_TARGET_NEED.pattern + r"|\d만원")       # 흥국생명 주계약: 줄어든 금액을 만원으로 적는다("재해 이외의 원인으로 … 50만원 지급")
# 재해가 원인이면 감액 기간에도 전액을 준다는 풀이 문장. "감액"이라는 말이 없다. PieceView.accident_full인 추출 단위(미래에셋생명)만 본다.
# "재해 이외의 원인"이 든 문장은 재해 예외가 아니다
_ACCIDENT_FULL = re.compile(r"^(?![^\n]*재해이외)[^\n]*재해[^\n]*보험가입금액의100%")
_EXCEPT_NEED_FULL = re.compile(_EXCEPT_NEED.pattern + "|" + _ACCIDENT_FULL.pattern)


def exception_cell(v: Mapping[str, Any], cover: CoverView, piece: PieceView | None) -> tuple[str, list[str]]:
    """감액예외 칸의 원문 구절과, 찾지 못한 항목.

    감액이 일부 경우에만 걸리면(감액대상) 그 감액 문장을, 감액하지 않는 경우(감액예외)는 그 문장을 옮긴다.
    삼성화재 규칙(table_rules)이 일부 경우에만 걸리는 감액 문장을 감액예외 칸에 옮기는 것과 같다.
    """
    parts, missing = [], []
    needs = _EXCEPT_NEED_FULL if piece is not None and piece.accident_full else _EXCEPT_NEED
    needs = getattr(getattr(piece, "house", None), "except_need", needs)          # 한화손해보험의 "상해로 인한 경우 … 100% 지급"(hanwhafire.py)
    if v.get("감액대상"):
        c = clause_with(v["감액대상"], ("지급금액", "지급사유"), cover, piece,
                        _TARGET_NEED_WON if hasattr(getattr(piece, "house", None), "base_ok") else _TARGET_NEED)
        (parts if c else missing).append(c or f"감액대상 {v['감액대상']}")
    for e in v.get("감액예외") or []:
        place = (e["자리"],) if e["자리"] != "주석" else ("주석",)
        c = clause_with(e["대상"], place, cover, piece, needs)
        if c is None and e["자리"] != "주석":       # 자리를 잘못 적었어도 다른 칸에 있으면 찾는다
            c = clause_with(e["대상"], PLACES, cover, piece, needs)
        (parts if c else missing).append(c or f"감액예외 {e['대상']}")
    return " / ".join(dict.fromkeys(p for p in parts if p)), missing


# ---------------------------------------------------------------------------
# 기계 검사
# ---------------------------------------------------------------------------

_PERCENT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%(?!\s*(?:이상|미만|초과|이하))")
_WAIT_DAYS = (re.compile(r"보장개시일[^※\n]{0,60}?(\d+)(일|개월|년)"), re.compile(r"(\d+)(일|개월|년)이(?:지난|경과)"))
_PAGE_REACH = 120           # 쪽 글자에서 보장개시일 이름 뒤로 날수를 찾는 거리. 표가 풀리며 옆 칸 글자가 끼어든다
# 감액을 가리키는 말(빈칸을 뗀 글에서). 계약일부터의 기간 뒤에 "이전, 미만, 이내"가 오고 30자 안에 비율이나 금액이 붙은 말,
# "N% 감액", "감액 지급", "경과시점 전일"(표가 풀려 "전일이"에서 끊긴 꼴도). "보험금지급기간」이내"나 "사고일로부터 180일
# 이내 치료"처럼 뒤에 비율이 붙지 않는 "이내", "15세 미만"처럼 기간이 아닌 "미만", "감액기간 없음"은 걸리지 않는다
_CUT_HINT = re.compile(r"\d+(?:년|개월|일)(?:경과[가-힣]{0,6}?시점)?(?:전일)?(?:이전|미만|이내)[^%]{0,30}?"
                       r"\d+(?:\.\d+)?(?:%|만원|원)|\d+(?:일|년)미만시|\d+(?:\.\d+)?%감액|감액지급|경과(?:암진단)?시점전일")
# 한도를 가리키는 말(빈칸을 뗀 글에서). "연간 총지급액 한도"처럼 돈의 한도는 수가 붙지 않아 걸리지 않는다
_LIMIT_HINT = re.compile(r"\d+회한|\d+회에한|\d+일(?:을)?한도|최초\d+회|(?:연간|월간)\d+(?:회|일)|\d+(?:회|일)까지")
# "동일한 가나병당 1회를 한도로"로 적은 한도. PieceView.accident_full인 추출 단위(미래에셋생명)만 본다
_LIMIT_HINT_TO = re.compile(r"\d+(?:회|일)를한도")
# 한도가 줄 전체가 아니라 칸 안 표의 항목마다 걸리는 행없음사유. 한도 표시를 보지 않는다
_ITEM_TABLES = ("가입금액구간별금액표", "항목별금액표")
# 수술은 "수술 1회당" 주고 수술 이외의 치료에만 "연간 1회한"이 걸리는 지급사유(빈칸을 뗀 글에서). 지급단위가 1회당인 줄은
# "수술 이외" 토막(닫는 괄호나 줄 끝까지)의 한도를 그 줄의 한도로 보지 않는다
_SURGERY_EACH = re.compile(r"수술1회당")
_NOT_SURGERY = re.compile(r"수술이외[^)\n]*")


def _fmt(x: float) -> str:
    return f"{x:g}"


def _percent_in(value: float, texts: Sequence[str]) -> bool:
    pattern = re.compile(rf"(?<![\d.]){re.escape(_fmt(value))}\s*%")
    return any(pattern.search(t) for t in texts)


def _period_in(n: int, unit: str, texts: Sequence[str]) -> bool:
    pattern = re.compile(rf"(?<![\d.]){n}\s*{unit}")
    return any(pattern.search(t) for t in texts)


# "500/250/250만원"처럼 "/"로 이은 금액 목록(생명보험사 요약서의 기준 줄과 가입금액 구간별 금액). 목록의 값마다 금액이다
_MONEY_LIST = re.compile(r"(?<![\d.,])((?:\d[\d,]*(?:\.\d+)?\s*/\s*)+\d[\d,]*(?:\.\d+)?)\s*(?:만\s*원|만|万)")
# "0.5만", "1,000万"처럼 "원" 없이 "만"이나 "万"으로 끝난 금액. 뒤의 숫자는 같은 줄에서만 본다
# ("1년이내: 0.5만" 다음 줄의 "1년초과: 1만"이 앞 금액을 막지 않게)
_MONEY_BARE = re.compile(r"(?<![\d.,/])(\d[\d,]*(?:\.\d+)?)\s*(?:万|만)(?!\s*원)(?![^\S\n]*\d)")


def _money_forms(manwon: float) -> list[str]:
    """금액이 문서에 적힐 수 있는 표기(benefits.amount_forms)에 "5백만원"처럼 백만 단위를 쓴 표기를 더한다(100만~900만원)."""
    forms = B.amount_forms(manwon)
    if float(manwon).is_integer() and 0 < manwon < 1000 and manwon % 100 == 0:
        forms.append(f"{int(manwon) // 100}백만원")
    return forms


def _money_in(manwon: float, texts: Sequence[str]) -> bool:
    if any(re.search(B._spaced(f), t) for f in _money_forms(manwon) for t in texts):
        return True
    for t in texts:
        for m in _MONEY_LIST.finditer(t or ""):
            if any(float(x.replace(",", "")) == manwon for x in re.split(r"\s*/\s*", m.group(1))):
                return True
        for m in _MONEY_BARE.finditer(t or ""):
            if float(m.group(1).replace(",", "")) == manwon:
                return True
    return False


_DEFINES = re.compile(r"\d+(?:일|개월|년)이?(?:지난|경과)|보장개시일[은는]")
_PARA_HEAD = re.compile(r"^\s*(?:[※▷▶◆■□●○·∙ㆍ•․*＊]|[-–]\s|주\s*\d*\))")
_NAMED_START = re.compile(r"[가-힣A-Za-z0-9)Ⅰ-Ⅻ]보장개시일(?![은는])")


def split_remarks(reason: str) -> tuple[str, str]:
    """지급사유를 (본문, 붙은 ※ 풀이)로 가른다.

    표 읽기(tables.py)는 특약 끝의 "※ 가나보장개시일은 … 90일이 지난 다음날" 같은 풀이 행을 그 특약의 모든 줄
    지급사유 끝에 붙인다. 그래서 면책이 없는 줄에도 날수 문장이 있다. 줄 첫머리가 "※"이고 날수나 보장개시일의 뜻을
    정하는 말("N일이 지난", "보장개시일은")이 든 문단을 풀이로 본다. 위첨자 ※가 줄 사이로 옮겨 온 "※보험기간 중 …"은
    뜻을 정하는 말이 없으므로 본문에 남는다.
    """
    paragraphs: list[tuple[bool, list[str]]] = []      # (※로 연 문단인가, 줄들)
    for line in (reason or "").split("\n"):
        if line.lstrip().startswith("※"):
            paragraphs.append((True, [line]))
        elif paragraphs and paragraphs[-1][0] and line.strip() and not _PARA_HEAD.match(line):
            paragraphs[-1][1].append(line)              # 풀이 문단이 줄을 바꿔 이어진다
        else:
            paragraphs.append((False, [line]))
    body, notes = [], []
    for marked, lines in paragraphs:
        text = "\n".join(lines)
        (notes if marked and _DEFINES.search(_squash(text)) else body).append(text)
    return "\n".join(body).strip(), "\n".join(notes).strip()


def points_to_start(cover: CoverView) -> bool:
    """지급사유 본문(붙은 ※ 풀이를 뺀 글)이 보장개시일을 가리키는가."""
    return "보장개시일" in _squash(split_remarks(cover.reason)[0])


def points_to_named_start(cover: CoverView) -> bool:
    """지급사유 본문이 이름이 붙은 보장개시일(가나보장개시일)을 가리키는가. 이름 없는 "보장개시일 이후"는 계약일이다."""
    return bool(_NAMED_START.search(split_remarks(cover.reason)[0]))


# 내용 칸 하나에 지급사유와 금액을 함께 적는 표(PieceView.content)의 면책 날수. "보장개시일 이후 …" 뒤에 같은 글로 "1일이상 입원", "1년미만은 50%",
# "90일미만시 5%"가 이어지고 "수술을 받고 365일이 경과한 후"도 나오므로, 계약일(가입일)부터 세어 "N일이 지난 (날의) 다음날"이라고 적은 날수만 본다
_CONTENT_DAYS = re.compile(r"(?:계약일|가입일)(?:로)?부터(?:그날을포함하여)?(\d+)(일|개월|년)이지난(?:날|다음날)")


_CONTENT_LOOSE = re.compile(r"[\s(),·․․.]")


def own_reason(cover: CoverView, piece: PieceView | None) -> str:
    """내용 칸 하나인 표(PieceView.content)에서 세부보장 여럿이 글과 금액표를 함께 쓰면, 다른 세부보장만의 금액표 줄("· 이름: 값")을 뺀 지급사유.

    세부보장 이름에서 서로 같은 앞뒤를 떼고 남은 낱말("파킨슨병", "뇌전증")로 줄의 임자를 가린다. 남은 낱말이 세 글자가 안 되거나 제 이름의 줄이
    표에 없으면(원문의 이름이 목록과 표에서 다르면) 지급사유를 그대로 돌려준다. 다른 회사는 언제나 그대로다.
    """
    if piece is None or not piece.content:
        return cover.reason
    names = [_CONTENT_LOOSE.sub("", c.name) for c in piece.covers if c.reason == cover.reason]
    mine = _CONTENT_LOOSE.sub("", cover.name)
    if len(set(names)) < 2 or mine not in names:
        return cover.reason
    head = len(os.path.commonprefix(names))
    tail = min(len(os.path.commonprefix([n[::-1] for n in names])), min(map(len, names)) - head)
    keys = {n: n[head:len(n) - tail] for n in names}
    if min(map(len, keys.values())) < 3:
        return cover.reason
    kept, found = [], False
    for line in cover.reason.split("\n"):
        left = _CONTENT_LOOSE.sub("", line.split(": ", 1)[0]) if line.startswith("· ") else ""
        own = keys[mine] in left
        found = found or own
        if own or not any(k in left for k in keys.values()):
            kept.append(line)
    return "\n".join(kept) if found else cover.reason


def _days_found(flat: str, piece: PieceView | None = None) -> set[int]:
    patterns = (_CONTENT_DAYS,) if piece is not None and piece.content else _WAIT_DAYS
    return {T._days(int(n), unit) for p in patterns for n, unit in p.findall(flat)}


def wait_days_in(cover: CoverView, piece: PieceView | None) -> set[int]:
    """그 세부보장의 글자와 그 특약의 주석에 보장개시일 날수로 적힌 수.

    지급사유 끝에 붙은 ※ 풀이(split_remarks)는 본문이 보장개시일을 가리킬 때만 그 줄의 근거로 센다.
    """
    body, remarks = split_remarks(cover.reason)
    parts = [body, cover.amount] + (list(piece.notes) if piece is not None else [])
    if remarks and points_to_start(cover):
        parts.append(remarks)
    return _days_found(_squash("\n".join(p for p in parts if p)), piece)


_LIST_ITEM = 60             # 보장개시일 이름 나열에서 이름 하나의 길이 한도


def _boundary(flat: str, start: int, spaced: bool = False) -> bool:
    """flat[start:]에서 시작하는 이름이 다른 이름의 꼬리가 아닌가("유사암보장개시일" 속의 "암보장개시일"이 아닌가).

    spaced: 원문에서 이름 바로 앞이 빈칸이나 줄바꿈인가. 문장이 끝난 뒤("…합니다 가나보장개시일은")면 경계로 본다.
    "이 계약의 가나보장개시일은", "이 특약의 가나보장개시일은"처럼 "계약의", "특약의" 바로 뒤도 경계다.
    """
    if start == 0 or flat.endswith(("및", "보장개시일과", "보장개시일와", "계약의", "특약의"), 0, start):
        return True
    if spaced and flat.endswith(("다", "다.", "음", "함"), 0, start):
        return True
    return not re.match(r"[가-힣A-Za-z0-9Ⅰ-Ⅻ(]", flat[start - 1])


def _flat_map(text: str) -> tuple[str, list[int]]:
    """빈칸을 뗀 글과, 그 글자마다 원문에서의 자리."""
    pos = [i for i, ch in enumerate(text) if not ch.isspace()]
    return "".join(text[i] for i in pos), pos


_CASE = re.compile(r"의경우.{0,20}?보장개시일[은는]")     # 나열 끝 이름 뒤의 "의 경우 (짧은 말) 보장개시일은"


def _listed_days(flat: str, end: int) -> int | None:
    """flat[end:]가 이름 나열의 나머지(", 나보장개시일 및 다보장개시일")와 "은/는"이면, 그 뒤에 처음 나오는 날수.

    나열이 "의 경우"와 짧은 말 뒤의 "보장개시일은 … N일"로 이어지면 나열의 마지막 이름(뒤에 쉼표나 "및"이 없는 이름) 바로
    뒤가 "의 경우"이므로, 그 꼴도 받는다.
    """
    tail = flat[end:end + 2000]
    case = _CASE.match(tail)
    if tail[:1] in ("은", "는"):
        stop = 1
    elif case:
        stop = case.end()
    else:
        if not tail.startswith((",", "및", "과", "와")):
            return None
        m = re.search(r"보장개시일[은는]", tail)
        if m is None:
            return None
        items = tail[1:m.end() - 1].split(",")
        if not all(x.endswith("보장개시일") and len(x) <= _LIST_ITEM for x in items):
            return None
        stop = m.end()
    m = re.search(r"(?<!\d)(\d+)(일|개월|년)", tail[stop:stop + _PAGE_REACH])
    return T._days(int(m.group(1)), m.group(2)) if m else None


_ITEM_HEAD_END = "에관한사항"
_ITEM_HEAD_MAX = 150        # 안내 항목 머리 줄의 길이 한도(빈칸 뗀 글자 수). 넘으면 문장으로 보고 머리로 보지 않는다
_ITEM_REACH = 600           # 안내 항목 본문에서 날수를 찾는 길이 한도(빈칸 뗀 글자 수)
# 안내 항목 본문의 끝: 원문자 번호, 네모와 동그라미 같은 머리 부호, "2."나 "가." 같은 번호로 시작하는 줄.
# 본문 안의 "1)", "2)" 같은 세부 번호와 "※" 줄에서는 끊지 않는다
_ITEM_MARK = re.compile(r"^\s*(?:[①-⑳■□◆◇●○◦▶▷►]|\d+\.(?!\d)|[가나다라마바사아자차카타파하]\.)")
_ITEM_NAME_TAIL = re.compile(rf"(?:보장특별약관|특별약관|보장특약|특약)?(?:및|,|{_ITEM_HEAD_END}\Z)")
_ITEM_RIDER_TAIL = re.compile(r"(?:보장특별약관|특별약관|보장특약|특약)\Z")
_ITEM_WAIT = re.compile(r"(?<!\d)(\d+)(일|개월|년)면책기간")
# 면책기간을 두지 않는다는 문구("면책기간을 적용하지 않음", "면책기간 없음", "면책기간 미적용", "면책기간 제외").
# 숫자(다음 세부 번호)를 넘어가지 않는 가까운 거리만 본다
_ITEM_NO_WAIT = re.compile(r"면책기간[^\d.]{0,15}?(?:않|없|미적용|제외|아니)")
# 날수가 적힌 줄이 머리 줄의 특약이 아닌 특약을 따로 가리키면("다라특약: 90일 면책기간") 머리 줄 특약의 날수라고 볼 수 없다
_ITEM_OTHER_RIDER = re.compile(r"특약|특별약관")


def _item_head(line: str) -> bool:
    flat = _squash(line)
    return flat.endswith(_ITEM_HEAD_END) and len(flat) <= _ITEM_HEAD_MAX


def _head_riders(head: str) -> set[str]:
    """안내 항목 머리 줄(빈칸 뗀 글)에 든 특약 이름들. "갱신형"과 꼬리말("보장특약" 등)을 떼어 같은 특약은 하나로 센다."""
    body = re.sub(r"^[^가-힣A-Za-z0-9(]+", "", head[: -len(_ITEM_HEAD_END)])
    out = set()
    for part in re.split(r"및|,", body):
        part = _ITEM_RIDER_TAIL.sub("", part.removeprefix("갱신형"))
        if part:
            out.add(part)
    return out


def _head_names(head: str, key: str) -> bool:
    """안내 항목 머리 줄(빈칸 뗀 글)에 이름 key가 한 특약의 이름으로 들어 있는가.

    이름 앞은 _boundary의 경계(줄 첫머리, 원문자 번호, "및", 쉼표)여야 하고 "갱신형"이 붙어도 된다. 이름 뒤는 꼬리말("보장특약",
    "특약", "특별약관")을 지나 "및", 쉼표, 끝의 "에 관한 사항"이어야 한다. "다라가나진단비보장특약에 관한 사항" 속의
    "가나진단비"나 "가나진단비(2년 대기형)보장특약" 속의 "가나진단비"는 세지 않는다.
    """
    for m in re.finditer(re.escape(key), head):
        start = m.start() - 3 if head.endswith("갱신형", 0, m.start()) else m.start()
        if _boundary(head, start) and _ITEM_NAME_TAIL.match(head, m.end()):
            return True
    return False


def _item_days(keys: Sequence[str], text: str) -> set[int]:
    """안내 항목 형식의 날수(wait_days_on_page의 네 번째 형식)."""
    lines = text.split("\n")
    out: set[int] = set()
    for i, line in enumerate(lines):
        if not _item_head(line):
            continue
        head = _squash(line)
        if not any(_head_names(head, k) for k in keys):
            continue
        # 머리 줄에 서로 다른 특약이 둘 이상이면 본문의 날수가 어느 특약의 것인지 알 수 없어 받지 않는다
        # (같은 특약의 갱신형과 비갱신형 이름만 나열한 머리는 하나로 센다)
        if len(_head_riders(head)) != 1:
            continue
        body = []
        for nxt in lines[i + 1:]:
            if _ITEM_MARK.match(nxt) or _item_head(nxt):
                break
            body.append(_squash(nxt))
        flat_body = "".join(body)[:_ITEM_REACH]
        if _ITEM_NO_WAIT.search(flat_body):
            continue
        rider = next(iter(_head_riders(head)))
        if any(_ITEM_WAIT.search(b) and _ITEM_OTHER_RIDER.search(b) and rider not in b for b in body):
            continue
        found ={T._days(int(n), unit) for n, unit in _ITEM_WAIT.findall(flat_body)}
        if len(found) == 1:
            out |= found
    return out


def _noted_days(page: NotedPage, key: str, found: set[int]) -> set[int]:
    """각주와 안내를 따로 읽은 쪽에서 이름 key(빈칸 뗀 글)의 날수. found는 쪽 글자에서 기존 규칙으로 찾은 날수다.

    - 각주나 안내에 전체가 같은 이름이 있으면 그 날수다. 같은 이름의 날수가 둘 이상이면 받지 않는다.
    - 각주 이름의 끝만 적은 이름은 받지 않는다. 기존 규칙은 닫는 괄호 뒤를 이름의 경계로 보아 "산정특례대상 보장개시일"을
      "…(가암) 산정특례대상 보장개시일"과 "…(나암) 산정특례대상 보장개시일" 둘 다와 짝짓는다.
    - 그 밖의 이름은 기존 규칙대로 읽되 날수가 하나일 때만 받는다.
    """
    notes = [(_squash(_word(n)), d) for n, d in (*page.starts, *page.riders)]
    same = {d for n, d in notes if n == key}
    if not same and any(n.endswith(key) and _boundary(n, len(n) - len(key)) for n, _ in notes):
        return set()
    days = same or found
    return days if len(days) == 1 else set()


def _exact_days(page: NotedPage, names: Sequence[str]) -> set[int]:
    """코드가 칸 단위로 읽은 날수만 받는 쪽(tables.ExactPage)에서 이름 전체가 같은 날수. 한 이름의 날수가 둘 이상이면 그 이름은 받지 않는다."""
    out: set[int] = set()
    for key in {_squash(_word(n)) for n in names}:
        same = {d for n, d in (*page.starts, *page.riders) if _squash(_word(n)) == key}
        out |= same if len(same) == 1 else set()
    return out


def _table_days(piece: PieceView | None, pages: Mapping[int, str] | None) -> set[int]:
    """특약별 면책기간 표를 칸 단위로 읽은 쪽(tables.ExactPage)들에 그 특약의 이름으로 적힌 날수. 이 형의 쪽이 없는 회사는 빈 집합이다."""
    names = {_squash(_word(n)) for n in (piece.title, *piece.names)} if piece is not None else set()
    return {d for page in (pages or {}).values() if getattr(page, "exact", False) for n, d in page.riders if _squash(_word(n)) in names}


def wait_days_on_page(names: str | Sequence[str], page_text: str) -> set[int]:
    """쪽 글자에서 이름과 짝지어 적힌 날수. 이름이 없으면 빈 집합.

    메리츠화재 요약서는 보장개시일의 날수를 표 밖(쪽 아래 ※ 줄, 다른 쪽)에 적기도 해서 조각에 없을 수 있다.
    판독자가 적은 면책근거쪽의 글자에서 네 가지 형식을 본다.
    - 정의 문장: "<보장개시일 이름>은 … N일이 지난 다음날"
    - 나열 문장: "가보장개시일, 나보장개시일 및 다보장개시일은 … 90일 …, 라보장개시일은 … 1년 …". 이름마다 그 이름이 든
      나열의 "은/는" 뒤에 처음 나오는 날수와 짝짓는다. "유사암보장개시일" 속의 "암보장개시일"은 세지 않는다.
      나열 끝 이름 뒤가 "은/는"이 아니라 "의 경우"이고 짧은 말 뒤에 "보장개시일은 … N일"이 오는 나열도 같다
      ("가보장개시일 및 나보장개시일의 경우 그 보장개시일은 … 90일").
    - 표: 면책기간 표의 "<보장명> 90일"처럼 이름 바로 옆 칸에 날수가 있다(글자로 풀면 이름 바로 뒤). 표의 칸은 글자로
      풀면 앞 칸에 붙으므로, 원문에서 이름 앞이 빈칸이나 줄바꿈이면 경계로 본다.
    - 안내 항목: "⑩ 갱신형 가나진단비보장특약 및 가나진단비보장특약에 관한 사항"처럼 "에 관한 사항"으로 끝나는 머리 줄에
      이름이 한 특약의 이름으로 들어 있고(_head_names: 앞은 경계나 "갱신형", 뒤는 꼬리말 "보장특약", "특약", "특별약관"을
      지나 "및", 쉼표, "에 관한 사항"), 그 항목의 본문(다음 줄부터 원문자 번호 ①~⑳, "■" 같은 머리 부호, "2.", "가."
      같은 번호로 시작하는 줄이나 다음 머리 줄 전까지, 빈칸 뗀 글자 _ITEM_REACH자까지)에 "N일 면책기간"(N일, N개월, N년)이
      있으면 N. 다음은 받지 않는다: 본문에 서로 다른 날수의 "면책기간"이 둘 이상, 본문에 면책기간을 두지 않는다는 문구
      ("적용하지 않음", "없음", "미적용", "제외"), 머리 줄에 서로 다른 특약이 둘 이상(같은 특약의 갱신형과 비갱신형은 하나로
      센다), 날수가 적힌 줄이 다른 특약을 따로 가리킴("다라특약: 90일 면책기간"), 이름이 본문에만 있음(메리츠화재 요약서의
      특약별 안내 항목).
    names에는 보장개시일 이름과 세부보장명, 특약명을 준다.
    각주와 안내의 날수를 따로 읽은 쪽(tables.NotedPage. KB손해보험)은 이름마다 _noted_days로 다시 거른다.
    표 아래 풀이와 특약별 면책기간 표를 칸 단위로 읽은 쪽(tables.ExactPage. NH농협손해보험)은 그 날수만 받는다(_exact_days).
    """
    if getattr(page_text, "exact", False):
        return _exact_days(page_text, [names] if isinstance(names, str) else names)
    text = page_text or ""
    flat, pos = _flat_map(text)
    out: set[int] = set()
    keys = []
    for name in ([names] if isinstance(names, str) else names):
        key = _squash(_word(name))
        if len(key) < 3:
            continue
        keys.append(key)
        found: set[int] = set()
        for m in re.finditer(re.escape(key), flat):
            spaced = m.start() > 0 and text[pos[m.start()] - 1].isspace()
            if _boundary(flat, m.start(), spaced):
                listed = _listed_days(flat, m.end())
                if listed is not None:
                    found.add(listed)
                    continue
            if not (m.start() == 0 or spaced or _boundary(flat, m.start())):
                continue
            beside = re.match(r"(\d+)(일|개월|년)(?!\d)", flat[m.end():])
            if beside and not flat[m.end() + beside.end():].startswith(("이", "경과", "미만", "이내", "전", "후")):
                found.add(T._days(int(beside.group(1)), beside.group(2)))
        out |= _noted_days(page_text, key, found) if isinstance(page_text, NotedPage) else found
    return out | _item_days(keys, text)


def leftovers(v: Mapping[str, Any], cover: CoverView, piece: PieceView | None = None) -> list[str]:
    """지급금액 칸에 적힌 비율과 금액 가운데 판독이 쓰지 않은 것. "80%이상"처럼 조건으로 쓴 수는 뺀다.

    지급사유 칸은 보지 않는다. 진단 기준 수치(당화혈색소 7.0%)처럼 지급액이 아닌 수가 적힌다. 내용 칸 하나인 표(PieceView.content)는
    지급금액 칸이 없으므로 지급사유 글에서 첫 금액 줄("●")부터의 비율만 본다(암 100%와 유사암 20%를 100% 하나로 적은 줄을 가린다). 금액표를 함께
    쓰는 세부보장은 제 이름의 줄만 본다(own_reason).
    """
    used_pct = set()
    if _num(v.get("지급률")):
        used_pct.add(float(v["지급률"]))
    used_money = set()
    for name in ("지급액만원", "기준가입금액만원"):
        if _num(v.get(name)):
            used_money.add(float(v[name]))
    for c in v.get("감액") or []:
        (used_money if c["값기준"] == "만원" else used_pct).add(float(c["값"]))
        if c["값기준"] == "보험금":
            used_pct.add(100 - float(c["값"]))       # "50% 감액"처럼 덜 주는 몫으로 적은 경우
    out = []
    if piece is not None and piece.content:
        paid = "" if v.get("지급률곱") else "●".join(own_reason(cover, piece).split("●")[1:])
        out += [f"{_fmt(float(m.group(1)))}%" for m in _PERCENT.finditer(paid) if float(m.group(1)) not in used_pct]
    for text in (cover.amount,):
        for m in _PERCENT.finditer(text or ""):
            value = float(m.group(1))
            if value not in used_pct:
                out.append(f"{_fmt(value)}%")
        flat = B.squash(text or "")
        for m, value in B._amounts(flat):
            after = flat[m.end():m.end() + 2]
            if value and value not in used_money and not after.startswith(("미만", "이상", "초과", "이하")):
                out.append(f"{_fmt(value)}만원")
    return list(dict.fromkeys(out))


_LIMIT_AFTER = re.compile(r"\s*\d+\s*(?:일|회)")      # "1회 입원당 180일"의 "1회 입원당"은 지급단위가 아니라 한도 앞말이다


def amount_unit(cover: CoverView) -> str | None:
    """지급금액 칸에 적힌 지급단위. 하나만 적혀 있을 때만 돌려준다. 없거나 둘 이상이면 None.

    지급단위는 지급금액 칸을 따르고, 그 칸에 단위가 없을 때만 지급사유 칸의 "1회당", "1일당"을 따른다.
    """
    found = set()
    for unit in UNITS[1:]:
        for pattern in _unit_patterns(unit):
            for m in pattern.finditer(cover.amount or ""):
                if not _LIMIT_AFTER.match(cover.amount[m.end():]):
                    found.add(unit)
    return found.pop() if len(found) == 1 else None


_WAIT_CUT_LINE = re.compile(rf"^(.+) {WAIT_CUT_WORD} (\d+)(년|개월)미만 50%감액지급$", re.M)


def wait_cuts_on_pages(names: Sequence[str], pages: Mapping[int, str] | None) -> set[tuple[int, str]]:
    """특약별 면책기간 표의 감액 줄(tables.wait_lines가 표 쪽 글자 뒤에 붙인 "<이름> 감액기간 1년미만 50%감액지급")에서
    이름이 names 가운데 하나와 같은(빈칸 무시) 줄의 (기간, 단위). 그런 줄이 없는 쪽 글자(다른 회사 꼴)에서는 빈 집합이다."""
    keys = {_squash(n) for n in names if n}
    out: set[tuple[int, str]] = set()
    for text in (pages or {}).values():
        if WAIT_CUT_WORD not in (text or ""):
            continue
        for m in _WAIT_CUT_LINE.finditer(text):
            if _squash(m.group(1)) in keys:
                out.add((int(m.group(2)), m.group(3)))
    return out


def _cut_in_note(c: Mapping[str, Any], piece: PieceView | None) -> bool:
    """감액 항목이 그 특약의 풀이 문단에만 있는 감액(PieceView.note_cuts. 동양생명 통합치료비 특약)인가."""
    return (piece is not None and c.get("값기준") == "보험금"
            and (c.get("기간"), c.get("단위"), float(c.get("값") or 0)) in (piece.note_cuts or ()))


def _cut_in_table(c: Mapping[str, Any], cover: CoverView, piece: PieceView | None,
                  pages: Mapping[int, str] | None) -> bool:
    """감액 항목(보험금의 50%)이 그 특약의 면책기간 표 감액 줄에 있는가."""
    if c.get("값기준") != "보험금" or float(c.get("값") or 0) != 50:
        return False
    names = [cover.name] + ([piece.title, *piece.names] if piece else [])
    return (c.get("기간"), c.get("단위")) in wait_cuts_on_pages(names, pages)


_MONEY_PAIR = re.compile(r"(?<![\d,.])([\d,]+)만원\s*([\d,]+)만원\s*$")


def _ratio_in_money_rows(c: Mapping[str, Any], cover: CoverView, piece: PieceView | None) -> bool:
    """내용 칸 하나인 표의 만원 금액표에서 감액 항목(보험금에 대한 비율)을 확인한다. "…1년미만 …1년이상" 머리 줄 아래에서 두 금액으로 끝나는
    줄("· 가나수술: 수술당 750만원 1,500만원")이 둘 이상이고, 모든 줄에서 앞 금액이 뒤 금액의 그 비율일 때만 참이다."""
    if piece is None or not piece.content or c.get("값기준") != "보험금":
        return False
    head = re.compile(rf"(?<!\d){c['기간']}{c['단위']}미만.*(?<!\d){c['기간']}{c['단위']}이상$")
    on, pairs = False, []
    for line in own_reason(cover, piece).split("\n"):
        found = _MONEY_PAIR.search(line)
        if found and on:
            pairs.append([float(x.replace(",", "")) for x in found.groups()])
        elif not found:
            on = bool(head.search(_squash(line)))
    return len(pairs) > 1 and all(b and abs(a / b * 100 - float(c["값"])) < 0.01 for a, b in pairs)


def _check_numbers(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str],
                   problems: list[str], marks: list[str], pages: Mapping[int, str] | None = None) -> None:
    """지급률, 금액, 감액의 숫자가 그 세부보장의 글자에 있는가(숫자 경계까지)와 범위.

    감액은 그 세부보장의 글자에 없으면 특약별 면책기간 표의 감액 줄(wait_cuts_on_pages)에서도 찾는다(현대해상).
    """
    form = v.get("꼴")
    texts = [cover.amount, cover.reason]
    rate = v.get("지급률")
    if form == RATIO and _num(rate) and "지급률" not in unknown:
        bare = re.search(r"가입금액", _squash(cover.amount + cover.reason))
        if not (_percent_in(rate, texts) or (rate == 100 and bare) or (piece is not None and piece.shinhan and SH.percent_in(rate, texts))):
            problems.append(f"숫자없음: 지급률 {_fmt(rate)}%")
    if form == AMOUNT:
        for name in ("지급액만원", "기준가입금액만원"):
            # 기준 가입금액마다 표가 되풀이되는 특약(동양생명 통합치료비)은 다른 기준의 줄도 주석에 있으므로 그 줄의 적용범위에서만 찾는다
            scoped = piece is not None and piece.note_cuts is not None and "기준(" in cover.only and name == "기준가입금액만원"
            base_ok = getattr(piece.house, "base_ok", None) if piece is not None and name == "기준가입금액만원" else None
            if base_ok is not None and _num(v.get(name)) and name not in unknown:       # 흥국생명: 그 세부보장의 표에 걸린 기준 줄과만 대조한다
                if not base_ok(cover, float(v[name])):
                    problems.append(f"숫자없음: {name} {_fmt(v[name])} (그 표의 기준 줄에 없음)")
                continue
            where = [cover.only] if scoped else _texts(cover, piece)
            if _num(v.get(name)) and name not in unknown and not _money_in(float(v[name]), where):
                problems.append(f"숫자없음: {name} {_fmt(v[name])}")
    _check_cut(cover, v, piece, unknown, problems, pages)
    if form == RATIO and _num(rate) and not 0 < rate <= 1000:
        problems.append(f"범위: 지급률 {_fmt(rate)}")


def _check_cut(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str],
               problems: list[str], pages: Mapping[int, str] | None = None) -> None:
    """감액의 숫자가 그 세부보장의 글자(없으면 면책기간 표의 감액 행)에 있는가와 범위.

    행없음 판독(금액 없는 급부)은 값기준이 가입금액이나 만원이면 받는 비율을 계산할 수 없다. 이 경우는 문제로 보지 않고 행을 만들 때
    감액을 비운다(no_row_cut). 행을 만드는 유형(가입금액비율, 금액)은 지금처럼 문제로 본다.
    """
    texts = [cover.amount, cover.reason]
    if "감액" not in unknown:
        for c in v.get("감액") or []:
            if _cut_in_table(c, cover, piece, pages) or _cut_in_note(c, piece):
                continue
            if not _period_in(c["기간"], c["단위"], texts):
                problems.append(f"숫자없음: 감액 기간 {c['기간']}{c['단위']}")
            ok = _money_in(float(c["값"]), texts) if c["값기준"] == "만원" else _percent_in(float(c["값"]), texts)
            if not ok and c["값기준"] == "보험금":      # "75% 감액 지급"은 보험금의 25%를 받는다
                ok = any(re.search(rf"(?<![\d.]){re.escape(_fmt(100 - float(c['값'])))}\s*%\s*감액", t) for t in texts) \
                    or _ratio_in_money_rows(c, cover, piece) \
                    or (piece is not None and piece.house is not None and v.get("꼴") == NO_ROW and piece.house.cut_ratio(c, cover)) \
                    or (piece is not None and piece.shinhan and SH.paired_cut(c, cover.amount))
            if not ok:
                problems.append(f"숫자없음: 감액 값 {_fmt(c['값'])}{'만원' if c['값기준'] == '만원' else '%'}")
        steps = cut_steps(v)
        if steps is None:
            if v.get("꼴") != NO_ROW:
                problems.append("범위: 감액 비율을 계산할 수 없음")
        else:
            for (months, r), c in zip(steps, sorted(v.get("감액") or [], key=lambda c: T._months(c["기간"], c["단위"])[0])):
                if not 0 < r < 1:
                    problems.append(f"범위: 감액 비율 {r:g}가 0과 1 사이가 아님")
                if not T._months(c["기간"], c["단위"])[1]:
                    problems.append(f"범위: 감액 기간 {c['기간']}{c['단위']}이 개월로 떨어지지 않음")
                if not 1 <= months <= 60:
                    problems.append(f"범위: 감액 기간 {months}개월")
            if len(steps) == 2 and not (steps[0][0] < steps[1][0] and steps[0][1] <= steps[1][1]):
                problems.append("범위: 두 감액 구간의 기간이 겹치거나 짧은 기간의 비율이 더 큼")


def _check_wait(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str],
                pages: Mapping[int, str] | None, problems: list[str], marks: list[str]) -> None:
    """면책 일수의 근거: 그 세부보장의 글자와 그 특약의 주석, 없으면 판독자가 적은 면책근거쪽의 쪽 글자. 면책근거쪽이 비어 있으면
    요약서가 아닌 문서의 특약별 안내에 그 특약의 날수로 적힌 수(PieceView.guide_days)도 근거로 받는다.

    지급사유 끝에 붙은 ※ 풀이는 그 줄의 근거로 보지 않는다. 그 줄에 면책이 걸리는지는 지급사유 본문이 보장개시일을
    가리키는지로 본다(split_remarks). 본문의 보장개시일에 이름이 없어도, 칸 단위로 읽은 특약별 면책기간 표(tables.ExactPage.
    NH농협손해보험)에 그 특약의 날수가 있으면 면책일수 0에 표시를 붙인다(_table_days).
    """
    if piece is not None and piece.starts is not None:
        _check_defined_wait(cover, v, piece, piece.starts, unknown, problems, marks)
        return
    if piece is not None and piece.house is not None:
        piece.house.check(cover, v, unknown, problems, marks)
        return
    days = v.get("면책일수", 0)
    page = (pages or {}).get(v.get("면책근거쪽")) if v.get("면책근거쪽") is not None else None
    if "면책일수" not in unknown:
        written = wait_days_in(cover, piece)
        guided = piece.guide_days if piece is not None and v.get("면책근거쪽") is None else 0
        if days and days not in written and days != guided:
            if page is None:
                where = "조각과 주석에 없고 면책근거쪽이 없음" if v.get("면책근거쪽") is None else \
                    "조각과 주석에 없고 면책근거쪽의 글자가 없음"
                problems.append(f"숫자없음: 면책일수 {days} ({where})")
            else:
                names = [v.get("보장개시일", ""), cover.name] + ([piece.title, *piece.names] if piece else [])
                if getattr(page, "exact", False) and _word(names[0]) not in _word("\n".join(_texts(cover, piece))):
                    names[0] = ""       # 그 세부보장이 가리키지 않는 보장개시일의 날수는 근거가 아니다
                if days not in wait_days_on_page([n for n in names if n], page):
                    problems.append(f"숫자없음: 면책일수 {days} ({v['면책근거쪽']}쪽에 그 이름의 날수로 없음)")
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if not days and "감액및면책기간미적용" not in _squash(cover.name):
            body_days = _days_found(_squash(split_remarks(cover.reason)[0]), piece)
            if points_to_named_start(cover) or body_days:
                shown = f" ({', '.join(map(str, sorted(written)))}일)" if written else ""
                marks.append(f"지급사유 본문이 보장개시일을 가리키는데 면책일수가 0{shown}")
            elif _NAMED_START.search(cover.amount or ""):
                marks.append("지급금액 칸이 이름이 붙은 보장개시일을 가리키는데 면책일수가 0")
            elif piece is not None and piece.content and piece.guide_days and points_to_start(cover):
                marks.append(f"지급사유가 보장개시일을 가리키고 요약서의 보장개시일 문단에 이 특약의 날수({piece.guide_days}일)가 있는데 면책일수가 0")
            elif points_to_start(cover) and (listed := _table_days(piece, pages)):
                # 이름 없는 "보장개시일 이후"는 계약일로 보지만, 특약별 면책기간 표에 날수가 있는 특약은 그 날수가 면책이다
                marks.append("지급사유 본문이 보장개시일을 가리키고 특약별 면책기간 표에 날수가 있는데 면책일수가 0 "
                             f"({', '.join(map(str, sorted(listed)))}일)")
    if v.get("보장개시일") and "보장개시일" not in unknown:
        here = _word("\n".join(_texts(cover, piece))) + _word(page or "")
        if _word(v["보장개시일"]) not in here:
            problems.append("낱말없음: 보장개시일")


def _start_named(name: str, text: str) -> bool:
    """text에 보장개시일 이름 name(빈칸과 따옴표를 뗀 글)이 있는가. 더 긴 이름의 꼬리("가나암보장개시일" 속의 "암보장개시일")는 세지 않는다."""
    body = r"[\s「」『』\"'“”‘’]*".join(re.escape(ch) for ch in name)
    return bool(name) and re.search(rf"(?<![가-힣A-Za-z0-9]){body}", text or "") is not None


_TWO_SUBJECTS = re.compile(r"거나,\s*(?=(?:이 특약의 )?보험기간 중)")
_KIND_LINE = re.compile(r"\n· ([^,:\n(]+)")
_QUOTE = "'‘’\"“”"


def own_subject(cover: CoverView) -> CoverView:
    """지급사유 하나에 "가나보장개시일 이후에 '가암' … 거나, 이 특약의 보험기간 중 '나암' …"으로 두 대상을 적고 구분 칸("· 가암", "· 나암, 다암")으로 행을
    나눈 표(미래에셋생명)에서, 그 행의 대상이 나오는 쪽의 글만 지급사유로 남긴 세부보장. 구분의 첫 이름이 따옴표로 묶여 한쪽에만 나올 때만 나눈다."""
    kind = _KIND_LINE.search(cover.reason)
    parts = _TWO_SUBJECTS.split(cover.reason[:kind.start()]) if kind else []
    if len(parts) != 2:
        return cover
    mine = [p for p in parts if re.search(rf"[{_QUOTE}]{re.escape(kind.group(1).strip())}[{_QUOTE}(]", p)]
    return replace(cover, reason=mine[0]) if len(mine) == 1 else cover


# 이름과 띄어 쓴 보장개시일("가나 보장개시일", "가나(다라 제외)에 대한 보장개시일"). _NAMED_START는 바로 앞에 글자가 붙은 이름만 읽는다.
# PieceView.accident_full인 추출 단위(미래에셋생명)만 본다. 이름 없는 "보험기간 중 보장개시일"과 "이 특약의 보장개시일", 뜻을 정하는
# "보장개시일은"은 세지 않는다. 따옴표나 쉼표 뒤의 "보장개시일"도 이름이 없는 것이다
_SPACED_START = re.compile(r"(?<!\S)(?!(?:중|및|또는|각|각각|그|해당|이후|최초)\s)\S*[가-힣A-Za-z0-9)Ⅰ-Ⅻ](?<!기간중)(?<!약의)\s+보장개시일(?![은는])")


def _check_defined_wait(cover: CoverView, v: Mapping[str, Any], piece: PieceView, starts: Sequence[tuple[str, int]],
                        unknown: set[str], problems: list[str], marks: list[str]) -> None:
    """그 특약의 풀이 문단이 보장개시일 이름마다 날수를 정하는 형식(PieceView.starts)의 면책 검사.

    기본 검사(_check_wait)는 그 특약의 칸과 주석에 "N일이 지난"으로 적힌 수를 모두 근거로 받는다. 이 형식은 지급금액 칸의 감액 조건도
    "1년이 지난 계약해당일 전일 이전"으로 적어, 감액 기간 365일이나 다른 대상의 날수를 면책으로 읽어도 통과한다. 그래서 판독 값의 보장개시일
    이름이 풀이 문단이 정한 이름과 같고(공백과 따옴표 무시), 날수가 그 이름의 날수이고, 그 이름이 지급사유나 지급금액 칸에 있을 때만 받는다.
    풀이 문단이 날수를 정한 이름을 지급사유가 가리키는데 면책일수가 0이면 표시한다. 풀이 문단에 날수가 없어도 지급사유가 이름 붙은
    보장개시일을 가리키면 표시한다(띄어 쓴 이름은 미래에셋생명만. _SPACED_START). 면책근거쪽은 보지 않는다(날수는 늘 그 특약의 풀이
    문단에 있다)."""
    if "면책일수" in unknown:
        return
    days, name = v.get("면책일수", 0), _word(v.get("보장개시일", ""))
    if piece.accident_full:
        cover = own_subject(cover)
    here = f"{cover.reason}\n{cover.amount}"
    for number, start, n in piece.item_starts:       # 치료항목 표의 줄: 풀이 문단이 그 줄의 치료 구분을 들어 정한 이름과 날수
        if number == cover.number:
            starts, here = ((start, n),), f"{here}\n{start}"
    known = {_word(n): d for n, d in starts}
    if days:
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if "보장개시일" in unknown:
            return
        if name not in known:
            problems.append(f"숫자없음: 면책일수 {days} (그 특약의 풀이 문단이 그 보장개시일의 날수를 정하지 않음)")
        elif known[name] != days:
            problems.append(f"숫자없음: 면책일수 {days} (풀이 문단의 그 보장개시일은 {known[name]}일)")
        if not _start_named(name, here):
            problems.append("낱말없음: 보장개시일")
        if cover.number in piece.mixed and "주의" not in unknown and "면책예외" not in (v.get("주의") or []):
            marks.append(f"{MISSED}: 계약일부터 보장하는 대상이 함께 있는데 주의에 면책예외가 없음")
        return
    if name and "보장개시일" not in unknown and not _start_named(name, here):
        problems.append("낱말없음: 보장개시일")
    shown = sorted({d for n, d in known.items() if _start_named(n, here)})
    if shown:
        marks.append(f"지급사유 본문이 보장개시일을 가리키는데 면책일수가 0 ({', '.join(map(str, shown))}일)")
    elif points_to_named_start(cover) or (piece.accident_full and _SPACED_START.search(split_remarks(cover.reason)[0])):
        marks.append("지급사유 본문이 보장개시일을 가리키는데 면책일수가 0")


def _check_limits(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str],
                  problems: list[str]) -> None:
    if "한도" not in unknown:
        for x in v.get("한도") or []:
            if limit_phrase(x, cover, piece) is None:
                problems.append(f"구절없음: 한도 {x['앞말']} {x['수']}{x['단위']}")


MISSED, NAME_MARK = "빠진 값", "이름 표식"
_SUBCOLUMN_LINE = re.compile(r"^([^:\n]{1,40}):\s*(\S.*)$")


def same_subcolumns(amount: str) -> bool:
    """지급금액 칸이 하위 칸 줄("1년이내: 800만원" / "1년초과: 800만원")로만 되어 있고 값이 모두 같은가.

    생명보험사 요약서(blocks.py)는 지급금액 하위 칸을 "머리: 값" 줄로 적는다. 종마다 값이 다른 칸에서 읽을 종의 토막만 남기면
    (kind_text) 기간별 값이 같아지는 줄이 많다("1년이내" 칸이 있어도 감액이 없다). 옆으로 병합된 하위 칸 한 줄
    ("1년이내, 1년초과: 1만원")도 같은 값이다. 이런 칸은 감액을 가리키는 말로 보지 않는다.
    """
    lines = [l.strip() for l in (amount or "").split("\n") if l.strip()]
    found = [_SUBCOLUMN_LINE.match(l) for l in lines]
    if not lines or not all(found) or any(re.search(r"[:：]", m.group(2)) for m in found if m):
        return False        # 값 안에 다시 "180일이내: …" 같은 기간 칸이 있으면 감액을 가리킬 수 있다
    if len(lines) == 1:
        return "," in found[0].group(1)
    return len({_squash(m.group(2)) for m in found}) == 1


# 감액 기간을 "N년이 지난 계약해당일 전일 이전"으로 적은 말(빈칸을 뗀 글에서). PieceView.starts가 있는 추출 단위(NH농협생명)만 본다
_CUT_HINT_DAY = re.compile(r"\d+(?:년|개월)이지난계약해당일전일[’'”\"]?이전")
# 감액이 재해가 아닌 원인에만 걸린다는 말(빈칸을 뗀 지급금액 칸에서). 마찬가지로 NH농협생명 추출 단위만 본다
_CUT_OTHER_CAUSE = re.compile(r"이전에재해이외의원인으로")
_CUT_OTHER_CAUSE_UNDER = re.compile(r"미만에재해이외의(?:동일한)?원인으로")       # 같은 뜻을 "1년 미만에"로 적은 말. note_cuts가 있는 추출 단위(동양생명)만 본다
# 연간 한도에 붙은 지급기간과 총 횟수의 상한(빈칸을 뗀 글에서). 한도 항목에 담을 수 없어 주의의 그밖으로 알린다. note_cuts가 있는 추출 단위(동양생명)만 본다
_CAPPED = re.compile(r"최대\d+년간|최대\d+회지급")


def _cut_hinted(flat: str, piece: PieceView | None) -> bool:
    """감액을 가리키는 말이 있는가. 내용 칸 하나인 표는 "5년미만 : 가입금액의 100%"처럼 다 주는 구간(체증형)의 말을 세지 않는다."""
    if piece is None or not piece.content:
        return bool(_CUT_HINT.search(flat))
    return any(not re.search(r"(?<![\d.])[1-9]\d\d%$", m.group(0)) for m in _CUT_HINT.finditer(flat))


def _check_missed(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str], marks: list[str]) -> None:
    """함께 빠뜨린 값: 그 줄의 글자(지급사유 본문과 지급금액 칸)에 감액이나 한도를 가리키는 말이 있는데 그 칸이 빈 줄.

    두 판독이 같은 방식으로 빠뜨리면 견줌으로는 잡히지 않는다. 지급사유 끝에 붙은 ※ 풀이(split_remarks)는 그 특약의
    모든 줄에 붙으므로 보지 않는다. 감액은 행없음 판독도 본다(2026-12-14 부터 금액 없는 급부도 감액을 적는다), 한도는 행없음 줄도 보되 칸 안 표의
    항목마다 한도가 걸리는 행없음(_ITEM_TABLES)은 보지 않는다. 지급단위가 1회당이고 지급사유가 "수술 1회당, 수술 이외의 치료는
    연간 1회한" 꼴이면 수술 이외 토막의 한도는 보지 않는다. 보장개시일을 가리키는데 면책일수가 0인 줄은 _check_wait가 낸다.
    표시에는 원문 구절을 싣지 않는다(값 파일에 들어간다). 내용 칸 하나인 표에서 금액표를 함께 쓰는 세부보장은 제 이름의 줄만 본다(own_reason).
    """
    flat = _squash(split_remarks(own_reason(cover, piece))[0]) + "\n" + ("" if same_subcolumns(cover.amount) else _squash(cover.amount))
    form = v.get("꼴")
    cut_said = _cut_hinted(flat, piece) or (piece is not None and piece.starts is not None and bool(_CUT_HINT_DAY.search(flat)))
    if form in (RATIO, AMOUNT, NO_ROW) and "감액" not in unknown and not v.get("감액") and cut_said:
        marks.append(f"{MISSED}: 감액을 가리키는 말이 있는데 감액이 비어 있음")
    if piece is not None and piece.note_cuts and form in (RATIO, AMOUNT, NO_ROW) and "감액" not in unknown and not v.get("감액"):
        marks.append(f"{MISSED}: 풀이 문단이 이 특약의 감액을 정하는데 감액이 비어 있음")
    if piece is not None and piece.starts is not None and v.get("감액") and not v.get("감액대상") \
            and not {"감액", "감액대상"} & unknown and (
                (SH.CUT_OTHER_CAUSE if piece.shinhan else _CUT_OTHER_CAUSE).search(_squash(cover.amount))
                or (piece.note_cuts is not None and _CUT_OTHER_CAUSE_UNDER.search(_squash(cover.amount)))):
        marks.append(f"{MISSED}: 재해가 아닌 원인에만 감액한다는 말이 있는데 감액대상이 비어 있음")
    if piece is not None and piece.note_cuts is not None and "주의" not in unknown and _CAPPED.search(flat) and "그밖" not in (v.get("주의") or []):
        marks.append(f"{MISSED}: 지급기간이나 총 횟수의 상한이 있는데 주의에 그밖이 없음")
    limit_flat = flat
    if v.get("지급단위") == "1회당" and _SURGERY_EACH.search(flat):
        limit_flat = _NOT_SURGERY.sub("", flat)
    if piece is not None and piece.shinhan:
        limit_flat = SH.without_daily(limit_flat)
    limit_said = _LIMIT_HINT.search(limit_flat) or (piece is not None and piece.accident_full and _LIMIT_HINT_TO.search(limit_flat))
    if "한도" not in unknown and not v.get("한도") and limit_said \
            and not (form == NO_ROW and v.get("행없음사유") in _ITEM_TABLES):
        marks.append(f"{MISSED}: 한도를 가리키는 말이 있는데 한도가 비어 있음")


# 갱신형 특약의 주석에 있는 "최초계약의 1년 이내 감액은 갱신계약에는 적용하지 않는다"는 뜻의 문장(빈칸을 뗀 글에서)
_RENEWAL_NO_CUT = re.compile(r"감액[^\n]{0,30}?갱신계약[^\n]{0,10}?적용하지")
# 같은 뜻을 "적용"이라는 말 없이, 갱신계약이면 감액이 없다고 바로 적은 말. PieceView.starts가 있는 추출 단위(NH농협생명)만 본다
_RENEWAL_NO_CUT_SAID = re.compile(r"갱신계약의경우(?:에는|에)?감액하지않")


def _check_renewal_cut(v: Mapping[str, Any], piece: PieceView | None, unknown: set[str], marks: list[str]) -> None:
    """감액이 있는 줄인데 그 특약의 주석이 갱신계약에는 감액을 적용하지 않는다고 하고, 감액예외에 갱신계약이 없는 줄.

    두 판독이 함께 빠뜨리면 갱신 뒤에도 감액이 걸리는 것으로 확정되므로 표시를 내어 판정으로 보낸다.
    """
    if piece is None or not v.get("감액") or {"감액", "감액예외"} & unknown:
        return
    said = (_RENEWAL_NO_CUT,) + ((_RENEWAL_NO_CUT_SAID,) if piece.starts is not None else ())
    if not any(p.search(_squash(note)) for note in piece.notes for p in said):
        return
    if not any("갱신" in (e.get("대상") or "") for e in v.get("감액예외") or []):
        marks.append(f"{MISSED}: 주석에 갱신계약에는 감액을 적용하지 않는다는 문장이 있는데 감액예외에 갱신계약이 없음")


# 감액이 일부 경우에만 걸린다는 지급금액 칸의 단서(빈칸과 따옴표를 뗀 글에서): "가암의경우계약일로부터1년미만…50%",
# "2년미만에재해이외의원인으로". PieceView.accident_full인 추출 단위(미래에셋생명)만 본다
_CUT_SOME = re.compile(r"다만,[^%]*?(?:의경우(?:최초)?계약일로부터\d+(?:년|일)미만|미만에재해이외의원인으로)[^%]*?\d+%")


def _check_accident_full(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str], marks: list[str]) -> None:
    """감액이 있는 줄인데 그 특약의 풀이가 재해면 가입금액의 100%를 준다고 하고 감액예외에 재해가 없는 줄, 감액이 일부 경우에만 걸리는데 감액대상이
    빈 줄. 두 판독이 함께 빠뜨리면 재해나 다른 대상에도 감액이 걸리는 것으로 확정되므로 판정으로 보낸다. 풀이 문장이 세부보장 이름을 들어
    한정하면(1-5종수술의 1종과 2종) 그 세부보장만 본다."""
    if piece is None or not piece.accident_full or not v.get("감액") or "감액" in unknown:
        return
    names = [_word(c.name) for c in piece.covers]
    said = [s for note in piece.notes for s in _clauses(note, _CLAUSE_CUT_ITEM) if _ACCIDENT_FULL.search(_word(s))]
    mine = [s for s in said if _word(cover.name) in _word(s) or not any(n in _word(s) for n in names)]
    if mine and "감액예외" not in unknown and not any("재해" in (e.get("대상") or "") for e in v.get("감액예외") or []):
        marks.append(f"{MISSED}: 풀이 문단에 재해면 감액하지 않는다는 문장이 있는데 감액예외에 재해가 없음")
    if not v.get("감액대상") and "감액대상" not in unknown and _CUT_SOME.search(_word(cover.amount)):
        marks.append(f"{MISSED}: 감액이 일부 경우에만 걸린다는 말이 있는데 감액대상이 비어 있음")


_YEARLY_CAP = re.compile(r"\(연간(\d+)천만원한도\)")


def _check_yearly_cap(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str], marks: list[str]) -> None:
    """이름이 "가나보험금(연간 2천만원 한도)"인 금액 줄의 기준 가입금액은 그 한도다(미래에셋생명의 통합치료비. 표에 기준 가입금액 줄이 없다). 지급액이
    1,000만원인 줄은 기준을 1,000만원으로 잘못 적어도 숫자 대조를 통과하므로 이름과 맞는지 따로 본다. PieceView.accident_full인 추출 단위만."""
    cap = _YEARLY_CAP.search(_word(cover.name)) if piece is not None and piece.accident_full and v.get("꼴") == AMOUNT else None
    if cap and "기준가입금액만원" not in unknown and v.get("기준가입금액만원") != int(cap.group(1)) * 1000:
        marks.append(f"{NAME_MARK}: 이름의 연간 한도 {cap.group(1)}천만원과 기준가입금액만원이 다름")


_NAME_LIMIT = re.compile(r"(연간|최초)(\d+)회한")
_NAME_DAYS = re.compile(r"(?<!\d)(\d+)일한도")
_NAME_NO_CUT = re.compile(r"감액(?:및면책)?기간미적용|감액없음")
_NAME_NO_WAIT = re.compile(r"면책기간미적용")


def name_marks(piece: PieceView | None, cover: CoverView) -> dict[str, Any]:
    """특약명과 세부보장명(빈칸 무시)에 적힌 표식. 한도(앞말, 수, 단위), 일수 한도, 감액 없음, 면책 없음, 일당.

    세부보장명과 그 조각의 특약명을 함께 본다. 본형, 갱신형 이름을 "/"로 이은 이름에서 같은 표식이 두 번 나와도 한 번만 센다.
    """
    text = "\n".join(dict.fromkeys(_squash(n) for n in (cover.name, *((piece.title,) if piece else ())) if n))
    # 내용 칸 하나인 표에서 세부보장 이름에 횟수가 있으면 그것이 그 줄의 횟수다("…(연간1회한)" 특약의 "…(최초1회한)" 세부보장)
    own = piece is not None and piece.content and _NAME_LIMIT.search(_squash(cover.name))
    each = piece is not None and hasattr(piece.house, "each_time") and piece.house.each_time(cover)     # 롯데손해보험(lotteins.LotteRules)
    return {
        "한도": sorted({(m.group(1), int(m.group(2)), "회") for m in _NAME_LIMIT.finditer("" if each else _squash(cover.name) if own else text)}),
        "일수한도": sorted({int(m.group(1)) for m in _NAME_DAYS.finditer(text)}),
        "감액없음": bool(_NAME_NO_CUT.search(text)),
        "면책없음": bool(_NAME_NO_WAIT.search(text)),
        "일당": "일당" in text,
    }


def _check_name_marks(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str],
                      marks: list[str]) -> None:
    """이름의 표식과 판독 값의 모순. 이름에 "연간N회한", "최초1회한", "N일한도"가 있는데 한도에 그 항목이 없거나,
    "감액기간미적용", "감액및면책기간미적용", "감액없음"이 있는데 감액이 있거나, "면책기간미적용"이 있는데 면책일수가 있거나,
    "일당"이 있는데 지급단위가 비어 있는(한 번에 주는 돈) 줄.

    일당 이름에 1회당 같은 다른 지급단위를 적은 줄은 걸지 않는다. 통원일당이 "통원 1회당"으로 주는 것처럼 칸에 그 단위가
    적혀 있고, 그 구절이 칸에 있는지는 지급단위 구절 검사가 본다. 지급단위는 행을 만드는 유형만, 감액은 행없음 판독도 본다.
    """
    marked = name_marks(piece, cover)
    form = v.get("꼴")
    if "한도" not in unknown:
        limits = {(x["앞말"], x["수"], x["단위"]) for x in v.get("한도") or []}
        for lead, n, unit in marked["한도"]:
            if (lead, n, unit) not in limits:
                marks.append(f"{NAME_MARK}: 이름에 {lead} {n}{unit} 한도가 있는데 한도에 없음")
        for n in marked["일수한도"]:
            if not any(x[1] == n and x[2] == "일" for x in limits):
                marks.append(f"{NAME_MARK}: 이름에 {n}일 한도가 있는데 한도에 없음")
    rows = form in (RATIO, AMOUNT)
    if form in (RATIO, AMOUNT, NO_ROW) and marked["감액없음"] and v.get("감액") and "감액" not in unknown:
        marks.append(f"{NAME_MARK}: 이름에 감액 미적용이 있는데 감액이 있음")
    if marked["면책없음"] and v.get("면책일수") and "면책일수" not in unknown:
        marks.append(f"{NAME_MARK}: 이름에 면책기간 미적용이 있는데 면책일수가 있음")
    if rows and marked["일당"] and not v.get("지급단위") and "지급단위" not in unknown:
        marks.append(f"{NAME_MARK}: 이름에 일당이 있는데 지급단위가 비어 있음")


def exclusion_dropped(target: str, reason: str, whole: bool = False) -> bool:
    """지급사유에서 대상 낱말 바로 뒤에 "제외"가 든 괄호가 이어지는가(빈칸과 따옴표를 뗀 글에서).

    대상은 괄호 안의 제외 단서까지 원문 그대로 적는다(판독 지시문 4.11절). 급부ID를 만드는 다듬기는 괄호 글자만 떼고 안의 글은
    남기므로, 단서를 뗀 대상은 단서를 둔 대상과 급부ID가 다르다. 대상이 원문에 그대로 없으면(낱말없음 검사가 본다) 보지 않는다.
    whole(PieceView.accident_full. 미래에셋생명)이면 더 긴 이름의 꼬리는 세지 않는다("나다암(마바 제외)" 속의 "암").
    """
    t, flat = _word(target), _word(reason)
    if not t:
        return False
    # 원문에서 낱말의 첫머리인 자리(따옴표와 빈칸을 떼기 전의 바로 앞 글자가 낱말 글자가 아님)
    kept = [k for k, ch in enumerate(reason or "") if _word(ch)]
    heads = {n for n, k in enumerate(kept) if k == 0 or not re.match(r"[가-힣A-Za-z0-9]", reason[k - 1])}
    i = flat.find(t)
    while i >= 0:
        end = i + len(t)
        if flat.startswith("(", end) and not (whole and i not in heads):
            depth = 0
            for j in range(end, len(flat)):
                depth += {"(": 1, ")": -1}.get(flat[j], 0)
                if depth == 0:
                    break
            if "제외" in flat[end:j + 1]:
                return True
        i = flat.find(t, i + 1)
    return False


def _cut_problems(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None, unknown: set[str],
                  pages: Mapping[int, str] | None = None) -> list[str]:
    """행없음 판독의 감액 문제: 숫자와 범위(_check_cut), 감액대상과 감액예외의 구절. 행을 만드는 유형은 machine_checks가 따로 본다."""
    problems: list[str] = []
    _check_cut(cover, v, piece, unknown, problems, pages)
    if "감액대상" not in unknown and "감액예외" not in unknown:
        _, missing = exception_cell(v, cover, piece)
        problems += [f"구절없음: {m}" for m in missing]
    return problems


def no_row_cut(v: Mapping[str, Any], cover: CoverView, piece: PieceView | None,
               pages: Mapping[int, str] | None = None) -> str:
    """행없음 판독(금액 없는 급부 행)의 감액을 행에 적을 수 없는 사유. 적을 수 있거나 감액 세 항목이 모두 비었으면 빈 글.

    금액 행과 같은 규칙이다: 모름인 항목이 없고(두 판독의 감액이 다르면 final_readings가 모름으로 둔다), 숫자 검사와 구절 검사를
    통과하고, 받는 비율을 계산할 수 있어야 한다. 값기준이 가입금액이나 만원이면 금액 없는 급부에는 지급률과 지급액이 없어 비율을
    계산할 수 없다. 사유가 있으면 build_rows가 그 행의 감액만 비우고(행은 만든다) cut_cleared에 사유를 남긴다.
    """
    blank = [b for b in v.get("모름") or [] if isinstance(b, Mapping) and b.get("칸") in CUT_FIELDS]
    if blank:
        why = ", ".join(dict.fromkeys(str(b.get("이유") or "") for b in blank if b.get("이유")))
        return f"모름인 칸: {', '.join(sorted({b['칸'] for b in blank}))}" + (f" ({why})" if why else "")
    if not any(v.get(name) for name in CUT_FIELDS):
        return ""
    if v.get("감액") and cut_steps(v) is None:
        return "감액 비율을 계산할 수 없음(값기준이 가입금액이나 만원)"
    problems = _cut_problems(cover, v, piece, set(), pages)
    return f"기계 검사: {'; '.join(problems)}" if problems else ""


def _without_cut(v: Mapping[str, Any]) -> dict[str, Any]:
    """감액 세 항목을 비우고 그 항목의 모름을 뺀 판독 값."""
    return {**v, "감액": [], "감액대상": "", "감액예외": [],
            "모름": [b for b in v.get("모름") or [] if not (isinstance(b, Mapping) and b.get("칸") in CUT_FIELDS)]}


def machine_checks(cover: CoverView, v: Mapping[str, Any], piece: PieceView | None = None,
                   pages: Mapping[int, str] | None = None,
                   docs: Mapping[str, Mapping[int, str]] | None = None) -> tuple[list[str], list[str]]:
    """(문제, 표시). 문제는 원문에 근거가 없거나 범위를 벗어난 값, 표시는 판독이 쓰지 않은 숫자처럼 사람이 볼 곳.

    두 판독이 같은 방식으로 틀리는 것을 잡으려는 검사다. 값이 같아도 문제나 표시가 있으면 확정하지 않는다.
    pages: {쪽 번호: 쪽 글자}. 주면 조각에 없는 면책 날수를 판독 값의 면책근거쪽 글자에서 찾고, 조각에 없는 감액을
    면책기간 표의 감액 줄(wait_cuts_on_pages)에서 찾는다.
    docs: {문서: {쪽: 글자}}. 지급단위근거가 가리키는 다른 문서의 쪽 글자(요약서 쪽은 pages로 충분하다).
    행없음 판독은 행을 만들지 않아도 남기는 항목(면책일수, 보장개시일, 한도)과 금액 없는 급부 행에 적는 감액(감액예외 구절 포함)을 본다.
    """
    problems: list[str] = []
    marks: list[str] = []
    form = v.get("꼴")
    if form == UNKNOWN:
        return problems, marks
    if piece is not None and piece.house is not None:
        cover = piece.house.view(cover)         # 메트라이프생명: 담지 않기로 한 제2보험기간의 금액 따위를 뺀 글로 검사한다
    unknown = _unknown_fields(v)
    if form == NO_ROW:
        _check_wait(cover, v, piece, unknown, pages, problems, marks)
        _check_limits(cover, v, piece, unknown, problems)
        problems += _cut_problems(cover, v, piece, unknown, pages)
        _check_missed(cover, v, piece, unknown, marks)
        _check_renewal_cut(v, piece, unknown, marks)
        _check_accident_full(cover, v, piece, unknown, marks)
        _check_name_marks(cover, v, piece, unknown, marks)
        return problems, marks
    _check_numbers(cover, v, piece, unknown, problems, marks, pages)
    _check_wait(cover, v, piece, unknown, pages, problems, marks)
    _check_limits(cover, v, piece, unknown, problems)
    _check_missed(cover, v, piece, unknown, marks)
    _check_renewal_cut(v, piece, unknown, marks)
    _check_accident_full(cover, v, piece, unknown, marks)
    _check_yearly_cap(cover, v, piece, unknown, marks)
    _check_name_marks(cover, v, piece, unknown, marks)
    # 대상 낱말이 그 줄의 글자에 있는가(급부ID 다듬기 기준으로)
    if v.get("대상") and "대상" not in unknown:
        here = target_key(f"{cover.reason}\n{cover.amount}\n{cover.name}")
        if target_key(v["대상"]) not in here and not (hasattr(getattr(piece, "house", None), "target_in") and piece.house.target_in(v["대상"], cover)):
            problems.append("낱말없음: 대상")
        elif exclusion_dropped(v["대상"], cover.reason, piece is not None and piece.accident_full):
            marks.append("대상: 지급사유에서 대상 바로 뒤에 제외가 든 괄호가 이어지는데 대상에 없음")
    # 구절을 잘라 쓸 수 있는가
    if "지급단위" not in unknown:
        if unit_basis(v, cover, piece, _with_summary(pages, docs)) is None:
            basis = v.get("지급단위근거")
            where = f" ({basis['문서']} {basis['쪽']}쪽에 그 특약의 지급단위로 없음)" if basis else ""
            problems.append(f"구절없음: 지급단위 {v['지급단위']}{where}")
        expected = amount_unit(cover)
        if expected and v.get("지급단위", "") != expected:
            marks.append(f"지급단위: 지급금액 칸의 단위는 {expected}")
    if v.get("지급률곱") and "지급률곱" not in unknown and times_phrase(cover, piece) is None:
        problems.append("구절없음: 지급률곱")
    if not v.get("지급률곱") and _TIMES_RE.search(cover.amount or ""):
        marks.append("지급금액 칸에 지급률을 곱하는 표시가 있는데 지급률곱이 거짓")
    if "감액대상" not in unknown and "감액예외" not in unknown:
        _, missing = exception_cell(v, cover, piece)
        problems += [f"구절없음: {m}" for m in missing]
    # 판독이 쓰지 않은 숫자(지급금액 칸만)
    left = leftovers(v, cover, piece)
    if left:
        marks.append(f"남은 숫자: {', '.join(left)}")
    return problems, marks


def same_name_groups(piece: PieceView) -> list[list[CoverView]]:
    """한 조각 안에서 이름(빈칸 무시)이 같은 세부보장 묶음. 둘 이상인 것만."""
    groups: dict[str, list[CoverView]] = {}
    for c in piece.covers:
        groups.setdefault(_squash(c.name), []).append(c)
    return [g for g in groups.values() if len(g) > 1]


def unresolved_targets(covers: Sequence[CoverView], readings: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """이름이 같은 줄 가운데 대상으로 서로 가려지지 않는 줄의 번호. 대상이 비었거나 다른 줄과 열쇠가 같다.

    판독이 없는 줄은 세지 않는다(따로 판독 없음으로 잡힌다).
    """
    keys = {c.number: target_key((readings.get(c.number) or {}).get("대상") or "") for c in covers
            if readings.get(c.number) is not None}
    count = Counter(keys.values())
    return [n for n, k in keys.items() if not k or count[k] > 1]


def same_name_splits(pieces: Iterable[PieceView], readings: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    """같은 조각 안에서 이름이 같은 세부보장이 서로 다른 값으로 갈리는 묶음. {조각번호/이름: [번호들]}.

    대상이 서로 다른 줄은 급부명이 "세부보장명(대상)"으로 갈리므로 갈림으로 세지 않는다. 대상으로 가려지지 않는 줄
    (unresolved_targets)끼리 값이 다를 때만 갈림이다.
    """
    out = {}
    for p in pieces:
        for covers in same_name_groups(p):
            values = [readings.get(c.number) for c in covers]
            if any(x is None for x in values):
                continue
            loose = set(unresolved_targets(covers, readings))
            rest = [readings[c.number] for c in covers if c.number in loose]
            if len({repr(sorted({k: x for k, x in normalized(v).items() if k != "대상"}.items())) for v in rest}) > 1:
                out[f"{p.number}/{covers[0].name}"] = [c.number for c in covers if c.number in loose]
    return out


def same_name_unlabeled(pieces: Iterable[PieceView], readings: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    """이름이 같은 세부보장이 있는데 대상이 비었거나 서로 같은 줄. {조각번호/이름: [번호들]}. 판정필요로 둔다."""
    out = {}
    for p in pieces:
        for covers in same_name_groups(p):
            loose = unresolved_targets(covers, readings)
            if loose:
                out[f"{p.number}/{covers[0].name}"] = loose
    return out


# ---------------------------------------------------------------------------
# 형과 종형 잇기
# ---------------------------------------------------------------------------

def variants_for(segment: str, variant_names: Sequence[str], common: str = "공통", in_kind: bool = False,
                 at_end: bool = False) -> list[str]:
    """조각의 형에 드는 종형 이름들.

    형 구간이 없는 문서(segment "")와 "공통" 조각은 그 요약서를 쓰는 모든 종형에 든다. 형이 적힌 조각은 종형명이
    그 형으로 시작하는 종형에만 든다(대상 설정의 종형명은 사업방법서 세목 표의 형 표기를 앞에 둔다. 예:
    "통합간편심사형 2형(…) 1종(…) 315간편심사형"은 "통합간편심사형" 조각을 쓴다).
    in_kind(tables.Layout.segment_in_kind. KB손해보험)이면 종 번호 뒤 괄호에 형을 적은 종형명("3종(간편심사형) 1형(…) …")도
    그 괄호 안의 글이 형과 같을 때 잇는다. 끄면 종 번호로 시작하는 종형은 형이 적힌 추출 단위와 이어지지 않는다.
    at_end(tables.Layout.segment_at_end. NH농협손해보험)이면 맨 끝 괄호에 형을 적은 종형명("5종(가나형(325간편심사형))")도 그 괄호 안의
    글이 형과 같을 때 잇는다.
    """
    if not segment or segment == common:
        return list(variant_names)
    key = _squash(segment)
    in_kinds = re.compile(rf"\d+종\({re.escape(key)}\)") if in_kind else None
    last = re.compile(rf"\d+종\(.*\({re.escape(key)}\)\)") if at_end else None
    return [n for n in variant_names
            if _squash(n).startswith(key) or (in_kinds is not None and in_kinds.match(_squash(n)))
            or (last is not None and last.fullmatch(_squash(n)))]


# ---------------------------------------------------------------------------
# 읽을 종: 한 급부 표 안에 종별 값이 함께 있는 요약서(삼성생명)
# ---------------------------------------------------------------------------
# 표 안의 종 표시. "[1종,2종]", "[3종]", "[1, 2종]", "[1/3종(가형)]". "[단, 3종(…)의 경우 …]" 같은 문장이나
# "[가나 수술(1-3종수술)]" 같은 이름 토막은 표시가 아니다
_KIND_MARK = re.compile(r"\[\s*((?:\d+\s*종?\s*[,·/~]\s*)*\d+\s*종)\s*(?:\([^()\[\]]*\))?\s*\]")
_KIND_NAME = re.compile(r"^\s*(\d+)\s*종\s*$")
_KIND_NUMBERS = re.compile(r"(\d+)\s*종?\s*(?:~\s*(\d+))?")


def kind_number(kind: str) -> int:
    """읽을 종("2종")의 번호. 꼴이 다르면 ValueError."""
    m = _KIND_NAME.match(kind or "")
    if not m:
        raise ValueError(f"읽을 종은 '2종' 꼴이어야 합니다: {kind!r}")
    return int(m.group(1))


_NOT_KIND = re.compile(r"\d+\s*(?=간편|회)")


def scope_kinds(text: str, by_segment: bool = False) -> frozenset[int]:
    """적용범위나 종 표시의 글자("1,2,3종", "1종,2종", "1/3종(가형)", "1~3종")가 가리키는 종 번호. 없으면 빈 집합.

    by_segment(for_kind와 같은 스위치. NH농협생명)이면 간편심사 유형과 지급 횟수의 숫자를 종 번호로 읽지 않는다("355간편가입형Ⅱ",
    "12회 확정지급형"). 끄면 숫자를 모두 종 번호로 읽는다."""
    body = re.sub(r"\([^()]*\)", "", text or "")
    if by_segment:
        body = _NOT_KIND.sub("", body)
    out: set[int] = set()
    for low, high in _KIND_NUMBERS.findall(body):
        out.update(range(int(low), int(high or low) + 1))
    return frozenset(out)


def cover_kinds(cover: CoverView, by_segment: bool = False) -> frozenset[int]:
    """세부보장 한 줄이 걸리는 종. 적용범위가 있으면 그것, 없으면 지급사유 칸의 종 표시들("[1/3종(…)] …[2/4종(…)] …")을
    모두 합친 것. 둘 다 없으면 빈 집합(모든 종에 걸린다). 지급금액 칸의 표시는 보지 않는다(값만 종마다 다르다).
    by_segment는 scope_kinds에 넘긴다."""
    if cover.only:
        return scope_kinds(cover.only, by_segment)
    found: set[int] = set()
    for m in _KIND_MARK.finditer(cover.reason or ""):
        found |= scope_kinds(m.group(1))
    return frozenset(found)


def kind_text(text: str, kind: int) -> str:
    """글자에서 다른 종의 토막을 뗀다. 줄마다 첫 종 표시 앞의 글은 두고, 표시 뒤의 토막(다음 표시나 줄 끝까지)은 그 표시가
    kind를 포함할 때만 둔다. 표시 글자와 토막 첫머리의 ":"는 뗀다. 표시가 없는 줄은 그대로다.

    "1년이내: [1종,2종] 800만원 [3종] 400만원"은 2종으로 "1년이내: 800만원"이 된다.
    """
    out = []
    for line in (text or "").split("\n"):
        marks = list(_KIND_MARK.finditer(line))
        if not marks:
            out.append(line)
            continue
        kept = [line[:marks[0].start()].rstrip()]
        for k, m in enumerate(marks):
            end = marks[k + 1].start() if k + 1 < len(marks) else len(line)
            if kind in scope_kinds(m.group(1)):
                kept.append(line[m.end():end].strip().lstrip(":：").strip())
        out.append(" ".join(x for x in kept if x))
    return "\n".join(out)


_KIND_SEGMENT = re.compile(r"^(\d+)종\([^()]+\)$")


def segment_kind(segment: str) -> int | None:
    """추출 단위의 형이 종 이름("2종(비갱신형)")이면 그 종 번호, 아니면 None."""
    m = _KIND_SEGMENT.match(_squash(segment))
    return int(m.group(1)) if m else None


def for_kind(pieces: Sequence[PieceView], kind: str, by_segment: bool = False) -> tuple[list[PieceView], list[str], list[int]]:
    """읽을 종의 조각들. (남은 조각, 뺀 세부보장 번호, 통째로 뺀 조각 순번).

    조각의 적용범위가 그 종을 포함하지 않으면 조각을 통째로 빼고, 세부보장의 적용범위(cover_kinds)가 그 종을 포함하지 않는
    줄은 뺀다. 남은 줄의 지급사유와 지급금액은 kind_text로 다른 종의 토막을 뗀다(번호와 이름, 쪽, 적용범위는 그대로). 남는
    줄이 없는 조각도 뺀다. 조각 지문(cover_fingerprint)은 이것이 아니라 원래 조각으로 만든다.
    by_segment이면 한 특약의 종마다 추출 단위가 따로이고 종이 추출 단위의 형인 형식(blocks.LifeLayout.kind. NH농협생명)이다. 형이 다른 종인
    추출 단위를 통째로 빼고, 형이 없는 추출 단위(종 구분 없이 표가 하나인 특약)는 둔다. 적용범위의 숫자는 scope_kinds의 by_segment로 읽는다.
    """
    n = kind_number(kind)
    kept: list[PieceView] = []
    dropped_covers: list[str] = []
    dropped_pieces: list[int] = []
    for p in pieces:
        scope = scope_kinds(p.only, by_segment)
        own = segment_kind(p.segment) if by_segment else None
        if (scope and n not in scope) or own not in (None, n):
            dropped_pieces.append(p.index)
            dropped_covers += [c.number for c in p.covers]
            continue
        covers = []
        for c in p.covers:
            kinds = cover_kinds(c, by_segment)
            if kinds and n not in kinds:
                dropped_covers.append(c.number)
                continue
            covers.append(replace(c, reason=kind_text(c.reason, n), amount=kind_text(c.amount, n)))
        if not covers:
            dropped_pieces.append(p.index)
            continue
        kept.append(replace(p, covers=tuple(covers)))
    return kept, dropped_covers, dropped_pieces


# ---------------------------------------------------------------------------
# 읽을 계약 단계: 한 특약 안에 계약 단계마다 표가 따로 있는 요약서(교보생명)
# ---------------------------------------------------------------------------
# 교보생명 요약서는 한 특약 안에서 "■ 최초계약" / "■ 갱신계약", "■ 보장형 계약" / "■ 연장전환형 계약" 줄이 표를 가르고,
# 추출 단위를 만드는 코드(blocks.py)가 그 단계 이름을 세부보장의 적용범위에 둔다. 같은 세부보장이 단계마다 되풀이되므로
# 정밀 비교는 가입 시점의 단계(최초계약, 보장형 계약) 하나만 읽는다.

def stage_of(cover: CoverView, by_segment: bool = False) -> str:
    """세부보장의 적용범위가 계약 단계 이름이면 그 이름. 종 표시("1,2종")이거나 적용범위가 없으면 "". by_segment는 scope_kinds에 넘긴다."""
    scope = (cover.only or "").strip()
    return scope if scope and not scope_kinds(scope, by_segment) else ""


def for_stages(pieces: Sequence[PieceView], stages: Sequence[str],
               by_segment: bool = False) -> tuple[list[PieceView], list[str], list[int]]:
    """읽을 계약 단계의 추출 단위들. (남은 추출 단위, 뺀 세부보장 번호, 통째로 뺀 추출 단위 순번).

    적용범위가 계약 단계 이름(stage_of)인데 stages(빈칸 무시)에 없는 세부보장을 뺀다. 적용범위가 없거나 종 표시인 줄은 두고,
    글자도 바꾸지 않는다(번호, 이름, 쪽, 적용범위, 주석 그대로). 남는 줄이 없는 추출 단위는 뺀다. stages가 비면 아무것도 빼지 않는다.
    by_segment(NH농협생명)는 적용범위의 숫자를 읽는 법이다(scope_kinds).
    """
    wanted = {_squash(s) for s in stages if s and s.strip()}
    if not wanted:
        return list(pieces), [], []
    kept: list[PieceView] = []
    dropped_covers: list[str] = []
    dropped_pieces: list[int] = []
    for p in pieces:
        covers = []
        for c in p.covers:
            stage = stage_of(c, by_segment)
            if stage and _squash(stage) not in wanted:
                dropped_covers.append(c.number)
                continue
            covers.append(c)
        if not covers:
            dropped_pieces.append(p.index)
            continue
        kept.append(replace(p, covers=tuple(covers)) if len(covers) < len(p.covers) else p)
    return kept, dropped_covers, dropped_pieces


# ---------------------------------------------------------------------------
# 내용 칸 하나인 표(DB손해보험)의 추출 단위
# ---------------------------------------------------------------------------

def for_layout(pieces: Sequence[PieceView], layout: Any, pages: Mapping[int, str] | None = None) -> list[PieceView]:
    """이름 칸과 내용 칸 둘뿐인 표(tables.Layout.content_heads)의 추출 단위에 기계 검사와 이름 검사의 기준을 켠다. 다른 형식은 그대로다.

    pages(tables.with_wait_notes를 거친 쪽 글자)에 특약별 날수가 있으면(NotedPage.riders) 그 특약의 추출 단위에 날수를 붙인다(guide_days).
    급부 표에 날수가 없는 특약의 값을 그 문단과 대조하고, 두 판독이 함께 면책을 빠뜨린 줄을 표시하려는 것이다. 적재와 교차 검증이 같은
    함수를 쓴다.
    """
    if not getattr(layout, "content_heads", ()):
        return list(pieces)
    listed: dict[str, set[int]] = {}
    for text in (pages or {}).values():
        for name, days in getattr(text, "riders", ()):
            listed.setdefault(name, set()).add(days)
    out = []
    for p in pieces:
        found = [listed.get(_squash(n), set()) for n in (p.names or (p.title,))]
        days = set().union(*found)
        out.append(replace(p, content=True, guide_days=next(iter(days)) if len(days) == 1 and all(found) else p.guide_days))
    return out


def pick_renewal(pieces: Sequence[PieceView], renewal: bool) -> list[PieceView]:
    """이름 끝의 "(비갱신형/갱신형)"을 두 이름으로 푼 추출 단위(tables.Layout.renewal_pairs)에서 종형이 가입하는 이름 하나만 남긴다.

    세만기 종형(renewal 거짓)은 표시를 뗀 이름, 갱신형 종형은 "(갱신형)" 이름이다. 세부보장이 하나라 세부보장 이름이 특약 이름과 같으면
    함께 바꾼다. 두 이름으로 풀지 않은 추출 단위("(갱신형)"만 적은 특약 따위)는 그대로다. 행을 만들기 직전에만 쓴다(조각 지문은 원래 추출
    단위로 맞춘다)."""
    out = []
    for p in pieces:
        pair = split_renewal(p.title)
        if not pair or tuple(map(_squash, pair)) != tuple(map(_squash, p.names)):
            out.append(p)
            continue
        name = p.names[1 if renewal else 0]
        covers = tuple(replace(c, name=name) if _squash(c.name) == _squash(p.names[0]) else c for c in p.covers)
        out.append(replace(p, names=(name,), covers=covers))
    return out


# ---------------------------------------------------------------------------
# 판독 값에서 시트 행 만들기
# ---------------------------------------------------------------------------

_RENEWAL = re.compile(r"\[갱신형\]|(?<!비)갱신형|【갱신계약】")


def is_renewal(name: str) -> bool:
    """특약 이름에 갱신형 표시가 있는가. 삼성화재는 "[갱신형]", 메리츠화재는 "갱신형 …", KB손해보험은 이름 끝(독립특별약관은
    "특별약관" 앞)의 "【갱신계약】"으로 적는다. 괄호 없이 쓴 "갱신계약"은 갱신형 표시로 보지 않는다."""
    return bool(_RENEWAL.search(_squash(name)))


def renews(name: str, piece: PieceView) -> bool:
    """그 추출 단위의 특약이 갱신형인가. 추출 단위에 갱신 여부가 적혀 있으면(PieceView.renewal) 그것, 아니면 이름의 표시로 정한다."""
    return is_renewal(name) if piece.renewal is None else piece.renewal


@dataclass
class Built:
    riders: list[dict[str, Any]] = field(default_factory=list)
    benefits: list[dict[str, Any]] = field(default_factory=list)
    numbers: dict[str, tuple[str, ...]] = field(default_factory=dict)   # 급부ID → 번호들
    skipped: dict[str, str] = field(default_factory=dict)              # 번호 → 행을 만들지 않은 사유
    skipped_riders: dict[str, str] = field(default_factory=dict)       # 특약명 → 특약 행(과 그 급부 행)을 만들지 않은 사유
    no_rows: dict[str, dict[str, Any]] = field(default_factory=dict)   # 행없음 줄 번호 → 남기는 정보(사유, 면책, 한도 구절)
    repeated: dict[str, int] = field(default_factory=dict)             # 요약서가 되풀이해 적어 만들지 않은 특약 이름 → 횟수
    cut_cleared: dict[str, str] = field(default_factory=dict)          # 행없음 판독 번호 → 감액을 행에 적지 않고 비운 사유(no_row_cut)
    notes: list[str] = field(default_factory=list)


def reading_of(v: Mapping[str, Any], cover: CoverView, piece: PieceView | None, name: str,
               target: str = "", docs: Mapping[str, Mapping[int, str]] | None = None) -> T.Reading:
    """판독 값을 table_rules.Reading으로 바꾼다. 한도와 감액예외는 원문 구절로 채운다.

    target을 주면 급부명이 table_rules와 같이 "이름(대상)"이 된다(Reading.label).
    """
    steps = tuple(T.Step(m, r) for m, r in (cut_steps(v) or ()))
    parts = [unit_basis(v, cover, piece, docs) or ""]
    if v.get("지급률곱"):
        parts.append(times_phrase(cover, piece) or "")
    parts += [limit_phrase(x, cover, piece) or "" for x in v.get("한도") or []]
    exception, _ = exception_cell(v, cover, piece)
    return T.Reading(
        name=name,
        target=target_text(target),
        percent=float(v["지급률"]) if v.get("꼴") == RATIO else 100.0,
        steps=steps,
        waiting_days=int(v.get("면책일수") or 0),
        limit=" / ".join(dict.fromkeys(p for p in parts if p)),
        exception=exception if steps else "",
    )


HOLD = "보류"
# 이름 칸에 든 지급사유 문장의 표시. 세부보장명에는 나오지 않는 말이다
# "해약환급금 미지급형"처럼 특약 이름에 든 "미지급"은 문장의 말이 아니다. 지급 방식을 이름에 붙인 "(수술회당지급)",
# "(80%이상,월지급형)"도 문장이 아니다
_SENTENCE_NAME = re.compile(r"(?<!미)(?<!회당)지급(?!형)|경우|되고|되었|확정시|로써|한하여")
# 지급 횟수를 괄호로 붙인 이름 "(매회지급)", "(상급종합병원, 매회지급)"(KB손해보험)도 문장이 아니다. 그 괄호만 떼고 본다. 괄호 밖의
# "매회지급"은 지급금액 칸의 글일 수 있어 그대로 걸린다
_EACH_TIME_TAG = re.compile(r"\((?:[^()]*,)?\s*매회지급\s*\)")
# 내용 칸 하나인 표(PieceView.content. DB손해보험)의 이름에 붙은 지급 조건 괄호: "(동일사고당 1회지급)", "(연간1회한,동일질병당1회지급)", "(1회지급)",
# "(1년감액지급)", "(소액암1년감액지급)", "(10년지급대상)"과 이름 앞의 "(남성의 경우)", "(여성의 경우)". 이 괄호만 떼고 본다
_CONTENT_TAG = re.compile(r"\((?:[^()]*,)?\s*(?:동일(?:사고|질병)당\s*)?1회\s*지급\s*\)|\([^()]{0,10}\d+년\s*감액\s*지급\)|\(\d+년\s*지급\s*대상\)"
                          r"|^\((?:남성|여성)의\s*경우\)")
_QUOTED = re.compile(r"「([^」]{2,40})」")
_DIAGNOSED = re.compile(r"(?:으로|로)\s*진단\s*확정")
_SUBJECT_HEAD = re.compile(r"(?:에|중|후|「|」|※|·)\s*")
_TAG = re.compile(r"\([^()]*\)")


def _reason_subjects(reason: str) -> list[tuple[str, int]]:
    """지급사유의 대상 낱말과 그 줄 번호. 「」 안의 말과 "…(으)로 진단확정"의 앞말(바로 앞의 "에", "중", "후" 뒤)."""
    out = []
    for k, line in enumerate((reason or "").split("\n")):
        out += [(_word(m.group(1)), k) for m in _QUOTED.finditer(line)]
        for m in _DIAGNOSED.finditer(line):
            head = line[:m.start()]
            if head.endswith("」"):
                continue
            word = _word(_SUBJECT_HEAD.split(head)[-1])
            if 2 <= len(word) <= 40:
                out.append((word, k))
    return out


def _subjects_in(part: str, reason: str) -> tuple[int, int]:
    """part(빈칸 뗀 이름)에 겹치지 않게 든 지급사유 대상 낱말의 수와, 그 낱말이 나온 지급사유 줄의 수. 긴 낱말부터 잡는다.
    길이가 같으면 글자 순, 줄 번호 순이다(실행할 때마다 순서가 바뀌면 결과가 달라진다)."""
    taken = [False] * len(part)
    found, lines = 0, set()
    for word, line in sorted(set(_reason_subjects(reason)), key=lambda x: (-len(x[0]), x)):
        at = part.find(word)
        while at >= 0 and any(taken[at:at + len(word)]):
            at = part.find(word, at + 1)
        if at >= 0:
            taken[at:at + len(word)] = [True] * len(word)
            found += 1
            lines.add(line)
    return found, len(lines)


_SQUARE = re.compile(r"\[[^\[\]]*\]")


def _glued_tag(part: str) -> str | None:
    """같은 괄호 꼬리표("(체증형)")가 두 번 이상 나오고, 그 가운데 하나 바로 뒤에 빈칸 없이 다른 이름이 이어지는가.

    대괄호 안의 하위 이름은 따로 본다. "가나(다라)마바보험금[가나(다라) 사아치료]"처럼 하위 이름이 특약 이름의 앞토막을
    되풀이하는 것은 원문 그대로의 한 이름이다. 그래서 대괄호 밖의 글(대괄호 토막을 뗀 것)과 대괄호 안의 글마다 꼬리표를 센다.
    대괄호 밖에서 "가암(체증형)나암(체증형)"처럼 붙은 이름은 그대로 걸린다.
    """
    for text in [_SQUARE.sub("", part)] + [m.group(0)[1:-1] for m in _SQUARE.finditer(part)]:
        ends: dict[str, list[int]] = {}
        for m in _TAG.finditer(text):
            ends.setdefault(m.group(0), []).append(m.end())
        for tag, at in ends.items():
            if len(at) > 1 and any(e < len(text) and not text[e].isspace() and text[e] not in "([/" for e in at):
                return tag
    return None


def broken_brackets(name: str) -> bool:
    """소괄호와 대괄호의 짝이 맞지 않는가. 원문에서 괄호 하나가 빠진 이름이다("가나(다라(마바)")."""
    depth = 0
    for ch in name or "":
        depth += ch in "(["
        depth -= ch in ")]"
        if depth < 0:
            return True
    return depth != 0


def _outside_groups(name: str) -> str:
    """이름에서 괄호 묶음(안에 든 묶음까지)을 모두 뗀 글."""
    while _TAG.search(name):
        name = _TAG.sub("", name)
    return name


def name_problem(cover: CoverView, piece: PieceView | None = None) -> str:
    """조각의 세부보장명으로 급부 행을 만들면 안 되는 사유. 괜찮으면 빈 글.

    급부ID는 이 이름으로 만들어 뒤에 고칠 수 없다(hum_담보매핑이 급부ID로 이어진다). 표 읽기가 이름을 잘못 낸 줄은 행을
    만들지 않고 보류로 남긴다. 조각 글자만 보고 정하므로 같은 문서를 다시 읽으면 같은 줄이 걸린다.
    - 이름 칸에 지급사유 문장: 이름에 "지급", "경우", "확정시" 같은 문장의 말이 있다(표 읽기에서 칸이 뒤바뀐 줄).
      "미지급형", "(수술회당지급)", "월지급형", "(매회지급)"처럼 이름에 붙은 지급 방식은 문장의 말로 보지 않는다.
    - 이름 여럿이 이어 붙음: 칸 안의 여러 줄(세부보장 여럿)을 표 읽기가 한 줄로 합친 이름. "/"로 가른 이름 토막마다 본다.
      ① 지급사유의 대상 낱말(「」 안의 말, "…(으)로 진단확정"의 앞말) 둘 이상이 겹치지 않게 이름에 들어 있고, 그 낱말들이
      지급사유의 서로 다른 줄에서 나왔다(세부보장마다 지급사유 문단이 따로 있다).
      ② 같은 괄호 꼬리표가 두 번 이상 나오고 그중 하나 바로 뒤에 빈칸 없이 다른 이름이 이어진다("가암(체증형)나암(체증형)").
    - 괄호 짝이 맞지 않음: 원문에서 괄호 하나가 빠진 이름(broken_brackets). 표 읽기는 빠진 자리가 분명한 것만 고친다
      (tables.mend_brackets). 이름을 정해야 ID를 만들 수 있다.
    piece가 내용 칸 하나인 표의 추출 단위(PieceView.content)면 이름의 지급 조건 괄호(_CONTENT_TAG)는 문장의 말로 보지 않고, ①은 괄호 밖의
    글로만 본다. 이 표의 이름은 이름 칸이나 세부보장 목록의 글자라, 괄호 안에 질병 이름을 늘어놓은 이름("체증형가나진단비(가암,나병)")이 있다.
    """
    content = piece is not None and piece.content
    plain = _EACH_TIME_TAG.sub("", cover.name or "")
    if piece is not None and hasattr(piece.house, "plain_name"):
        plain = piece.house.plain_name(plain)       # 흥국화재: "(5년간매월지급)"처럼 이름에 괄호로 붙인 지급 방식을 뗀다(heungkukfire.py). 한화손해보험은 "1년감액지급"
    if _SENTENCE_NAME.search(_CONTENT_TAG.sub("", plain) if content else plain):
        return f"{HOLD}: 이름 칸에 지급사유 문장이 들어 있음(표 읽기에서 칸이 뒤바뀜)"
    if broken_brackets(cover.name) and not (piece is not None and hasattr(piece.house, "odd_brackets") and piece.house.odd_brackets(cover.name)):
        return f"{HOLD}: 이름의 괄호 짝이 맞지 않음(원문에서 괄호가 빠짐)"
    for part in (cover.name or "").split("/"):
        found, lines = _subjects_in(_word(_outside_groups(part) if content else part), cover.reason)
        if (found >= 2 and lines >= 2) or _glued_tag(part):
            return f"{HOLD}: 세부보장 이름 여럿이 한 줄에 이어 붙음(표 읽기에서 칸 안의 줄이 합쳐짐)"
    return ""


def row_problem(v: Mapping[str, Any] | None, cover: CoverView, piece: PieceView,
                pages: Mapping[int, str] | None = None, docs: Mapping[str, Mapping[int, str]] | None = None) -> str:
    """이 판독 값으로 행을 만들 수 없는 사유. 만들 수 있으면 빈 글."""
    if v is None:
        return "판독 값 없음"
    form = v.get("꼴")
    if form == NO_ROW and v.get("행없음사유") not in NO_AMOUNT_BASIS:
        return f"스키마가 담지 못하는 꼴: {v.get('행없음사유')}"
    if form == UNKNOWN:
        return "모름"
    unknown = _unknown_fields(v)
    if unknown:
        return f"모름인 칸: {', '.join(sorted(unknown))}"
    if check_format(v):
        return "판독 값의 꼴이 틀림"
    problems, _ = machine_checks(cover, v, piece, pages, docs)
    if problems:
        return f"기계 검사: {'; '.join(problems)}"
    return ""


def no_row_info(v: Mapping[str, Any], cover: CoverView, piece: PieceView | None) -> dict[str, Any]:
    """행없음 줄에서도 남기는 정보: 사유, 면책일수, 보장개시일, 한도(원문 구절)."""
    unknown = _unknown_fields(v)
    out: dict[str, Any] = {"행없음사유": v.get("행없음사유") or ""}
    for name in ("면책일수", "보장개시일"):
        out[name] = None if name in unknown else v.get(name)
    out["한도"] = None if "한도" in unknown else \
        [limit_phrase(x, cover, piece) or f"{x['앞말']} {x['수']}{x['단위']}" for x in v.get("한도") or []]
    return out


RenewalYears = int | Mapping[str, int] | None


def years_for(name: str, renewal_years: RenewalYears) -> int | None:
    """그 특약의 갱신주기년. renewal_years는 모든 갱신형 특약에 같은 값(정수)이나 {특약명: 값}(빈칸 무시로 찾는다)."""
    if renewal_years is None or isinstance(renewal_years, int):
        return renewal_years
    if name in renewal_years:
        return renewal_years[name]
    keyed = {_squash(k): x for k, x in renewal_years.items()}
    return keyed.get(_squash(name))


def build_rows(variant_id: str, pieces: Sequence[PieceView], readings: Mapping[str, Mapping[str, Any]],
               renewal_years: RenewalYears = None, pages: Mapping[int, str] | None = None,
               docs: Mapping[str, Mapping[int, str]] | None = None) -> Built:
    """판정이 끝난 판독 값(번호 → 값)으로 sys_특약, sys_급부 행을 만든다.

    - 특약 행: 조각의 특약명들마다 하나(table_rules.build_rows와 같다). 같은 이름이 또 나오면 table_rules.id_name이
      "(선택계약)" 같은 구분을 붙인 이름으로 ID를 만든다. 담보구분은 조각 파일의 주계약 표시가 참이거나(구분을 "주계약"으로
      적는 KB라이프생명) 구분이 기본계약이면 주계약이다.
    - 갱신형 특약: 이름에 갱신형 표시가 있으면 갱신여부를 참으로 하고 renewal_years(사람이 정한 값. 정수 하나나
      {특약명: 값})의 주기를 적는다. 그 특약의 주기가 없으면 특약 행과 그 급부 행을 만들지 않고 skipped_riders에 사유를
      남기고 notes에 수를 센다. 이름은 ID를 만들 이름 목록(id_name)에 그대로 넣어, 나중에 주기를 주어 다시 만들어도
      다른 특약의 ID가 바뀌지 않는다.
    - 급부 행: 가입금액비율은 table_rules.benefit_row(가입금액 100만원당 지급률), 금액은 그 행의 기준가입금액,
      기준지급금액, 지급기준구분을 판독 값으로 바꾼다. 행없음 줄은 행없음사유가 NO_AMOUNT_BASIS에 있으면 금액 없는 급부
      행이 된다: 지급기준구분은 묶은 값(차등지급, 실손보상, 분할지급, 현물급부), 두 금액은 비우고, 면책기간일수, 지급횟수제한
      (한도 구절), 근거 쪽은 읽은 대로 채운다. 감액 네 열과 감액예외는 2026-12-14 부터 금액 행과 같은 규칙으로 채운다(보험금 대비
      비율). 감액을 적을 수 없는 판독(no_row_cut: 두 판독이 다름, 숫자 검사, 비율을 계산할 수 없음)은 감액만 비우고 행은 만들며
      cut_cleared에 사유를 남긴다. 감액 때문에 급부 행이 빠지지는 않는다.
      급부ID 규칙은 table_rules와 같다(ids.benefit_id).
      이름이 여럿인 조각에 세부보장이 하나면 급부 이름을 특약 이름으로 바꿔 적는다(table_rules와 같다).
    - 되풀이한 특약 행: 같은 요약서에 이름과 구분(담보구분)이 같은 특약 행이 또 나오고, 그 행의 급부 행이 근거문서쪽수와
      띄어쓰기를 뺀 모든 값에서 앞의 행과 같으면, 둘째 행은 별개 특약이 아니다. 특약 행도 급부 행도 만들지 않고(앞 행의
      특약ID와 급부ID는 그대로) skipped에 "되풀이" 사유를 남기고 notes에 수를 센다. 값이 하나라도 다르면 위처럼 구분을 붙여
      별개 특약으로 만든다. 둘째 행의 특약ID 몫은 id_name으로 그대로 쓴 것으로 셈해, 셋째 행 이후의 ID는 바뀌지 않는다.
    - 행을 만들 수 없는 줄(행없음사유가 "그밖"인 줄, 모름, 기계 검사에 걸린 줄)은 skipped에 사유를 남긴다. 행없음 줄은
      행이 되든 안 되든 no_rows에 사유, 면책일수, 보장개시일, 한도 구절을 남긴다. 표 읽기가 이름을 잘못 낸 줄(name_problem)은 판독 값과 상관없이 "보류"로 남긴다.
      특약명들 가운데 괄호 짝이 맞지 않는 이름(broken_brackets)이 있는 추출 단위는 특약 행을 만들지 않고 세부보장마다 "보류"로 남긴다.
    - 한 조각 안에 이름이 같은 세부보장이 여럿이면, 대상이 모두 있고 서로 다를 때 줄마다 "세부보장명(대상)"으로 급부
      행을 만든다(table_rules의 원시급부명 규칙). 대상으로 가려지지 않으면 삼성화재 적재(job._drop_repeats)처럼 행이
      글자까지 같을 때만 하나를 남기고 번호를 모두 단다. 값이 다르거나 그중 하나라도 행을 만들 수 없으면 그 이름의
      줄은 모두 행을 만들지 않는다.
    """
    out = Built()
    docs = _with_summary(pages, docs)       # 지급단위근거가 가리키는 문서별 쪽 글자(다른 문서는 docs로 받는다)
    readings, out.cut_cleared = _no_row_cuts(pieces, readings, pages)
    taken: set[str] = set()
    firsts: dict[str, list[tuple[dict[str, Any], str, bool, list[dict[str, Any]], list]]] = {}   # 이름 → 만든 특약, 그 급부 행, 세부보장 요약
    lost = 0                    # 갱신주기년이 없어 뺀 특약에 걸린 세부보장 줄 수(특약마다 센다)
    for piece in pieces:
        names = piece.names or (piece.title,)
        role = "주급부" if len(piece.covers) == 1 else "대등복합"
        # 특약 이름의 괄호 짝이 맞지 않으면(원문에서 괄호가 빠짐) 특약ID를 만들 수 없다. 그 추출 단위는 특약 행도 만들지 않는다
        rider_hold = (f"{HOLD}: 특약 이름의 괄호 짝이 맞지 않음(원문에서 괄호가 빠짐)"
                      if any(broken_brackets(n) for n in names) else "")
        problems = {c.number: rider_hold or name_problem(c, piece) or row_problem(readings.get(c.number), c, piece, pages, docs)
                    for c in piece.covers}
        for c in piece.covers:
            if problems[c.number]:
                out.skipped[c.number] = problems[c.number]
            v = readings.get(c.number)
            if v is not None and v.get("꼴") == NO_ROW:
                out.no_rows[c.number] = no_row_info(v, c, piece)
        if rider_hold:
            continue
        groups: dict[str, list[CoverView]] = {}
        for c in piece.covers:
            groups.setdefault(_squash(c.name), []).append(c)
        labelled = {key: len(covers) > 1 and not unresolved_targets(covers, readings)
                    for key, covers in groups.items()}
        sig = _piece_sig(piece, problems, readings)
        for name in names:
            # 같은 이름이 또 나오기 전에 먼저 나온 특약이 있었는지 본다(id_name이 taken에 이름을 넣기 전에)
            seen = firsts.get(name, ()) if name in taken else ()
            key_name = T.id_name(name, piece.label, taken)
            renewal = renews(name, piece)
            years = years_for(name, renewal_years) if renewal else None
            if renewal and years is None:
                out.skipped_riders[name] = "갱신형 특약인데 갱신주기년이 없음(사람이 정할 값)"
                lost += len(piece.covers)
                continue
            for prev_rider, prev_label, prev_main, prev_rows, prev_sig in seen:
                if (prev_label, prev_main) != (piece.label, piece.main):
                    continue
                trial = Built()
                _emit(trial, prev_rider, name, piece, names, role, groups, labelled, problems, readings, docs)
                if _same_piece(trial.benefits, prev_rows, sig, prev_sig):
                    # 요약서가 같은 특약 행을 되풀이해 적었다. 둘째 행은 별개 특약이 아니므로 만들지 않는다.
                    # key_name은 이미 taken에 넣었다. 셋째 행부터 붙는 구분이 둘째 행을 만들 때와 같아 ID가 바뀌지 않는다
                    why = (f"{REPEAT}: 같은 요약서에 같은 이름, 같은 구분의 특약 행이 값까지 같게 앞에서 나옴"
                           f"(특약ID {prev_rider['특약ID']})")
                    out.repeated[name] = out.repeated.get(name, 0) + 1
                    for c in piece.covers:
                        out.skipped.setdefault(c.number, why)
                    break
            else:
                rider = T.rider_row(variant_id, name, T.MAIN_LABEL if piece.main else piece.label, years, key_name)
                if renewal:
                    rider["갱신여부"] = True
                    rider["갱신주기년"] = years
                out.riders.append(rider)
                before = len(out.benefits)
                _emit(out, rider, name, piece, names, role, groups, labelled, problems, readings, docs)
                firsts.setdefault(name, []).append((rider, piece.label, piece.main, out.benefits[before:], sig))
    _drop_clashes(out)
    if out.skipped_riders:
        examples = ", ".join(list(out.skipped_riders)[:3])
        out.notes.append(f"갱신주기년이 없어 뺀 갱신형 특약 {len(out.skipped_riders)}개, 그 특약의 세부보장 {lost}줄"
                         f"(사람이 정할 값). 예: {examples}")
    if out.repeated:
        examples = ", ".join(list(out.repeated)[:3])
        out.notes.append(f"요약서가 같은 특약 행을 되풀이해 적어 둘째 행부터 만들지 않은 특약 {sum(out.repeated.values())}개"
                         f"(이름, 구분, 급부 값이 같고 근거문서쪽수와 띄어쓰기만 다름). 예: {examples}")
    kinds = Counter(why.split(":", 1)[0].split("(", 1)[0] for why in out.skipped.values())
    if kinds:
        out.notes.append("행을 만들지 않은 줄: " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
    return out


REPEAT = "되풀이"


def _squash_values(row: Mapping[str, Any]) -> dict[str, Any]:
    """되풀이인지 가리려고 급부 행을 비교할 때 쓰는 값. 근거문서쪽수를 빼고, 글자 값은 띄어쓰기를 없앤다."""
    return {k: (re.sub(r"\s+", "", v) if isinstance(v, str) else v) for k, v in row.items() if k != "근거문서쪽수"}


def _squash_any(v: Any) -> Any:
    if isinstance(v, str):
        return re.sub(r"\s+", "", v)
    if isinstance(v, Mapping):
        return {k: _squash_any(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_squash_any(x) for x in v]
    return v


def _piece_sig(piece: PieceView, problems: Mapping[str, str], readings: Mapping[str, Mapping[str, Any]]) -> list:
    """추출 단위의 세부보장별 이름, 지급사유, 지급금액, 행을 만들 수 있는지, 판정이 끝난 값(쪽 번호는 뺀다). 띄어쓰기는 없앤다."""
    return [[_squash_any([c.name, c.reason, c.amount, c.only]), bool(problems[c.number]),
             _squash_any({k: x for k, x in (readings.get(c.number) or {}).items() if k not in ("쪽", "면책근거쪽")})]
            for c in piece.covers]


def _same_piece(a: Sequence[Mapping[str, Any]], b: Sequence[Mapping[str, Any]], sig_a: list, sig_b: list) -> bool:
    """같은 특약 행을 되풀이한 것인가. 급부 행이 있으면 근거문서쪽수와 띄어쓰기를 뺀 값이 모두 같을 때,
    급부 행이 둘 다 없으면(검수 대기 따위) 세부보장의 원문 글자와 판정 값이 같을 때."""
    if a or b:
        return ([x[1] for x in sig_a] == [x[1] for x in sig_b] and len(a) == len(b)
                and all(_squash_values(x) == _squash_values(y) for x, y in zip(a, b)))
    return sig_a == sig_b


def _emit(out: Built, rider: Mapping[str, Any], name: str, piece: PieceView, names: Sequence[str], role: str,
          groups: Mapping[str, Sequence[CoverView]], labelled: Mapping[str, bool], problems: Mapping[str, str],
          readings: Mapping[str, Mapping[str, Any]], docs: Mapping[str, Mapping[int, str]] | None) -> None:
    """한 특약(rider)에 이 추출 단위의 세부보장들로 급부 행을 만들어 out에 넣는다."""
    for key, covers in groups.items():
        if labelled[key]:
            for c in covers:
                if not problems[c.number]:
                    _add(out, rider, readings[c.number], c, piece, role, c.name,
                         readings[c.number].get("대상") or "", docs)
            continue
        rows = []
        for c in covers:
            if problems[c.number]:
                rows = []
                break
            label = name if len(names) > 1 and len(piece.covers) == 1 else c.name
            rows.append((c, _row(rider, readings[c.number], c, piece, role, label, docs=docs)))
        if len(covers) > 1:
            blocked = any(problems[c.number] for c in covers)
            distinct = {repr(sorted(r.items())) for _, r in rows}
            if blocked or len(distinct) > 1:
                why = "그중 행을 만들 수 없는 줄이 있음" if blocked else "값이 서로 다름"
                nums = [c.number for c in covers]
                for n in nums:
                    out.skipped.setdefault(n, f"이름이 같은 세부보장({', '.join(nums)})의 {why}. 급부ID가 겹침")
                continue
        for _, row in rows[:1]:
            out.benefits.append(row)
            bid = row["급부ID"]
            out.numbers[bid] = tuple(dict.fromkeys(out.numbers.get(bid, ()) + tuple(x.number for x, _ in rows)))


def _no_row_cuts(pieces: Sequence[PieceView], readings: Mapping[str, Mapping[str, Any]],
                 pages: Mapping[int, str] | None) -> tuple[dict[str, Mapping[str, Any]], dict[str, str]]:
    """금액 없는 급부 행이 될 행없음 판독의 감액을 행에 적을 수 있는지 본다(no_row_cut). 적을 수 없으면 그 판독의 감액 세 항목만
    비운 판독 값으로 바꾸고 사유를 돌려준다. 행을 만드는 유형과 "그밖" 행없음 판독은 그대로 둔다."""
    out = dict(readings)
    cleared: dict[str, str] = {}
    for piece in pieces:
        for c in piece.covers:
            v = readings.get(c.number)
            if v is None or v.get("꼴") != NO_ROW or v.get("행없음사유") not in NO_AMOUNT_BASIS:
                continue
            why = no_row_cut(v, c, piece, pages)
            if why:
                out[c.number] = _without_cut(v)
                cleared[c.number] = why
    return out, cleared


def _row(rider: Mapping[str, Any], v: Mapping[str, Any], cover: CoverView, piece: PieceView, role: str, label: str,
         target: str = "", docs: Mapping[str, Mapping[int, str]] | None = None) -> dict[str, Any]:
    row = T.benefit_row(rider["특약ID"], reading_of(v, cover, piece, label, target, docs), role, cover.page)
    if v["꼴"] == AMOUNT:
        row.update({"기준가입금액만원": float(v["기준가입금액만원"]), "기준지급금액만원": float(v["지급액만원"]),
                    "지급기준구분": AMOUNT})
    elif v["꼴"] == NO_ROW:
        # benefit_row가 채운 가입금액비율 100%를 남기면 그럴듯한 가짜 값이 된다. 빠뜨리면 형식 검사(validate)가 잡는다.
        # 감액과 감액예외는 금액 행과 같이 reading_of가 채운다(보험금 대비 비율. 적을 수 없는 판독은 build_rows가 미리 비웠다)
        row.update({"기준가입금액만원": None, "기준지급금액만원": None, "지급기준구분": NO_AMOUNT_BASIS[v["행없음사유"]]})
    return row


def _add(out: Built, rider: Mapping[str, Any], v: Mapping[str, Any], cover: CoverView, piece: PieceView, role: str,
         label: str, target: str, docs: Mapping[str, Mapping[int, str]] | None = None) -> None:
    row = _row(rider, v, cover, piece, role, label, target, docs)
    out.benefits.append(row)
    bid = row["급부ID"]
    out.numbers[bid] = tuple(dict.fromkeys(out.numbers.get(bid, ()) + (cover.number,)))


def _drop_clashes(out: Built) -> None:
    """조각이 달라도 급부ID가 같아지는 행(이름의 구두점만 다른 경우 따위). 글자까지 같으면 하나만, 다르면 모두 뺀다."""
    by_id: dict[str, list[dict[str, Any]]] = {}
    for row in out.benefits:
        by_id.setdefault(row["급부ID"], []).append(row)
    kept = []
    for bid, rows in by_id.items():
        if len({repr(sorted(r.items())) for r in rows}) > 1:
            for n in out.numbers.pop(bid, ()):
                out.skipped.setdefault(n, "다른 세부보장과 급부ID가 겹치고 값이 다름")
            continue
        kept.append(rows[0])
    out.benefits = kept


def final_readings(lines: Iterable[Mapping[str, Any]], a_name: str, b_name: str) -> dict[str, dict[str, Any]]:
    """견줌 결과 파일(scripts/compare_readers.py의 값 파일)의 줄에서 판정이 끝난 값을 고른다.

    판정이 "확정"이면 판독 A의 값(두 값이 같다), a_name이나 b_name이면 그 판독의 값, "수정"이면 판정값 칸의 값이다.
    판정이 비었거나 "검토 대기"인 줄은 넣지 않는다.

    판정 값이 행없음이면 감액을 두 판독이 같게 읽었는지 다시 본다(no_row_cut_agreed). 같지 않으면 감액 세 항목을 모름으로 두어
    금액 없는 급부 행의 감액을 비우게 한다(행은 만든다. build_rows).
    """
    out = {}
    for line in lines:
        verdict = line.get("판정") or ""
        if verdict == CONFIRMED or verdict == a_name:
            value = line.get(a_name)
        elif verdict == b_name:
            value = line.get(b_name)
        elif verdict == "수정":
            value = line.get("판정값")
        else:
            continue
        if isinstance(value, Mapping):
            blanks = [{"칸": k, "이유": "값 파일에서 생략"} for k in value.get("모름칸") or []]
            if value.get("꼴") == NO_ROW and not no_row_cut_agreed(line, a_name, b_name, value):
                had = {b["칸"] for b in blanks}
                blanks += [{"칸": k, "이유": CUT_NOT_AGREED} for k in CUT_FIELDS if k not in had]
            out[line["번호"]] = {**DEFAULTS, **{k: v for k, v in value.items() if k in _KEYS}, "모름": blanks,
                                 "번호": line["번호"], "쪽": int(value.get("쪽") or line.get("쪽") or 0)}
    return out


CUT_NOT_AGREED = "두 판독과 판정 값의 감액이 같지 않음"


def _cut_key(value: Mapping[str, Any]) -> tuple | None:
    """값 파일에 적힌 판독 값의 감액 세 항목을 비교할 열쇠. 감액은 (개월, 값, 값기준)을 짧은 기간부터, 감액대상과 감액예외는
    공백과 따옴표를 뗀 낱말(normalized와 같은 다듬기)이다. 감액 세 항목 가운데 하나라도 모름칸에 있으면 None.

    유형(꼴)이 모름인 판독도 감액을 적고 감액을 모름칸에 넣지 않았으면 그 값을 쓴다(현대해상의 종별 금액 세부보장은 두 판독이
    유형을 모름으로 두고 감액은 적었다). 받는 비율로 바꾸지 않고 적힌 대로 비교하므로 유형과 지급률에 따라 열쇠가 달라지지 않는다.
    """
    if set(value.get("모름칸") or []) & set(CUT_FIELDS):
        return None
    cuts = tuple(sorted((T._months(int(c["기간"]), c["단위"])[0], float(c["값"]), c["값기준"]) for c in value.get("감액") or []))
    excepts = tuple(sorted({_word(e["대상"]) for e in value.get("감액예외") or []}))
    return cuts, _word(value.get("감액대상", "")), excepts


def no_row_cut_agreed(line: Mapping[str, Any], a_name: str, b_name: str, value: Mapping[str, Any]) -> bool:
    """행없음 판정 값의 감액(감액, 감액대상, 감액예외)을 두 판독이 같게 읽었는가.

    2026-12-14 에 행없음 판독도 감액을 비교하게 했다(NO_ROW_FIELDS). 두 판독이 모두 행없음이고 비교 결과(일치)에 감액 세 항목이
    있으면 그 비교를 거쳐 판정한 건이다: 확정이면 두 값이 같고, 판독 이름이나 수정이면 메인 세션이 감액까지 보고 정했다. 그 전에
    만든 값 파일은 행없음 판독의 감액을 비교하지 않았으므로(판정이 확정이어도 감액은 다를 수 있다), 두 판독 값과 판정 값의 감액 세
    항목이 적힌 대로 같을 때만(_cut_key) 같게 읽은 것으로 본다. 한쪽 판독이 없거나 감액을 모름으로 두었으면 같지 않다.
    """
    a, b = line.get(a_name), line.get(b_name)
    if not (isinstance(a, Mapping) and isinstance(b, Mapping)):
        return False
    state = line.get("일치") or {}
    if a.get("꼴") == b.get("꼴") == NO_ROW and all(k in state for k in CUT_FIELDS):
        return True
    keys = [_cut_key(x) for x in (a, b, value)]
    return keys[0] is not None and keys[0] == keys[1] == keys[2]


def stored_value(v: Mapping[str, Any]) -> dict[str, Any]:
    """값 파일(data/crosscheck)에 적을 판독 값. 모름의 이유(판독자가 쓴 글)는 빼고 칸 이름만 남긴다."""
    out = {k: v[k] for k in ("쪽", "면책근거쪽") + FIELDS if k in v}
    if v.get("지급단위근거") is not None:
        out["지급단위근거"] = v["지급단위근거"]
    out["모름칸"] = sorted({b["칸"] for b in v.get("모름") or []})
    return out
