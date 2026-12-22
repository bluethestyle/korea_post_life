"""시트에 쓰기 전에 행을 점검한다. 글자 그대로 확인되는 것은 코드가 먼저 본다."""
from __future__ import annotations

import re
from typing import Any

from . import kcd, roles
from .schema import TABS

# 표준담보 사전의 보장대분류(화면 순서). site/compare.py 의 GROUP_ORDER 와 매핑 선택지 표(extract/mapping.py)가 이 차례를 쓴다.
# 공통보장 뒤의 아홉은 2026-12-02 사전 확장(재해와 상해, 사망, 장해까지 전 담보)에서 더했다
DICTIONARY_GROUPS: tuple[str, ...] = (
    "암보장", "뇌혈관보장", "심장보장", "뇌심장보장", "공통보장", "특정질병보장", "치매간병보장", "상해보장", "장해보장",
    "사망보장", "어린이보장", "임신출산보장", "치아보장", "비용배상보장",
)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")

ALLOWED: dict[tuple[str, str], set[str]] = {
    # 인수기준비교와 관문전용은 같은 뜻의 새 값과 옛 값이다. 옛 값은 대상 설정과 행 패키지에 남아 있어 빼지 않는다(roles.py)
    ("sys_상품종형", "비교역할구분"): set(roles.ALLOWED),
    ("sys_상품종형", "심사유형"): {"일반심사", "간편심사"},
    ("sys_상품종형", "갱신유형"): {"비갱신", "갱신"},
    # 서면: 진단서나 소견서 같은 서면에 적힌 소견만. 서면과 진료기록부: 진료기록부에 적고 환자에게 설명하거나 권유한 소견까지
    ("sys_상품종형", "고지소견범위"): {"서면", "서면과 진료기록부"},
    ("sys_특약", "담보구분"): {"주계약", "의무특약", "선택특약"},
    ("sys_급부", "급부역할"): {"주급부", "부수급부", "대등복합"},
    # 비어 있으면 금액으로 본다. 뒤의 넷은 금액 하나로 담기지 않는 꼴(NO_AMOUNT_BASES)
    ("sys_급부", "지급기준구분"): {"금액", "가입금액비율", "차등지급", "실손보상", "분할지급", "현물급부"},
    ("sys_보험료예시", "성별"): {"M", "F"},
    # 안내장: 우체국 상품 안내장의 특약별 보험료 표(2026-12-02 추가)
    ("sys_보험료예시", "출처구분"): {"요약서", "계산기", "안내장"},
    # 합산연동: 대상 묶음의 가입금액 합계 ≤ 기준 묶음의 가입금액 합계 x 제약수치(비율). 가입불가: 그 종형에서 가입할 수 없는 특약
    # (기준특약ID는 주계약). 둘 다 2026-12-02 추가
    ("sys_결합제약", "제약유형"): {"의무부가", "배타선택", "최대연동", "선행가입", "합산연동", "가입불가"},
    ("sys_결합제약", "제약단위"): {"비율", "만원", "건수"},
    ("sys_급부질병코드", "포함여부"): {"Y", "N"},
    ("sys_시장동향", "분류유형"): {
        "배타적사용권", "신담보출시", "상품개정", "판매중지",
        "간편고지완화", "한도한시상향", "제도변화",
    },
    ("sys_시장동향", "수집경로"): {"검색", "RSS", "게시판"},
    ("sys_작업로그", "작업단계"): {"추출", "코드대조", "판정", "재추출", "사람검토이관"},
    ("sys_작업로그", "결과"): {"통과", "반려", "보류"},
    # 검사, 장해, 사망, 생활자금, 비용은 2026-12-02 사전 확장(재해와 상해, 사망, 장해까지 전 담보)에서 더했다
    ("hum_표준담보사전", "급부유형"): {"진단", "수술", "입원", "통원", "치료", "검사", "장해", "사망", "생활자금", "비용"},
    # 차례는 DICTIONARY_GROUPS(화면 순서). 앞의 다섯 밖은 2026-12-02 사전 확장에서 더했다
    ("hum_표준담보사전", "보장대분류"): set(DICTIONARY_GROUPS),
    ("hum_담보매핑", "검토상태"): {"자동확정", "대기", "승인", "수정", "오류", "대상외"},
    ("hum_기준값", "기준분류"): {"법정한도", "색상기준", "판정구간", "대표조건", "표시문구"},
}


# 표준담보 사전의 비교기준단위만원(같은 보장금액 기준 비교의 기준 지급액, docs/planning.md 의 hum_표준담보사전)이 가질 수 있는 값과
# 급부유형별 상한. 시드 테스트(tests/test_seed.py)와 셀 수정 도구(scripts/apply_cell_fixes.py)가 함께 쓴다. 시트에 쓰기 전의
# 형식 검사(check_row)에는 넣지 않는다.
DICTIONARY_UNIT_STEPS: tuple[float, ...] = (1.0, 10.0, 100.0, 1000.0)
DICTIONARY_UNIT_MAX: dict[str, float] = {
    "진단": 1000.0, "수술": 100.0, "입원": 1.0, "통원": 1.0, "치료": 1000.0, "검사": 10.0, "장해": 1000.0, "사망": 1000.0,
    "생활자금": 1000.0, "비용": 1000.0,
}


def dictionary_unit_problem(benefit_type: Any, unit: Any) -> str | None:
    """표준담보 사전의 비교기준단위만원이 단계(DICTIONARY_UNIT_STEPS)와 급부유형 상한(DICTIONARY_UNIT_MAX)에 맞지 않으면 그 이유."""
    if isinstance(unit, bool) or unit not in DICTIONARY_UNIT_STEPS:
        return f"비교기준단위만원은 {', '.join(f'{s:g}' for s in DICTIONARY_UNIT_STEPS)} 가운데 하나입니다: {unit!r}"
    top = DICTIONARY_UNIT_MAX.get(benefit_type)
    if top is None:
        return f"급부유형의 비교 단위 상한이 정해져 있지 않습니다: {benefit_type!r}"
    if unit > top:
        return f"비교기준단위만원이 급부유형 {benefit_type}의 상한 {top:g}을 넘습니다: {unit!r}"
    return None


# 제약묶음키를 쓰는 제약유형. 선행가입은 같은 종형, 같은 대상특약, 같은 묶음키의 행 가운데 하나만 충족하면 되고(기준 특약 중 하나 이상),
# 의무부가는 같은 종형, 같은 기준특약, 같은 묶음키의 행 가운데 하나만 가입하면 된다(대상 특약 중 하나 이상). 합산연동은 같은 종형,
# 같은 묶음키의 행들의 기준특약ID 집합(기준 묶음)과 대상특약ID 집합(대상 묶음)을 가리킨다
GROUPED_KINDS: tuple[str, ...] = ("선행가입", "의무부가", "합산연동")


# 지급기준구분 가운데 두 금액을 비우는 값. 이 값의 급부는 금액 하나로 비교할 수 없다. 감액(감액개월과 감액지급률 두 구간,
# 감액예외)은 2026-12-14 부터 금액 행과 같은 규칙으로 읽은 대로 채운다(실무자 답 "감액을 적는다". 그 전에는 반드시 비웠다)
NO_AMOUNT_BASES: tuple[str, ...] = ("차등지급", "실손보상", "분할지급", "현물급부")
_AMOUNT_COLS = ("기준가입금액만원", "기준지급금액만원")


def _type_ok(value: Any, kind: str) -> bool:
    if kind == "str":
        return isinstance(value, str)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "date":
        return isinstance(value, str) and bool(_DATE.match(value))
    if kind == "datetime":
        return isinstance(value, str) and bool(_DATETIME.match(value))
    return False


def check_row(tab_name: str, row: dict[str, Any]) -> list[str]:
    """문제 목록을 돌려준다. 비어 있으면 통과."""
    tab = TABS[tab_name]
    problems: list[str] = []
    for extra in set(row) - set(tab.header):
        problems.append(f"정의되지 않은 열: {extra}")
    for col in tab.columns:
        value = row.get(col.name)
        if value is None or value == "":
            if col.required:
                problems.append(f"필수 열이 비어 있음: {col.name}")
            continue
        if not _type_ok(value, col.type):
            problems.append(f"자료형이 다름: {col.name}={value!r} (기대 {col.type})")
            continue
        allowed = ALLOWED.get((tab_name, col.name))
        if allowed and value not in allowed:
            problems.append(f"허용값이 아님: {col.name}={value!r}")
    problems.extend(_logic(tab_name, row))
    return problems


def _logic(tab_name: str, row: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if tab_name == "sys_가입조건":
        lo, hi = row.get("최저가입나이"), row.get("최고가입나이")
        if isinstance(lo, int) and isinstance(hi, int) and lo > hi:
            out.append(f"최저가입나이({lo})가 최고가입나이({hi})보다 큼")
    if tab_name == "sys_상품종형":
        if row.get("심사유형") == "간편심사" and row.get("고지최근소견개월") in (None, ""):
            out.append("간편심사인데 고지 요건이 비어 있음")
        if row.get("갱신유형") == "갱신" and row.get("갱신주기년") in (None, ""):
            out.append("갱신형인데 갱신주기년이 비어 있음")
        names, count = row.get("고지중대질병목록"), row.get("고지중대질병수")
        if isinstance(names, str) and names.strip():
            items = [n.strip() for n in names.split(",")]
            if not all(items):
                out.append(f"고지중대질병목록에 빈 항목이 있음: {names!r}")
            elif isinstance(count, int) and not isinstance(count, bool) and len(items) != count:
                out.append(f"고지중대질병목록의 질병 수({len(items)})가 고지중대질병수({count})와 다름")
        start, end = row.get("적용시작일"), row.get("판매종료일")
        if start and end and str(end) < str(start):
            out.append("판매종료일이 적용시작일보다 앞섬")
        if row.get("비교역할구분") == roles.PRECISE:
            # 관문 표시에만 쓰는 종형 때문에 선택 열로 둔 값이지만, 정밀 비교에서는 색상 규칙에 필요하다
            for name in ("환급유형", "납입면제적용", "요약서해시"):
                if row.get(name) in (None, ""):
                    out.append(f"정밀비교 종형인데 {name}이(가) 비어 있음")
    if tab_name == "sys_특약":
        if row.get("갱신여부") is True and row.get("갱신주기년") in (None, ""):
            out.append("갱신형 특약인데 갱신주기년이 비어 있음")
    if tab_name == "sys_급부":
        basis = row.get("지급기준구분")
        if basis in NO_AMOUNT_BASES:
            # 두 금액을 읽지 않은 유형이다. 값이 남아 있으면 덮어쓰기를 빠뜨린 행이다. 감액은 아래에서 금액 행과 같은 검사를 받는다
            for name in _AMOUNT_COLS:
                if row.get(name) not in (None, ""):
                    out.append(f"지급기준구분이 {basis}인데 {name}이 있음")
        else:
            label = basis if basis not in (None, "") else "금액"
            for name in _AMOUNT_COLS:
                if row.get(name) in (None, ""):
                    out.append(f"지급기준구분이 {label}인데 {name}이 비어 있음")
        for name in _AMOUNT_COLS:      # 읽지 못한 금액이 0으로 들어온 행
            if isinstance(row.get(name), (int, float)) and not isinstance(row[name], bool) and row[name] <= 0:
                out.append(f"{name}이 0 이하: {row[name]}")
        for n in ("1", "2"):
            rate = row.get(f"감액지급률{n}")
            if isinstance(rate, (int, float)) and not 0 < rate < 1:
                out.append(f"감액지급률{n}은 0과 1 사이여야 함: {rate}")
            if (row.get(f"감액개월{n}") in (None, "")) != (rate in (None, "")):
                out.append(f"감액개월{n}과 감액지급률{n}은 함께 있어야 함")
        if isinstance(row.get("면책기간일수"), int) and row["면책기간일수"] < 0:
            out.append("면책기간일수가 음수")
    if tab_name == "sys_특약":
        unit = row.get("가입단위만원")
        if isinstance(unit, (int, float)) and not isinstance(unit, bool) and unit <= 0:
            out.append(f"가입단위만원이 0 이하: {unit}")
    if tab_name == "sys_결합제약":
        kind, group = row.get("제약유형"), row.get("제약묶음키")
        if row.get("제약수치") not in (None, "") and row.get("제약단위") in (None, ""):
            out.append("제약수치가 있는데 제약단위가 비어 있음")
        if group not in (None, "") and kind not in GROUPED_KINDS:
            out.append(f"제약묶음키는 {', '.join(GROUPED_KINDS)}에만 씀: 제약유형={kind!r}")
        if kind == "합산연동":
            if group in (None, ""):
                out.append("합산연동인데 제약묶음키가 비어 있음")
            number = row.get("제약수치")
            if number in (None, "") or row.get("제약단위") != "비율":
                out.append("합산연동은 제약수치와 제약단위(비율)가 있어야 함")
            elif isinstance(number, (int, float)) and not isinstance(number, bool) and number <= 0:
                out.append(f"합산연동의 제약수치가 0 이하: {number}")
        if kind == "가입불가" and row.get("제약수치") not in (None, ""):
            out.append("가입불가에는 제약수치를 적지 않음")
    if tab_name in ("sys_급부질병코드", "hum_표준질병군"):
        s, e = row.get("시작코드"), row.get("끝코드")
        if isinstance(s, str) and isinstance(e, str):
            try:
                if not kcd.ordered(s, e):
                    out.append(f"끝코드({e})가 시작코드({s})보다 앞섬")
            except ValueError as err:
                out.append(str(err))
    if tab_name == "sys_보험료예시":
        if isinstance(row.get("월납보험료원"), int) and row["월납보험료원"] <= 0:
            out.append("월납보험료원이 0 이하")
    return out


def check_rows(tab_name: str, rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    """기본키별 문제 목록. 문제 없는 행은 들어가지 않는다."""
    tab = TABS[tab_name]
    result: dict[str, list[str]] = {}
    seen: set[str] = set()
    for row in rows:
        key = str(row.get(tab.key))
        problems = check_row(tab_name, row)
        if key in seen:
            problems.append("기본키 중복")
        seen.add(key)
        if problems:
            result[key] = problems
    return result
