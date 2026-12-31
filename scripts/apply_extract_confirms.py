"""추출 검수 대기인 급부를 문서 대조 결과로 확정한다. 급부 값은 고치지 않고 작업 로그(sys_작업로그)에 기록만 더한다. 모델을 부르지 않는다.

  python scripts/apply_extract_confirms.py --decisions data/decisions/extract_confirms_20261231.jsonl \\
      --snapshot data/snapshot                                    # 접속 정보 없이 스냅샷으로 계획만 출력
  python scripts/apply_extract_confirms.py --decisions <파일> --dry-run --result result/extract_confirms.json
  python scripts/apply_extract_confirms.py --decisions <파일> --result result/extract_confirms.json      # 시트에 씀

검수 대기는 sys_급부의 열이 아니라 sys_작업로그의 기록으로 정해진다. 화면(site/model.py의 Data._pending)과 재추출(extract/rerun.py의
pending_benefits)은 급부마다 작업단계가 "판정"이나 "사람검토이관"인 기록 가운데 가장 나중 실행의 것만 보고, 그 실행에 사람검토이관이
있으면 검수 대기로 읽는다(결과가 "통과"인 사람검토이관도 대기로 읽는다). 그래서 확정은 더 나중 시각의 "판정 통과" 한 행이다.

결정 파일은 행마다 {"급부ID", "확인한값", "근거", "결정일"}인 JSON Lines다(UTF-8, BOM이 있어도 읽는다). 한 행이 급부 하나의 확정이다.
- 확인한값: 문서와 대조한 열과 그 값의 객체. 검수 대기의 대상 열이 모두 있어야 한다. 대기 기록에 대상 열이 없으면 무엇이
  대기인지 알 수 없으므로 값 열(VALUE_COLUMNS)을 모두 적는다. 값은 열의 자료형으로 적고 빈 값은 null이다. ID 열과 ID의 재료 열은 적지 않는다.
- 근거: 문서 종류와 쪽 번호, 요지. 비울 수 없고 쪽 번호("12쪽")가 있어야 한다. 작업 로그의 사유에 그대로 남아 공개되므로 원문 문장을
  옮기지 않는다. 결정일: YYYY-MM-DD.

계획
- 급부ID가 sys_급부에 한 번만 있고, 확인한 값이 시트의 지금 값과 모두 같고(1과 1.0은 같고 문자열 "1"과 숫자 1은 다르다), 화면과 같은
  규칙으로 지금 검수 대기인 급부만 기록을 더한다. 값이 다르면 오류다. 값을 고쳐 확정하는 급부는 셀 수정(apply_cell_fixes.py)을 먼저
  반영한 뒤 이 도구로 확정한다.
- 값이 같고 검수 대기가 아니면 "이미 반영됨"으로 세고 쓰지 않는다. 이 도구가 남긴 기록으로 확정된 것인지, 원래 대기가 아니었는지를
  함께 출력한다.
- 자기 기록이 없는 행은 같은 요약서를 쓰는 다른 종형의 기록을 옮겨 읽는다. 그래서 한 종형의 급부를 확정하면 결정 파일에 없는 다른
  종형의 같은 급부까지 검수 대기가 해제될 수 있다. 그런 급부가 있으면 오류로 멈추고 급부ID를 출력한다(값을 확인하지 않은 행을 확정하지
  않는다). 그 급부도 확인해 같은 파일에 적는다.
오류가 하나라도 있으면 아무것도 쓰지 않고 종료 코드 1이다. 결정 파일 자체를 읽지 못하면 종료 코드 2다.

더하는 기록(확률 산정 모델의 통과 기록과 구별된다)
- 작업단계 "판정", 결과 "통과", 대상탭 sys_급부, 대상열은 확인한 열이다. 호출모델은 모델 이름이 아니라 "문서 대조"(METHOD)이고 판정확률은
  비운다. 이중 추출 적재의 기록이 호출모델에 "교차 확인"을 적는 것과 같은 방식이다. 값을 바꾸지 않으므로 변경전값과 변경후값은 비운다.
- 사유에 문서 대조에 따른 확정이고 권고로 정했으며 실무자가 확인하지 않았다는 것, 결정일, 결정 파일 이름, 근거를 적는다.

시트에 쓸 때의 순서(scripts/apply_row_adds.py와 같다)
1. sys_급부, sys_특약, sys_상품종형, sys_작업로그를 읽어 계획한다. 머리글이 스키마와 다르면 쓰지 않는다.
2. 쓰기 직전에 다시 읽어 다시 계획한다. 그 사이에 걸리는 행이 생겼으면 쓰지 않는다.
3. 작업 로그 탭 끝에 요청 하나로 덧붙인다. 다른 탭은 쓰지 않는다.
4. 네 탭을 다시 읽어 더한 기록이 로그ID마다 하나씩 있고 값이 같은지, 이미 있던 기록이 그대로인지, 대상 급부가 검수 대기로 읽히지
   않고 확인한 값이 그대로인지 본다. 어긋나면 종료 코드 1이다. 그 사이 다른 배치가 덧붙인 기록은 몇 행인지만 알린다.
도중에 예외가 나면 어느 단계까지 했는지 결과 JSON에 남기고 종료 코드 1이다.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# 셀 수정 도구, 행 추가 도구와 같은 규칙(값 비교, 탭 읽기, 검수 대기 판별, 결과 JSON, ID 가림)을 쓴다
from apply_cell_fixes import (CREDENTIALS, EDITABLE, ID_SOURCES, Report, Table, _equal, _typed, _value_error, _where, canon,  # noqa: E402
                              from_snapshot, locate)
from apply_mapping_decisions import _redact, same  # noqa: E402
from apply_row_adds import BENEFITS, LOGS, READ_TABS, RIDERS, VARIANTS, _no_repeated_keys, waiting  # noqa: E402
from postlife.extract import rerun as R  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.snapshot import KST, read_snapshot  # noqa: E402
from postlife.validate import check_row  # noqa: E402
from postlife.worklog import WorkLog  # noqa: E402

FIELDS = ("급부ID", "확인한값", "근거", "결정일")
METHOD = "문서 대조"                 # 더하는 기록의 호출모델. 모델이 아니라 문서 대조로 정했다는 표시다("교차 확인"과 같은 방식)
JUDGE, PASS = "판정", "통과"
VALUE_COLUMNS: tuple[str, ...] = EDITABLE[BENEFITS]     # 대기 기록에 대상 열이 없을 때 모두 확인해야 하는 열. 셀 수정이 고칠 수 있는 값 열과 같다
REASON_LIMIT = 400                    # WorkLog가 사유를 자르는 길이. 근거가 잘리면 기록이 불완전해지므로 넘으면 오류로 둔다
_PAGE = re.compile(r"\d\s*쪽")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--decisions", type=Path, required=True, help="추출 검수 대기 확정 결정 파일 (JSON Lines)")
    p.add_argument("--dry-run", action="store_true", help="시트를 읽되 쓰지 않는다. 확정할 급부와 확인한 값을 출력한다")
    p.add_argument("--snapshot", type=Path, help="시트 대신 이 스냅샷 폴더를 읽는다. 시트에 쓰지 않는다")
    p.add_argument("--result", type=Path, help="결과 JSON (계획, 더한 기록, 다시 읽어 확인한 결과)")
    return p.parse_args(argv)


def load_confirms(path: Path) -> list[dict[str, Any]]:
    """결정 파일을 읽는다. 파일이 없거나, JSON 객체가 아니거나, 항목이 빠지거나 더 있거나 두 번 적혔거나, 항목의 자료형이 다르면
    (확인한값은 객체, 나머지는 문자열) ValueError. 항목의 내용은 plan이 본다."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"결정 파일을 읽지 못했습니다: {path} ({e})") from e
    out = []
    for no, text in enumerate(lines, 1):
        if not text.strip():
            continue
        try:
            line = json.loads(text, object_pairs_hook=_no_repeated_keys)
        except ValueError as e:
            raise ValueError(f"결정 파일 {no}행을 JSON으로 읽지 못했습니다 ({e})") from e
        if not isinstance(line, dict):
            raise ValueError(f"결정 파일 {no}행이 객체가 아닙니다")
        missing, unknown = [f for f in FIELDS if f not in line], [f for f in line if f not in FIELDS]
        if missing or unknown:
            raise ValueError(f"결정 파일 {no}행의 항목이 다릅니다: " + ", ".join(
                [f"빠진 항목 {f}" for f in missing] + [f"모르는 항목 {f}" for f in unknown]))
        bad = [f for f in FIELDS if not isinstance(line[f], dict if f == "확인한값" else str)]
        if bad:
            raise ValueError(f"결정 파일 {no}행의 자료형이 다릅니다: {', '.join(bad)}")
        out.append({"번호": no, **line})
    return out


@dataclass
class Plan:
    confirms: list[dict[str, Any]] = field(default_factory=list)   # 확정할 급부: 번호, 급부ID, 이름, 대기열, 확인한값, 근거, 결정일
    already: list[dict[str, Any]] = field(default_factory=list)    # 값이 같고 검수 대기가 아닌 급부: 번호, 급부ID, 이름, 상태
    errors: list[dict[str, Any]] = field(default_factory=list)     # 어긴 결정: 번호, 급부ID, 이유
    logs: list[dict[str, Any]] = field(default_factory=list)       # 더할 작업 로그 행


def reason_text(d: dict[str, Any], source: str) -> str:
    return (f"문서 대조에 따른 확정(확률 산정 모델을 쓰지 않음, 권고로 정함, 실무자 미확인). 결정일 {d['결정일']}, "
            f"결정 파일 {Path(source).name}. 근거: {d['근거'].strip()}")


def static_error(d: dict[str, Any], source: str) -> str | None:
    """시트를 보지 않고 알 수 있는 결정의 오류(급부ID, 확인한 열과 값의 자료형, 근거, 결정일)."""
    if not d["급부ID"].strip():
        return "급부ID가 비어 있습니다"
    kinds = {c.name: c.type for c in TABS[BENEFITS].columns}
    if not d["확인한값"]:
        return "확인한값이 비어 있습니다(문서와 대조한 열과 값을 적습니다)"
    for col, value in d["확인한값"].items():
        if col not in kinds:
            return f"확인한값의 열이 {BENEFITS}에 없습니다: {col}"
        if col in ID_SOURCES[BENEFITS]:
            return f"ID 열이나 ID의 재료가 되는 열은 확인한값에 적지 않습니다: {col}"
        if why := _value_error(f"확인한값의 {col}", value, kinds[col], False):
            return why
    if not d["근거"].strip():
        return "근거가 비어 있습니다(문서 종류와 쪽 번호, 요지를 적습니다)"
    if not _PAGE.search(d["근거"]):
        return "근거에 문서의 쪽 번호가 없습니다(예: 요약서 31쪽)"
    try:
        if not _DAY.fullmatch(d["결정일"]):
            raise ValueError
        date.fromisoformat(d["결정일"])
    except ValueError:
        return f"결정일은 YYYY-MM-DD로 적습니다: {d['결정일']!r}"
    if (size := len(reason_text(d, source))) > REASON_LIMIT:
        return f"근거가 길어 작업 로그의 사유({REASON_LIMIT}자)에 다 들어가지 않습니다. {size - REASON_LIMIT}자를 줄입니다"
    return None


def _judged(logs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in logs if r.get("대상탭") == BENEFITS and r.get("작업단계") in R.JUDGE_STEPS]


def screen_waiting(typed: dict[str, list[dict[str, Any]]]) -> dict[str, list[str] | None]:
    """화면(site/model.py의 Data._pending)이 검수 대기로 읽는 {급부ID: 대기 대상 열}. 대기 기록 가운데 대상 열이 없거나 급부 탭의 열이
    아닌 것이 있으면 None(무엇이 대기인지 알 수 없음)이다. 인자의 행은 스키마 자료형이다."""
    owner = {r["특약ID"]: r["종형ID"] for r in typed[RIDERS]}
    rows = {b["급부ID"]: owner.get(b["특약ID"]) for b in typed[BENEFITS]}
    header = TABS[BENEFITS].header
    out: dict[str, list[str] | None] = {}
    for bid, review in R.waiting_rows(rows, _judged(typed[LOGS]), R.sharing_of(typed[VARIANTS]), R.per_variant_runs(typed[LOGS])).items():
        named = [[c.strip() for c in str(r.get("대상열") or "").split(",") if c.strip()] for r in review]
        cols = {c for n in named for c in n}
        out[bid] = [c for c in header if c in cols] if all(named) and cols <= set(header) else None
    return out


def _latest_methods(logs: list[dict[str, Any]]) -> dict[str, set[str]]:
    """급부ID마다 가장 나중 실행의 판정 기록에 적힌 호출모델."""
    last: dict[str, tuple[str, set[str]]] = {}
    for r in _judged(logs):
        stamp, target = str(r.get("실행일시") or ""), r.get("대상행ID")
        if target not in last or stamp > last[target][0]:
            last[target] = (stamp, set())
        if stamp == last[target][0]:
            last[target][1].add(r.get("호출모델") or "")
    return {target: methods for target, (_, methods) in last.items()}


def plan(decisions: list[dict[str, Any]], tables: dict[str, Table], now: datetime, source: str) -> Plan:
    """결정 파일의 급부를 지금 탭에 대조해 확정할 급부, 이미 확정된 급부, 오류를 나누고 더할 작업 로그를 만든다."""
    out = Plan()
    typed = {t: [_typed(t, r) for r in table.rows] for t, table in tables.items()}
    pending, methods = screen_waiting(typed), _latest_methods(typed[LOGS])
    benefits = tables[BENEFITS]
    at: dict[str, list[int]] = {}
    for i, r in enumerate(benefits.rows):
        at.setdefault(r["급부ID"], []).append(i)
    rider_names = {r["특약ID"]: r["원시특약명"] for r in tables[RIDERS].rows}
    seen: dict[str, int] = {}
    for d in decisions:
        bid = d["급부ID"]

        def fail(why: str) -> None:
            out.errors.append({"번호": d["번호"], "급부ID": bid, "이유": why})

        if why := static_error(d, source):
            fail(why)
            continue
        if bid in seen:
            fail(f"같은 급부ID가 결정 파일에 두 번 나옵니다({seen[bid]}행과 {d['번호']}행)")
            continue
        seen[bid] = d["번호"]
        found = at.get(bid, [])
        if not found:
            fail(f"급부ID가 {BENEFITS}에 없습니다")
            continue
        if len(found) > 1:
            fail(f"같은 급부ID가 {BENEFITS}에 {len(found)}번 있습니다({_where(found, benefits.numbers)})")
            continue
        row = benefits.rows[found[0]]
        values = {c: canon(v) for c, v in d["확인한값"].items()}
        if diff := [c for c, v in values.items() if not _equal(row[c], v)]:
            fail("확인한 값이 시트의 지금 값과 다릅니다(값을 고쳐 확정하려면 셀 수정을 먼저 반영합니다): " + ", ".join(
                f"{c} 시트 {row[c]!r}, 결정 {values[c]!r}" for c in diff))
            continue
        item = {"번호": d["번호"], "급부ID": bid, "이름": f"{rider_names.get(row['특약ID'])}, {row['원시급부명']}"}
        if bid not in pending:
            mine = METHOD in methods.get(bid, set())
            out.already.append({**item, "상태": "문서 대조로 확정한 기록이 있음" if mine else "검수 대기가 아니었음(이 도구의 기록 없음)"})
            continue
        needs = pending[bid]
        if lack := [c for c in (VALUE_COLUMNS if needs is None else needs) if c not in values]:
            fail(("대기 기록에 대상 열이 없어 값 열을 모두 확인해야 합니다. " if needs is None else "검수 대기인 열을 확인하지 않았습니다. ")
                 + f"확인한값에 없는 열: {', '.join(lack)}")
            continue
        out.confirms.append({**item, "대기열": needs, "확인한값": values, "근거": d["근거"], "결정일": d["결정일"]})
    if not out.errors and out.confirms:
        _plan_logs(out, typed, now, source)
    return out


def _plan_logs(out: Plan, typed: dict[str, list[dict[str, Any]]], now: datetime, source: str) -> None:
    log = WorkLog(now, BENEFITS)
    header = TABS[BENEFITS].header
    for c in out.confirms:
        log.add(JUDGE, c["급부ID"], PASS, reason_text(c, source), model=METHOD,
                column=", ".join(x for x in header if x in c["확인한값"]))
    if problems := [p for r in log.rows for p in check_row(LOGS, r)]:
        raise AssertionError(f"작업 로그 행이 형식 검사에 걸립니다: {problems[:3]}")
    targets = {c["급부ID"]: c for c in out.confirms}
    before = waiting(typed[BENEFITS], typed, typed[LOGS])
    after = waiting(typed[BENEFITS], typed, typed[LOGS] + log.rows)
    stuck = targets.keys() & after
    others = sorted(before - after - targets.keys())
    out.errors += [{"번호": targets[b]["번호"], "급부ID": b, "이유": "통과 기록을 더해도 검수 대기로 읽힙니다(지금 시각과 같거나 나중인 "
                    "실행의 기록이 있는지 확인합니다)"} for b in sorted(stuck)]
    # 자기 기록이 없는 행은 급부ID의 종형ID 뒤 꼬리가 같은 다른 종형의 기록을 옮겨 읽는다. 어느 결정이 푸는지 꼬리로 찾는다
    owner = {r["특약ID"]: r["종형ID"] for r in typed[RIDERS]}
    tail = {b["급부ID"]: b["급부ID"][len(owner.get(b["특약ID"]) or ""):] for b in typed[BENEFITS]}
    for b in others:
        cause = [c["번호"] for c in out.confirms if tail[c["급부ID"]] == tail[b]]
        out.errors.append({"번호": cause[0] if cause else 0, "급부ID": b, "이유": "결정 파일에 없는 급부인데 "
                           f"{', '.join(f'{n}행' for n in cause) or '이 파일'}의 확정으로 검수 대기가 함께 해제됩니다(자기 기록이 없어 같은 "
                           "요약서를 쓰는 종형의 기록을 옮겨 읽음). 이 급부도 확인해 결정 파일에 적습니다"})
    if out.errors:
        out.errors.sort(key=lambda e: (e["번호"], e["급부ID"]))
        return
    out.logs = log.rows


def _show(values: dict[str, Any]) -> str:
    return ", ".join(f"{c} {'빈 값' if v == '' else repr(v)}" for c, v in values.items())


def describe(p: Plan, source: str) -> str:
    text = (f"결정 파일 {source}: 확정할 급부 {len(p.confirms)}개, 이미 반영됨 {len(p.already)}개, 오류 {len(p.errors)}개, "
            f"더할 작업 로그 {len(p.logs)}행\n")
    if p.confirms:
        text += "\n확정할 급부\n" + "\n".join(
            f"- {c['급부ID']} ({c['이름']}): 대기 열 {', '.join(c['대기열']) if c['대기열'] else '기록에 없음'}. 확인한 값 {_show(c['확인한값'])}"
            for c in p.confirms) + "\n"
    if p.already:
        text += "\n이미 반영됨 (건너뜀)\n" + "\n".join(f"- {a['급부ID']} ({a['이름']}): {a['상태']}" for a in p.already) + "\n"
    if p.errors:
        text += "\n오류\n" + "\n".join(f"- {e['번호']}행 {e['급부ID']}: {e['이유']}" for e in p.errors) + "\n"
    return text


class ConfirmReport(Report):
    """결과 JSON. 셀 수정 도구의 Report에서 셀 항목을 작업 로그 항목으로 바꿨다."""

    def __init__(self, path: Path | None, mode: str, source: str):
        super().__init__(path, mode, source)
        for name in ("address_check", "cells"):
            del self.body[name]
        self.body.update(logs=[])

    def set_plan(self, p: Plan) -> None:
        self.body["plan"] = {"stats": {"확정할 급부": len(p.confirms), "이미 반영됨": len(p.already), "오류": len(p.errors),
                                       "더할 작업 로그": len(p.logs)},
                             "confirms": p.confirms, "skipped": p.already, "errors": p.errors, "logs": p.logs}


def verify_logs(before: Table, after: Table, logs: list[dict[str, Any]]) -> tuple[list[str], int]:
    """다시 읽은 작업 로그가 쓰기 직전의 기록에 더한 기록을 덧붙인 것인지 본다. (어긋난 점, 다른 배치가 그 사이 덧붙인 행 수)."""
    diff: list[str] = []
    size = len(before.rows)
    if after.rows[:size] != before.rows:
        diff.append("이미 있던 작업 로그의 값이나 순서가 쓰기 직전과 다릅니다")
    tail = after.rows[size:]
    found: dict[str, list[dict[str, Any]]] = {}
    for r in tail:
        found.setdefault(r["로그ID"], []).append(r)
    for want in logs:
        got = found.get(want["로그ID"], [])
        if len(got) != 1:
            diff.append(f"{want['대상행ID']}: 더한 기록이 하나여야 하는데 {len(got)}개입니다")
            continue
        diff += [f"{want['대상행ID']} {c}: 기대값 {canon(want[c])!r}, 읽은 값 {got[0][c]!r}" for c in TABS[LOGS].header
                 if not same(got[0][c], canon(want[c]))]
    mine = {r["로그ID"] for r in logs}
    return diff, sum(1 for r in tail if r["로그ID"] not in mine)


def _summary(text: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(_redact("## 추출 검수 대기 확정 반영\n\n" + text.replace("\n", "\n\n")))


def _after_plan(report: ConfirmReport, p: Plan, source: str, why_not: str) -> int:
    """계획을 출력하고 결과에 남긴다. 오류가 있으면 1, 쓰지 않는 실행이면 0, 아니면 -1(계속 진행)."""
    report.body["stage"] = "계획"
    text = describe(p, source)
    print(_redact(text))
    _summary(text)
    report.set_plan(p)
    if p.errors:
        return report.finish(1, "오류가 있는 결정이 있어 시트에 아무것도 쓰지 않았습니다.")
    if why_not:
        return report.finish(0, f"시트에 쓰지 않았습니다 ({why_not}).")
    return -1


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    try:
        decisions = load_confirms(args.decisions)
    except ValueError as e:
        print(e)
        return 2
    if not decisions:
        print(f"결정 파일에 행이 없습니다: {args.decisions}")
        return 2
    source = str(args.decisions)

    if args.snapshot:
        data = read_snapshot(args.snapshot)
        missing = [t for t in READ_TABS if t not in data]
        if missing:
            print(f"스냅샷에 없는 탭: {missing}")
            return 2
        tables = {t: from_snapshot(t, data[t]) for t in READ_TABS}
        return _after_plan(ConfirmReport(args.result, "snapshot", source), plan(decisions, tables, datetime.now(KST), source),
                           source, "스냅샷으로 실행")

    if not all(os.environ.get(k) for k in CREDENTIALS):
        print("접속 정보(GOOGLE_SERVICE_ACCOUNT_JSON, SPREADSHEET_ID)가 없어 시트를 읽지 못했습니다. "
              "환경변수로 넘기거나, 계획만 보려면 --snapshot data/snapshot 으로 실행합니다.")
        return 1
    report = ConfirmReport(args.result, "dry_run" if args.dry_run else "write", source)
    try:
        return _run_sheet(args, decisions, source, report)
    except Exception as e:      # 어느 단계에서 멈췄는지 결과 JSON에 남긴다
        return report.finish(1, f"{report.body['stage']} 단계에서 예외가 나 멈췄습니다: {type(e).__name__}: {e}",
                             error=f"{type(e).__name__}: {e}")


def _read_tables(store: Any) -> dict[str, Table]:
    return {t: locate(t, store.read_values(t)) for t in READ_TABS}


def _run_sheet(args: argparse.Namespace, decisions: list[dict[str, Any]], source: str, report: ConfirmReport) -> int:
    from postlife.sheets_io import RestBackend, SheetStore

    store = SheetStore(RestBackend.from_env())
    report.body["stage"] = "읽기"
    p = plan(decisions, _read_tables(store), datetime.now(KST), source)
    code = _after_plan(report, p, source, "--dry-run" if args.dry_run else "")
    if code >= 0:
        return code
    if not p.confirms:
        return report.finish(0, "확정할 급부가 없어 시트에 쓰지 않았습니다.")

    report.body["stage"] = "쓰기 직전 다시 읽기"
    fresh = _read_tables(store)
    p = plan(decisions, fresh, datetime.now(KST), source)
    report.set_plan(p)
    if p.errors:
        print(_redact(describe(p, source)))
        return report.finish(1, "쓰기 직전에 다시 읽은 시트에서 걸리는 결정이 생겨 아무것도 쓰지 않았습니다.")
    if not p.confirms:
        return report.finish(0, "쓰기 직전에 다시 읽으니 모두 이미 반영되어 있어 시트에 쓰지 않았습니다.")

    report.body.update(stage="쓰기", logs=p.logs)
    try:
        store.append(LOGS, p.logs)
    except Exception as e:
        failure = f"{type(e).__name__}: {e}"
        report.body["stage"] = "쓰기 실패 뒤 확인"
        try:
            diff, _ = verify_logs(fresh[LOGS], locate(LOGS, store.read_values(LOGS)), p.logs)
            state = {"결과": "일치" if not diff else "불일치", "다른 점": diff}
        except Exception as e2:     # 다시 읽기도 실패하면 확인하지 못했다고 남긴다
            state = {"결과": "확인 못 함", "오류": f"{type(e2).__name__}: {e2}"}
        return report.finish(1, f"쓰기 요청이 실패했습니다: {failure}. 더할 기록의 지금 상태는 결과 JSON의 verify에 있습니다.",
                             error=failure, verify=state)
    report.body["written"] = True
    print(f"작업 로그에 씀: 행 {len(p.logs)}개")

    report.body["stage"] = "확인"
    after = _read_tables(store)
    diff, foreign = verify_logs(fresh[LOGS], after[LOGS], p.logs)
    left = plan(decisions, after, datetime.now(KST), source)        # 모두 "이미 반영됨"이어야 한다(대기가 풀렸고 확인한 값이 그대로다)
    diff += [f"{c['급부ID']}: 기록을 더했는데 검수 대기로 읽힙니다" for c in left.confirms]
    diff += [f"{e['급부ID']}: {e['이유']}" for e in left.errors]
    report.body["stage"] = "끝"
    if foreign:
        print(f"쓰는 사이 다른 배치가 작업 로그에 {foreign}행을 덧붙였습니다(이 도구의 기록이 아님).")
    if diff:
        print(_redact("쓴 뒤 다시 읽은 탭이 기대와 다릅니다.\n" + "\n".join(f"- {d}" for d in diff)))
        return report.finish(1, f"확인에서 다른 점 {len(diff)}개가 나왔습니다.", verify={"결과": "불일치", "다른 점": diff})
    return report.finish(0, f"다시 읽어 확인함: 기록 {len(p.logs)}행이 하나씩 있고 값이 같으며, 대상 급부가 검수 대기로 읽히지 않습니다.",
                         verify={"결과": "일치", "다른 점": []})


if __name__ == "__main__":
    sys.exit(main())
