"""담당자가 정한 담보 매핑 값(승인, 수정, 대상외 확정)을 hum_담보매핑에 반영한다. 모델을 부르지 않는다.

  python scripts/apply_mapping_decisions.py --decisions data/decisions/mapping_decisions_20261210.jsonl \\
      --snapshot data/snapshot                                    # 접속 정보 없이 스냅샷으로 계획만 출력
  python scripts/apply_mapping_decisions.py --decisions <파일> --dry-run --result result/mapping_decisions.json
  python scripts/apply_mapping_decisions.py --decisions <파일> --result result/mapping_decisions.json   # 시트에 씀

결정 파일은 행마다 {"급부ID", "원시급부명", "검토상태", "확정표준담보ID", "담당자메모", "결정일"}인 JSON Lines다(UTF-8,
BOM이 있어도 읽는다).
- 검토상태는 승인, 수정, 대상외 가운데 하나다. 승인은 추천표준담보ID를 그대로 확정한 것, 수정은 추천과 다른 표준담보로
  정한 것, 대상외는 표준담보 사전 범위 밖으로 확정한 것이다.
- 승인과 수정은 확정표준담보ID가 표준담보 사전에 있고 사용여부가 참이어야 한다. 승인은 그 값이 시트 행의
  추천표준담보ID와 같아야 하고, 수정은 달라야 한다(같으면 승인으로 적는다).
- 대상외는 확정표준담보ID를 비우고 담당자메모를 "대상외 확정"으로 시작한다(mapping.settled가 이 머리말로 담당자가
  정한 대상외 행을 알아본다).
- 담당자메모는 세 상태 모두 비울 수 없다. 결정일은 ASCII 숫자의 YYYY-MM-DD이고 실제 있는 날짜여야 한다. 결정일은 결과
  JSON에만 적는다.

hum_담보매핑에서 급부ID로 행을 찾아 검토상태, 확정표준담보ID, 담당자메모 세 셀만 쓴다. 탭 전체를 다시 쓰지 않는다
(다시 쓰면 대상이 아닌 행의 셀 자료형이 바뀌거나, 빈 행 아래의 행이 한 행씩 올라가거나, 그 사이 담당자가 고친 행을 덮어쓸
수 있다). 다음 가운데 하나라도 걸리는 행이 있으면 아무 셀도 쓰지 않고 종료 코드 1로 끝낸다(잘못된 값이 섞여 일부만 쓰이는
일을 막는다).
- 급부ID가 시트에 없거나, 시트에 두 번 이상 있다(어느 행을 바꿀지 정할 수 없다). 결정과 관계없는 급부ID의 중복 행은
  건드리지 않고 몇 건인지만 출력과 결과 JSON에 알린다.
- 결정 파일의 원시급부명이 시트 행의 원시급부명과 다르다(ids.normalize로 전각과 반각, 공백, 대소문자 차이만 없애고 비교한다).
- 시트 행의 검토상태가 대기가 아니다. 다만 이미 같은 결정이 반영된 행(검토상태와 확정표준담보ID가 같고 담당자가 정한
  행으로 인식되는 행)은 "이미 반영됨"으로 넘어간다. 그래서 같은 파일을 다시 실행해도 안전하다.
- 승인, 수정, 대상외의 규칙을 어긴다. 같은 급부ID가 결정 파일에 두 번 나온다.
- 바꾼 뒤의 행이 형식 검사(validate.check_rows)에 걸린다.
결정 파일 자체를 읽지 못하면(파일 없음, 빈 파일, JSON이 아님, 빠진 열) 종료 코드 2다.

시트에 쓸 때의 순서
1. 탭의 원시 값(머리글 행 포함, 빈 행도 위치 그대로)을 읽어 머리글 이름으로 열 위치를 찾고(열 문자를 고정하지 않는다.
   머리글이 스키마와 다르면 쓰지 않는다), 결정마다 시트 행 번호를 찾아 계획한다.
2. 쓰기 직전에 원시 값을 다시 읽어 같은 검사와 형식 검사를 다시 한다. 그 사이에 걸리는 행이 생겼으면 쓰지 않는다.
   행 번호와 열 위치는 이 두 번째 읽기에서 정한다.
3. 주소 대조: 2에서 정한 대상 행을 A1 범위(A열부터 머리글 폭까지, 행 번호로 직접 지정)로 요청 하나에 따로 읽어,
   급부ID가 결정의 급부ID와 같고 검토상태가 대기이며 세 셀의 값과 자료형이 탭 전체 읽기에서 본 값과 같은지 대조한다.
   탭 전체 읽기의 순번으로 센 행 번호가 실제 시트 행과 어긋나면(응답이 빈 행을 빼고 오거나 1행부터 오지 않는 경우)
   여기서 걸린다. 하나라도 다르면 아무 셀도 쓰지 않고 종료 코드 1이다.
4. 대상 행의 세 셀만 values batchUpdate(RAW) 요청 하나로 쓴다. 확정표준담보ID를 비울 때는 빈 문자열을 쓴다.
5. 그 행들을 3과 같은 A1 범위로 다시 읽어 급부ID와 세 셀이 기대한 값이고 자료형도 같은지(문자열이어야 할 셀이 숫자로
   읽히면 불일치) 확인한다. 다르면 어느 셀이 다른지 출력하고 종료 코드 1이다.
도중에 예외가 나면 어느 단계까지 했는지 결과 JSON에 남기고 종료 코드 1로 끝낸다. 쓰기 요청이 실패하면 시트를 다시 읽어
대상 셀의 지금 값을 함께 남긴다.

--dry-run은 시트를 읽기만 하고 결정마다 시트 행 번호, 지금 값, 바꿀 값을 출력한다. 읽기만 하는 주소 대조(3)도 하고
결정마다 그 결과와 "주소 대조 N건 모두 일치" 같은 요약을 출력한다(불일치가 있으면 종료 코드 1). --snapshot은 스냅샷에 행 번호가
없으므로 행 번호 없이 계획만 출력하고 주소 대조도 하지 않는다. --snapshot 없이 실행하는데 접속 정보(GOOGLE_SERVICE_ACCOUNT_JSON,
SPREADSHEET_ID)가 없으면 종료 코드 1이다.

작업 로그(sys_작업로그)는 쓰지 않는다. 작업 로그는 모델과 배치가 한 일의 기록이고 화면의 AI 작업 내역과 통계가 이 탭을
센다. 담당자 결정을 판정 통과로 적으면 그 통계가 달라진다. 결정의 기록은 담당자메모, 결정 파일(git), 결과 JSON이다.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from postlife import ids  # noqa: E402
from postlife.extract import mapping  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import values_to_rows  # noqa: E402
from postlife.snapshot import read_snapshot  # noqa: E402
from postlife.validate import check_rows  # noqa: E402

TAB = mapping.MAPPING_TAB
TABS_READ = ["hum_표준담보사전", TAB]
FIELDS = ("급부ID", "원시급부명", "검토상태", "확정표준담보ID", "담당자메모", "결정일")
KEY = "급부ID"
CHANGED = ("검토상태", "확정표준담보ID", "담당자메모")       # 이 스크립트가 쓰는 열. 다른 열은 그대로 둔다
STATES = ("승인", "수정", "대상외")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
CREDENTIALS = ("GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID")


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--decisions", type=Path, required=True, help="담당자 결정 파일 (JSON Lines)")
    p.add_argument("--dry-run", action="store_true", help="시트를 읽되 쓰지 않는다. 결정마다 시트 행 번호와 지금 값, 바꿀 값을 출력한다")
    p.add_argument("--snapshot", type=Path, help="시트 대신 이 스냅샷 폴더를 읽는다. 시트에 쓰지 않는다")
    p.add_argument("--result", type=Path, help="결과 JSON (계획, 쓴 셀, 다시 읽어 확인한 결과)")
    return p.parse_args(argv)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def load_decisions(path: Path) -> list[dict[str, Any]]:
    """결정 파일을 읽는다(utf-8-sig라 BOM이 있어도 된다). 파일이 없거나, JSON이 아니거나, 객체가 아니거나, 빠진 열이
    있거나, 값이 문자열(확정표준담보ID는 None도 받는다)이 아니면 ValueError. 행별 규칙(상태, 사전, 중복)은 plan이 본다."""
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
            raise ValueError(f"결정 파일 {no}행에 빠진 열이 있습니다: {', '.join(missing)}")
        bad = [f for f in FIELDS if not (isinstance(line[f], str) or (f == "확정표준담보ID" and line[f] is None))]
        if bad:
            raise ValueError(f"결정 파일 {no}행의 값이 문자열이 아닙니다: {', '.join(bad)}")
        out.append({**line, "_행": no})
    return out


def valid_date(text: str) -> bool:
    """ASCII 숫자의 YYYY-MM-DD이고 실제 있는 날짜인지. 전각 숫자, 13월 같은 값, 뒤에 붙은 줄바꿈은 받지 않는다."""
    if not _DATE.fullmatch(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


@dataclass
class Plan:
    changes: list[dict[str, Any]] = field(default_factory=list)    # 바꿀 행: 시트행, 급부ID, 원시급부명, 결정일, 전, 후
    already: list[dict[str, Any]] = field(default_factory=list)    # 이미 반영된 행: 시트행, 급부ID, 원시급부명, 이유
    errors: list[dict[str, Any]] = field(default_factory=list)     # 어긴 행: 행, 급부ID, 이유
    rows: dict[str, dict[str, Any]] = field(default_factory=dict)  # 급부ID → 바꾼 뒤의 hum_담보매핑 행 전체(형식 검사용)
    repeats: dict[str, int] = field(default_factory=lambda: {"급부ID": 0, "행": 0})   # 결정과 관계없는 급부ID 중복


def _decision_error(d: dict[str, Any], dictionary: dict[str, dict[str, Any]], row: dict[str, Any]) -> str | None:
    """결정 한 행이 상태별 규칙을 어기면 그 이유. row는 시트의 지금 행이다."""
    state, std, memo = _text(d["검토상태"]), _text(d["확정표준담보ID"]), _text(d["담당자메모"])
    recommended = _text(row.get("추천표준담보ID"))
    if state not in STATES:
        return f"검토상태는 {', '.join(STATES)} 가운데 하나여야 합니다: {d['검토상태']!r}"
    if not valid_date(_text(d["결정일"])):
        return f"결정일은 ASCII 숫자의 YYYY-MM-DD 형식이고 실제 있는 날짜여야 합니다: {d['결정일']!r}"
    if not memo:
        return "담당자메모가 비어 있습니다"
    if state == "대상외":
        if std:
            return f"대상외인데 확정표준담보ID가 채워져 있습니다: {std}"
        if not memo.startswith(mapping.EXCLUDED_MARK):
            return f"대상외의 담당자메모는 '{mapping.EXCLUDED_MARK}'으로 시작해야 합니다"
        return None
    if not std:
        return f"{state}인데 확정표준담보ID가 비어 있습니다"
    entry = dictionary.get(std)
    if entry is None:
        return f"확정표준담보ID가 표준담보 사전에 없습니다: {std}"
    if entry.get("사용여부") is not True:
        return f"확정표준담보ID의 사용여부가 참이 아닙니다: {std} ({entry.get('사용여부')!r})"
    if state == "승인" and std != recommended:
        return f"승인인데 확정표준담보ID({std})가 추천표준담보ID({recommended or '없음'})와 다릅니다. 다른 값으로 정했으면 수정으로 적습니다"
    if state == "수정" and std == recommended:
        return f"수정인데 확정표준담보ID({std})가 추천표준담보ID와 같습니다. 추천을 그대로 받아들였으면 승인으로 적습니다"
    return None


def _already(d: dict[str, Any], row: dict[str, Any]) -> bool:
    """시트 행에 같은 결정이 이미 반영됐는지: 검토상태와 확정표준담보ID가 같고 담당자가 정한 행(mapping.settled)이다.
    담당자메모는 시트에서 담당자가 고쳤을 수 있어 비교하지 않는다."""
    return (mapping.review_state(row) == _text(d["검토상태"])
            and _text(row.get("확정표준담보ID")) == _text(d["확정표준담보ID"]) and mapping.settled(row))


def _where(indexes: list[int], numbers: list[int] | None) -> str:
    if numbers is not None:
        return ", ".join(f"시트 {numbers[i]}행" for i in indexes)
    return ", ".join(f"스냅샷 {i + 1}번째 행" for i in indexes)


def plan(decisions: list[dict[str, Any]], mapping_rows: list[dict[str, Any]],
         dictionary_rows: list[dict[str, Any]], numbers: list[int] | None = None) -> Plan:
    """결정 파일의 행을 지금 hum_담보매핑과 표준담보 사전에 대조해 바꿀 행, 이미 반영된 행, 오류를 나눈다.
    numbers는 mapping_rows와 같은 순서의 시트 행 번호다(스냅샷이면 None). 결정의 급부ID가 시트에 두 번 이상 있으면 오류다."""
    positions: dict[str, list[int]] = {}
    for i, r in enumerate(mapping_rows):
        if r.get(KEY) not in (None, ""):
            positions.setdefault(r[KEY], []).append(i)
    dictionary = {d["표준담보ID"]: d for d in dictionary_rows}
    targets = {_text(d["급부ID"]) for d in decisions}
    out = Plan()
    unrelated = [idx for bid, idx in positions.items() if len(idx) > 1 and bid not in targets]
    out.repeats = {"급부ID": len(unrelated), "행": sum(len(idx) for idx in unrelated)}
    seen: dict[str, int] = {}
    for d in decisions:
        bid = _text(d["급부ID"])

        def fail(why: str) -> None:
            out.errors.append({"행": d["_행"], "급부ID": bid, "이유": why})

        if bid in seen:
            fail(f"같은 급부ID가 결정 파일에 두 번 나옵니다({seen[bid]}행과 {d['_행']}행)")
            continue
        seen[bid] = d["_행"]
        found = positions.get(bid, [])
        if not found:
            fail("급부ID가 hum_담보매핑에 없습니다")
            continue
        if len(found) > 1:
            fail(f"같은 급부ID가 hum_담보매핑에 {len(found)}번 있습니다({_where(found, numbers)}). 어느 행을 바꿀지 정할 수 없습니다")
            continue
        row = mapping_rows[found[0]]
        number = numbers[found[0]] if numbers is not None else None
        if ids.normalize(d["원시급부명"]) != ids.normalize(row.get("원시급부명") or ""):
            fail(f"원시급부명이 시트 행과 다릅니다: 결정 파일 {d['원시급부명']!r}, 시트 {row.get('원시급부명')!r}")
            continue
        why = _decision_error(d, dictionary, row)
        if why:
            fail(why)
            continue
        state = mapping.review_state(row)
        if state != "대기":
            if _already(d, row):
                out.already.append({"시트행": number, "급부ID": bid, "원시급부명": row.get("원시급부명"),
                                    "이유": f"이미 반영됨({state})"})
            else:
                fail(f"시트 행의 검토상태가 대기가 아닙니다({state or '빈 값'}). 담당자가 이미 정한 행이나 배치가 정한 행은 덮어쓰지 않습니다")
            continue
        after = {"검토상태": _text(d["검토상태"]), "확정표준담보ID": _text(d["확정표준담보ID"]) or None,
                 "담당자메모": _text(d["담당자메모"])}
        out.rows[bid] = {**row, **after}
        out.changes.append({"시트행": number, "급부ID": bid, "원시특약명": row.get("원시특약명"),
                            "원시급부명": row.get("원시급부명"), "공시상품명": row.get("공시상품명"),
                            "결정일": _text(d["결정일"]), "추천표준담보ID": row.get("추천표준담보ID"),
                            "전": {c: row.get(c) for c in CHANGED}, "후": after})
    return out


@dataclass
class Located:
    """원시 값에서 찾은 열 위치와 행. rows와 numbers는 같은 순서이고 빈 행은 뺐다."""
    columns: dict[str, int]          # 열 이름 → 열 번호(1부터)
    rows: list[dict[str, Any]]       # 스키마 자료형으로 읽은 행
    numbers: list[int]               # 각 행의 시트 행 번호(머리글이 1행)
    values: list[list[Any]] = field(default_factory=list)   # 탭 전체 읽기의 원시 값(i번째가 i+1행이라고 가정한 것)


def locate(values: list[list[Any]]) -> Located:
    """탭의 원시 값(머리글 행부터, 빈 행도 위치 그대로)에서 머리글 이름으로 열 위치를 찾고 행마다 시트 행 번호를 붙인다.
    머리글이 스키마와 글자 그대로 같지 않으면 ValueError(열 위치를 믿을 수 없어 쓰지 않는다)."""
    tab = TABS[TAB]
    if not values:
        raise ValueError(f"{TAB}: 탭이 비어 있습니다(머리글 행이 없습니다)")
    header = [str(h) for h in values[0]]
    if header != tab.header:
        raise ValueError(f"{TAB}: 머리글이 스키마와 다릅니다. 시트={header}, 스키마={tab.header}")
    rows, numbers = [], []
    for number, raw in enumerate(values[1:], start=2):
        if not any(v != "" for v in raw[:len(header)]):       # values_to_rows와 같은 기준으로 빈 행을 건너뛴다
            continue
        rows.append(values_to_rows(tab, [values[0], raw])[0])
        numbers.append(number)
    return Located({c: header.index(c) + 1 for c in (KEY, *CHANGED)}, rows, numbers, values)


def cells_to_write(p: Plan, columns: dict[str, int]) -> list[dict[str, Any]]:
    """바꿀 행마다 세 셀(시트행, 열 번호, 값). 확정표준담보ID를 비울 때는 빈 문자열을 쓴다."""
    out = []
    for c in p.changes:
        for name in CHANGED:
            value = c["후"][name]
            out.append({"시트행": c["시트행"], "급부ID": c["급부ID"], "열": name, "열번호": columns[name],
                        "값": "" if value is None else value})
    return out


def _at(line: list[Any], col: int) -> Any:
    """원시 값 한 행에서 열 번호(1부터)의 셀. 행 끝의 빈 셀은 응답에서 빠지므로 없으면 빈 문자열이다."""
    return line[col - 1] if 0 < col <= len(line) else ""


def same(a: Any, b: Any) -> bool:
    """값과 자료형이 모두 같은지. 1과 1.0, 1과 True, "1000"과 1000을 다른 값으로 본다."""
    return type(a) is type(b) and a == b


def address_check(p: Plan, located: Located, read: dict[int, list[Any]]) -> list[dict[str, Any]]:
    """주소 대조. 계획한 행 번호로 따로 읽은 행(read: 행 번호 → 원시 값)이 탭 전체 읽기에서 본 그 행과 같은 행인지 본다.
    급부ID가 결정의 급부ID와 같고, 검토상태가 대기이고, 세 셀의 값과 자료형이 탭 전체 읽기와 같아야 일치다.
    결정마다 {시트행, 급부ID, 결과, 다른 항목}을 반환한다."""
    out = []
    for c in p.changes:
        number, bid = c["시트행"], c["급부ID"]
        line = read.get(number, [])
        full = located.values[number - 1] if 0 < number <= len(located.values) else []
        diff = []
        got = _at(line, located.columns[KEY])
        if not same(got, bid):
            diff.append({"열": KEY, "기대값": bid, "읽은 값": got})
        state = _at(line, located.columns["검토상태"])
        if mapping.review_state({"검토상태": state}) != "대기":
            diff.append({"열": "검토상태", "기대값": "대기", "읽은 값": state})
        for name in CHANGED:
            seen, got = _at(full, located.columns[name]), _at(line, located.columns[name])
            if not same(got, seen) and not (name == "검토상태" and any(d["열"] == name for d in diff)):
                diff.append({"열": name, "기대값": seen, "읽은 값": got})
        out.append({"시트행": number, "급부ID": bid, "결과": "불일치" if diff else "일치", "다른 항목": diff})
    return out


def describe_address_check(checks: list[dict[str, Any]]) -> str:
    lines = []
    for a in checks:
        if not a["다른 항목"]:
            lines.append(f"- 주소 대조: 시트 {a['시트행']}행의 급부ID가 일치함({a['급부ID']}, 검토상태 대기, "
                         "세 셀이 탭 전체 읽기와 같음)")
            continue
        lines.append(f"- 주소 대조: 시트 {a['시트행']}행이 결정 {a['급부ID']}의 행과 다름: " + "; ".join(
            f"{d['열']} 기대값 {d['기대값']!r}, 읽은 값 {d['읽은 값']!r}" for d in a["다른 항목"]))
    bad = sum(1 for a in checks if a["다른 항목"])
    lines.append(f"주소 대조 {len(checks)}건 모두 일치" if not bad else f"주소 대조 {len(checks)}건 가운데 불일치 {bad}건")
    return "\n".join(lines)


def verify(read: dict[int, list[Any]], p: Plan, cells: list[dict[str, Any]], columns: dict[str, int]) -> list[dict[str, Any]]:
    """대상 행을 행 번호로 다시 읽은 원시 값(read: 행 번호 → 원시 값)에서 급부ID와 세 셀이 기대한 값이고 자료형도 같은지
    본다. 다른 셀의 목록(비어 있으면 일치)."""
    diff = []
    for c in p.changes:
        got = _at(read.get(c["시트행"], []), columns[KEY])
        if not same(got, c["급부ID"]):
            diff.append({"시트행": c["시트행"], "급부ID": c["급부ID"], "열": KEY, "기대값": c["급부ID"], "읽은 값": got})
    for cell in cells:
        got = _at(read.get(cell["시트행"], []), cell["열번호"])
        if not same(got, cell["값"]):
            diff.append({"시트행": cell["시트행"], "급부ID": cell["급부ID"], "열": cell["열"], "기대값": cell["값"], "읽은 값": got})
    return diff


def _row_label(number: int | None) -> str:
    return "" if number is None else f"시트 {number}행 "


def _show(value: Any) -> str:
    return "빈 값" if value in (None, "") else f"'{value}'"


def describe(p: Plan, source: str) -> str:
    text = (f"결정 파일 {source}: 바꿀 행 {len(p.changes)}개, 이미 반영됨 {len(p.already)}개, 오류 {len(p.errors)}개\n")
    if p.changes:
        lines = []
        for c in p.changes:
            if c["시트행"] is None:      # 스냅샷: 행 번호 없이
                lines.append(f"- {c['급부ID']} {c['원시급부명']}: 검토상태 {c['전']['검토상태']} → {c['후']['검토상태']}, "
                             f"확정표준담보ID {c['전']['확정표준담보ID'] or '없음'} → {c['후']['확정표준담보ID'] or '없음'} "
                             f"(추천 {c['추천표준담보ID'] or '없음'})")
                continue
            lines.append(f"- 시트 {c['시트행']}행 {c['급부ID']} {c['원시급부명']} (추천 {c['추천표준담보ID'] or '없음'})\n"
                         "    지금 값: " + ", ".join(f"{n} {_show(c['전'][n])}" for n in CHANGED) + "\n"
                         "    바꿀 값: " + ", ".join(f"{n} {_show(c['후'][n])}" for n in CHANGED))
        text += "\n바꿀 행\n" + "\n".join(lines) + "\n"
    if p.already:
        text += "\n이미 반영된 행 (건너뜀)\n" + "\n".join(
            f"- {_row_label(a['시트행'])}{a['급부ID']} {a['원시급부명']}: {a['이유']}" for a in p.already) + "\n"
    if p.errors:
        text += "\n오류\n" + "\n".join(f"- {e['행']}행 {e['급부ID']}: {e['이유']}" for e in p.errors) + "\n"
    if p.repeats["급부ID"]:
        text += (f"\n결정과 관계없는 급부ID 중복: 급부ID {p.repeats['급부ID']}개, 행 {p.repeats['행']}개 "
                 "(건드리지 않습니다)\n")
    return text


class Report:
    """결과 JSON. 실제로 한 일(계획, 쓰기 여부, 쓴 셀, 다시 읽어 확인한 결과)을 단계마다 채운다."""

    def __init__(self, path: Path | None, mode: str, source: str):
        self.path = path
        self.body: dict[str, Any] = {"mode": mode, "decisions": source, "stage": "시작", "plan": None,
                                     "address_check": None, "written": False, "cells": [], "verify": None,
                                     "error": None, "message": None}

    def set_plan(self, p: Plan) -> None:
        self.body["plan"] = {"stats": {"바꿀 행": len(p.changes), "이미 반영됨": len(p.already), "오류": len(p.errors)},
                             "changes": p.changes, "skipped": p.already, "errors": p.errors,
                             "unrelated_repeats": p.repeats}

    def finish(self, code: int, message: str, **extra: Any) -> int:
        print(_redact(message))
        self.body.update(extra, message=message, exit_code=code)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(_redact(json.dumps(self.body, ensure_ascii=False, indent=1)), encoding="utf-8")
        return code


def _redact(text: str) -> str:
    """출력과 결과 JSON에서 스프레드시트 ID를 가린다. 요청 주소에 ID가 들어 있어 접속 예외의 문구에 그대로 나올 수 있고,
    결과 JSON은 Actions 아티팩트로 올라가므로(로그와 달리 비밀값이 자동으로 가려지지 않는다) 쓰기 전에 지운다."""
    sid = os.environ.get("SPREADSHEET_ID")
    return text.replace(sid, "***") if sid else text


def _check(p: Plan) -> dict[str, list[str]]:
    return check_rows(TAB, list(p.rows.values()))


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    try:
        decisions = load_decisions(args.decisions)
    except ValueError as e:
        print(e)
        return 2
    if not decisions:
        print(f"결정 파일에 행이 없습니다: {args.decisions}")
        return 2
    source = str(args.decisions)

    if args.snapshot:
        report = Report(args.result, "snapshot", source)
        data = read_snapshot(args.snapshot)
        missing = [t for t in TABS_READ if t not in data]
        if missing:
            print(f"스냅샷에 없는 탭: {missing}")
            return 2
        p = plan(decisions, data[TAB], data["hum_표준담보사전"])
        return _after_plan(report, p, source, "스냅샷으로 실행")

    if not all(os.environ.get(k) for k in CREDENTIALS):
        print("접속 정보(GOOGLE_SERVICE_ACCOUNT_JSON, SPREADSHEET_ID)가 없어 시트를 읽지 못했습니다. "
              "환경변수로 넘기거나, 계획만 보려면 --snapshot data/snapshot 으로 실행합니다.")
        return 1
    report = Report(args.result, "dry_run" if args.dry_run else "write", source)
    try:
        return _run_sheet(args, decisions, source, report)
    except Exception as e:      # 어느 단계에서 멈췄는지 결과 JSON에 남긴다
        return report.finish(1, f"{report.body['stage']} 단계에서 예외가 나 멈췄습니다: {type(e).__name__}: {e}",
                             error=f"{type(e).__name__}: {e}")


def _after_plan(report: Report, p: Plan, source: str, why_not: str) -> int:
    """계획을 출력하고 결과에 남긴다. 오류나 형식 검사에 걸리면 1, 아니면 -1(계속 진행), 쓰지 않는 실행이면 0."""
    report.body["stage"] = "계획"
    text = describe(p, source)
    print(text)
    _summary(text)
    report.set_plan(p)
    if p.errors:
        return report.finish(1, "오류가 있는 행이 있어 시트에 아무 셀도 쓰지 않았습니다.")
    errors = _check(p)
    if errors:
        return report.finish(1, "형식 검사에 걸려 시트에 쓰지 않았습니다: " + json.dumps(errors, ensure_ascii=False)[:1500],
                             check_errors=errors)
    if why_not:
        return report.finish(0, f"시트에 쓰지 않았습니다 ({why_not}).")
    return -1


def _run_sheet(args: argparse.Namespace, decisions: list[dict[str, Any]], source: str, report: Report) -> int:
    from postlife.sheets_io import RestBackend, SheetStore

    store = SheetStore(RestBackend.from_env())
    report.body["stage"] = "읽기"
    dictionary = store.read(["hum_표준담보사전"])["hum_표준담보사전"]
    first = locate(store.read_values(TAB))
    p = plan(decisions, first.rows, dictionary, first.numbers)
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
        return report.finish(0, "바꿀 매핑 행이 없어 시트에 쓰지 않았습니다.")

    # 쓰기 직전에 원시 값을 다시 읽어 같은 검사를 다시 한다. 행 번호와 열 위치도 이 읽기로 정한다
    report.body["stage"] = "쓰기 직전 다시 읽기"
    fresh = locate(store.read_values(TAB))
    again = plan(decisions, fresh.rows, dictionary, fresh.numbers)
    report.set_plan(again)
    if again.errors:
        print(describe(again, source))
        return report.finish(1, "쓰기 직전에 다시 읽은 시트에서 걸리는 행이 생겨 아무 셀도 쓰지 않았습니다.")
    errors = _check(again)
    if errors:
        return report.finish(1, "쓰기 직전에 다시 계획한 행이 형식 검사에 걸려 시트에 쓰지 않았습니다: "
                             + json.dumps(errors, ensure_ascii=False)[:1500], check_errors=errors)
    if not again.changes:
        return report.finish(0, "쓰기 직전에 다시 읽으니 모두 이미 반영되어 있어 시트에 쓰지 않았습니다.")
    code = _address_check(store, report, again, fresh)
    if code >= 0:
        return code

    cells = cells_to_write(again, fresh.columns)
    report.body["cells"] = cells
    report.body["stage"] = "쓰기"
    try:
        response = store.write_cells(TAB, [(c["시트행"], c["열번호"], c["값"]) for c in cells])
    except Exception as e:
        failure = f"{type(e).__name__}: {e}"
        report.body["stage"] = "쓰기 실패 뒤 확인"
        try:
            diff = verify(store.read_row_values(TAB, _numbers(again)), again, cells, fresh.columns)
            state = {"결과": "일치" if not diff else "불일치", "다른 셀": diff}
        except Exception as e2:     # 다시 읽기도 실패하면 확인하지 못했다고 남긴다
            state = {"결과": "확인 못 함", "오류": f"{type(e2).__name__}: {e2}"}
        return report.finish(1, f"쓰기 요청이 실패했습니다: {failure}. 대상 셀의 지금 상태는 결과 JSON의 verify에 있습니다.",
                             error=failure, verify=state)
    report.body["written"] = True
    report.body["response"] = {k: response.get(k) for k in ("totalUpdatedCells", "totalUpdatedRows") if k in response}
    print(f"시트에 씀: {len(again.changes)}행, 셀 {len(cells)}개")

    report.body["stage"] = "확인"
    diff = verify(store.read_row_values(TAB, _numbers(again)), again, cells, fresh.columns)
    if diff:
        print("쓴 뒤 다시 읽은 값이 기대한 값과 다릅니다.")
        for d in diff:
            print(f"- 시트 {d['시트행']}행 {d['급부ID']} {d['열']}: 기대값 {d['기대값']!r}, 읽은 값 {d['읽은 값']!r}")
        report.body["stage"] = "끝"
        return report.finish(1, f"확인에서 다른 셀 {len(diff)}개가 나왔습니다.", verify={"결과": "불일치", "다른 셀": diff})
    report.body["stage"] = "끝"
    return report.finish(0, f"다시 읽어 확인함: {len(again.changes)}행의 급부ID와 세 셀이 모두 기대한 값입니다.",
                         verify={"결과": "일치", "다른 셀": []})


def _numbers(p: Plan) -> list[int]:
    return [c["시트행"] for c in p.changes]


def _address_check(store: Any, report: Report, p: Plan, located: Located) -> int:
    """대상 행을 행 번호로 요청 하나에 읽어 주소 대조를 하고 출력과 결과 JSON에 남긴다. 불일치가 있으면 1, 아니면 -1."""
    report.body["stage"] = "주소 대조"
    checks = address_check(p, located, store.read_row_values(TAB, _numbers(p)))
    text = describe_address_check(checks)
    print(text)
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
            f.write(("## 담당자 매핑 결정 반영\n\n" if heading else "") + text.replace("\n", "\n\n"))


if __name__ == "__main__":
    sys.exit(main())
