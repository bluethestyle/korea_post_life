r"""타사 특약 가입조건과 결합 제약의 이중 추출 도구: 일감 만들기, 판독 하나 검사, 두 판독 대조, 저장소 값 파일 내보내기.

판독 지시문은 docs/backfill_rider_conditions_guide.md, 절차는 docs/handoff.md의 "타사 특약 가입조건 적재"다. 공시 문서 원문(PDF, 쪽 글자
파일)과 일감, 판독, 판정 파일은 git 제외 폴더(local/)에 두고 경로로 넘긴다. 저장소에 남는 것은 export가 쓰는 값 파일뿐이다(이름, 숫자,
허용값, 20자 이하 낱말만. 원문 문장과 판정 사유는 싣지 않는다). 시트 행은 scripts/load_rider_conditions.py가 만든다.

  # 1. 일감 만들기: 계획 파일(사업방법서, 종형, 가입나이 표 쪽, 결합 제약 항목 쪽)로 <일감>.task.json
  python scripts/compare_rider_conditions.py task <계획.json> --out <일감 폴더>
  # 2. 판독자가 자기 판독 파일을 검사한다(꼴, 원문 대조, 범위, 이름 잇기)
  python scripts/compare_rider_conditions.py check <일감.task.json> <판독.json> --pages <쪽 글자.json>
  # 3. 두 판독 대조와 판정 적용: 로컬 값 파일(.jsonl)과 보고. 판정필요 줄을 원문 쪽으로 보고 판정 파일을 써서 다시 돌린다
  python scripts/compare_rider_conditions.py compare <일감.task.json> --answers <판독 폴더> --readers sonnet opus \
      --pages <쪽 글자.json> [--crosscheck <대조 자료.jsonl>] [--judgments <판정.json>] --out <값.jsonl> [--report <보고.json>]
  # 4. 판정이 끝난 일감들의 로컬 값 파일을 저장소 값 파일 두 개로 합친다(원문 구절이 없는지 기계로 확인)
  python scripts/compare_rider_conditions.py export --tasks <일감 폴더> --values <값 폴더> --pattern 'SF_REFRESH7_*' \
      --pages <쪽 글자.json> --conditions data/crosscheck/<회사>_<상품>_rider_conditions_2reader.jsonl \
      --constraints data/crosscheck/<회사>_<상품>_rider_constraints_2reader.jsonl

시트의 특약 목록(이름 잇기)은 --snapshot(기본 data/snapshot)의 sys_특약에서 읽고, 표기가 다른 같은 특약은 --aliases(기본
data/crosscheck/*_rider_name_aliases.json)로 잇는다. 이 스크립트는 시트에 쓰지 않고 모델을 부르지 않는다.
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from postlife.extract import reader_rider_conditions as RR  # noqa: E402
from postlife.extract import rider_conditions as RC  # noqa: E402

SNAPSHOT = ROOT / "data" / "snapshot"
ALIASES = "data/crosscheck/*_rider_name_aliases.json"


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return RC.read_lines(path)


def snapshot_riders(folder: Path) -> list[dict[str, Any]]:
    return _jsonl(folder / "sys_특약.jsonl")


def alias_files(given: list[Path] | None) -> list[Path]:
    return list(given) if given is not None else sorted(Path(p) for p in glob.glob(str(ROOT / ALIASES)))


def linker_of(args: argparse.Namespace):
    return RC.linkers(snapshot_riders(args.snapshot), RC.load_aliases(alias_files(args.aliases)))


# ---------------------------------------------------------------------------
# task: 일감 만들기
# ---------------------------------------------------------------------------

def make_tasks(plan: dict[str, Any], riders: list[dict[str, Any]], variants: list[dict[str, Any]], pages: dict[int, str],
               pdf_sha16: str | None) -> list[dict[str, Any]]:
    """계획 → 일감 목록. 계획 꼴:
    {"일감접두어": "SF_REFRESH7", "기관코드": "SAMSUNGFIRE", "종구분": "7종", "종형": [종형ID, ...],
     "사업방법서": {"PDF": <경로>, "글자": <쪽 글자 파일 경로>, "해시": <없으면 PDF에서 계산>},
     "가입나이": {"쪽묶음": [[2, 3], ...], "표끝쪽": 15, "읽을구간": "...", "쪽안내": {...}},
     "결합제약": [{"쪽범위": [33, 34], "읽을항목": ["주1)", ...], "안내": "..."}]}
    종형들의 특약 목록이 같아야 한다(일감 하나에 종형을 모두 넣고 행은 종형마다 만든다)."""
    want = plan["종형"]
    by_variant = collections.defaultdict(list)
    for r in riders:
        by_variant[r["종형ID"]].append(r)
    mine = by_variant[want[0]]
    keys = {r["특약계보키"] for r in mine}
    for v in want[1:]:
        if {r["특약계보키"] for r in by_variant[v]} != keys:
            raise SystemExit(f"종형들의 특약 목록이 다름: {want[0]}와 {v}")
    known = {v["종형ID"]: v for v in variants}
    digest = plan["사업방법서"].get("해시") or pdf_sha16
    for v in want:
        if v not in known:
            raise SystemExit(f"사본에 없는 종형: {v}")
        if digest and known[v].get("사업방법서해시") and known[v]["사업방법서해시"] != digest:
            raise SystemExit(f"{v}: 사업방법서 해시가 시트({known[v]['사업방법서해시']})와 다름({digest})")
    doc = {"PDF": plan["사업방법서"].get("PDF"), "글자": plan["사업방법서"]["글자"], "쪽수": len(pages), "해시": digest}
    rows_v = [{"종형ID": v, "공시상품코드": known[v]["공시상품코드"], "종형명": known[v]["종형명"],
               "심사유형": known[v].get("심사유형"), "간편고지약칭": known[v].get("간편고지약칭")} for v in want]
    pkeys = {p: RC.page_key(t) for p, t in pages.items()}
    prefix = plan["일감접두어"]
    tasks = []
    age = plan.get("가입나이") or {}
    ranges = age.get("쪽묶음") or []
    end = age.get("표끝쪽") or (ranges[-1][1] if ranges else 0)
    first = ranges[0][0] if ranges else 0
    found = {}
    for r in mine:
        k = RC.name_key(r["원시특약명"])
        hit = next((p for p in range(first, end + 1) if k and k in pkeys.get(p, "")), None)
        if hit is None and k:
            hit = next((p for p in range(first, end + 1) if k[:14] in pkeys.get(p, "")), None)
        found[r["특약계보키"]] = hit
    for n, (a, b) in enumerate(ranges, 1):
        rows = [{"특약계보키": r["특약계보키"], "원시특약명": r["원시특약명"], "찾은쪽": found[r["특약계보키"]]}
                for r in mine if found[r["특약계보키"]] is not None and a <= found[r["특약계보키"]] <= b]
        tasks.append({"형식": RC.TASK_FORMAT, "일감": f"{prefix}_A{n:02d}", "종류": RC.AGE, "기관코드": plan["기관코드"],
                      "사업방법서": doc, "쪽범위": [a, b], "이어읽기끝쪽": min(b + 1, end),
                      "읽을구간": age.get("읽을구간", ""), "종구분": plan.get("종구분", ""), "쪽안내": age.get("쪽안내", {}),
                      "종형": rows_v, "특약": rows})
    for n, c in enumerate(plan.get("결합제약") or [], 1):
        a, b = c["쪽범위"]
        text = "".join(pkeys.get(p, "") for p in range(a, b + 1))
        named = [{"특약계보키": r["특약계보키"], "원시특약명": r["원시특약명"]} for r in mine
                 if RC.name_key(r["원시특약명"]) and RC.name_key(r["원시특약명"]) in text]
        tasks.append({"형식": RC.TASK_FORMAT, "일감": f"{prefix}_C{n:02d}", "종류": RC.CONSTRAINT, "기관코드": plan["기관코드"],
                      "사업방법서": doc, "쪽범위": [a, b], "읽을항목": c["읽을항목"], "쪽안내": {c.get("안내", ""): [a, b]},
                      "종구분": plan.get("종구분", ""), "종형": rows_v, "특약": named, "특약전체수": len(mine)})
    unplaced = [r["원시특약명"] for r in mine if found[r["특약계보키"]] is None]
    if unplaced:
        print(f"가입나이 표에서 이름을 찾지 못한 특약 {len(unplaced)}개(일감에 넣지 않음. 별칭이나 판정으로 처리):")
        for x in unplaced:
            print(" -", x)
    return tasks


def cmd_task(args: argparse.Namespace) -> int:
    plan = _read(args.plan)
    pages = RR.load_pages(Path(plan["사업방법서"]["글자"]))
    pdf = plan["사업방법서"].get("PDF")
    digest = hashlib.sha256(Path(pdf).read_bytes()).hexdigest()[:16] if pdf and Path(pdf).exists() else None
    tasks = make_tasks(plan, snapshot_riders(args.snapshot), _jsonl(args.snapshot / "sys_상품종형.jsonl"), pages, digest)
    args.out.mkdir(parents=True, exist_ok=True)
    for t in tasks:
        (args.out / f"{t['일감']}.task.json").write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{t['일감']}: {t['종류']} {t['쪽범위'][0]}~{t['쪽범위'][1]}쪽, 특약 {len(t['특약'])}")
    return 0


# ---------------------------------------------------------------------------
# check, compare, export
# ---------------------------------------------------------------------------

def cmd_check(args: argparse.Namespace) -> int:
    task, rd = _read(args.task), _read(args.reading)
    lk = linker_of(args)(task["종형"][0]["종형ID"])
    out = RR.check(task, rd, RR.load_pages(args.pages), lk)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    task = _read(args.task)
    readings = {n: _read(args.answers / f"{task['일감']}.{n}.json") for n in args.readers}
    lk = linker_of(args)(task["종형"][0]["종형ID"])
    lines, report = RR.compare(task, readings, RR.load_pages(args.pages), lk, args.crosscheck)
    if args.judgments:
        report["판정메모"] = RR.apply_judgments(lines, _read(args.judgments))
    report["판정"] = dict(collections.Counter(x["판정"] or "비어있음" for x in lines))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=sorted), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1, default=sorted))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    tasks = {Path(p).name[: -len(".task.json")]: _read(Path(p)) for p in sorted(glob.glob(str(args.tasks / f"{args.pattern}.task.json")))}
    if not tasks:
        print("일감 파일이 없음")
        return 1
    pages = RR.load_pages(args.pages) if args.pages else None
    out = {RC.AGE: [], RC.CONSTRAINT: []}
    missing = []
    for name, task in tasks.items():
        path = args.values / f"{name}{args.suffix}"
        if not path.exists():
            missing.append(path.name)
            continue
        out[task["종류"]] += [RR.value_line(task, x, args.readers) for x in _jsonl(path)]
    if missing:
        print("값 파일이 없는 일감:", missing)
        return 1
    problems = RR.export_problems(out[RC.AGE] + out[RC.CONSTRAINT], pages)
    waiting = [f"{x['일감']} {RR.key_of(x)}" for x in out[RC.AGE] + out[RC.CONSTRAINT]
               if x.get("판정") not in (RC.CONFIRMED, RC.FIX, *args.readers)]
    print(f"가입나이 {len(out[RC.AGE])}줄, 결합제약 {len(out[RC.CONSTRAINT])}줄, 판정이 끝나지 않은 줄 {len(waiting)}, "
          f"원문 구절 검사 문제 {len(problems)}")
    for p in problems[:30]:
        print(" -", p)
    if problems:
        print("원문 구절 검사에 걸려 쓰지 않습니다.")
        return 1
    for path, lines in ((args.conditions, out[RC.AGE]), (args.constraints, out[RC.CONSTRAINT])):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
        print(f"씀: {path} ({len(lines)}줄)")
    return 0


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(q: argparse.ArgumentParser) -> None:
        q.add_argument("--snapshot", type=Path, default=SNAPSHOT, help="sys_특약, sys_상품종형을 읽을 사본 폴더")
        q.add_argument("--aliases", type=Path, nargs="*", help=f"이름 별칭 파일(기본 {ALIASES})")

    q = sub.add_parser("task", help="계획 파일로 일감 파일을 만든다")
    q.add_argument("plan", type=Path)
    q.add_argument("--out", type=Path, required=True)
    common(q)
    q = sub.add_parser("check", help="판독 하나를 검사한다")
    q.add_argument("task", type=Path)
    q.add_argument("reading", type=Path)
    q.add_argument("--pages", type=Path, required=True, help="사업방법서 쪽 글자 파일(로컬)")
    common(q)
    q = sub.add_parser("compare", help="두 판독을 대조하고 판정을 넣는다")
    q.add_argument("task", type=Path)
    q.add_argument("--answers", type=Path, required=True)
    q.add_argument("--readers", nargs=2, default=list(RC.READERS))
    q.add_argument("--pages", type=Path, required=True)
    q.add_argument("--crosscheck", type=Path)
    q.add_argument("--judgments", type=Path)
    q.add_argument("--out", type=Path)
    q.add_argument("--report", type=Path)
    common(q)
    q = sub.add_parser("export", help="판정이 끝난 로컬 값 파일을 저장소 값 파일로 합친다")
    q.add_argument("--tasks", type=Path, required=True, help="일감 파일 폴더")
    q.add_argument("--values", type=Path, required=True, help="로컬 값 파일 폴더(<일감><suffix>)")
    q.add_argument("--pattern", default="*", help="일감 이름 패턴(예: SF_REFRESH7_*)")
    q.add_argument("--suffix", default=".final.jsonl")
    q.add_argument("--readers", nargs=2, default=list(RC.READERS))
    q.add_argument("--pages", type=Path, help="사업방법서 쪽 글자 파일. 주면 긴 이름이 그 문서에 있는지도 본다")
    q.add_argument("--conditions", type=Path, required=True)
    q.add_argument("--constraints", type=Path, required=True)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    return {"task": cmd_task, "check": cmd_check, "compare": cmd_compare, "export": cmd_export}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
