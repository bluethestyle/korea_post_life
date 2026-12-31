"""시스템 탭(sys_)과 표준담보 사전에 이미 있는 행의 일부 셀을 결정 파일에 따라 고친다. 모델을 부르지 않는다.
담당자 탭은 표준담보 사전(hum_표준담보사전)의 비교기준단위만원만 받고, 이 값은 사용자가 정한 것만 결정 파일로 반영한다.

  python scripts/apply_cell_fixes.py --decisions data/decisions/cell_fixes_20261214.jsonl \\
      --snapshot data/snapshot                                    # 접속 정보 없이 스냅샷으로 계획만 출력
  python scripts/apply_cell_fixes.py --decisions <파일> --dry-run --result result/cell_fixes.json
  python scripts/apply_cell_fixes.py --decisions <파일> --result result/cell_fixes.json      # 시트에 씀

결정 파일은 행마다 {"탭", "키열", "키값", "열", "기존값", "새값", "근거"}인 JSON Lines다(UTF-8, BOM이 있어도 읽는다).
한 행이 셀 하나의 수정이다. 같은 행의 여러 열을 고치면 여러 행으로 적는다.
- 탭과 열은 허용 목록(EDITABLE)에 있어야 한다. 키열은 그 탭의 기본키 열(스키마의 key)이어야 한다.
- 기존값과 새값은 열의 자료형으로 적는다. 문자열 열은 문자열, 숫자 열은 JSON 숫자다. 빈 값은 null이나 빈 문자열이다.
  기존값과 새값이 같으면 오류다. 새값의 앞뒤에 공백이 있으면 오류다.
- 근거는 비울 수 없다(공시 문서의 종류와 쪽 번호, 요지. 사전의 비교 단위는 사용자 결정의 날짜와 사유). 근거는
  시트에 쓰지 않고 결과 JSON에만 남는다.

계획
- 시트 행의 지금 값이 기존값과 같으면 새값으로 바꿀 셀이다. 이미 새값이면 "이미 반영됨"으로 세고 쓰지 않는다(같은 파일을
  다시 실행해도 안전하다). 둘 다 아니면 오류다. 숫자는 1과 1.0을 같은 값으로 보지만 문자열 "1"과 숫자 1은 다른 값이다.
- 키값이 시트에 없거나 두 번 이상 있으면 오류다(어느 행을 바꿀지 정할 수 없다). 결정과 관계없는 키의 중복 행은 건드리지
  않고 몇 건인지만 알린다. 같은 (탭, 키값, 열)이 결정 파일에 두 번 나와도 오류다.
- 바꾼 뒤의 행을 형식 검사(validate.check_row)에 넣어, 바꾸기 전에 없던 문제가 생기거나 고친 열에 문제가 있으면 오류다
  (허용 값 집합이 있는 열은 그 집합 안이어야 하고, 필수 열은 비울 수 없다). 같은 행의 여러 셀은 함께 바꾼 행으로 본다.
- 급부의 감액 열은 형식 검사가 보지 않는 범위를 이 도구가 더 본다(reduction_problems): 감액개월은 1 이상이고, 둘째 구간은 첫
  구간이 있을 때만 있고 개월 수가 더 크며, 감액예외는 감액 구간이 있을 때만 있다. 감액지급률(0과 1 사이), 감액개월과 감액지급률의
  짝, 면책기간일수(0 이상), 두 금액(0보다 큼, 지급기준구분과의 관계)은 형식 검사가 본다.
- 표준담보 사전의 비교기준단위만원은 새값이 1, 10, 100, 1000 가운데 하나이고 그 행의 급부유형 상한을 넘지 않아야 한다
  (validate.dictionary_unit_problem. 시드 테스트와 같은 정의다). 이미 새값인 셀에도 적용한다.
오류가 하나라도 있으면 아무 셀도 쓰지 않고 종료 코드 1이다(잘못된 값이 섞여 일부만 쓰이는 일을 막는다).
결정 파일 자체를 읽지 못하면(파일 없음, 빈 파일, JSON이 아님, 빠진 항목, 자료형이 다름) 종료 코드 2다.

시트에 쓸 때의 순서(scripts/apply_mapping_decisions.py와 같다)
1. 대상 탭마다 원시 값(머리글 행 포함, 빈 행도 위치 그대로)을 읽어 머리글 이름으로 열 위치를 찾는다. 머리글이 스키마와
   다르면 쓰지 않는다. 결정마다 시트 행 번호를 찾아 계획한다.
2. 쓰기 직전에 원시 값을 다시 읽어 다시 계획한다. 그 사이에 걸리는 행이 생겼으면 쓰지 않는다. 행 번호와 열 위치는 이 두 번째
   읽기에서 정한다.
3. 주소 대조: 대상 행을 A1 범위(A열부터 머리글 폭까지, 행 번호로 직접 지정)로 따로 읽어, 키 열이 결정의 키값과 같고 고칠
   셀의 값과 자료형이 탭 전체 읽기에서 본 값과 같은지 본다. 하나라도 다르면 아무 셀도 쓰지 않는다.
4. 대상 셀만 values batchUpdate(RAW) 요청 하나로 쓴다(탭이 여럿이어도 요청 하나). 빈 값은 빈 문자열로 쓴다.
5. 그 행들을 3과 같은 A1 범위로 다시 읽어 키 열과 쓴 셀이 기대한 값이고 자료형도 같은지 확인한다.
도중에 예외가 나면 어느 단계까지 했는지 결과 JSON에 남기고 종료 코드 1이다. 쓰기 요청이 실패하면 대상 셀의 지금 값을
다시 읽어 함께 남긴다.

--dry-run은 시트를 읽기만 하고 셀마다 시트 행 번호, 지금 값, 바꿀 값과 주소 대조 결과를 출력한다. --snapshot은 스냅샷에
행 번호가 없으므로 행 번호 없이 계획만 출력하고 주소 대조도 하지 않는다. --snapshot 없이 실행하는데 접속 정보
(GOOGLE_SERVICE_ACCOUNT_JSON, SPREADSHEET_ID)가 없으면 종료 코드 1이다.

급부 값을 고친 뒤
- 급부ID와 담보 매핑은 바뀌지 않는다(ID의 재료 열을 고치지 않는다).
- 추출 검수 대기 상태는 이 도구가 바꾸지 않는다. 값을 고친 급부가 검수 대기이면 scripts/apply_extract_confirms.py로 확정한다.
- 그 종형의 급부를 다시 추출하거나 행 패키지로 다시 적재하면 고친 값이 덮어써지므로 이 파일을 다시 실행해야 한다. 다시 실행할 때
  추출한 값이 기존값과도 새값과도 다르면 오류로 멈춘다.
- 다시 추출할 때 모델이 급부 이름의 괄호 안 표기를 다르게 적으면, 이전 급부ID를 잇는 규칙(extract/rerun.py의 same_key)이 두 금액과
  감액 두 구간이 같은 행만 같은 급부로 본다. 이 열을 고친 급부는 원래 값으로 추출된 행과 같다고 보지 않아 급부ID를 잇지 못하고
  매핑이 끊길 수 있다. 이름이 그대로 추출되면 급부ID도 그대로다. 면책기간일수, 감액예외, 지급횟수제한은 이 비교에 들지 않는다.

작업 로그(sys_작업로그)는 쓰지 않는다. 작업 로그는 모델과 배치가 한 일의 기록이고 화면의 AI 작업 내역과 통계가 이 탭을
센다. 셀 수정의 기록은 결정 파일(git)과 결과 JSON이다. 탭 전체를 다시 쓰지 않는다(다시 쓰면 대상이 아닌 행의 셀 자료형이
바뀌거나 그 사이 다른 사람이 고친 행을 덮어쓸 수 있다).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from apply_mapping_decisions import _at, _redact, same  # noqa: E402  같은 규칙(셀 위치, 값과 자료형 비교, ID 가림)을 쓴다
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import _from_cell, a1_cell  # noqa: E402
from postlife.snapshot import read_snapshot  # noqa: E402
from postlife.validate import check_row, dictionary_unit_problem  # noqa: E402

FIELDS = ("탭", "키열", "키값", "열", "기존값", "새값", "근거")
CREDENTIALS = ("GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID")

# 고칠 수 있는 탭과 열. 여기에 없는 탭(다른 담당자 탭 hum_, 작업 로그, 그 밖의 sys_ 탭)과 열은 모두 거부한다.
# - 탭: 키가 시트에서 유일한 네 탭만 받는다. 담당자 탭은 표준담보 사전의 비교기준단위만원만 받고, 이 값은 사용자가 정한 것만 결정
#   파일로 반영한다(매핑은 apply_mapping_decisions.py). 작업 로그는 배치의 기록이라 고치지 않는다.
# - 열: 공시 문서를 다시 대조해 고칠 일이 생긴 값만 받는다. ID 열과 ID의 재료가 되는 열(ID_SOURCES)은 넣지 않는다.
#   sys_급부 지급횟수제한: 지급 한도 문구 보완(재진단 주기, 연간 한도, 입원 4일째부터 지급 등).
#   sys_급부 지급기준구분, 두 금액, 면책기간일수, 감액 두 구간, 감액예외(2026-12-31 추가): 검수 대기나 판정 보류인 급부를 공시
#   문서와 대조해 찾은 오류. 지급기준구분을 금액이 없는 유형(validate.NO_AMOUNT_BASES)으로 바꿀 때는 두 금액을 비우는 셀도 같은
#   파일에 함께 적는다(같은 행의 셀은 함께 바꾼 행으로 검사한다). 다시 추출하거나 다시 적재하면 덮어써진다(위 설명).
#   sys_특약 최소가입금액만원, 최대가입금액만원, 가입단위만원: 가입 한도 조회 결과를 빈 셀에 채움.
#   sys_상품종형 비교역할구분: 값 이전. 새값은 validate.ALLOWED의 허용 값 안이어야 한다.
#   hum_표준담보사전 비교기준단위만원: 비교 단위 재계산 결과 가운데 사용자가 승인한 값. 사전 동기화(mapping.sync_dictionary)는 행
#   추가와 사용여부 변경만 하므로 이미 있는 행의 단위는 이 도구로 고친다.
EDITABLE: dict[str, tuple[str, ...]] = {
    "sys_급부": ("지급기준구분", "기준가입금액만원", "기준지급금액만원", "지급횟수제한", "면책기간일수",
               "감액개월1", "감액지급률1", "감액개월2", "감액지급률2", "감액예외"),
    "sys_특약": ("최소가입금액만원", "최대가입금액만원", "가입단위만원"),
    "sys_상품종형": ("비교역할구분",),
    "hum_표준담보사전": ("비교기준단위만원",),
}
DICTIONARY_UNIT = ("hum_표준담보사전", "비교기준단위만원")

# ID 열과 ID의 재료가 되는 열(src/postlife/ids.py). 이 열을 고치면 다시 추출할 때 다른 ID가 나오거나, 이미 있는 ID와 내용이
# 어긋나 hum_담보매핑(급부ID로 연결)과 보험료, 결합 제약(특약ID로 연결)의 연결이 끊긴다. EDITABLE과 겹치면 불러올 때 멈춘다.
# - 급부ID = benefit_id(특약ID, 원시급부명)
# - 특약ID = rider_id(종형ID, 원시특약명), 특약계보키 = rider_lineage_key(원시특약명)
# - 종형ID = variant_id(기관코드, 공시상품코드, 종형명), 개정판ID = revision_id(모상품ID, 개정연월),
#   종형계보키 = variant_lineage_key(모상품ID, 심사유형, 간편고지약칭, 갱신유형, 환급유형) (extract/variants.py)
ID_SOURCES: dict[str, tuple[str, ...]] = {
    "sys_급부": ("급부ID", "특약ID", "원시급부명"),
    "sys_특약": ("특약ID", "종형ID", "특약계보키", "원시특약명"),
    "sys_상품종형": ("종형ID", "개정판ID", "모상품ID", "종형계보키", "기관코드", "공시상품코드", "종형명",
                    "심사유형", "간편고지약칭", "갱신유형", "환급유형"),
    "hum_표준담보사전": ("표준담보ID",),      # 매핑(확정표준담보ID)과 정의, 관계 시드가 이 ID로 연결된다
}

KINDS = ("str", "int", "float")      # 허용 열의 자료형. bool, date 열은 값 비교 규칙이 달라 받지 않는다


def _check_constants() -> None:
    for tab, cols in EDITABLE.items():
        schema = TABS[tab]
        for col in cols:
            kind = next((c.type for c in schema.columns if c.name == col), None)
            if kind is None:
                raise AssertionError(f"허용 목록의 열이 스키마에 없습니다: {tab}.{col}")
            if kind not in KINDS:
                raise AssertionError(f"허용 목록의 열 자료형을 받지 않습니다: {tab}.{col} ({kind})")
            if col in ID_SOURCES[tab] or col == schema.key:
                raise AssertionError(f"ID 열이나 ID의 재료 열은 허용 목록에 넣을 수 없습니다: {tab}.{col}")


_check_constants()


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--decisions", type=Path, required=True, help="셀 수정 결정 파일 (JSON Lines)")
    p.add_argument("--dry-run", action="store_true", help="시트를 읽되 쓰지 않는다. 셀마다 시트 행 번호와 지금 값, 바꿀 값을 출력한다")
    p.add_argument("--snapshot", type=Path, help="시트 대신 이 스냅샷 폴더를 읽는다. 시트에 쓰지 않는다")
    p.add_argument("--result", type=Path, help="결과 JSON (계획, 쓴 셀, 다시 읽어 확인한 결과)")
    return p.parse_args(argv)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def canon(value: Any) -> Any:
    """셀 값을 비교하고 쓰는 형식으로 맞춘다. None은 빈 문자열, 정수인 실수는 정수(1.0 → 1)다. Sheets API는 정수인 숫자를 정수로
    돌려주므로 이 형식으로 써야 쓴 뒤 다시 읽은 값이 자료형까지 같다."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def load_fixes(path: Path) -> list[dict[str, Any]]:
    """결정 파일을 읽는다(utf-8-sig라 BOM이 있어도 된다). 파일이 없거나, JSON이 아니거나, 객체가 아니거나, 빠진 항목이
    있거나, 자료형이 다르면(탭, 키열, 키값, 열, 근거는 문자열, 기존값과 새값은 문자열, 숫자, null) ValueError.
    탭과 열의 허용 여부, 값과 열 자료형의 대조는 plan이 본다."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"결정 파일을 읽지 못했습니다: {path} ({e})") from e
    out = []
    for no, text in enumerate(lines, 1):
        if not text.strip():
            continue
        try:
            line = json.loads(text)
        except ValueError as e:
            raise ValueError(f"결정 파일 {no}행이 JSON이 아닙니다 ({e})") from e
        if not isinstance(line, dict):
            raise ValueError(f"결정 파일 {no}행이 객체가 아닙니다")
        missing = [f for f in FIELDS if f not in line]
        if missing:
            raise ValueError(f"결정 파일 {no}행에 빠진 항목이 있습니다: {', '.join(missing)}")
        bad = [f for f in ("탭", "키열", "키값", "열", "근거") if not isinstance(line[f], str)]
        bad += [f for f in ("기존값", "새값")
                if not (line[f] is None or isinstance(line[f], str) or _is_number(line[f]))]
        if bad:
            raise ValueError(f"결정 파일 {no}행의 자료형이 다릅니다: {', '.join(bad)}")
        out.append({**line, "_행": no})
    return out


def _value_error(name: str, value: Any, kind: str, new: bool) -> str | None:
    """결정의 기존값이나 새값이 열 자료형과 맞지 않으면 그 이유."""
    if value is None or value == "":
        return None
    if kind == "str":
        if not isinstance(value, str):
            return f"{name}은 문자열 열이라 문자열로 적습니다: {value!r}"
        if new and value != value.strip():
            return f"{name}의 앞뒤에 공백이 있습니다: {value!r}"
        return None
    if not _is_number(value):
        return f"{name}은 숫자 열이라 JSON 숫자로 적습니다(따옴표 없이): {value!r}"
    if not math.isfinite(value):
        return f"{name}이 유한한 숫자가 아닙니다: {value!r}"
    if kind == "int" and not float(value).is_integer():
        return f"{name}은 정수 열이라 정수로 적습니다: {value!r}"
    return None


@dataclass
class Table:
    """한 탭의 행. 시트에서 읽었으면 열 위치와 시트 행 번호, 원시 값도 둔다. rows와 numbers는 같은 순서이고 빈 행은 뺐다."""
    tab: str
    rows: list[dict[str, Any]]                          # 열 이름 → canon 값(빈 셀은 빈 문자열)
    numbers: list[int] | None = None                    # 각 행의 시트 행 번호(머리글이 1행). 스냅샷이면 None
    columns: dict[str, int] = field(default_factory=dict)   # 열 이름 → 열 번호(1부터)
    values: list[list[Any]] = field(default_factory=list)   # 탭 전체 읽기의 원시 값(i번째가 i+1행이라고 가정한 것)


def locate(tab: str, values: list[list[Any]]) -> Table:
    """탭의 원시 값(머리글 행부터, 빈 행도 위치 그대로)에서 머리글 이름으로 열 위치를 찾고 행마다 시트 행 번호를 붙인다.
    머리글이 스키마와 글자 그대로 같지 않으면 ValueError(열 위치를 믿을 수 없어 쓰지 않는다)."""
    header_schema = TABS[tab].header
    if not values:
        raise ValueError(f"{tab}: 탭이 비어 있습니다(머리글 행이 없습니다)")
    header = [str(h) for h in values[0]]
    if header != header_schema:
        raise ValueError(f"{tab}: 머리글이 스키마와 다릅니다. 시트={header}, 스키마={header_schema}")
    rows, numbers = [], []
    for number, raw in enumerate(values[1:], start=2):
        if not any(v != "" for v in raw[:len(header)]):       # values_to_rows와 같은 기준으로 빈 행을 건너뛴다
            continue
        rows.append({c: canon(_at(raw, i)) for i, c in enumerate(header, 1)})
        numbers.append(number)
    return Table(tab, rows, numbers, {c: i for i, c in enumerate(header, 1)}, values)


def from_snapshot(tab: str, rows: list[dict[str, Any]]) -> Table:
    return Table(tab, [{c: canon(r.get(c)) for c in TABS[tab].header} for r in rows])


@dataclass
class Plan:
    changes: list[dict[str, Any]] = field(default_factory=list)    # 바꿀 셀: 행, 탭, 키값, 열, 시트행, 전, 후, 근거
    already: list[dict[str, Any]] = field(default_factory=list)    # 이미 새값인 셀
    errors: list[dict[str, Any]] = field(default_factory=list)     # 어긴 결정: 행, 탭, 키값, 열, 이유
    repeats: dict[str, dict[str, int]] = field(default_factory=dict)   # 탭 → 결정과 관계없는 키 중복 {키값, 행}


def _typed(tab: str, row: dict[str, Any]) -> dict[str, Any]:
    """canon 값의 행을 스키마 자료형의 행으로(values_to_rows와 같은 변환). 형식 검사에 넣는다."""
    return {c.name: _from_cell(row.get(c.name), c.type) for c in TABS[tab].columns}


def _where(indexes: list[int], numbers: list[int] | None) -> str:
    if numbers is not None:
        return ", ".join(f"시트 {numbers[i]}행" for i in indexes)
    return ", ".join(f"스냅샷 {i + 1}번째 행" for i in indexes)


def static_error(d: dict[str, Any]) -> str | None:
    """시트를 보지 않고 알 수 있는 결정의 오류(허용 탭과 열, 키열, 값의 자료형, 근거)."""
    tab, col = d["탭"], d["열"]
    if tab not in EDITABLE:
        return f"고칠 수 없는 탭입니다: {tab}. 이 도구는 {', '.join(EDITABLE)}만 고칩니다"
    schema = TABS[tab]
    if d["키열"] != schema.key:
        return f"{tab}의 키열은 {schema.key}입니다: {d['키열']!r}"
    if not d["키값"].strip():
        return "키값이 비어 있습니다"
    if col in ID_SOURCES[tab]:
        return f"ID 열이나 ID의 재료가 되는 열은 고칠 수 없습니다: {tab}.{col}"
    if col not in EDITABLE[tab]:
        return f"고칠 수 없는 열입니다: {tab}.{col}. 고칠 수 있는 열은 {', '.join(EDITABLE[tab])}입니다"
    kind = next(c.type for c in schema.columns if c.name == col)
    why = _value_error("기존값", d["기존값"], kind, False) or _value_error("새값", d["새값"], kind, True)
    if why:
        return why
    if _equal(canon(d["기존값"]), canon(d["새값"])):
        return "기존값과 새값이 같습니다"
    if not d["근거"].strip():
        return "근거가 비어 있습니다(공시 문서의 종류와 쪽 번호, 요지를 적습니다)"
    return None


def value_rule_error(tab: str, col: str, row: dict[str, Any], new: Any) -> str | None:
    """열에 따로 정한 값 규칙. 표준담보 사전의 비교기준단위만원만 있다(단계와 그 행의 급부유형 상한). 빈 값은 형식 검사가 본다."""
    if (tab, col) != DICTIONARY_UNIT or new == "":
        return None
    return dictionary_unit_problem(row.get("급부유형"), new)


def reduction_problems(tab: str, row: dict[str, Any]) -> list[str]:
    """급부의 감액 열 가운데 형식 검사(validate.check_row)가 보지 않는 범위와 앞뒤 관계의 문제. row는 스키마 자료형의 행이다."""
    if tab != "sys_급부":
        return []
    first, second = row.get("감액개월1"), row.get("감액개월2")
    out = [f"{name}은 1 이상이어야 함: {months}" for name, months in (("감액개월1", first), ("감액개월2", second))
           if _is_number(months) and months < 1]
    if second is not None and first is None:
        out.append("감액개월2가 있는데 감액개월1이 비어 있음")
    if _is_number(first) and _is_number(second) and second <= first:
        out.append(f"감액개월2({second})는 감액개월1({first})보다 커야 함")
    if row.get("감액예외") is not None and first is None:
        out.append("감액예외가 있는데 감액개월1이 비어 있음")
    return out


def _equal(a: Any, b: Any) -> bool:
    """canon 값끼리 같은지. 숫자는 값만 보고(1과 1.0은 같다), 그 밖에는 자료형까지 본다."""
    if _is_number(a) and _is_number(b):
        return a == b
    return same(a, b)


def _row_problems(tab: str, row: dict[str, Any]) -> list[str]:
    typed = _typed(tab, row)
    return check_row(tab, typed) + reduction_problems(tab, typed)


def plan(fixes: list[dict[str, Any]], tables: dict[str, Table]) -> Plan:
    """결정 파일의 행을 지금 탭에 대조해 바꿀 셀, 이미 반영된 셀, 오류를 나눈다. tables에는 결정에 나오는 허용 탭이 있어야
    한다. 같은 행의 여러 셀을 바꾸면 그 행에 모두 적용한 뒤 형식 검사를 한다."""
    out = Plan()
    positions: dict[str, dict[str, list[int]]] = {}
    for tab, table in tables.items():
        key = TABS[tab].key
        pos: dict[str, list[int]] = {}
        for i, r in enumerate(table.rows):
            if r.get(key) not in (None, ""):
                pos.setdefault(r[key], []).append(i)
        positions[tab] = pos
        targets = {d["키값"] for d in fixes if d["탭"] == tab}
        unrelated = [idx for k, idx in pos.items() if len(idx) > 1 and k not in targets]
        out.repeats[tab] = {"키값": len(unrelated), "행": sum(len(idx) for idx in unrelated)}

    seen: dict[tuple[str, str, str], int] = {}
    pending: dict[tuple[str, int], list[dict[str, Any]]] = {}     # (탭, 행 순번) → 그 행에서 바꿀 셀
    for d in fixes:
        tab, kv, col = d["탭"], d["키값"], d["열"]

        def fail(why: str) -> None:
            out.errors.append({"행": d["_행"], "탭": tab, "키값": kv, "열": col, "이유": why})

        why = static_error(d)
        if why:
            fail(why)
            continue
        ident = (tab, kv, col)
        if ident in seen:
            fail(f"같은 탭, 키값, 열이 결정 파일에 두 번 나옵니다({seen[ident]}행과 {d['_행']}행)")
            continue
        seen[ident] = d["_행"]
        table = tables[tab]
        found = positions[tab].get(kv, [])
        if not found:
            fail(f"키값이 {tab}에 없습니다")
            continue
        if len(found) > 1:
            fail(f"같은 키값이 {tab}에 {len(found)}번 있습니다({_where(found, table.numbers)}). 어느 행을 바꿀지 정할 수 없습니다")
            continue
        index = found[0]
        now, old, new = table.rows[index][col], canon(d["기존값"]), canon(d["새값"])
        number = table.numbers[index] if table.numbers is not None else None
        why = value_rule_error(tab, col, table.rows[index], new)
        if why:
            fail(why)
            continue
        item = {"행": d["_행"], "탭": tab, "키값": kv, "열": col, "시트행": number, "근거": d["근거"]}
        if _equal(now, new):
            out.already.append({**item, "값": now})
            continue
        if not _equal(now, old):
            fail(f"시트의 지금 값이 기존값과 다릅니다: 지금 값 {now!r}, 기존값 {old!r}, 새값 {new!r}")
            continue
        pending.setdefault((tab, index), []).append({**item, "전": now, "후": new})

    # 바꾼 뒤의 행을 형식 검사에 넣는다. 바꾸기 전에 없던 문제가 생기거나 고친 열에 문제가 있으면 그 행의 셀은 모두 오류다
    for (tab, index), cells in pending.items():
        before = tables[tab].rows[index]
        after = {**before, **{c["열"]: c["후"] for c in cells}}
        old_problems = _row_problems(tab, before)
        names = {c["열"] for c in cells}
        bad = [p for p in _row_problems(tab, after)
               if p not in old_problems or any(n in p for n in names)]
        if bad:
            for c in cells:
                out.errors.append({"행": c["행"], "탭": tab, "키값": c["키값"], "열": c["열"],
                                   "이유": "바꾼 뒤의 행이 형식 검사에 걸립니다: " + "; ".join(bad)})
            continue
        out.changes.extend(cells)
    out.changes.sort(key=lambda c: c["행"])
    out.errors.sort(key=lambda e: e["행"])
    return out


def cells_to_write(p: Plan, tables: dict[str, Table]) -> list[dict[str, Any]]:
    """바꿀 셀마다 (탭, 시트행, 키값, 열, 열 번호, 값). 빈 값은 빈 문자열로 쓴다."""
    return [{"탭": c["탭"], "시트행": c["시트행"], "키값": c["키값"], "열": c["열"],
             "열번호": tables[c["탭"]].columns[c["열"]], "값": c["후"]} for c in p.changes]


def _rows_by_tab(p: Plan) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for c in p.changes:
        out.setdefault(c["탭"], []).append(c["시트행"])
    return {tab: sorted(set(n)) for tab, n in out.items()}


def read_rows(store: Any, p: Plan) -> dict[str, dict[int, list[Any]]]:
    """대상 행을 탭마다 행 번호의 A1 범위로 읽는다. 탭 → {행 번호: 원시 값}."""
    return {tab: store.read_row_values(tab, numbers) for tab, numbers in _rows_by_tab(p).items()}


def address_check(p: Plan, tables: dict[str, Table], read: dict[str, dict[int, list[Any]]]) -> list[dict[str, Any]]:
    """주소 대조. 계획한 행 번호로 따로 읽은 행이 탭 전체 읽기에서 본 그 행과 같은 행인지 본다. 키 열이 결정의 키값과 같고,
    고칠 셀의 값과 자료형이 탭 전체 읽기와 같아야 일치다. 대상 행마다 {탭, 시트행, 키값, 결과, 다른 항목}을 반환한다."""
    groups: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for c in p.changes:
        groups.setdefault((c["탭"], c["시트행"]), []).append(c)
    out = []
    for (tab, number), cells in groups.items():
        table = tables[tab]
        key = TABS[tab].key
        line = read.get(tab, {}).get(number, [])
        full = table.values[number - 1] if 0 < number <= len(table.values) else []
        diff = []
        got = _at(line, table.columns[key])
        if not same(got, cells[0]["키값"]):
            diff.append({"열": key, "기대값": cells[0]["키값"], "읽은 값": got})
        for c in cells:
            seen, got = _at(full, table.columns[c["열"]]), _at(line, table.columns[c["열"]])
            if not same(got, seen):
                diff.append({"열": c["열"], "기대값": seen, "읽은 값": got})
        out.append({"탭": tab, "시트행": number, "키값": cells[0]["키값"], "결과": "불일치" if diff else "일치",
                    "다른 항목": diff})
    return out


def describe_address_check(checks: list[dict[str, Any]]) -> str:
    lines = []
    for a in checks:
        if not a["다른 항목"]:
            lines.append(f"- 주소 대조: {a['탭']} 시트 {a['시트행']}행의 키가 일치함({a['키값']}, 고칠 셀이 탭 전체 읽기와 같음)")
            continue
        lines.append(f"- 주소 대조: {a['탭']} 시트 {a['시트행']}행이 결정 {a['키값']}의 행과 다름: " + "; ".join(
            f"{d['열']} 기대값 {d['기대값']!r}, 읽은 값 {d['읽은 값']!r}" for d in a["다른 항목"]))
    bad = sum(1 for a in checks if a["다른 항목"])
    lines.append(f"주소 대조 {len(checks)}건 모두 일치" if not bad else f"주소 대조 {len(checks)}건 가운데 불일치 {bad}건")
    return "\n".join(lines)


def verify(read: dict[str, dict[int, list[Any]]], cells: list[dict[str, Any]], tables: dict[str, Table]) -> list[dict[str, Any]]:
    """대상 행을 행 번호로 다시 읽은 원시 값에서 키 열과 쓴 셀이 기대한 값이고 자료형도 같은지 본다. 다른 셀의 목록."""
    diff = []
    checked: set[tuple[str, int]] = set()
    for cell in cells:
        tab, number = cell["탭"], cell["시트행"]
        line = read.get(tab, {}).get(number, [])
        if (tab, number) not in checked:
            checked.add((tab, number))
            key = TABS[tab].key
            got = _at(line, tables[tab].columns[key])
            if not same(got, cell["키값"]):
                diff.append({"탭": tab, "시트행": number, "키값": cell["키값"], "열": key, "기대값": cell["키값"], "읽은 값": got})
        got = _at(line, cell["열번호"])
        if not same(got, cell["값"]):
            diff.append({"탭": tab, "시트행": number, "키값": cell["키값"], "열": cell["열"], "기대값": cell["값"], "읽은 값": got})
    return diff


def _show(value: Any) -> str:
    return "빈 값" if value in (None, "") else repr(value)


def _place(c: dict[str, Any]) -> str:
    return f"{c['탭']} " + ("" if c["시트행"] is None else f"시트 {c['시트행']}행 ") + c["키값"]


def describe(p: Plan, source: str) -> str:
    text = f"결정 파일 {source}: 바꿀 셀 {len(p.changes)}개, 이미 반영됨 {len(p.already)}개, 오류 {len(p.errors)}개\n"
    if p.changes:
        text += "\n바꿀 셀\n" + "\n".join(
            f"- {_place(c)} {c['열']}: {_show(c['전'])} → {_show(c['후'])}" for c in p.changes) + "\n"
    if p.already:
        text += "\n이미 반영된 셀 (건너뜀)\n" + "\n".join(
            f"- {_place(a)} {a['열']}: 이미 {_show(a['값'])}" for a in p.already) + "\n"
    if p.errors:
        text += "\n오류\n" + "\n".join(f"- {e['행']}행 {e['탭']} {e['키값']} {e['열']}: {e['이유']}" for e in p.errors) + "\n"
    for tab, r in p.repeats.items():
        if r["키값"]:
            text += f"\n결정과 관계없는 {tab} 키 중복: 키값 {r['키값']}개, 행 {r['행']}개 (건드리지 않습니다)\n"
    return text


class Report:
    """결과 JSON. 실제로 한 일(계획, 쓰기 여부, 쓴 셀, 다시 읽어 확인한 결과)을 단계마다 채운다."""

    def __init__(self, path: Path | None, mode: str, source: str):
        self.path = path
        self.body: dict[str, Any] = {"mode": mode, "decisions": source, "stage": "시작", "plan": None,
                                     "address_check": None, "written": False, "cells": [], "verify": None,
                                     "error": None, "message": None}

    def set_plan(self, p: Plan) -> None:
        self.body["plan"] = {"stats": {"바꿀 셀": len(p.changes), "이미 반영됨": len(p.already), "오류": len(p.errors)},
                             "changes": p.changes, "skipped": p.already, "errors": p.errors,
                             "unrelated_repeats": p.repeats}

    def finish(self, code: int, message: str, **extra: Any) -> int:
        print(_redact(message))
        self.body.update(extra, message=message, exit_code=code)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(_redact(json.dumps(self.body, ensure_ascii=False, indent=1)), encoding="utf-8")
        return code


def _tabs(fixes: list[dict[str, Any]]) -> list[str]:
    """결정에 나오는 허용 탭(허용 목록 순서). 허용되지 않은 탭은 읽지 않고 plan에서 오류로 센다."""
    named = {d["탭"] for d in fixes}
    return [t for t in EDITABLE if t in named]


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    try:
        fixes = load_fixes(args.decisions)
    except ValueError as e:
        print(e)
        return 2
    if not fixes:
        print(f"결정 파일에 행이 없습니다: {args.decisions}")
        return 2
    source = str(args.decisions)

    if args.snapshot:
        report = Report(args.result, "snapshot", source)
        data = read_snapshot(args.snapshot)
        missing = [t for t in _tabs(fixes) if t not in data]
        if missing:
            print(f"스냅샷에 없는 탭: {missing}")
            return 2
        tables = {t: from_snapshot(t, data[t]) for t in _tabs(fixes)}
        return _after_plan(report, plan(fixes, tables), source, "스냅샷으로 실행")

    if not all(os.environ.get(k) for k in CREDENTIALS):
        print("접속 정보(GOOGLE_SERVICE_ACCOUNT_JSON, SPREADSHEET_ID)가 없어 시트를 읽지 못했습니다. "
              "환경변수로 넘기거나, 계획만 보려면 --snapshot data/snapshot 으로 실행합니다.")
        return 1
    report = Report(args.result, "dry_run" if args.dry_run else "write", source)
    try:
        return _run_sheet(args, fixes, source, report)
    except Exception as e:      # 어느 단계에서 멈췄는지 결과 JSON에 남긴다
        return report.finish(1, f"{report.body['stage']} 단계에서 예외가 나 멈췄습니다: {type(e).__name__}: {e}",
                             error=f"{type(e).__name__}: {e}")


def _after_plan(report: Report, p: Plan, source: str, why_not: str) -> int:
    """계획을 출력하고 결과에 남긴다. 오류가 있으면 1, 쓰지 않는 실행이면 0, 아니면 -1(계속 진행)."""
    report.body["stage"] = "계획"
    text = describe(p, source)
    print(_redact(text))
    _summary(text)
    report.set_plan(p)
    if p.errors:
        return report.finish(1, "오류가 있는 결정이 있어 시트에 아무 셀도 쓰지 않았습니다.")
    if why_not:
        return report.finish(0, f"시트에 쓰지 않았습니다 ({why_not}).")
    return -1


def _read_tables(store: Any, fixes: list[dict[str, Any]]) -> dict[str, Table]:
    return {t: locate(t, store.read_values(t)) for t in _tabs(fixes)}


def _run_sheet(args: argparse.Namespace, fixes: list[dict[str, Any]], source: str, report: Report) -> int:
    from postlife.sheets_io import RestBackend, SheetStore

    store = SheetStore(RestBackend.from_env())
    report.body["stage"] = "읽기"
    first = _read_tables(store, fixes)
    p = plan(fixes, first)
    code = _after_plan(report, p, source, "")
    if code >= 0:
        return code
    if args.dry_run:
        if p.changes:
            code = _address_check(store, report, p, first)
            if code >= 0:
                return code
        return report.finish(0, "시트에 쓰지 않았습니다 (--dry-run).")
    if not p.changes:
        return report.finish(0, "바꿀 셀이 없어 시트에 쓰지 않았습니다.")

    # 쓰기 직전에 원시 값을 다시 읽어 다시 계획한다. 행 번호와 열 위치도 이 읽기로 정한다
    report.body["stage"] = "쓰기 직전 다시 읽기"
    fresh = _read_tables(store, fixes)
    again = plan(fixes, fresh)
    report.set_plan(again)
    if again.errors:
        print(_redact(describe(again, source)))
        return report.finish(1, "쓰기 직전에 다시 읽은 시트에서 걸리는 결정이 생겨 아무 셀도 쓰지 않았습니다.")
    if not again.changes:
        return report.finish(0, "쓰기 직전에 다시 읽으니 모두 이미 반영되어 있어 시트에 쓰지 않았습니다.")
    code = _address_check(store, report, again, fresh)
    if code >= 0:
        return code

    cells = cells_to_write(again, fresh)
    report.body["cells"] = cells
    report.body["stage"] = "쓰기"
    try:
        # 탭이 여럿이어도 values batchUpdate 요청 하나로 쓴다(탭마다 따로 쓰면 둘째 요청이 실패할 때 일부만 남는다)
        response = store.backend.update_ranges(
            [(a1_cell(c["탭"], c["시트행"], c["열번호"]), [[c["값"]]]) for c in cells])
    except Exception as e:
        failure = f"{type(e).__name__}: {e}"
        report.body["stage"] = "쓰기 실패 뒤 확인"
        try:
            diff = verify(read_rows(store, again), cells, fresh)
            state = {"결과": "일치" if not diff else "불일치", "다른 셀": diff}
        except Exception as e2:     # 다시 읽기도 실패하면 확인하지 못했다고 남긴다
            state = {"결과": "확인 못 함", "오류": f"{type(e2).__name__}: {e2}"}
        return report.finish(1, f"쓰기 요청이 실패했습니다: {failure}. 대상 셀의 지금 상태는 결과 JSON의 verify에 있습니다.",
                             error=failure, verify=state)
    report.body["written"] = True
    report.body["response"] = {k: response.get(k) for k in ("totalUpdatedCells", "totalUpdatedRows") if k in response}
    print(f"시트에 씀: 셀 {len(cells)}개")

    report.body["stage"] = "확인"
    diff = verify(read_rows(store, again), cells, fresh)
    report.body["stage"] = "끝"
    if diff:
        print("쓴 뒤 다시 읽은 값이 기대한 값과 다릅니다.")
        for d in diff:
            print(f"- {d['탭']} 시트 {d['시트행']}행 {d['키값']} {d['열']}: 기대값 {d['기대값']!r}, 읽은 값 {d['읽은 값']!r}")
        return report.finish(1, f"확인에서 다른 셀 {len(diff)}개가 나왔습니다.", verify={"결과": "불일치", "다른 셀": diff})
    return report.finish(0, f"다시 읽어 확인함: 셀 {len(cells)}개와 그 행의 키가 모두 기대한 값입니다.",
                         verify={"결과": "일치", "다른 셀": []})


def _address_check(store: Any, report: Report, p: Plan, tables: dict[str, Table]) -> int:
    """대상 행을 행 번호로 읽어 주소 대조를 하고 출력과 결과 JSON에 남긴다. 불일치가 있으면 1, 아니면 -1."""
    report.body["stage"] = "주소 대조"
    checks = address_check(p, tables, read_rows(store, p))
    text = describe_address_check(checks)
    print(_redact(text))
    _summary(text + "\n", heading=False)
    bad = [a for a in checks if a["다른 항목"]]
    report.body["address_check"] = {"결과": "불일치" if bad else "일치", "건수": len(checks), "불일치": len(bad),
                                     "행": checks}
    if bad:
        return report.finish(1, f"주소 대조에서 불일치 {len(bad)}건이 나와 시트에 아무 셀도 쓰지 않았습니다. 탭 전체 읽기로 센 "
                                "행 번호가 실제 시트 행과 어긋났거나 그 사이 대상 행이 바뀌었습니다.")
    return -1


def _summary(text: str, heading: bool = True) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(_redact(("## 셀 수정 결정 반영\n\n" if heading else "") + text.replace("\n", "\n\n")))


if __name__ == "__main__":
    sys.exit(main())
