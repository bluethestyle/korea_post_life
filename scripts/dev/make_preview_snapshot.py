"""미리보기 스냅샷: 표준담보 사전(과 매핑)을 넓힌 뒤의 화면을 미리 만들어 보는 스냅샷 복사본을 저장소 밖에 만든다.

쓰기: python scripts/dev/make_preview_snapshot.py <저장소 밖 폴더> [--snapshot data/snapshot]
      [--dictionary data/seed/hum_표준담보사전.jsonl] [--mapping data/proposals/담보매핑_6차행선지.jsonl]
      [--state 자동확정] [--skip-missing]

- 스냅샷(data/snapshot)의 파일을 모두 복사하고, 사전(hum_표준담보사전)을 --dictionary(기본은 시드 416행)로 바꾼다. 시드의
  정수 값 실수(1000.0)는 시트에서 읽은 스냅샷과 같게 정수(1000)로 적는다. 지금 사전 87행은 시드의 같은 행과 값이 같다.
- --mapping 을 주면 그 파일(한 줄에 {"급부ID", "표준담보ID"})의 급부마다 매핑 행의 검토상태를 --state(기본 자동확정)로,
  확정표준담보ID 와 추천표준담보ID 를 그 표준담보ID 로, 추천표준담보명을 사전의 이름으로 바꾸고 매핑확률은 비운다. 실제 반영
  도구(scripts/apply_mapping_opinion.py, extract/mapping.py 의 cross_check)가 두 의견이 같은 급부에 쓰는 행과 같은 꼴이다.
  다른 열(담당자메모 따위)은 그대로 둔다. 매핑 행이 없는 급부는 sys_급부에 있으면 반영 도구처럼 매핑 행을 새로 만든다
  (--skip-missing 을 주면 건너뛰고 수만 알린다). sys_급부에 없는 급부는 건너뛴다. 표준담보ID 가 바꾼 사전에 없으면 멈춘다.
- meta.json 의 row_counts 를 바꾼 탭의 행 수로 고친다. 자료 시각(snapshot_at)은 그대로 둔다(화면 자료의 자료 시각이 지금과 같아
  지금 화면 자료와 바로 비교할 수 있다). 무엇을 바꿨는지는 PREVIEW.json 에 적는다(read_snapshot 은 이 파일을 읽지 않는다).

만든 복사본으로 화면 자료를 만들 때는 --snapshot 에 그 폴더를 주고 출력도 저장소 밖에 쓴다. 예:
    python scripts/export_app_data.py --snapshot <폴더> --out <다른 폴더>             # 기본 범위(화면에 싣는 범위만)
    python scripts/export_app_data.py --snapshot <폴더> --out <다른 폴더> --scope all # 넓힌 화면(사전 전부)
    python proto_src/graph/build_data.py <다른 폴더>/graph.json --snapshot <폴더> [--scope all]
출력 폴더는 저장소 밖이어야 한다(저장소 안에는 쓰지 않는다). 이미 있으면 비었거나 이 도구가 쓴 폴더(PREVIEW.json 이 있는
폴더)일 때만 다시 쓴다. 모델 호출, 시트 쓰기, 외부 접속은 하지 않는다. 입력은 읽기만 한다.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from postlife.schema import TABS  # noqa: E402
from postlife.snapshot import read_snapshot, to_jsonl  # noqa: E402

DICT_TAB, MAP_TAB = "hum_표준담보사전", "hum_담보매핑"
SEED = ROOT / "data" / "seed" / "hum_표준담보사전.jsonl"
PROPOSAL = ROOT / "data" / "proposals" / "담보매핑_6차행선지.jsonl"
MARK = "PREVIEW.json"
STATES = ("자동확정", "승인", "수정")
DEFAULT_STATE = "자동확정"           # 실제 반영 도구가 두 의견이 같은 급부에 쓰는 검토상태(lineup.py 의 D 비교 자료도 이 상태만 읽는다)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def _int_like(value: Any) -> Any:
    return int(value) if isinstance(value, float) and value.is_integer() else value


def dictionary_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """시드 사전 행을 시트에서 읽은 스냅샷 꼴로(정수 값 실수는 정수로)."""
    return [{k: _int_like(v) for k, v in r.items()} for r in rows]


def apply_mapping(tables: dict[str, list[dict[str, Any]]], proposals: list[dict[str, Any]], state: str = DEFAULT_STATE,
                  add_missing: bool = True) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """매핑 제안을 반영한 새 매핑 행 목록과 수. 사전(tables[DICT_TAB])에 없는 표준담보ID 가 있으면 ValueError."""
    if state not in STATES:
        raise ValueError(f"검토상태는 {', '.join(STATES)} 가운데 하나다: {state}")
    known = {r["표준담보ID"]: r.get("표준담보명") for r in tables.get(DICT_TAB, [])}
    unknown = sorted({p["표준담보ID"] for p in proposals if p["표준담보ID"] not in known})
    if unknown:
        raise ValueError(f"사전에 없는 표준담보ID {len(unknown)}개: {', '.join(unknown[:5])}")
    benefits = {b["급부ID"]: b for b in tables.get("sys_급부", [])}
    riders = {r["특약ID"]: r for r in tables.get("sys_특약", [])}
    variants = {v["종형ID"]: v for v in tables.get("sys_상품종형", [])}
    rows = [dict(m) for m in tables.get(MAP_TAB, [])]
    at = {m["급부ID"]: i for i, m in enumerate(rows)}
    n = {"제안": len(proposals), "반영": 0, "새 매핑 행": 0, "매핑 행 없음(건너뜀)": 0, "급부 없음(건너뜀)": 0}
    for p in proposals:
        bid, sid = p["급부ID"], p["표준담보ID"]
        if bid not in benefits:
            n["급부 없음(건너뜀)"] += 1
            continue
        if bid not in at:
            if not add_missing:
                n["매핑 행 없음(건너뜀)"] += 1
                continue
            b = benefits[bid]
            rider = riders.get(b["특약ID"], {})
            row = {c: None for c in TABS[MAP_TAB].header}
            row.update({"급부ID": bid, "원시급부명": b.get("원시급부명"), "원시특약명": rider.get("원시특약명"),
                        "공시상품명": variants.get(rider.get("종형ID"), {}).get("공시상품명")})
            at[bid] = len(rows)
            rows.append(row)
            n["새 매핑 행"] += 1
        rows[at[bid]] = {**rows[at[bid]], "검토상태": state, "확정표준담보ID": sid, "추천표준담보ID": sid,
                         "추천표준담보명": known[sid], "매핑확률": None}
        n["반영"] += 1
    return rows, n


def make(snapshot: Path, out: Path, dictionary: Path = SEED, mapping: Path | None = None, state: str = DEFAULT_STATE,
         add_missing: bool = True) -> dict[str, Any]:
    """미리보기 스냅샷을 out 에 쓴다. 바꾼 내용(PREVIEW.json 과 같은 것)을 돌려준다. out 을 가리는 검사는 하지 않는다(main 이 한다)."""
    snapshot, out = Path(snapshot), Path(out)
    tables = read_snapshot(snapshot)
    tables[DICT_TAB] = dictionary_rows(read_jsonl(dictionary))
    changed = [DICT_TAB]
    info: dict[str, Any] = {"원본": str(snapshot), "사전": str(dictionary), "사전 행": len(tables[DICT_TAB])}
    if mapping is not None:
        tables[MAP_TAB], counts = apply_mapping(tables, read_jsonl(mapping), state, add_missing)
        changed.append(MAP_TAB)
        info.update({"매핑 제안": str(mapping), "검토상태": state, "매핑 행 없는 급부": "새로 만듦" if add_missing else "건너뜀",
                     "매핑": counts})
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(snapshot.iterdir()):
        if f.is_file() and f.name != "meta.json" and f.stem not in changed:
            shutil.copyfile(f, out / f.name)
    for name in changed:
        (out / f"{name}.jsonl").write_text(to_jsonl(name, tables[name]), encoding="utf-8")
    meta = json.loads((snapshot / "meta.json").read_text(encoding="utf-8"))
    counts = meta.get("row_counts")
    if isinstance(counts, dict):
        meta["row_counts"] = {**counts, **{name: len(tables[name]) for name in changed}}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    info["바꾼 탭"] = changed
    (out / MARK).write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return info


def out_refusal(out: Path) -> str | None:
    """out 에 쓸 수 없는 까닭. 저장소 안이면 막고, 이미 있으면 비었거나 이 도구가 쓴 폴더(PREVIEW.json)일 때만 쓴다."""
    resolved = out.resolve()
    if resolved == ROOT.resolve() or ROOT.resolve() in resolved.parents:
        return f"{out} 는 저장소 안이다. 미리보기 스냅샷은 저장소 밖에 쓴다"
    if not out.exists():
        return None
    if out.is_symlink() or not out.is_dir():
        return f"{out} 는 폴더가 아니다"
    entries = list(out.iterdir())
    if entries and not (out / MARK).is_file():
        return f"{out} 는 비어 있지 않고 이 도구가 쓴 폴더({MARK} 가 있는 폴더)도 아니라서 쓰지 않는다"
    return None


def main() -> int:
    p = argparse.ArgumentParser(description="사전(과 매핑)을 넓힌 미리보기 스냅샷 복사본을 저장소 밖에 만든다")
    p.add_argument("out", type=Path, help="쓸 폴더(저장소 밖)")
    p.add_argument("--snapshot", type=Path, default=ROOT / "data" / "snapshot", help="원본 스냅샷 폴더")
    p.add_argument("--dictionary", type=Path, default=SEED, help="바꿔 넣을 사전(기본 data/seed/hum_표준담보사전.jsonl)")
    p.add_argument("--mapping", type=Path, default=None,
                   help=f"매핑 제안 파일(한 줄에 급부ID, 표준담보ID. 예: {PROPOSAL.relative_to(ROOT)}). 주지 않으면 사전만 바꾼다")
    p.add_argument("--state", default=DEFAULT_STATE, choices=STATES,
                   help="제안을 반영한 매핑 행의 검토상태(기본 자동확정. 실제 반영 도구와 같다)")
    p.add_argument("--skip-missing", action="store_true",
                   help="매핑 행이 없는 급부를 건너뛴다(기본은 sys_급부에 있는 급부에 매핑 행을 새로 만든다. 반영 도구와 같다)")
    args = p.parse_args()
    if not (args.snapshot / "meta.json").is_file():
        print(f"{args.snapshot} 에 meta.json 이 없다(스냅샷 폴더가 아니다)")
        return 1
    refusal = out_refusal(args.out)
    if refusal:
        print(refusal)
        return 1
    try:
        info = make(args.snapshot, args.out, args.dictionary, args.mapping, args.state, not args.skip_missing)
    except ValueError as e:
        print("오류:", e)
        return 1
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
