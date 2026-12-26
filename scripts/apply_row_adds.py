"""시스템 탭(sys_급부)에 결정 파일의 행을 추가한다. 이미 있는 행은 고치거나 지우지 않는다. 모델을 부르지 않는다.

  python scripts/apply_row_adds.py --decisions data/decisions/row_adds_20261226.jsonl \\
      --snapshot data/snapshot                                    # 접속 정보 없이 스냅샷으로 계획만 출력
  python scripts/apply_row_adds.py --decisions <파일> --dry-run --result result/row_adds.json
  python scripts/apply_row_adds.py --decisions <파일> --result result/row_adds.json      # 시트에 씀

급부 추출이 빠뜨린 행만 넣을 때 쓴다. 급부 전체를 다시 추출하면 응답의 표기가 달라져 기존 급부ID가 바뀌고 hum_담보매핑의
연결이 끊길 수 있다.

결정 파일은 행마다 {"탭", "행", "근거"}인 JSON Lines다(UTF-8, BOM이 있어도 읽는다). "행"은 그 탭의 모든 열을 담은 객체이고
빈 값은 null이다. 근거는 시트에 쓰지 않고 결과 JSON에만 남는다.

규칙
- 탭은 허용 목록(ADDABLE)에 있어야 한다. "행"의 열은 스키마와 글자 그대로 같아야 한다(빠진 열과 모르는 열이 없음).
- 급부ID는 ids.benefit_id(특약ID, 원시급부명)과 같아야 한다(추출과 같은 규칙의 ID). 특약ID는 시트의 sys_특약에 있어야 한다.
- 형식 검사(validate.check_row. 적재 코드가 쓰는 검사)를 통과해야 한다. 문자열의 앞뒤 공백과 유한하지 않은 숫자는 받지 않는다.
- 같은 급부ID가 결정 파일에 두 번 나오면 오류다. 시트에 이미 있으면 모든 열의 값이 같을 때만 "이미 반영됨"으로 건너뛰고(같은
  파일을 다시 실행해도 안전하다) 하나라도 다르면 오류다. 값 비교는 apply_cell_fixes.py와 같다(빈 값은 null과 빈 문자열이 같고,
  1과 1.0은 같으며, 문자열 "1"과 숫자 1은 다르다).
- 근거는 비울 수 없다.
오류가 하나라도 있으면 아무 행도 쓰지 않고 종료 코드 1이다. 결정 파일 자체를 읽지 못하면 종료 코드 2다.

작업 로그(sys_작업로그)
- 추가한 행이 화면에서 검수 대기로 보일 때만 그 급부ID에 "판정 통과" 한 행을 쓴다. 추출이 반려한 급부는 시트에 행이 없어도
  그 급부ID로 사람검토이관 기록이 남아 있고, 추출과 같은 규칙의 ID로 행을 추가하면 화면(site/model.py의 Data._pending)과
  재추출(extract/rerun.py의 pending_benefits)이 그 기록을 읽어 검수 대기로 본다. 두 곳은 가장 나중 실행의 기록만 보므로
  통과 기록이 있으면 확정된 행으로 읽는다. 판정 기록이 없는 행은 이미 확정으로 읽으므로 로그를 쓰지 않는다.
- 자기 기록이 없는 다른 종형의 행은 같은 요약서를 쓰는 종형의 기록을 옮겨 읽는다. 통과 기록 때문에 이미 있는 다른 행의 검수
  대기까지 해제되면 오류로 멈춘다.
- 이미 반영된 행이 검수 대기이면 알리기만 하고 해제하지 않는다(나중의 추출이 남긴 표시일 수 있다).

시트에 쓸 때의 순서
1. sys_급부, sys_특약, sys_상품종형, sys_작업로그를 읽어 계획한다. 머리글이 스키마와 다르면 쓰지 않는다.
2. 쓰기 직전에 다시 읽어 다시 계획한다. 그 사이에 걸리는 행이 생겼으면 쓰지 않는다.
3. 필요한 작업 로그를 먼저 덧붙이고 급부 행을 탭 끝에 덧붙인다(탭마다 요청 하나). 로그를 먼저 쓰는 이유: 급부 쓰기가 실패하면
   같은 파일을 다시 실행하면 되지만, 급부만 쓰이고 로그가 실패하면 다시 실행해도 "이미 반영됨"이라 검수 대기가 남는다.
4. 탭을 다시 읽어 추가한 행이 급부ID마다 하나씩 있고 값이 같은지, 행 수가 추가한 만큼만 늘었는지, 이미 있던 행이 그대로인지
   확인한다. 로그를 썼으면 추가한 행이 검수 대기로 읽히지 않는지도 확인한다. 어긋나면 종료 코드 1이다.
도중에 예외가 나면 어느 단계까지 했는지 결과 JSON에 남기고 종료 코드 1이다.

추가한 행에는 담보 매핑이 없다. 매핑은 매핑 배치나 매핑 의견 반영으로 따로 넣는다.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# 셀 수정 도구와 같은 규칙(값 비교, 탭 읽기, 결과 JSON, ID 가림)을 쓴다
from apply_cell_fixes import CREDENTIALS, Report, Table, _equal, _typed, canon, from_snapshot, locate  # noqa: E402
from apply_mapping_decisions import _redact, same  # noqa: E402
from postlife import ids  # noqa: E402
from postlife.extract import rerun as R  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import rows_to_values  # noqa: E402
from postlife.snapshot import KST, read_snapshot  # noqa: E402
from postlife.validate import check_row  # noqa: E402
from postlife.worklog import WorkLog  # noqa: E402

FIELDS = ("탭", "행", "근거")
BENEFITS, RIDERS, VARIANTS, LOGS = "sys_급부", "sys_특약", "sys_상품종형", "sys_작업로그"
READ_TABS = (BENEFITS, RIDERS, VARIANTS, LOGS)
# 행을 추가할 수 있는 탭. 넓히려면 그 탭의 ID 규칙과 부모 행 확인을 static_error와 plan에 더해야 한다
ADDABLE = (BENEFITS,)


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--decisions", type=Path, required=True, help="행 추가 결정 파일 (JSON Lines)")
    p.add_argument("--dry-run", action="store_true", help="시트를 읽되 쓰지 않는다. 추가할 행의 값을 출력한다")
    p.add_argument("--snapshot", type=Path, help="시트 대신 이 스냅샷 폴더를 읽는다. 시트에 쓰지 않는다")
    p.add_argument("--result", type=Path, help="결과 JSON (계획, 쓴 행, 다시 읽어 확인한 결과)")
    return p.parse_args(argv)


def _no_repeated_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out = dict(pairs)
    if len(out) != len(pairs):
        names = [k for k, _ in pairs]
        raise ValueError(f"같은 항목이 두 번 있습니다: {', '.join(sorted({k for k in names if names.count(k) > 1}))}")
    return out


def load_adds(path: Path) -> list[dict[str, Any]]:
    """결정 파일을 읽는다. 파일이 없거나, JSON 객체가 아니거나, 빠진 항목이나 두 번 적은 항목이 있거나, 항목의 자료형이 다르면
    (탭과 근거는 문자열, 행은 객체) ValueError. 탭의 허용 여부와 행의 내용은 plan이 본다."""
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
        missing = [f for f in FIELDS if f not in line]
        if missing:
            raise ValueError(f"결정 파일 {no}행에 빠진 항목이 있습니다: {', '.join(missing)}")
        bad = [f for f, kind in (("탭", str), ("행", dict), ("근거", str)) if not isinstance(line[f], kind)]
        if bad:
            raise ValueError(f"결정 파일 {no}행의 자료형이 다릅니다: {', '.join(bad)}")
        out.append({"번호": no, **{f: line[f] for f in FIELDS}})
    return out


@dataclass
class Plan:
    adds: list[dict[str, Any]] = field(default_factory=list)      # 추가할 행: 번호, 탭, 키값, 특약명, 값(열 → canon 값), 근거
    already: list[dict[str, Any]] = field(default_factory=list)   # 시트에 같은 값으로 있는 행: 번호, 탭, 키값, 검수대기
    errors: list[dict[str, Any]] = field(default_factory=list)    # 어긴 결정: 번호, 탭, 키값, 이유
    logs: list[dict[str, Any]] = field(default_factory=list)      # 검수 대기를 해제하는 작업 로그 행


def static_error(d: dict[str, Any]) -> str | None:
    """시트를 보지 않고 알 수 있는 결정의 오류(허용 탭, 열 이름, 형식 검사, ID 규칙, 근거)."""
    tab, row = d["탭"], d["행"]
    if tab not in ADDABLE:
        return f"행을 추가할 수 없는 탭입니다: {tab}. 이 도구는 {', '.join(ADDABLE)}에만 추가합니다"
    header = TABS[tab].header
    missing, unknown = [c for c in header if c not in row], [c for c in row if c not in header]
    if missing or unknown:
        return "행의 열이 스키마와 다릅니다: " + ", ".join(
            [f"빠진 열 {c}" for c in missing] + [f"모르는 열 {c}" for c in unknown])
    problems = check_row(tab, row)
    problems += [f"앞뒤에 공백이 있음: {c}={v!r}" for c, v in row.items() if isinstance(v, str) and v != v.strip()]
    problems += [f"유한한 숫자가 아님: {c}={v!r}" for c, v in row.items() if isinstance(v, float) and not math.isfinite(v)]
    if problems:
        return "형식 검사에 걸립니다: " + "; ".join(problems)
    want = ids.benefit_id(row["특약ID"], row["원시급부명"])
    if row["급부ID"] != want:
        return f"급부ID가 특약ID와 원시급부명으로 만든 ID와 다릅니다: {row['급부ID']!r} (규칙대로면 {want!r})"
    if not d["근거"].strip():
        return "근거가 비어 있습니다(공시 문서의 이름, 쪽, 주석이나 조항 번호, 요지를 적습니다)"
    return None


def waiting(benefits: list[dict[str, Any]], tables: dict[str, list[dict[str, Any]]], logs: list[dict[str, Any]]) -> set[str]:
    """검수 대기로 읽히는 급부ID. 화면의 규칙(R.waiting_rows에 판정 기록을 모두 넣음. site/model.py의 Data._pending)과 재추출의
    규칙(R.pending_benefits) 가운데 하나라도 대기로 보면 대기다. 인자의 행은 스키마 자료형이다."""
    riders, variants = tables[RIDERS], tables[VARIANTS]
    judged = [r for r in logs if r.get("대상탭") == BENEFITS and r.get("작업단계") in R.JUDGE_STEPS]
    owner = {r["특약ID"]: r["종형ID"] for r in riders}
    rows = {b["급부ID"]: owner.get(b["특약ID"]) for b in benefits}
    screen = R.waiting_rows(rows, judged, R.sharing_of(variants), R.per_variant_runs(logs))
    return set(screen) | R.pending_benefits(benefits, riders, variants, logs)


def plan(decisions: list[dict[str, Any]], tables: dict[str, Table], now: datetime, source: str) -> Plan:
    """결정 파일의 행을 지금 탭에 대조해 추가할 행, 이미 반영된 행, 오류를 나누고, 추가할 행의 검수 대기를 해제할 로그를 만든다."""
    out = Plan()
    on_sheet: dict[str, list[dict[str, Any]]] = {}
    for r in tables[BENEFITS].rows:
        on_sheet.setdefault(r["급부ID"], []).append(r)
    rider_names = {r["특약ID"]: r["원시특약명"] for r in tables[RIDERS].rows}
    seen: dict[str, int] = {}
    for d in decisions:
        tab, row = d["탭"], d["행"]
        key = row.get("급부ID")

        def fail(why: str) -> None:
            out.errors.append({"번호": d["번호"], "탭": tab, "키값": key, "이유": why})

        why = static_error(d)
        if why:
            fail(why)
            continue
        if key in seen:
            fail(f"같은 급부ID가 결정 파일에 두 번 나옵니다({seen[key]}행과 {d['번호']}행)")
            continue
        seen[key] = d["번호"]
        if row["특약ID"] not in rider_names:
            fail(f"특약ID가 {RIDERS}에 없습니다: {row['특약ID']}")
            continue
        values = {c: canon(row[c]) for c in TABS[tab].header}
        item = {"번호": d["번호"], "탭": tab, "키값": key, "특약명": rider_names[row["특약ID"]], "근거": d["근거"]}
        found = on_sheet.get(key, [])
        if not found:
            out.adds.append({**item, "값": values})
        elif len(found) > 1:
            fail(f"같은 급부ID가 {tab}에 이미 {len(found)}번 있습니다")
        elif diff := [c for c in values if not _equal(found[0][c], values[c])]:
            fail("같은 급부ID의 행이 이미 있고 값이 다릅니다(이 도구는 이미 있는 행을 고치지 않습니다): " + ", ".join(
                f"{c} 시트 {found[0][c]!r}, 결정 {values[c]!r}" for c in diff))
        else:
            out.already.append({**item, "검수대기": False})
    if not out.errors:
        _plan_logs(out, tables, now, source)
    return out


def _plan_logs(out: Plan, tables: dict[str, Table], now: datetime, source: str) -> None:
    typed = {t: [_typed(t, r) for r in table.rows] for t, table in tables.items()}
    logs = typed[LOGS]
    before = waiting(typed[BENEFITS], typed, logs)
    for a in out.already:
        a["검수대기"] = a["키값"] in before
    after_rows = typed[BENEFITS] + [_typed(BENEFITS, a["값"]) for a in out.adds]
    needs = waiting(after_rows, typed, logs) & {a["키값"] for a in out.adds}
    if not needs:
        return
    log = WorkLog(now, BENEFITS)
    targets = [a for a in out.adds if a["키값"] in needs]
    for a in targets:
        log.add("판정", a["키값"], "통과", f"행 추가 결정 파일({Path(source).name}): 원문과 대조해 정한 값으로 행을 추가함. "
                "앞선 검수 대기를 해제함")
    after = waiting(after_rows, typed, logs + log.rows)
    others = sorted(before - after)
    if others or needs & after:
        why = (f"이 행의 검수 대기를 해제하는 작업 로그가 이미 있는 다른 급부의 검수 대기도 해제합니다: {', '.join(others[:5])}"
               if others else "통과 기록을 더해도 검수 대기로 읽힙니다(지금 시각보다 나중의 실행 기록이 있는지 확인합니다)")
        out.errors += [{"번호": a["번호"], "탭": a["탭"], "키값": a["키값"], "이유": why} for a in targets]
        return
    out.logs = log.rows


def describe(p: Plan, source: str) -> str:
    text = f"결정 파일 {source}: 추가할 행 {len(p.adds)}개, 이미 반영됨 {len(p.already)}개, 오류 {len(p.errors)}개\n"
    if p.adds:
        text += "\n추가할 행\n" + "\n".join(
            f"- {a['탭']} {a['키값']} ({a['특약명']}): " + ", ".join(
                f"{c} {v!r}" for c, v in a["값"].items() if v != "" and c not in ("급부ID", "특약ID")) for a in p.adds) + "\n"
    if p.logs:
        text += "\n검수 대기를 해제하는 작업 로그(판정 통과)를 함께 쓸 행\n" + "\n".join(f"- {r['대상행ID']}" for r in p.logs) + "\n"
    if p.already:
        text += "\n이미 반영된 행 (건너뜀)\n" + "\n".join(
            f"- {a['탭']} {a['키값']}" + (" (검수 대기 표시가 있음. 이 도구는 해제하지 않음)" if a["검수대기"] else "")
            for a in p.already) + "\n"
    if p.errors:
        text += "\n오류\n" + "\n".join(f"- {e['번호']}행 {e['탭']} {e['키값']}: {e['이유']}" for e in p.errors) + "\n"
    return text


class AddReport(Report):
    """결과 JSON. 셀 수정 도구의 Report에서 셀 항목을 행 항목으로 바꿨다."""

    def __init__(self, path: Path | None, mode: str, source: str):
        super().__init__(path, mode, source)
        for name in ("address_check", "cells"):
            del self.body[name]
        self.body.update(rows=[], logs=[], logs_written=False)

    def set_plan(self, p: Plan) -> None:
        self.body["plan"] = {"stats": {"추가할 행": len(p.adds), "이미 반영됨": len(p.already), "오류": len(p.errors)},
                             "adds": p.adds, "skipped": p.already, "errors": p.errors, "logs": p.logs}


def verify(before: Table, after: Table, adds: list[dict[str, Any]]) -> tuple[list[str], dict[str, int]]:
    """다시 읽은 탭이 쓰기 직전의 탭에 추가한 행만 더한 것인지 본다. (어긋난 점, {급부ID: 시트 행 번호})."""
    diff: list[str] = []
    numbers: dict[str, int] = {}
    added = {a["키값"] for a in adds}
    for a in adds:
        at = [i for i, r in enumerate(after.rows) if r["급부ID"] == a["키값"]]
        if len(at) != 1:
            diff.append(f"{a['키값']}: 추가한 행이 하나여야 하는데 {len(at)}개입니다")
            continue
        numbers[a["키값"]] = after.numbers[at[0]]
        got = after.rows[at[0]]
        diff += [f"{a['키값']} {c}: 기대값 {v!r}, 읽은 값 {got[c]!r}" for c, v in a["값"].items() if not same(got[c], v)]
    grown = len(after.rows) - len(before.rows)
    if grown != len(adds):
        diff.append(f"행 수가 {len(adds)}개 늘어야 하는데 {grown}개 늘었습니다({len(before.rows)}개에서 {len(after.rows)}개)")
    if [r for r in after.rows if r["급부ID"] not in added] != before.rows:
        diff.append("이미 있던 행의 값이나 순서가 쓰기 직전과 다릅니다")
    return diff, numbers


def _summary(text: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(_redact("## 시스템 탭 행 추가 결정 반영\n\n" + text.replace("\n", "\n\n")))


def _after_plan(report: AddReport, p: Plan, source: str, why_not: str) -> int:
    """계획을 출력하고 결과에 남긴다. 오류가 있으면 1, 쓰지 않는 실행이면 0, 아니면 -1(계속 진행)."""
    report.body["stage"] = "계획"
    text = describe(p, source)
    print(_redact(text))
    _summary(text)
    report.set_plan(p)
    if p.errors:
        return report.finish(1, "오류가 있는 결정이 있어 시트에 아무 행도 쓰지 않았습니다.")
    if why_not:
        return report.finish(0, f"시트에 쓰지 않았습니다 ({why_not}).")
    return -1


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    try:
        decisions = load_adds(args.decisions)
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
        return _after_plan(AddReport(args.result, "snapshot", source), plan(decisions, tables, datetime.now(KST), source),
                           source, "스냅샷으로 실행")

    if not all(os.environ.get(k) for k in CREDENTIALS):
        print("접속 정보(GOOGLE_SERVICE_ACCOUNT_JSON, SPREADSHEET_ID)가 없어 시트를 읽지 못했습니다. "
              "환경변수로 넘기거나, 계획만 보려면 --snapshot data/snapshot 으로 실행합니다.")
        return 1
    report = AddReport(args.result, "dry_run" if args.dry_run else "write", source)
    try:
        return _run_sheet(args, decisions, source, report)
    except Exception as e:      # 어느 단계에서 멈췄는지 결과 JSON에 남긴다
        return report.finish(1, f"{report.body['stage']} 단계에서 예외가 나 멈췄습니다: {type(e).__name__}: {e}",
                             error=f"{type(e).__name__}: {e}")


def _read_tables(store: Any) -> dict[str, Table]:
    return {t: locate(t, store.read_values(t)) for t in READ_TABS}


def _run_sheet(args: argparse.Namespace, decisions: list[dict[str, Any]], source: str, report: AddReport) -> int:
    from postlife.sheets_io import RestBackend, SheetStore

    store = SheetStore(RestBackend.from_env())
    report.body["stage"] = "읽기"
    p = plan(decisions, _read_tables(store), datetime.now(KST), source)
    code = _after_plan(report, p, source, "--dry-run" if args.dry_run else "")
    if code >= 0:
        return code
    if not p.adds:
        return report.finish(0, "추가할 행이 없어 시트에 쓰지 않았습니다.")

    report.body["stage"] = "쓰기 직전 다시 읽기"
    fresh = _read_tables(store)
    p = plan(decisions, fresh, datetime.now(KST), source)
    report.set_plan(p)
    if p.errors:
        print(_redact(describe(p, source)))
        return report.finish(1, "쓰기 직전에 다시 읽은 시트에서 걸리는 결정이 생겨 아무 행도 쓰지 않았습니다.")
    if not p.adds:
        return report.finish(0, "쓰기 직전에 다시 읽으니 모두 이미 반영되어 있어 시트에 쓰지 않았습니다.")

    if p.logs:
        report.body.update(stage="작업 로그 쓰기", logs=p.logs)
        store.append(LOGS, p.logs)
        report.body["logs_written"] = True
        print(f"작업 로그에 씀: 행 {len(p.logs)}개")
    report.body.update(stage="쓰기", rows=[{"탭": a["탭"], "키값": a["키값"], "시트행": None, "값": a["값"]} for a in p.adds])
    try:
        # SheetStore.append는 누적 탭만 받으므로 백엔드의 append(RAW)를 바로 쓴다
        store.backend.append(BENEFITS, rows_to_values(TABS[BENEFITS], [a["값"] for a in p.adds]))
    except Exception as e:
        failure = f"{type(e).__name__}: {e}"
        report.body["stage"] = "쓰기 실패 뒤 확인"
        try:
            diff, _ = verify(fresh[BENEFITS], locate(BENEFITS, store.read_values(BENEFITS)), p.adds)
            state = {"결과": "일치" if not diff else "불일치", "다른 점": diff}
        except Exception as e2:     # 다시 읽기도 실패하면 확인하지 못했다고 남긴다
            state = {"결과": "확인 못 함", "오류": f"{type(e2).__name__}: {e2}"}
        return report.finish(1, f"쓰기 요청이 실패했습니다: {failure}. 추가할 행의 지금 상태는 결과 JSON의 verify에 있습니다.",
                             error=failure, verify=state)
    report.body["written"] = True
    print(f"시트에 씀: 행 {len(p.adds)}개")

    report.body["stage"] = "확인"
    after = {**fresh, BENEFITS: locate(BENEFITS, store.read_values(BENEFITS))}
    diff, numbers = verify(fresh[BENEFITS], after[BENEFITS], p.adds)
    for r in report.body["rows"]:
        r["시트행"] = numbers.get(r["키값"])
    if p.logs:
        after[LOGS] = locate(LOGS, store.read_values(LOGS))
        typed = {t: [_typed(t, r) for r in table.rows] for t, table in after.items()}
        left = waiting(typed[BENEFITS], typed, typed[LOGS]) & {a["키값"] for a in p.adds}
        diff += [f"{bid}: 작업 로그를 썼는데 검수 대기로 읽힙니다" for bid in sorted(left)]
    report.body["stage"] = "끝"
    if diff:
        print(_redact("쓴 뒤 다시 읽은 탭이 기대와 다릅니다.\n" + "\n".join(f"- {d}" for d in diff)))
        return report.finish(1, f"확인에서 다른 점 {len(diff)}개가 나왔습니다.", verify={"결과": "불일치", "다른 점": diff})
    return report.finish(0, f"다시 읽어 확인함: 추가한 행 {len(p.adds)}개가 급부ID마다 하나씩 있고 값이 같으며, 이미 있던 행은 그대로입니다.",
                         verify={"결과": "일치", "다른 점": []})


if __name__ == "__main__":
    sys.exit(main())
