"""시스템 탭(sys_특약, sys_급부)에 결정 파일의 행을 추가한다. 이미 있는 행은 고치거나 지우지 않는다. 모델을 부르지 않는다.

  python scripts/apply_row_adds.py --decisions data/decisions/row_adds_20261226.jsonl \\
      --snapshot data/snapshot                                    # 접속 정보 없이 스냅샷으로 계획만 출력
  python scripts/apply_row_adds.py --decisions <파일> --dry-run --result result/row_adds.json
  python scripts/apply_row_adds.py --decisions <파일> --result result/row_adds.json      # 시트에 씀

급부 추출이 빠뜨렸거나 적재하지 않고 두었던 급부 행과, 그 급부의 특약이 시트에 없을 때 특약 행을 넣을 때 쓴다. 급부 전체를 다시
추출하면 응답의 표기가 달라져 기존 급부ID가 바뀌고 hum_담보매핑의 연결이 끊길 수 있다.

결정 파일은 행마다 {"탭", "행", "근거"}인 JSON Lines다(UTF-8, BOM이 있어도 읽는다). "행"은 그 탭의 모든 열을 담은 객체이고
빈 값은 null이다. 근거는 시트에 쓰지 않고 결과 JSON에만 남는다. 특약 행과 급부 행을 한 파일에 함께 적을 수 있고 순서는 상관없다.

규칙
- 탭은 허용 목록(ADDABLE)에 있어야 한다. "행"의 열은 스키마와 글자 그대로 같아야 한다(빠진 열과 모르는 열이 없음).
- 급부 행: 급부ID는 ids.benefit_id(특약ID, 원시급부명)과 같아야 한다(추출과 같은 규칙의 ID). 특약ID는 시트의 sys_특약이나 같은
  결정 파일의 특약 행에 있어야 한다.
- 특약 행: 특약ID는 ids.rider_id(종형ID, 원시특약명), 특약계보키는 ids.rider_lineage_key(원시특약명)과 같아야 한다. 종형은 시트의
  sys_상품종형에 있고, 급부를 적재하는 종형(인수기준만 모은 종형이 아님)이어야 한다. 갱신형이면 갱신주기년(1 이상)이 있어야 하고,
  갱신형이 아니면 비운다. 주계약 행이 이미 있는 종형에 주계약 행을 더하지 않는다.
- 형식 검사(validate.check_row. 적재 코드가 쓰는 검사)를 통과해야 한다. 문자열의 앞뒤 공백과 유한하지 않은 숫자는 받지 않는다.
- 같은 ID가 결정 파일에 두 번 나오면 오류다. 시트에 이미 있으면 모든 열의 값이 같을 때만 "이미 반영됨"으로 건너뛰고(같은
  파일을 다시 실행해도 안전하다) 하나라도 다르면 오류다. 값 비교는 apply_cell_fixes.py와 같다(빈 값은 null과 빈 문자열이 같고,
  1과 1.0은 같으며, 문자열 "1"과 숫자 1은 다르다).
- 특약 행의 가입한도 네 열(job.LIMIT_COLUMNS)은 급부 추출이 채우지 않고 셀 수정이나 특약 가입조건 적재가 나중에 채운다. 결정에서
  비워 둔 가입한도 열은 정하지 않은 값으로 보아, 시트에 값이 있어도 다른 값으로 보지 않고 출력에만 남긴다. 결정에 적은 값은 비교한다.
- 근거는 비울 수 없다.
오류가 하나라도 있으면 어느 탭에도 쓰지 않고 종료 코드 1이다. 결정 파일 자체를 읽지 못하면 종료 코드 2다.

작업 로그(sys_작업로그)
- 추가한 급부 행이 화면에서 검수 대기로 보일 때만 그 급부ID에 "판정 통과" 한 행을 쓴다. 추출이 반려한 급부는 시트에 행이 없어도
  그 급부ID로 사람검토이관 기록이 남아 있고, 추출과 같은 규칙의 ID로 행을 추가하면 화면(site/model.py의 Data._pending)과
  재추출(extract/rerun.py의 pending_benefits)이 그 기록을 읽어 검수 대기로 본다. 두 곳은 가장 나중 실행의 기록만 보므로
  통과 기록이 있으면 확정된 행으로 읽는다. 판정 기록이 없는 행은 이미 확정으로 읽으므로 로그를 쓰지 않는다.
- 자기 기록이 없는 다른 종형의 행은 같은 요약서를 쓰는 종형의 기록을 옮겨 읽는다. 통과 기록 때문에 이미 있는 다른 행의 검수
  대기까지 해제되면 오류로 멈춘다.
- 이미 반영된 행이 검수 대기이면 알리기만 하고 해제하지 않는다(나중의 추출이 남긴 표시일 수 있다).
- 특약 행에는 검수 대기가 없으므로 작업 로그를 쓰지 않는다.

시트에 쓸 때의 순서
1. sys_급부, sys_특약, sys_상품종형, sys_작업로그를 읽어 계획한다. 머리글이 스키마와 다르면 쓰지 않는다.
2. 쓰기 직전에 다시 읽어 다시 계획한다. 그 사이에 걸리는 행이 생겼으면 쓰지 않는다.
3. 필요한 작업 로그를 먼저 덧붙인다. 로그를 먼저 쓰는 이유: 급부 쓰기가 실패하면 같은 파일을 다시 실행하면 되지만, 급부만 쓰이고
   로그가 실패하면 다시 실행해도 "이미 반영됨"이라 검수 대기가 남는다.
4. 특약 행, 급부 행의 순서로(ADDABLE의 순서) 탭마다 요청 하나로 탭 끝에 덧붙이고, 덧붙일 때마다 그 탭을 다시 읽어 추가한 행이
   ID마다 하나씩 있고 값이 같은지, 행 수가 추가한 만큼만 늘었는지, 이미 있던 행이 그대로인지 확인한다. 특약을 먼저 쓰는 이유:
   특약 행이 없는 급부 행이 시트에 남지 않게 한다. 특약의 쓰기나 확인이 어긋나면 급부는 쓰지 않는다.
5. 로그를 썼으면 추가한 급부가 검수 대기로 읽히지 않는지도 확인한다. 어긋나면 종료 코드 1이다.
도중에 멈추면 어느 단계까지 했는지(stage, logs_written, 쓴 탭 written_tabs, 다시 읽은 결과 verify)를 결과 JSON에 남기고 종료 코드
1이다. written은 추가할 행을 모든 탭에 쓴 때만 참이다. 특약만 쓰고 멈췄으면 같은 파일을 다시 실행한다(특약은 "이미 반영됨"이 된다).

추가한 급부에는 담보 매핑이 없다. 매핑은 매핑 배치나 매핑 의견 반영으로 따로 넣는다.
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
from postlife import ids, roles  # noqa: E402
from postlife.extract import rerun as R  # noqa: E402
from postlife.extract.job import LIMIT_COLUMNS  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import rows_to_values  # noqa: E402
from postlife.snapshot import KST, read_snapshot  # noqa: E402
from postlife.validate import check_row  # noqa: E402
from postlife.worklog import WorkLog  # noqa: E402

FIELDS = ("탭", "행", "근거")
BENEFITS, RIDERS, VARIANTS, LOGS = "sys_급부", "sys_특약", "sys_상품종형", "sys_작업로그"
READ_TABS = (BENEFITS, RIDERS, VARIANTS, LOGS)
# 행을 추가할 수 있는 탭. 이 순서로 쓴다(부모인 특약이 먼저). 넓히려면 그 탭의 ID 규칙과 부모 행 확인을 _id_error와 _parent_error에
# 더해야 한다
ADDABLE = (RIDERS, BENEFITS)
MAIN_KIND = "주계약"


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
    # 시트에 같은 값으로 있는 행: 번호, 탭, 키값, 검수대기. 결정에서 비운 가입한도가 시트에 있으면 시트의가입한도
    already: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)    # 어긴 결정: 번호, 탭, 키값, 이유
    logs: list[dict[str, Any]] = field(default_factory=list)      # 검수 대기를 해제하는 작업 로그 행
    bare: list[str] = field(default_factory=list)                 # 추가할 특약 가운데 급부 행이 시트에도 이 파일에도 없는 특약ID

    def of(self, tab: str) -> list[dict[str, Any]]:
        return [a for a in self.adds if a["탭"] == tab]

    def by_tab(self) -> dict[str, dict[str, int]]:
        return {t: {name: sum(x["탭"] == t for x in items) for name, items in (
            ("추가할 행", self.adds), ("이미 반영됨", self.already), ("오류", self.errors))} for t in ADDABLE}


def _id_error(tab: str, row: dict[str, Any]) -> str | None:
    """ID가 추출과 같은 규칙의 값이 아니면 그 이유."""
    if tab == BENEFITS:
        rules = (("급부ID", "특약ID와 원시급부명으로 만든 ID와", ids.benefit_id(row["특약ID"], row["원시급부명"])),)
    else:
        rules = (("특약ID", "종형ID와 원시특약명으로 만든 ID와", ids.rider_id(row["종형ID"], row["원시특약명"])),
                 ("특약계보키", "원시특약명으로 만든 값과", ids.rider_lineage_key(row["원시특약명"])))
    wrong = [f"{col}가 {source} 다릅니다: {row[col]!r} (규칙대로면 {want!r})"
             for col, source, want in rules if row[col] != want]
    return "; ".join(wrong) or None


def _renewal_problems(row: dict[str, Any]) -> list[str]:
    """특약 행의 갱신 주기 가운데 형식 검사(validate.check_row. 갱신형이면 필수)가 보지 않는 것."""
    years = row.get("갱신주기년")
    if years in (None, "") or isinstance(years, bool) or not isinstance(years, int):
        return []
    out = [f"갱신주기년이 1 미만: {years}"] if years < 1 else []
    return out + ([f"갱신형이 아닌데 갱신주기년이 있음: {years}"] if row.get("갱신여부") is False else [])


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
    problems = check_row(tab, row) + (_renewal_problems(row) if tab == RIDERS else [])
    problems += [f"앞뒤에 공백이 있음: {c}={v!r}" for c, v in row.items() if isinstance(v, str) and v != v.strip()]
    problems += [f"유한한 숫자가 아님: {c}={v!r}" for c, v in row.items() if isinstance(v, float) and not math.isfinite(v)]
    if problems:
        return "형식 검사에 걸립니다: " + "; ".join(problems)
    why = _id_error(tab, row)
    if why:
        return why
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


def _parent_error(tab: str, row: dict[str, Any], tables: dict[str, Table], names: dict[str, str],
                  broken: dict[str, int]) -> str | None:
    """부모 행(급부는 특약, 특약은 종형)이 맞지 않으면 그 이유. names: 시트와 이 파일의 {특약ID: 특약명}. broken: 이 파일에서 오류가 난
    특약 행의 {특약ID: 결정 파일 행 번호}."""
    if tab == BENEFITS:
        rider = row["특약ID"]
        if rider in names:
            return None
        if rider in broken:
            return f"특약ID의 특약 행({broken[rider]}행)에 오류가 있습니다: {rider}"
        return f"특약ID가 {RIDERS}에 없습니다: {rider}. 새 특약이면 특약 행을 같은 결정 파일에 함께 적습니다"
    vid = row["종형ID"]
    found = [v["비교역할구분"] for v in tables[VARIANTS].rows if v["종형ID"] == vid]
    if len(found) != 1:
        return f"종형ID가 {VARIANTS}에 " + (f"{len(found)}번 있습니다: {vid}" if found else f"없습니다: {vid}")
    if roles.is_gate_only(found[0]):
        return f"인수기준만 모은 종형이라 특약 행을 추가하지 않습니다(비교역할구분 {found[0]}): {vid}"
    if row["담보구분"] == MAIN_KIND and any(r["종형ID"] == vid and r["담보구분"] == MAIN_KIND and r["특약ID"] != row["특약ID"]
                                       for r in tables[RIDERS].rows):
        return f"종형에 주계약 행이 이미 있습니다. 주계약 행은 종형마다 하나입니다: {vid}"
    return None


def plan(decisions: list[dict[str, Any]], tables: dict[str, Table], now: datetime, source: str) -> Plan:
    """결정 파일의 행을 지금 탭에 대조해 추가할 행, 이미 반영된 행, 오류를 나누고, 추가할 행의 검수 대기를 해제할 로그를 만든다.
    특약 행을 먼저 보므로 결정 파일에서 특약 행이 그 급부 행보다 뒤에 있어도 된다."""
    out = Plan()
    on_sheet: dict[str, dict[str, list[dict[str, Any]]]] = {t: {} for t in ADDABLE}
    for t in ADDABLE:
        for r in tables[t].rows:
            on_sheet[t].setdefault(r[TABS[t].key], []).append(r)
    names = {r["특약ID"]: r["원시특약명"] for r in tables[RIDERS].rows}
    broken: dict[str, int] = {}
    seen: dict[tuple[str, str], int] = {}
    for d in sorted(decisions, key=lambda x: x["탭"] != RIDERS):      # 파일 안의 순서는 유지된다(안정 정렬)
        tab, row = d["탭"], d["행"]
        key_name = TABS[tab].key if tab in ADDABLE else "급부ID"
        key = row.get(key_name)

        def fail(why: str) -> None:
            out.errors.append({"번호": d["번호"], "탭": tab, "키값": key, "이유": why})
            if tab == RIDERS and isinstance(key, str):
                broken.setdefault(key, d["번호"])

        why = static_error(d)
        if why:
            fail(why)
            continue
        if (tab, key) in seen:
            fail(f"같은 {key_name}가 결정 파일에 두 번 나옵니다({seen[tab, key]}행과 {d['번호']}행)")
            continue
        seen[tab, key] = d["번호"]
        why = _parent_error(tab, row, tables, names, broken)
        if why:
            fail(why)
            continue
        values = {c: canon(row[c]) for c in TABS[tab].header}
        item = {"번호": d["번호"], "탭": tab, "키값": key,
                "특약명": names[row["특약ID"]] if tab == BENEFITS else row["원시특약명"], "근거": d["근거"]}
        found = on_sheet[tab].get(key, [])
        if len(found) > 1:
            fail(f"같은 {key_name}가 {tab}에 이미 {len(found)}번 있습니다")
            continue
        if not found:
            out.adds.append({**item, "값": values})
            if tab == RIDERS:
                names[key] = row["원시특약명"]
            continue
        diff = [c for c in values if not _equal(found[0][c], values[c])]
        # 결정에서 비운 가입한도는 정하지 않은 값이다. 나중에 셀 수정이나 특약 가입조건 적재가 채운 값을 다른 값으로 보지 않는다
        filled = [c for c in diff if tab == RIDERS and c in LIMIT_COLUMNS and values[c] == ""]
        diff = [c for c in diff if c not in filled]
        if diff:
            fail(f"같은 {key_name}의 행이 이미 있고 값이 다릅니다(이 도구는 이미 있는 행을 고치지 않습니다): " + ", ".join(
                f"{c} 시트 {found[0][c]!r}, 결정 {values[c]!r}" for c in diff))
        else:
            out.already.append({**item, "검수대기": False, **({"시트의가입한도": {c: found[0][c] for c in filled}} if filled else {})})
    for items in (out.adds, out.already, out.errors):
        items.sort(key=lambda x: x["번호"])
    used = {r["특약ID"] for r in tables[BENEFITS].rows} | {a["값"]["특약ID"] for a in out.of(BENEFITS)}
    out.bare = [a["키값"] for a in out.of(RIDERS) if a["키값"] not in used]
    if not out.errors:
        _plan_logs(out, tables, now, source)
    return out


def _plan_logs(out: Plan, tables: dict[str, Table], now: datetime, source: str) -> None:
    typed = {t: [_typed(t, r) for r in table.rows] for t, table in tables.items()}
    logs = typed[LOGS]
    before = waiting(typed[BENEFITS], typed, logs)
    for a in out.already:
        a["검수대기"] = a["키값"] in before
    after_rows = typed[BENEFITS] + [_typed(BENEFITS, a["값"]) for a in out.of(BENEFITS)]
    # 새 특약의 급부도 종형을 찾아야 같은 요약서를 쓰는 다른 종형의 기록을 옮겨 읽는다
    typed = {**typed, RIDERS: typed[RIDERS] + [_typed(RIDERS, a["값"]) for a in out.of(RIDERS)]}
    needs = waiting(after_rows, typed, logs) & {a["키값"] for a in out.of(BENEFITS)}
    if not needs:
        return
    log = WorkLog(now, BENEFITS)
    targets = [a for a in out.of(BENEFITS) if a["키값"] in needs]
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
    text += "".join(f"- {t}: " + ", ".join(f"{name} {n}개" for name, n in counts.items()) + "\n" for t, counts in p.by_tab().items())
    if p.adds:
        text += "\n추가할 행\n" + "\n".join(
            f"- {a['탭']} {a['키값']} ({a['특약명']}): " + ", ".join(
                f"{c} {v!r}" for c, v in a["값"].items() if v != "" and c not in ("급부ID", "특약ID", "특약계보키")) for a in p.adds) + "\n"
    if p.bare:
        text += "\n급부 행이 시트에도 이 파일에도 없는 특약 (오류는 아님. 빠뜨린 급부가 없는지 확인)\n" + "\n".join(f"- {t}" for t in p.bare) + "\n"
    if p.logs:
        text += "\n검수 대기를 해제하는 작업 로그(판정 통과)를 함께 쓸 행\n" + "\n".join(f"- {r['대상행ID']}" for r in p.logs) + "\n"
    if p.already:
        text += "\n이미 반영된 행 (건너뜀)\n" + "\n".join(
            f"- {a['탭']} {a['키값']}" + (" (검수 대기 표시가 있음. 이 도구는 해제하지 않음)" if a["검수대기"] else "")
            + (" (결정에서 비운 가입한도가 시트에 있음: " + ", ".join(f"{c} {v!r}" for c, v in a["시트의가입한도"].items()) + ")"
               if a.get("시트의가입한도") else "")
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
        self.body.update(rows=[], logs=[], logs_written=False, written_tabs=[])

    def set_plan(self, p: Plan) -> None:
        self.body["plan"] = {"stats": {"추가할 행": len(p.adds), "이미 반영됨": len(p.already), "오류": len(p.errors)},
                             "by_tab": p.by_tab(), "riders_without_benefits": p.bare,
                             "adds": p.adds, "skipped": p.already, "errors": p.errors, "logs": p.logs}


def verify(before: Table, after: Table, adds: list[dict[str, Any]]) -> tuple[list[str], dict[str, int]]:
    """다시 읽은 탭이 쓰기 직전의 탭에 추가한 행만 더한 것인지 본다. (어긋난 점, {키값: 시트 행 번호}). adds는 그 탭의
    행만 준다."""
    key = TABS[before.tab].key
    diff: list[str] = []
    numbers: dict[str, int] = {}
    added = {a["키값"] for a in adds}
    for a in adds:
        at = [i for i, r in enumerate(after.rows) if r[key] == a["키값"]]
        if len(at) != 1:
            diff.append(f"{a['키값']}: 추가한 행이 하나여야 하는데 {len(at)}개입니다")
            continue
        numbers[a["키값"]] = after.numbers[at[0]]
        got = after.rows[at[0]]
        diff += [f"{a['키값']} {c}: 기대값 {v!r}, 읽은 값 {got[c]!r}" for c, v in a["값"].items() if not same(got[c], v)]
    grown = len(after.rows) - len(before.rows)
    if grown != len(adds):
        diff.append(f"행 수가 {len(adds)}개 늘어야 하는데 {grown}개 늘었습니다({len(before.rows)}개에서 {len(after.rows)}개)")
    if [r for r in after.rows if r[key] not in added] != before.rows:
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
    report.body["rows"] = [{"탭": a["탭"], "키값": a["키값"], "시트행": None, "값": a["값"]} for a in p.adds]
    todo = [t for t in ADDABLE if p.of(t)]
    after = dict(fresh)
    for tab in todo:
        code = _write_tab(store, report, tab, p.of(tab), fresh, after, last=tab == todo[-1])
        if code:
            return code

    if p.logs:
        report.body["stage"] = "검수 대기 확인"
        after[LOGS] = locate(LOGS, store.read_values(LOGS))
        typed = {t: [_typed(t, r) for r in table.rows] for t, table in after.items()}
        left = waiting(typed[BENEFITS], typed, typed[LOGS]) & {a["키값"] for a in p.of(BENEFITS)}
        if left:
            return _mismatch(report, [f"{bid}: 작업 로그를 썼는데 검수 대기로 읽힙니다" for bid in sorted(left)], "")
    report.body["stage"] = "끝"
    counts = ", ".join(f"{t} {len(p.of(t))}개" for t in todo)
    return report.finish(0, f"다시 읽어 확인함: 추가한 행 {len(p.adds)}개({counts})가 ID마다 하나씩 있고 값이 같으며, 이미 있던 행은 그대로입니다.",
                         verify={"결과": "일치", "다른 점": []})


def _mismatch(report: AddReport, diff: list[str], note: str) -> int:
    print(_redact("쓴 뒤 다시 읽은 탭이 기대와 다릅니다.\n" + "\n".join(f"- {d}" for d in diff)))
    return report.finish(1, f"확인에서 다른 점 {len(diff)}개가 나왔습니다.{note}", verify={"결과": "불일치", "다른 점": diff})


def _write_tab(store: Any, report: AddReport, tab: str, adds: list[dict[str, Any]], fresh: dict[str, Table],
               after: dict[str, Table], last: bool) -> int:
    """한 탭에 행을 덧붙이고 그 탭을 다시 읽어 확인한다. 어긋나면 1이고, 뒤의 탭은 쓰지 않는다. 맞으면 0이고 after에 다시 읽은 탭을
    넣는다."""
    done = report.body["written_tabs"]
    before = f" 앞서 쓴 탭: {', '.join(done)}." if done else ""
    rest = "" if last else " 뒤의 탭에는 쓰지 않았습니다."
    report.body["stage"] = f"쓰기({tab})"
    try:
        # SheetStore.append는 누적 탭만 받으므로 백엔드의 append(RAW)를 바로 쓴다
        store.backend.append(tab, rows_to_values(TABS[tab], [a["값"] for a in adds]))
    except Exception as e:
        failure = f"{type(e).__name__}: {e}"
        report.body["stage"] = f"쓰기 실패 뒤 확인({tab})"
        try:
            diff, _ = verify(fresh[tab], locate(tab, store.read_values(tab)), adds)
            state = {"탭": tab, "결과": "일치" if not diff else "불일치", "다른 점": diff}
        except Exception as e2:     # 다시 읽기도 실패하면 확인하지 못했다고 남긴다
            state = {"탭": tab, "결과": "확인 못 함", "오류": f"{type(e2).__name__}: {e2}"}
        return report.finish(1, f"{tab} 쓰기 요청이 실패했습니다: {failure}.{before}{rest} 추가할 행의 지금 상태는 결과 JSON의 verify에 "
                             "있습니다.", error=failure, verify=state)
    done.append(tab)
    report.body["written"] = last
    print(f"시트에 씀: {tab} 행 {len(adds)}개")

    report.body["stage"] = f"확인({tab})"
    after[tab] = locate(tab, store.read_values(tab))
    diff, numbers = verify(fresh[tab], after[tab], adds)
    for r in report.body["rows"]:
        if r["탭"] == tab:
            r["시트행"] = numbers.get(r["키값"])
    return _mismatch(report, diff, rest) if diff else 0


if __name__ == "__main__":
    sys.exit(main())
