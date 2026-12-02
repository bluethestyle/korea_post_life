r"""보험료 값 파일로 sys_보험료예시 행을 만들어 시트에 쓴다. 모델을 부르지 않는다.

값 파일(data/crosscheck/<회사>_premium_*.jsonl)의 줄을 특약에 잇는 규칙과 행 만들기, 행 패키지의 형식은
src/postlife/extract/premium_rows.py 에 있다. 대응표는 data/crosscheck/premium_name_map.json 이다.

  # 로컬: 스냅샷(data/snapshot)의 특약으로 이어 행 패키지를 만든다(시트에 쓰지 않음)
  python scripts/load_premiums.py --org epost --rows-out data/backfill_rows/epost_premiums.json
  # Actions: 패키지를 검증해 시트에 쓴다(.github/workflows/premium.yml)
  python scripts/load_premiums.py --org epost --rows-in data/backfill_rows/epost_premiums.json --result result/premiums.json
  # 쓰지 않고 스냅샷에 맞춰 보기
  python scripts/load_premiums.py --org epost --rows-in data/backfill_rows/epost_premiums.json --snapshot data/snapshot
  # 가상 스냅샷: 스냅샷의 임시 스냅샷(data/snapshot 이 아닌 폴더)에 패키지의 행을 쓴다(화면 자료를 미리 볼 때)
  python scripts/load_premiums.py --org epost --rows-in data/backfill_rows/epost_premiums.json --snapshot out/snap --snapshot-out out/snap

쓰는 범위: 패키지에 든 특약(패키지의 "특약")의 sys_보험료예시 행만 제거하고 패키지의 행을 넣는다. 그 탭의 다른 특약 행과 다른 탭은
건드리지 않는다. 같은 패키지를 두 번 써도 탭은 같다. 패키지의 특약이 시트의 sys_특약에 없으면(패키지를 만든 뒤 특약이 바뀜) 쓰지
않고 멈춘다. 작업 기록(sys_작업로그)에는 특약마다 한 줄("코드대조 통과")을 덧붙인다. 값 파일의 문장은 결과에 담지 않는다.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from postlife.extract import premium_rows as PR  # noqa: E402
from postlife.extract import row_package as P  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import MemoryBackend, SheetStore, rows_to_values  # noqa: E402
from postlife.snapshot import KST, read_snapshot, to_jsonl  # noqa: E402
from postlife.validate import check_rows  # noqa: E402
from postlife.worklog import WorkLog  # noqa: E402

TAB = PR.TAB
SNAPSHOT = ROOT / "data" / "snapshot"


@dataclass
class Report:
    org: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    riders: list[str] = field(default_factory=list)
    excluded: list[dict[str, Any]] = field(default_factory=list)
    missing_riders: list[str] = field(default_factory=list)
    replaced: int = 0                 # 제거한 기존 행(패키지에 든 특약의 행)
    kept: int = 0                     # 그대로 둔 다른 특약의 행
    errors: dict[str, list[str]] = field(default_factory=dict)
    logs: list[dict[str, Any]] = field(default_factory=list)
    merged: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    written: bool = False
    write_error: str | None = None


def snapshot_store(folder: Path) -> SheetStore:
    data = read_snapshot(folder)
    return SheetStore(MemoryBackend({n: [TABS[n].header] + rows_to_values(TABS[n], rows) for n, rows in data.items()}))


def prepare(org: str, store: SheetStore, root: Path = ROOT, values: Path | None = None, snapshot_at: str | None = None
            ) -> dict[str, Any]:
    """값 파일의 줄을 store 의 종형과 특약에 이어 패키지(dict)를 만든다. 시트에 쓰지 않는다."""
    values = Path(root) / PR.VALUE_FILES[org] if values is None else Path(values)
    sheet = store.read(["sys_상품종형", "sys_특약"])
    linker = PR.Linker(PR.load_name_map(Path(root) / PR.NAME_MAP, org), sheet["sys_상품종형"], sheet["sys_특약"])
    lines = PR.read_values(values)
    built = PR.build(org, lines, linker)
    return PR.package_of(org, built, len(lines), Path(root), snapshot_at, values=values)


def finish(store: SheetStore, package: dict[str, Any], now: datetime, dry_run: bool = False) -> Report:
    """패키지의 행을 시트에 맞춰 쓴다. 쓰는 범위는 패키지에 든 특약의 sys_보험료예시 행뿐이다."""
    org = package["회사"]
    report = Report(org, rows=list(PR.rows_of(package)), riders=list(package["특약"]), excluded=list(package["제외"]))
    sheet = store.read(["sys_특약", TAB])
    on_sheet = {r["특약ID"] for r in sheet["sys_특약"]}
    report.missing_riders = [t for t in report.riders if t not in on_sheet]
    report.errors = check_rows(TAB, report.rows)
    log = WorkLog(now, TAB)
    counted = collections.Counter(r["특약ID"] for r in report.rows)
    kinds = sorted({r["출처구분"] for r in report.rows})
    for tid in report.riders:
        log.add("코드대조", tid, "통과", f"보험료 {counted[tid]}행 적재(출처구분 {', '.join(kinds)}, 값 파일 "
                                       f"{package['값파일'][0]['경로']}, 행 패키지)", model="값 파일")
    report.logs = log.rows
    if report.missing_riders:
        report.notes.append(f"시트에 없는 특약 {len(report.missing_riders)}개(패키지를 만든 뒤 특약이 바뀜. 로컬에서 패키지를 다시 만들어야 함): "
                            f"{report.missing_riders[:5]}")
    try:
        report.merged, removed = PR.merge(sheet[TAB], report.rows, report.riders)
    except ValueError as e:
        report.errors = {**report.errors, "기본키": [str(e)]}
        return report
    report.replaced, report.kept = len(removed), len(sheet[TAB]) - len(removed)
    if report.errors or report.missing_riders or dry_run:
        return report
    try:
        store.write_tab(TAB, report.merged)
        store.append("sys_작업로그", report.logs)
    except Exception as e:  # noqa: BLE001  만든 결과는 호출한 쪽이 파일로 남길 수 있게 돌려준다
        report.write_error = f"{type(e).__name__}: {str(e)[:300]}"
        return report
    report.written = True
    return report


def markdown(report: Report) -> str:
    by_org_rider = collections.Counter(r["특약ID"].rsplit("_T", 1)[0] for r in report.rows)
    head = ["| 종형ID | 보험료 행 |", "| --- | --- |"] + [f"| {v} | {n} |" for v, n in sorted(by_org_rider.items())]
    out = "\n".join(head) + "\n\n"
    out += (f"회사 {report.org}: 보험료 행 {len(report.rows)}(특약 {len(report.riders)}), 적재하지 않은 줄 {len(report.excluded)}, "
            f"제거하고 다시 넣는 기존 행 {report.replaced}, 그대로 두는 다른 특약 행 {report.kept}\n")
    kinds = collections.Counter(x["분류"] for x in report.excluded)
    if kinds:
        out += "적재하지 않은 줄의 분류\n" + "".join(f"- {k}: {n}\n" for k, n in kinds.most_common())
    out += f"형식 오류: {sum(len(v) for v in report.errors.values())}건, 시트에 없는 특약: {len(report.missing_riders)}\n"
    out += f"작업 기록: {len(report.logs)}행\n"
    if report.notes:
        out += "\n주의\n" + "".join(f"- {n}\n" for n in report.notes)
    return out


def result_of(report: Report, package: dict[str, Any]) -> dict[str, Any]:
    return {"회사": report.org, "보험료 행": len(report.rows), "특약": len(report.riders), "연결방법": package.get("연결방법"),
            "제외분류": package.get("제외분류"), "제외": report.excluded, "제거한 기존 행": report.replaced,
            "그대로 둔 다른 특약 행": report.kept, "형식 오류": report.errors, "시트에 없는 특약": report.missing_riders,
            "기록 행 수": len(report.logs), "시트에 씀": report.written, "주의": report.notes}


def write_snapshot_tab(folder: Path, rows: list[dict[str, Any]]) -> None:
    """가상 스냅샷 폴더의 sys_보험료예시.jsonl 과 meta.json 의 행 수를 바꾼다. 저장소의 data/snapshot 에는 쓰지 않는다."""
    folder = Path(folder)
    if folder.resolve() == SNAPSHOT.resolve():
        raise SystemExit("data/snapshot 에는 쓰지 않습니다(주간 마감 자료는 weekly-close 가 만든다). 임시 스냅샷 폴더를 주세요")
    (folder / f"{TAB}.jsonl").write_text(to_jsonl(TAB, rows), encoding="utf-8")
    meta = folder / "meta.json"
    if meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        m.setdefault("row_counts", {})[TAB] = len(rows)
        meta.write_text(json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--org", required=True, choices=PR.ORGS)
    p.add_argument("--values", type=Path, help=f"값 파일. 비우면 {PR.VALUE_FILES['epost']} 형식의 그 회사 값 파일")
    p.add_argument("--rows-out", type=Path, metavar="패키지", help="값 파일로 만든 행을 행 패키지로 남긴다. 시트에 쓰지 않는다")
    p.add_argument("--rows-in", type=Path, metavar="패키지", help="이 행 패키지를 검증해 쓴다(--values, --rows-out 과 함께 쓰지 않는다)")
    p.add_argument("--snapshot", type=Path,
                   help="시트 대신 이 스냅샷 폴더를 읽는다(시트에 쓰지 않는다). --rows-out 은 이 값이 없으면 data/snapshot 을 읽는다")
    p.add_argument("--snapshot-out", type=Path, help="결과 탭을 이 스냅샷 폴더에 쓴다(가상 스냅샷. data/snapshot 은 거부한다)")
    p.add_argument("--dry-run", action="store_true", help="시트에 쓰지 않는다")
    p.add_argument("--result", type=Path, help="행 수, 적재하지 않은 줄과 사유를 JSON 으로 남길 경로")
    args = p.parse_args(argv)
    if args.rows_in and (args.values or args.rows_out):
        p.error("--rows-in 은 --values, --rows-out 과 함께 쓰지 않습니다")
    if args.snapshot_out and not args.snapshot:
        p.error("--snapshot-out 은 --snapshot 과 함께 씁니다")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    dry_run = args.dry_run or bool(args.snapshot) or bool(args.rows_out)
    if args.rows_out:
        folder = args.snapshot or SNAPSHOT
        store = snapshot_store(folder)
        meta = folder / "meta.json"
        at = json.loads(meta.read_text(encoding="utf-8")).get("snapshot_at") if meta.exists() else None
        try:
            package = prepare(args.org, store, ROOT, args.values, at)
        except P.PackageError as e:
            print("행 패키지를 만들지 못했습니다:", e)
            return 1
    else:
        if args.snapshot:
            store = snapshot_store(args.snapshot)
        else:
            has_sheet = bool(os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON") and os.environ.get("SPREADSHEET_ID"))
            if not has_sheet and not dry_run:
                print("시트 접속 정보가 없어 건너뜁니다. 흐름만 보려면 --dry-run 이나 --snapshot 을 붙이세요.")
                return 0
            if has_sheet:
                from postlife.sheets_io import RestBackend

                store = SheetStore(RestBackend.from_env())
            else:
                store = SheetStore(MemoryBackend())
        if args.rows_in:
            try:
                package = PR.read(args.rows_in, args.org, ROOT)
            except P.PackageError as e:
                print("행 패키지를 쓰지 않고 멈춥니다:", e)
                return 1
        else:
            package = prepare(args.org, store, ROOT, args.values)
    report = finish(store, package, datetime.now(KST), dry_run=dry_run)
    text = markdown(report)
    print(text)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        args.result.write_text(json.dumps(result_of(report, package), ensure_ascii=False, indent=1), encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## 보험료 적재\n\n" + text)
    if report.write_error:
        print("시트에 쓰지 못했습니다:", report.write_error)
        return 1
    if report.errors or report.missing_riders:
        print("형식 검사, 기본키 중복이나 시트에 없는 특약 때문에 쓰지 않았습니다:",
              json.dumps({"형식": report.errors, "없는 특약": report.missing_riders[:20]}, ensure_ascii=False)[:2000])
        return 1
    if not report.rows:
        print("적재할 보험료 행이 없습니다.")
        return 1
    if args.rows_out:
        PR.write(args.rows_out, package)
        print(f"행 패키지를 씀: {args.rows_out} ({json.dumps(package['행수'], ensure_ascii=False)})")
        return 0
    if args.snapshot_out:
        write_snapshot_tab(args.snapshot_out, report.merged)
        print(f"가상 스냅샷에 씀: {args.snapshot_out / (TAB + '.jsonl')} ({len(report.merged)}행)")
        return 0
    print("시트에 씀" if report.written else "시트에 쓰지 않았습니다(--dry-run, --snapshot 또는 --rows-out).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
