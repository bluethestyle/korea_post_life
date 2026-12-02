r"""로컬에 모은 보험료 행(git 제외 폴더 local/backfill/premium)을 저장소의 보험료 값 파일로 옮긴다.

옮기는 것은 상품 코드, 종형명, 특약 이름(자료의 표기), 나이, 성별, 기간, 금액, 보험료와 짧은 출처, 비고뿐이다. 로컬 행의 비고는
조회할 때 적은 긴 메모라 그대로 옮기지 않고, 정해 둔 문구(NOTE_TAGS)로만 바꿔 적는다. 메모가 어느 문구에도 걸리지 않으면 멈춘다.
옮긴 뒤 기계 검사(check)를 한다: 비고는 정해 둔 문구만, 출처는 정해 둔 형식만, 이름에 문장 어미가 없음, 우체국은 안내장 글자 파일에
비고와 출처 문구가 나오지 않음.

  python scripts/dev/make_premium_values.py [--local local/backfill/premium] [--out data/crosscheck]

만드는 파일: data/crosscheck/epost_premium_guide.jsonl(안내장, 두 판독이 일치한 행 rows_agreed.json),
kyobo_premium_calculator.jsonl, hyundai_premium_calculator.jsonl(가격공시 계산 화면), kyobo_rider_limits_calculator.jsonl
(교보생명 계산 화면이 받은 특약별 가입 한도. 특약ID 는 스냅샷으로 잇는다).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from postlife.extract import premium_rows as PR  # noqa: E402
from postlife.snapshot import read_snapshot  # noqa: E402

# 로컬 메모의 글귀 → 값 파일 비고에 적는 문구. 회사마다 차례대로 보고 걸리는 것을 모두 적는다
NOTE_TAGS = {
    "kyobo": [
        ("1,000만원(화면 기본값)", "화면 최저 가입금액(300만원)이 아니라 화면 기본값 1,000만원으로 조회(소액암진단특약 가입 한도 때문)"),
        ("필수부가", "급여수술(원인)특약과 함께 가입해야 하는 특약이라 화면 최저 가입금액으로 조회"),
        ("L형 선택", "화면의 L형으로 조회(스냅샷의 LH 특약에 붙임. H형은 조회하지 않음)"),
        ("대표 조건 90세만기가 이 특약 화면에 없어", "대표 조건 90세만기가 화면에 없어 100세만기로 조회"),
        ("100세만기만 있어", "이 특약은 100세만기만 있어 100세만기로 조회"),
        ("대표 가입금액 1만원(입원일당 1만원)을 화면이 받지 않아", "입원일당 1만원을 화면이 받지 않아 가입금액 100만원으로 조회"),
        ("갱신형(갱신주기 20년), 처음 갱신주기 보험료", "갱신형: 처음 갱신주기(20년)의 보험료"),
    ],
    "hyundai": [
        ("필수 기본계약", "필수 기본계약이라 화면 기본 가입금액으로 조회"),
        ("최대 400천원이하", "대표 가입금액 100만원을 화면이 받지 않아(최고 40만원) 40만원으로 조회"),
        ("종별 행으로 나뉘어", "화면이 1~5종으로 나눈 행. 화면 기본 가입금액으로 조회"),
        ("갱신형, 처음 갱신주기 20년 전기납", "갱신형: 처음 갱신주기(20년)의 보험료"),
        ("간편고지 유형(3.N1.N2.N3) 선택 칸이 없음", "화면에 간편심사 유형을 고르는 항목이 없어 어느 유형의 보험료인지 미확인"),
        ("대표 조건의 해약환급금 미지급형이 아닌 표준형(1종)", "대표 조건의 해약환급금 미지급형이 아닌 표준형(1종), 납입면제 미적용으로 조회"),
        ("3종은 보험료납입면제대상담보가 필수", "3종(해약환급금 미지급형)은 납입면제가 함께 적용됨"),
    ],
}
EPOST_TYPES = {"적립액지급형": "계약자적립액 지급형 값", "적립액미지급형": "계약자적립액 미지급형(N) 값"}
ALLOWED_NOTES = {t for tags in NOTE_TAGS.values() for _, t in tags} | set(EPOST_TYPES.values())
SCREEN = {"kyobo": "교보생명 가격공시실 보험료 계산 화면", "hyundai": "현대해상 공시실 가격공시(장기보험) 보험료 계산 화면"}
_DATE = re.compile(r"조회일\s*(\d{4}-\d{2}-\d{2})")
_PAGE = re.compile(r"안내장\s*p(\d+)")
SOURCE_FORMS = [re.compile(r"^.+ 안내장 \d+쪽$"), re.compile(r"^.+ 보험료 계산 화면, 조회일 \d{4}-\d{2}-\d{2}$")]
_SENTENCE = re.compile(r"(?:니다|다\.|요\.)")


def notes_of(org: str, memo: str) -> list[str]:
    tags = [t for key, t in NOTE_TAGS[org] if key in memo]
    if memo.strip() and not tags:
        raise SystemExit(f"{org} 메모가 정해 둔 문구에 걸리지 않음: {memo[:80]}")
    return tags


def epost_products(local: Path) -> dict[str, str]:
    """공시상품코드 → 상품 이름(안내장 대응 초안의 상품명)."""
    draft = json.loads((local / "epost_rows" / "name_map_draft.json").read_text(encoding="utf-8"))
    return {code: p["상품명"] for p in draft["상품"].values() for code in p["공시상품코드_전체"]}


def epost_line(row: dict, names: dict[str, str]) -> dict:
    page = _PAGE.search(row["쪽또는조회조건"])
    if not page:
        raise SystemExit(f"안내장 쪽을 읽지 못함: {row['쪽또는조회조건']}")
    kind = row.get("비고") or None
    if kind is not None and kind not in EPOST_TYPES:
        raise SystemExit(f"모르는 안내장 비고: {kind}")
    return PR.value_line(row, f"{names[row['공시상품코드']]} 안내장 {page.group(1)}쪽",
                         EPOST_TYPES[kind] if kind else "", kind)


def screen_line(org: str, row: dict) -> dict:
    day = _DATE.search(row["쪽또는조회조건"])
    if not day:
        raise SystemExit(f"조회일을 읽지 못함: {row['쪽또는조회조건'][:80]}")
    return PR.value_line(row, f"{SCREEN[org]}, 조회일 {day.group(1)}", "; ".join(notes_of(org, row.get("비고") or "")), None)


def limit_lines(local: Path, snapshot: Path, name_map: Path) -> list[dict]:
    """교보생명 계산 화면이 받은 특약별 가입 한도. 특약ID 는 보험료와 같은 연결 규칙으로 잇는다(이어지지 않으면 null 과 사유)."""
    seen = json.loads((local / "kyobo" / "limits_seen.json").read_text(encoding="utf-8"))
    snap = read_snapshot(snapshot)
    nm = PR.load_name_map(name_map, "kyobo")
    linker = PR.Linker(nm, snap["sys_상품종형"], snap["sys_특약"])
    out = []
    for x in seen:
        probe = {"공시상품코드": x["공시상품코드"], "종형명": x["종형명"], "특약명": x["특약명"], "유형": None}
        got = linker.link(probe)
        rider = linker.riders.get(got.특약ID) if got.특약ID else None
        out.append({
            "공시상품코드": x["공시상품코드"], "종형명": x["종형명"], "특약명": x["특약명"],
            "특약ID": got.특약ID, "원시특약명": rider["원시특약명"] if rider else None,
            "연결": got.방법, "사유": got.사유,
            "최소가입금액만원": x["최저가입금액만원"], "최대가입금액만원": x["최고가입금액만원"], "가입단위만원": x["가입단위만원"],
            "갱신형": x["갱신형"], "선택가능보험기간": x.get("선택가능 보험기간") or [],
            "출처": f"{SCREEN['kyobo']}, 조회일 2026-12-02",
            "조건": "보험나이 40, 50, 60세 남녀 여섯 조건에서 같은 값" if "여섯 조건에서 모두 같음" in (x.get("조건") or "") else None,
            "비고": "화면의 L형 특약 한도(스냅샷의 LH 특약에 붙임)" if got.방법 == PR.HOW_MAP and "L(" in x["특약명"] else "",
        })
    if any(o["조건"] is None for o in out):
        raise SystemExit("한도가 여섯 조건에서 같다는 기록이 없는 줄이 있음")
    return out


def check(lines: list[dict], local: Path) -> list[str]:
    """옮긴 값 파일의 기계 검사. 원문 문장이 들어오지 않았는지 본다."""
    problems = []
    texts = [p.read_text(encoding="utf-8") for p in sorted((local / "epost").glob("*.txt"))]
    for i, x in enumerate(lines, 1):
        for part in filter(None, (x.get("비고") or "").split("; ")):
            if part not in ALLOWED_NOTES:
                problems.append(f"{i}: 정해 둔 문구가 아닌 비고 {part[:40]}")
        if not any(f.match(x["출처"]) for f in SOURCE_FORMS):
            problems.append(f"{i}: 출처 형식이 다름 {x['출처'][:40]}")
        for key in ("특약명", "종형명"):
            if _SENTENCE.search(x[key] or "") or len(x[key] or "") > 60:
                problems.append(f"{i}: {key}이 이름이 아닌 글 {x[key][:40]}")
        for part in [*filter(None, (x.get("비고") or "").split("; ")), x["출처"]]:
            if len(part) >= 12 and any(part in t for t in texts):
                problems.append(f"{i}: 안내장 글자에 같은 글귀가 있음 {part[:40]}")
    return problems


def write_jsonl(path: Path, lines: list[dict]) -> None:
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--local", type=Path, required=True, help="로컬 보험료 폴더(local/backfill/premium)")
    p.add_argument("--out", type=Path, default=ROOT / "data" / "crosscheck")
    p.add_argument("--snapshot", type=Path, default=ROOT / "data" / "snapshot", help="한도 줄의 특약ID 를 이을 스냅샷")
    args = p.parse_args(argv)
    local = args.local
    names = epost_products(local)
    made = {
        "epost": [epost_line(r, names) for r in json.loads((local / "epost_rows" / "rows_agreed.json").read_text(encoding="utf-8"))],
        "kyobo": [screen_line("kyobo", r) for r in json.loads((local / "kyobo" / "premium_rows.json").read_text(encoding="utf-8"))],
        "hyundai": [screen_line("hyundai", r) for r in json.loads((local / "hyundai" / "premium_rows.json").read_text(encoding="utf-8"))],
    }
    bad = []
    for org, lines in made.items():
        bad += [f"{org} {e}" for e in check(lines, local)]
        bad += [f"{org} {i}: {e}" for i, x in enumerate(lines, 1) for e in PR.line_problems(x)]
    if bad:
        print("\n".join(bad[:50]))
        return 1
    for org, lines in made.items():
        path = args.out / Path(PR.VALUE_FILES[org]).name
        write_jsonl(path, lines)
        print(f"{path}: {len(lines)}줄")
    limits = limit_lines(local, args.snapshot, ROOT / PR.NAME_MAP)
    path = args.out / "kyobo_rider_limits_calculator.jsonl"
    write_jsonl(path, limits)
    print(f"{path}: {len(limits)}줄 (특약ID 이어짐 {sum(1 for x in limits if x['특약ID'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
