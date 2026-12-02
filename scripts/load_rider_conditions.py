r"""타사 특약 가입조건과 결합 제약을 이중 추출 값 파일에서 시트에 쓴다(행 패키지로). 첫 상품은 삼성화재 간편보험 새로고침 7종이다.

두 판독자가 사업방법서의 특약 가입나이 표와 결합 제약 항목을 따로 읽고, 코드가 대조하고(scripts/compare_rider_conditions.py),
메인 세션이 판정을 마친 값을 값 파일(data/crosscheck/<회사>_<상품>_rider_conditions_2reader.jsonl,
..._rider_constraints_2reader.jsonl)과 이름 별칭 파일(..._rider_name_aliases.json)에 둔다. 이 스크립트는 그 값으로 행을 만들어
(src/postlife/extract/rider_conditions.py) 행 패키지(data/backfill_rows/<회사>_rider_conditions.json)로 남기고, Actions는 패키지를
검증해 시트에 쓴다. 공시 문서는 받지 않는다(행을 만드는 데 원문이 필요 없다. 원문 대조는 판독 대조 단계에서 끝났다).

  # 로컬: 값 파일로 패키지 만들기(시트 대신 사본의 sys_특약, sys_상품종형으로 이름을 잇는다. 시트에 쓰지 않는다)
  python scripts/load_rider_conditions.py --org samsungfire --values --snapshot data/snapshot \
      --rows-out data/backfill_rows/samsungfire_rider_conditions.json --result r.json
  # Actions: 패키지를 검증해 시트에 쓴다(--dry-run이면 쓰지 않고, --snapshot이면 사본을 시트 삼아 확인만 한다)
  python scripts/load_rider_conditions.py --org samsungfire --rows-in data/backfill_rows/samsungfire_rider_conditions.json \
      --result r.json --rows rows.json

쓰는 범위(패키지의 종형목록에 든 종형만)
- sys_가입조건: 그 종형의 특약 가입조건 행(특약ID가 있는 행)을 패키지 행으로 바꾼다. 주계약 가입조건 행(특약ID가 빈 행)은 그대로 둔다.
- sys_결합제약: 그 종형의 결합 제약 행을 패키지 행으로 바꾼다.
- sys_특약: 패키지에 금액 채움이 있는 특약의 최소가입금액만원, 최대가입금액만원, 가입단위만원만 채운다(값이 없는 칸은 그대로). 채움이
  없으면 sys_특약을 쓰지 않는다. 시트에 다른 값이 이미 있으면 쓰지 않고 멈춘다.
- 급부, 다른 종형, 다른 회사의 행은 건드리지 않는다. 작업 기록은 종형마다 탭별로 한 줄(대상행ID는 종형ID)이다.

덮어쓰지 않는 규칙
- 이 경로가 쓴 결합 제약 행은 근거문구가 "사업방법서 N쪽 <번호>"로 시작한다(rider_conditions.MARK). 그 종형에 이 표시가 없고
  패키지에도 없는 결합 제약 행이 있으면 다른 경로(우체국 제미나이 배치 따위)가 쓴 행이므로 아무것도 쓰지 않고 멈춘다.
- 패키지에 없는 특약 가입조건 행이 그 종형에 있으면, 그 종형에 이 경로의 결합 제약 행이 있을 때만(앞선 패키지로 쓴 종형) 이번 패키지로
  바꾸고(빠지는 행 수를 보고한다), 아니면 멈춘다. --replace를 주면 두 경우 모두 바꾼다(로컬에서 확인한 뒤에만 쓴다).
- 시트의 종형 사업방법서해시가 패키지의 값과 다르면(문서가 개정됨) 멈춘다. 특약ID가 시트의 그 종형 특약에 없으면 멈춘다.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from load_table_product import snapshot_store  # noqa: E402  스크립트 폴더는 실행할 때 sys.path에 들어 있다
from postlife import ids  # noqa: E402
from postlife.extract import rider_conditions as RC  # noqa: E402
from postlife.extract import row_package as P  # noqa: E402
from postlife.sheets_io import MemoryBackend, SheetStore  # noqa: E402
from postlife.snapshot import KST  # noqa: E402
from postlife.validate import check_rows  # noqa: E402
from postlife.worklog import WorkLog  # noqa: E402

MODEL = "교차 확인"                 # sys_작업로그의 호출모델
ORGS = ("samsungfire", "meritz", "hyundai", "samsunglife", "kblife", "kyobo")
COND, CONS, RIDER = RC.CONDITION_TAB, RC.CONSTRAINT_TAB, RC.RIDER_TAB
PATTERNS = ("{org}_*_rider_conditions_2reader.jsonl", "{org}_*_rider_constraints_2reader.jsonl", "{org}_*_rider_name_aliases.json")


def value_files(org: str, root: Path = ROOT) -> tuple[list[Path], list[Path], list[Path]]:
    """그 회사의 값 파일(가입나이, 결합제약)과 별칭 파일. data/crosscheck/ 아래에서 이름 꼴로 찾는다."""
    folder = Path(root) / "data" / "crosscheck"
    return tuple(sorted(Path(p) for p in glob.glob(str(folder / pat.format(org=org)))) for pat in PATTERNS)   # type: ignore[return-value]


# ---------------------------------------------------------------------------
# 패키지 만들기와 읽기
# ---------------------------------------------------------------------------

def make_package(org: str, conditions: Sequence[Path], constraints: Sequence[Path], aliases: Sequence[Path],
                 riders: Sequence[Mapping[str, Any]], variants: Sequence[Mapping[str, Any]], root: Path = ROOT) -> dict[str, Any]:
    """값 파일로 행을 만들어 패키지로. 값 파일 줄에 원문 구절이 있거나(plain_problems), 줄의 종형이 사본에 없거나 사업방법서 해시가
    다르면 PackageError."""
    cond_lines = [x for p in conditions for x in RC.read_lines(p)]
    cons_lines = [x for p in constraints for x in RC.read_lines(p)]
    problems = [q for x in cond_lines + cons_lines for q in RC.plain_problems(x, f"{x.get('일감')} ")]
    if problems:
        raise P.PackageError(f"값 파일에 원문 구절로 보이는 글자가 있음({len(problems)}건): {problems[:3]}")
    known = {v["종형ID"]: v for v in variants}
    listed: dict[str, dict[str, Any]] = {}
    for x in cond_lines + cons_lines:
        for vid in x["종형ID"]:
            v = known.get(vid)
            if v is None:
                raise P.PackageError(f"값 파일의 종형 {vid}가 시트(사본)에 없음")
            if x.get("사업방법서해시") and v.get("사업방법서해시") and v["사업방법서해시"] != x["사업방법서해시"]:
                raise P.PackageError(f"{vid}: 시트의 사업방법서해시({v['사업방법서해시']})가 값 파일({x['사업방법서해시']})과 다름. "
                                     "문서가 바뀌었으면 다시 판독해야 함")
            listed[vid] = {"종형ID": vid, "공시상품코드": v["공시상품코드"], "사업방법서해시": x.get("사업방법서해시")}
    built = RC.build(cond_lines, cons_lines, RC.linkers(riders, RC.load_aliases(aliases)))
    rows = {COND: built.rows[COND], CONS: built.rows[CONS], RC.AMOUNT_KEY: built.rows[RC.AMOUNT_KEY]}
    package = {
        **P.header(P.RIDER_CONDITIONS, org, None, [*conditions, *constraints, *aliases], [], root),
        "종형목록": sorted(listed.values(), key=lambda v: v["종형ID"]),
        "행수": counts_of(rows),
        "제약유형별": dict(sorted(collections.Counter(r["제약유형"] for r in rows[CONS]).items())),
        "보류": RC.held_summary(built.held),
        "주의": built.notes,
        "행": rows,
    }
    return package


def counts_of(rows: Mapping[str, Sequence[Any]]) -> dict[str, int]:
    return {COND: len(rows.get(COND) or []), CONS: len(rows.get(CONS) or []), RC.AMOUNT_KEY: len(rows.get(RC.AMOUNT_KEY) or [])}


def read_package(path: Path, org: str, root: Path = ROOT) -> dict[str, Any]:
    """패키지를 읽고 체크아웃된 저장소와 맞춰 본다: 형식, 종류, 회사, 값 파일 해시와 묶음(지금 저장소의 그 회사 값 파일과 같아야 함),
    행수, 행마다 종형이 종형목록에 있는가, 조건행ID와 제약ID가 ids.py 규칙으로 다시 나오는가."""
    cond, cons, aliases = value_files(org, root)
    package = P.read(path, P.RIDER_CONDITIONS, org, None, root, [*cond, *cons, *aliases])
    rows = package.get("행")
    if not isinstance(rows, dict) or not isinstance(package.get("종형목록"), list):
        raise P.PackageError("행 패키지에 행이나 종형목록이 없음")
    P.check_counts(package, counts_of(rows))
    listed = {v["종형ID"] for v in package["종형목록"]}
    for tab in (COND, CONS, RC.AMOUNT_KEY):
        for r in rows.get(tab) or []:
            if r.get("종형ID") not in listed:
                raise P.PackageError(f"{tab} 행의 종형 {r.get('종형ID')}가 종형목록에 없음")
    for r in rows.get(COND) or []:
        if not r.get("특약ID"):
            raise P.PackageError(f"{COND} {r.get('조건행ID')}: 특약ID가 비었음(주계약 행은 이 패키지에 넣지 않음)")
        again = ids.condition_id(r["종형ID"], r["보험기간구분"], r["납입기간구분"], r["특약ID"], r.get("성별") or "",
                                 f"{r['최저가입나이']}-{r['최고가입나이']}")
        if again != r["조건행ID"]:
            raise P.PackageError(f"{COND} {r['조건행ID']}: 조건행ID가 행의 값으로 다시 나오지 않음({again})")
    for r in rows.get(CONS) or []:
        again = ids.constraint_id(r["종형ID"], r["기준특약ID"], r["대상특약ID"], r["제약유형"])
        if again != r["제약ID"]:
            raise P.PackageError(f"{CONS} {r['제약ID']}: 제약ID가 행의 값으로 다시 나오지 않음({again})")
    return package


# ---------------------------------------------------------------------------
# 시트에 맞춰 쓰기
# ---------------------------------------------------------------------------

@dataclass
class Loaded:
    rows: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: {COND: [], CONS: [], RIDER: []})
    counts: dict[str, dict[str, Any]] = field(default_factory=dict)      # 종형ID → 종형별 요약
    kept_mains: int = 0                  # 그대로 두는 주계약 가입조건 행
    dropped: dict[str, int] = field(default_factory=dict)               # 탭 → 이번에 빠지는(패키지에 없는) 이 경로의 행
    foreign: dict[str, list[str]] = field(default_factory=dict)         # 탭 → 다른 경로가 쓴 것으로 보여 멈추게 한 행 ID
    errors: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    logs: list[dict[str, Any]] = field(default_factory=list)
    written: bool = False
    write_error: str | None = None


def finish(store: SheetStore, package: Mapping[str, Any], now: datetime, dry_run: bool = False,
           replace: bool = False) -> Loaded:
    report = Loaded()
    report.notes += list(package.get("주의") or [])
    rows = package["행"]
    targets = {v["종형ID"]: v for v in package["종형목록"]}
    sheet = store.read(["sys_상품종형", RIDER, COND, CONS])
    variants = {r["종형ID"]: r for r in sheet["sys_상품종형"]}
    riders = {r["특약ID"]: r for r in sheet[RIDER]}
    problems: list[str] = []
    for vid, v in targets.items():
        on = variants.get(vid)
        if on is None:
            problems.append(f"{vid}: 시트에 종형 행이 없음(급부를 먼저 적재해야 함)")
        elif v.get("사업방법서해시") and on.get("사업방법서해시") != v["사업방법서해시"]:
            problems.append(f"{vid}: 시트의 사업방법서해시({on.get('사업방법서해시')})가 패키지({v['사업방법서해시']})와 다름")

    def rider_ok(rid: str | None, vid: str) -> bool:
        return bool(rid) and rid in riders and riders[rid]["종형ID"] == vid

    for r in rows[COND]:
        if not rider_ok(r["특약ID"], r["종형ID"]):
            problems.append(f"{COND} {r['조건행ID']}: 특약ID {r['특약ID']}가 시트의 그 종형 특약에 없음")
        elif riders[r["특약ID"]].get("담보구분") == "주계약":
            problems.append(f"{COND} {r['조건행ID']}: 주계약 특약의 행(주계약 가입조건은 다른 적재가 씀)")
    for r in rows[CONS]:
        for c in ("기준특약ID", "대상특약ID"):
            if not rider_ok(r[c], r["종형ID"]):
                problems.append(f"{CONS} {r['제약ID']}: {c} {r[c]}가 시트의 그 종형 특약에 없음")
    fills: dict[str, dict[str, Any]] = {}
    for r in rows.get(RC.AMOUNT_KEY) or []:
        if not rider_ok(r["특약ID"], r["종형ID"]):
            problems.append(f"{RIDER} {r['특약ID']}: 금액을 채울 특약이 시트의 그 종형에 없음")
            continue
        old = riders[r["특약ID"]]
        for c in RC.AMOUNT_COLUMNS:
            if r.get(c) is not None and old.get(c) not in (None, "") and float(old[c]) != float(r[c]):
                problems.append(f"{RIDER} {r['특약ID']}: {c}에 시트의 다른 값({old[c]})이 있음(패키지 {r[c]})")
        fills[r["특약ID"]] = r
    bad = {t: e for t in (COND, CONS) if (e := check_rows(t, rows[t]))}
    if bad:
        report.errors["형식"] = {t: dict(list(e.items())[:5]) for t, e in bad.items()}
    if problems:
        report.errors["시트와 맞지 않음"] = problems[:50]
        report.notes.append(f"시트와 맞지 않는 곳 {len(problems)}건")

    # 그 종형의 기존 행: 주계약 가입조건은 그대로, 특약 가입조건과 결합 제약은 이 경로의 행만 바꾼다
    mine = set(targets)
    new_cond = {r["조건행ID"] for r in rows[COND]}
    new_cons = {r["제약ID"] for r in rows[CONS]}
    mains = [r for r in sheet[COND] if r["종형ID"] in mine and not r.get("특약ID")]
    old_riders = [r for r in sheet[COND] if r["종형ID"] in mine and r.get("특약ID")]
    old_cons = [r for r in sheet[CONS] if r["종형ID"] in mine]
    loaded_before = {r["종형ID"] for r in old_cons if RC.is_marked(r)}
    stale_cond = [r for r in old_riders if r["조건행ID"] not in new_cond]
    stale_cons = [r for r in old_cons if r["제약ID"] not in new_cons]
    foreign = {COND: sorted(r["조건행ID"] for r in stale_cond if r["종형ID"] not in loaded_before),
               CONS: sorted(r["제약ID"] for r in stale_cons if not RC.is_marked(r))}
    report.foreign = {t: x for t, x in foreign.items() if x}
    report.dropped = {COND: len(stale_cond), CONS: len(stale_cons)}
    report.kept_mains = len(mains)
    clash = sorted(new_cond & {r["조건행ID"] for r in mains})
    if clash:
        report.errors["ID 겹침"] = {COND: clash[:10]}
    if report.foreign and not replace:
        report.errors["덮어쓰지 않음"] = {t: f"{len(x)}행(예: {x[:3]})" for t, x in report.foreign.items()}
        report.notes.append("이 경로가 쓰지 않은 것으로 보이는 기존 행이 있어 쓰지 않음. 로컬에서 확인한 뒤 --replace로만 바꾼다")

    held = package.get("보류") or []
    cond_by = collections.Counter(r["종형ID"] for r in rows[COND])
    cons_by = collections.Counter(r["종형ID"] for r in rows[CONS])
    log_cond, log_cons = WorkLog(now, COND), WorkLog(now, CONS)
    for vid in sorted(mine):
        v = variants.get(vid) or {}
        report.counts[vid] = {"공시상품코드": targets[vid]["공시상품코드"], "종형명": v.get("종형명"),
                              "특약 가입조건": cond_by[vid], "결합 제약": cons_by[vid],
                              "결합 제약 유형별": dict(sorted(collections.Counter(r["제약유형"] for r in rows[CONS]
                                                                           if r["종형ID"] == vid).items())),
                              "그대로 두는 주계약 가입조건": sum(1 for r in mains if r["종형ID"] == vid)}
        log_cond.add("판정", vid, "통과", f"특약 가입조건 {cond_by[vid]}행: 이중 추출(두 판독 대조와 원문 대조로 판정을 마친 값). "
                     f"주계약 가입조건 행은 그대로 둠", model=MODEL)
        log_cons.add("판정", vid, "통과", f"결합 제약 {cons_by[vid]}행: 이중 추출(두 판독 대조와 원문 대조로 판정을 마친 값). "
                     f"행으로 담지 않은 항목은 행 패키지의 보류 목록({len(held)}건, 패키지 전체)", model=MODEL)
    report.logs = log_cond.rows + log_cons.rows
    report.rows[COND] = list(rows[COND])
    report.rows[CONS] = list(rows[CONS])
    if fills:
        report.rows[RIDER] = [{**r, **{c: fills[r["특약ID"]][c] for c in RC.AMOUNT_COLUMNS
                                       if fills[r["특약ID"]].get(c) is not None}} if r["특약ID"] in fills else r
                              for r in sheet[RIDER] if r["종형ID"] in mine]
        if (e := check_rows(RIDER, report.rows[RIDER])):
            report.errors["형식"] = {**report.errors.get("형식", {}), RIDER: dict(list(e.items())[:5])}
    if report.errors or dry_run:
        return report
    try:
        store.replace_variants({COND: mains + report.rows[COND]}, mine, only=[COND])
        store.replace_variants({CONS: report.rows[CONS]}, mine, only=[CONS])
        if report.rows[RIDER]:
            store.replace_variants({RIDER: report.rows[RIDER]}, mine, only=[RIDER])
        store.append("sys_작업로그", report.logs)
    except Exception as e:  # noqa: BLE001  만든 결과는 호출한 쪽이 파일로 남길 수 있게 돌려준다
        report.write_error = f"{type(e).__name__}: {str(e)[:300]}"
        report.notes.append(f"시트에 쓰지 못함: {report.write_error}")
        return report
    report.written = True
    return report


def markdown(report: Loaded, package: Mapping[str, Any]) -> str:
    """실행 요약. 문서의 문장은 싣지 않는다."""
    head = ["| 공시상품코드 | 종형명 | 특약 가입조건 | 결합 제약 | 그대로 두는 주계약 가입조건 |", "| --- | --- | --- | --- | --- |"]
    body = [f"| {c['공시상품코드']} | {c['종형명']} | {c['특약 가입조건']} | {c['결합 제약']} | {c['그대로 두는 주계약 가입조건']} |"
            for c in report.counts.values()]
    out = "\n".join(head + body) + "\n\n"
    out += f"결합 제약 유형별(모든 종형): {json.dumps(package.get('제약유형별') or {}, ensure_ascii=False)}\n"
    out += f"sys_특약 금액 채움: {len(package['행'].get(RC.AMOUNT_KEY) or [])}특약\n"
    kinds = collections.Counter(h["보류유형"] for h in package.get("보류") or [])
    out += f"보류(행으로 담지 않은 항목, 종형을 묶어 센 수): {json.dumps(dict(kinds), ensure_ascii=False)}\n"
    out += f"이번에 빠지는 이 경로의 기존 행: {json.dumps(report.dropped, ensure_ascii=False)}\n"
    out += f"다른 경로가 쓴 것으로 보이는 기존 행: {json.dumps({t: len(x) for t, x in report.foreign.items()}, ensure_ascii=False) if report.foreign else '없음'}\n"
    out += f"멈춘 사유: {json.dumps(report.errors, ensure_ascii=False)[:1500] if report.errors else '없음'}\n"
    out += f"작업 기록: {len(report.logs)}행 (호출모델 '{MODEL}')\n"
    if report.notes:
        out += "\n주의\n" + "\n".join(f"- {n}" for n in report.notes) + "\n"
    return out


def result_of(report: Loaded, package: Mapping[str, Any]) -> dict[str, Any]:
    return {"종형": report.counts, "행수": package.get("행수"), "제약유형별": package.get("제약유형별"),
            "보류": package.get("보류"), "빠지는 행": report.dropped, "다른 경로의 행": report.foreign,
            "그대로 두는 주계약 가입조건 행": report.kept_mains, "멈춘 사유": report.errors, "주의": report.notes,
            "기록 행 수": len(report.logs), "시트에 씀": report.written}


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--org", default="samsungfire", choices=ORGS)
    p.add_argument("--values", nargs="*", type=Path, metavar="값 파일",
                   help="값 파일로 행을 만든다. 파일을 적지 않으면 data/crosscheck/<회사>_*_rider_{conditions,constraints}_2reader.jsonl"
                        "과 <회사>_*_rider_name_aliases.json")
    p.add_argument("--rows-out", type=Path, metavar="패키지", help="만든 행을 행 패키지로 남긴다(시트에 쓰지 않는다)")
    p.add_argument("--rows-in", type=Path, metavar="패키지", help="행 패키지를 검증해 시트에 쓴다")
    p.add_argument("--dry-run", action="store_true", help="시트에 쓰지 않는다")
    p.add_argument("--snapshot", type=Path, help="시트 대신 이 사본 폴더를 읽는다. 시트에 쓰지 않는다")
    p.add_argument("--replace", action="store_true", help="이 경로가 쓰지 않은 것으로 보이는 그 종형의 기존 행도 바꾼다")
    p.add_argument("--result", type=Path, help="종형별 행 수, 보류, 멈춘 사유를 JSON으로 남길 경로")
    p.add_argument("--rows", type=Path, help="쓸 행과 작업 기록을 JSON으로 남길 경로")
    args = p.parse_args(argv)
    if bool(args.rows_in) == (args.values is not None):
        p.error("--values(패키지 만들기)와 --rows-in(패키지로 쓰기) 가운데 하나를 줍니다")
    if args.rows_out and args.rows_in:
        p.error("--rows-out은 --values와 함께 씁니다")
    if args.values is not None and not args.snapshot and not (os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
                                                              and os.environ.get("SPREADSHEET_ID")):
        args.snapshot = ROOT / "data" / "snapshot"        # 로컬에서 패키지를 만들 때는 사본의 특약 목록으로 이름을 잇는다
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    dry_run = args.dry_run or bool(args.snapshot) or args.values is not None
    if args.snapshot:
        store = snapshot_store(args.snapshot)
    else:
        has_sheet = bool(os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON") and os.environ.get("SPREADSHEET_ID"))
        if not has_sheet and not dry_run:
            print("시트 접속 정보가 없어 건너뜁니다. 흐름만 보려면 --dry-run이나 --snapshot을 붙이세요.")
            return 0
        if has_sheet:
            from postlife.sheets_io import RestBackend

            store = SheetStore(RestBackend.from_env())
        else:
            store = SheetStore(MemoryBackend())
    try:
        if args.rows_in:
            package = read_package(args.rows_in, args.org)
        else:
            cond, cons, aliases = value_files(args.org)
            if args.values:
                cond = [p for p in args.values if p.name.endswith("_rider_conditions_2reader.jsonl")]
                cons = [p for p in args.values if p.name.endswith("_rider_constraints_2reader.jsonl")]
                aliases = [p for p in args.values if p.name.endswith("_rider_name_aliases.json")]
            sheet = store.read(["sys_상품종형", RIDER])
            package = make_package(args.org, cond, cons, aliases, sheet[RIDER], sheet["sys_상품종형"])
    except P.PackageError as e:
        print("행 패키지를 쓰지 않고 멈춥니다:", e)
        return 1
    report = finish(store, package, datetime.now(KST), dry_run=dry_run, replace=args.replace)
    text = markdown(report, package)
    print(text)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        args.result.write_text(json.dumps(result_of(report, package), ensure_ascii=False, indent=1), encoding="utf-8")
    if args.rows:
        args.rows.parent.mkdir(parents=True, exist_ok=True)
        args.rows.write_text(json.dumps({"행": report.rows, "작업로그": report.logs}, ensure_ascii=False, indent=1, default=str),
                             encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## 특약 가입조건과 결합 제약 적재 (이중 추출 행 패키지)\n\n" + text)
    if report.write_error:
        print("시트에 쓰지 못했습니다:", report.write_error)
        return 1
    if report.errors:
        print("검사에 걸려 시트에 쓰지 않았습니다.")
        return 1
    if args.rows_out:
        P.write(args.rows_out, package)
        print(f"행 패키지를 씀: {args.rows_out} ({json.dumps(package['행수'], ensure_ascii=False)})")
        return 0
    print("시트에 씀" if report.written else "시트에 쓰지 않았습니다(--dry-run, --snapshot 또는 --values).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
