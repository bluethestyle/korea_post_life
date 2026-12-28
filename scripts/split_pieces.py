"""급부 표 조각 파일(tables.write_riders의 결과)을 판독 묶음으로 나눈다. 초기 적재의 두 판독에 쓴다.

묶음은 쪽이 이어지는 10쪽 안팎이고, 특약(조각) 하나가 두 묶음에 갈리지 않는다. 조각 하나가 10쪽을 넘으면 그 조각만으로
묶음 하나다. 걸러 낸 조각 사이에 쪽이 비면(앞 조각의 끝쪽 다음 쪽보다 뒤에서 시작하면) 새 묶음을 연다(--gap으로 몇 쪽까지는 잇는다).
묶음 파일에는 판독자가 볼 것만 담는다: 번호, 쪽, 특약명, 세부보장명, 지급사유와 지급금액 칸의 글자, 그 특약에 걸린 주석.
번호는 원래 조각 파일의 순번을 그대로 쓴다(R012-3). 형이 있는 문서는 조각마다 형도 적는다. 한 칸을 쓰는 특약 이름이
여럿이면 특약명들을, 한 조각 안에 이름이 같은 세부보장이 여럿이면 그 줄에 "이름같은줄": true를 적는다(판독자가 대상을
적을 줄).

한 급부 표 안에 종별 값이 함께 있는 요약서(삼성생명)는 --kind로 읽을 종("2종")을 준다. 조각의 적용범위가 그 종을 포함하지
않으면 조각을 통째로 빼고, 세부보장의 적용범위(없으면 지급사유 칸의 "[1/3종(…)]" 같은 종 표시)가 그 종을 포함하지 않는 줄을
뺀다(reader_rows.for_kind와 같은 규칙. 급부 적재도 같은 줄만 쓴다). 남은 줄의 번호는 원래 차례 그대로이고, 묶음 파일에
"읽을종"을 적는다. 뺀 조각과 줄의 수는 화면과 색인 파일에 낸다. --kind가 없으면 묶음은 이 기능이 생기기 전과 같다.

한 특약의 종마다 추출 단위가 따로인 요약서(NH농협생명. 추출 단위의 형이 "2종(비갱신형)")도 --kind로 읽을 종을 준다. 형이 다른 종인
추출 단위를 통째로 빼고, 형이 없는 추출 단위는 둔다.

한 특약 안에 계약 단계마다 표가 따로 있는 요약서(교보생명의 최초계약과 갱신계약, 보장형 계약과 연장전환형 계약)는 --stage로
읽을 단계를 준다(여러 번. 예: --stage 최초계약 --stage "보장형 계약"). 세부보장의 적용범위가 계약 단계 이름인데 그 단계가
아닌 줄을 뺀다(reader_rows.for_stages와 같은 규칙. 급부 적재도 대상 설정의 읽을단계로 같은 줄만 쓴다). 적용범위가 없는 줄은
그대로 두고, 그 특약의 주석(뺀 단계의 단계 줄과 그 아래 ※ 문단 포함)도 그대로 싣는다. 남은 줄의 번호는 원래 차례 그대로이고,
배치 파일에 "읽을단계"를 적는다. --stage가 없으면 배치는 이 기능이 생기기 전과 같다.

급부가 같은 특약을 두 이름으로 적는 요약서(동양생명. 사망 시 계약자적립액 미지급형 (L1)과 지급형 (L2))는 --twin "(L2)" "(L1)"로 앞의 표시가
있는 특약을 뺀다(dongyang.drop_twins와 같은 규칙. 급부 적재도 대상 설정의 제외특약표시로 같은 줄만 쓴다). 짝이 없거나 급부가 다르면 멈춘다.

--numbers를 주면 그 번호의 세부보장만 배치에 담는다. 공시 문서가 교체됐을 때 다시 추출할 세부보장(scripts/compare_readers.py
--carry가 내는 "추출할 번호")만 나눌 때 쓴다. 남은 줄의 번호와 특약의 주석은 그대로다. 조각 파일에 없는 번호가 있으면 멈춘다.

조각에는 공시 문서의 원문 글자가 들어 있으므로 묶음 파일은 리포 밖(임시 폴더)에 쓴다.

  python scripts/split_pieces.py 조각.json --out 묶음폴더 [--name 6AFLT] [--pages 10] [--segment 통합간편심사형 --segment 공통] [--pdf 요약서.pdf]
  python scripts/split_pieces.py 조각.json --out 묶음폴더 --name LP0842003AB01V10A01 --kind 2종 --pdf /절대경로/요약서.pdf
  python scripts/split_pieces.py <추출 단위.json> --out <배치 폴더> --name 1001031 --stage 최초계약 --stage "보장형 계약" --pdf /절대경로/요약서.pdf
  python scripts/split_pieces.py <새 추출 단위.json> --out <배치 폴더> --name 6AFLT --numbers R254-1 R255-1 --pdf /절대경로/요약서.pdf
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import blocks, dongyang  # noqa: E402


def groups(pieces: Sequence[dict[str, Any]], pages: int, gap_pages: int = 0) -> list[list[tuple[int, dict[str, Any]]]]:
    """조각을 묶음 [(순번, 조각)]들로 나눈다. pieces의 조각마다 원래 순번이 _index 칸에 붙어 있다.
    앞 조각과 다음 조각 사이에 비는 쪽이 gap_pages를 넘으면 새 묶음을 연다."""
    out: list[list[tuple[int, dict[str, Any]]]] = []
    current: list[tuple[int, dict[str, Any]]] = []
    start = last = 0
    for p in pieces:
        first, end = int(p["첫쪽"]), int(p["끝쪽"])
        gap = current and first > last + 1 + gap_pages
        too_long = current and end - start + 1 > pages
        if gap or too_long:
            out.append(current)
            current = []
        if not current:
            start = first
        current.append((p["_index"], p))
        last = max(last, end) if len(current) > 1 else end
    if current:
        out.append(current)
    return out


def _covers(p: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    """조각의 세부보장 [(원래 순번, 세부보장)]. 읽을 종으로 걸렀으면 남은 줄만."""
    return p["_covers"] if "_covers" in p else list(enumerate(p["세부보장"], 1))


def bundle(name: str, number: int, members: list[tuple[int, dict[str, Any]]], notes: Sequence[dict[str, Any]],
           source: str, pdf: str | None, kind: str | None = None, stages: Sequence[str] = ()) -> dict[str, Any]:
    pieces = []
    for i, p in members:
        item: dict[str, Any] = {"조각번호": f"R{i:03d}", "쪽": [int(p["첫쪽"]), int(p["끝쪽"])], "특약명": p["특별약관"]}
        if len(p.get("특약명들") or []) > 1:
            item["특약명들"] = list(p["특약명들"])     # 본형, 추가형, 갱신형처럼 이름만 다른 특약 여럿이 한 칸을 쓴다
        if p.get("형"):
            item["형"] = p["형"]
        if kind and p.get("적용범위"):
            item["적용범위"] = p["적용범위"]          # 특약명 끝의 종 표시("1,2,3종")
        attached = RR.note_owners(p, notes)
        if attached:
            item["주석"] = attached
        item["세부보장"] = []
        covers = _covers(p)
        names = Counter(RR._squash(c["보장명"]) for _, c in covers)
        for j, c in covers:
            cover = {"번호": RR.number(i, j), "쪽": int(c["쪽"]), "세부보장명": c["보장명"],
                     "지급사유": c["지급사유"], "지급금액": c["지급금액"]}
            if c.get("적용범위"):
                cover["적용범위"] = c["적용범위"]
            if names[RR._squash(c["보장명"])] > 1:
                cover["이름같은줄"] = True                 # 판독자가 "대상"을 적어야 하는 줄
            item["세부보장"].append(cover)
        pieces.append(item)
    out: dict[str, Any] = {
        "형식": RR.BUNDLE_FORMAT,
        "묶음": f"{name}_B{number:02d}",
        "문서": source,
        "쪽": [min(int(p["첫쪽"]) for _, p in members), max(int(p["끝쪽"]) for _, p in members)],
        "조각수": len(members),
        "세부보장수": sum(len(_covers(p)) for _, p in members),
    }
    if kind:
        out["읽을종"] = kind
    if stages:
        out["읽을단계"] = list(stages)
    if pdf:
        out["PDF"] = pdf
    out["조각"] = pieces
    return out


class Dropped:
    """읽을 종이나 읽을 계약 단계가 아니어서 배치에서 뺀 것. (테스트가 이 스크립트를 sys.modules 밖에서 불러 dataclass를 쓰지 않는다)"""

    def __init__(self) -> None:
        self.pieces: list[str] = []     # 통째로 뺀 조각 번호(R012)
        self.covers: list[str] = []     # 뺀 세부보장 번호(통째로 뺀 조각의 줄 포함)


def split(data: dict[str, Any], name: str, pages: int = 10, segments: Sequence[str] = (),
          pdf: str | None = None, kind: str | None = None, dropped: Dropped | None = None,
          stages: Sequence[str] = (), numbers: Sequence[str] = (), gap_pages: int = 0,
          twin: Sequence[str] = ()) -> list[dict[str, Any]]:
    """kind(읽을 종, "2종")를 주면 그 종이 아닌 조각과 줄을 빼고(reader_rows.for_kind) dropped에 적는다.
    stages(읽을 계약 단계들)를 주면 적용범위가 다른 계약 단계인 줄을 빼고(reader_rows.for_stages) dropped에 적는다.
    numbers(세부보장 번호들)를 주면 그 번호의 줄만 담는다. 조각 파일에 없는 번호가 있으면 ValueError.
    twin(뺄 표시, 짝의 표시)을 주면 그 표시가 이름에 있는 특약을 뺀다(dongyang.drop_twins)."""
    if data.get("형식") != RR.PIECES_FORMAT:
        raise ValueError("급부 표 조각 파일이 아닙니다")
    dropped = dropped if dropped is not None else Dropped()
    stages = [s for s in stages if s and s.strip()]
    kept: set[str] | None = None
    if kind or stages or twin:
        left = [v for v in RR.load_pieces(data) if not segments or v.segment in segments]
        if twin:
            before = {v.index for v in left}
            left, out_covers = dongyang.drop_twins(left, {"표시": twin[0], "짝": twin[1]})
            dropped.pieces += [f"R{i:03d}" for i in sorted(before - {v.index for v in left})]
            dropped.covers += out_covers
        layout = blocks.LAYOUTS.get((data.get("출처") or {}).get("꼴"))
        by_segment = getattr(layout, "kind", None) is not None      # 종마다 추출 단위가 따로인 형식(NH농협생명)인가
        if kind:
            left, out_covers, out_pieces = RR.for_kind(left, kind, by_segment)
            dropped.pieces += [f"R{i:03d}" for i in out_pieces]
            dropped.covers += out_covers
        if stages:
            left, out_covers, out_pieces = RR.for_stages(left, stages, by_segment)
            dropped.pieces += [f"R{i:03d}" for i in out_pieces]
            dropped.covers += out_covers
        kept = {c.number for p in left for c in p.covers}
    if numbers:
        absent = sorted(set(numbers) - set(RR.covers_by_number(RR.load_pieces(data))), key=RR._order)
        if absent:
            raise ValueError(f"조각 파일에 없는 번호: {', '.join(absent)}")
        kept = set(numbers) if kept is None else kept & set(numbers)
    chosen = []
    for i, p in enumerate(data["조각"], 1):
        if segments and (p.get("형") or "") not in segments:
            continue
        if kept is not None:
            covers = [(j, c) for j, c in enumerate(p["세부보장"], 1) if RR.number(i, j) in kept]
            if not covers:
                continue
            p = {**p, "_covers": covers}
        chosen.append({**p, "_index": i})
    source = (data.get("출처") or {}).get("문서", "")
    return [bundle(name, n, members, data.get("주석") or [], source, pdf, kind, stages)
            for n, members in enumerate(groups(chosen, pages, gap_pages), 1)]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("pieces", type=Path, help="tables.write_riders로 쓴 조각 JSON")
    p.add_argument("--out", type=Path, required=True, help="묶음 파일을 쓸 폴더(리포 밖)")
    p.add_argument("--name", help="묶음 이름 앞머리. 비우면 문서 이름의 첫 토막(공시상품코드)")
    p.add_argument("--pages", type=int, default=10, help="묶음 하나의 쪽 수 기준")
    p.add_argument("--gap", type=int, default=0, metavar="쪽",
                   help="걸러 낸 조각 사이에 비는 쪽이 이 수 이하이면 묶음을 나누지 않는다(기본 0). 한 특약의 종마다 표가 따로인 "
                        "요약서(NH농협생명)를 --kind로 거르면 한 쪽 걸러 비어 묶음이 잘게 나뉜다")
    p.add_argument("--segment", action="append", default=[], help="이 형의 조각만 담는다. 여러 번 줄 수 있다")
    p.add_argument("--pdf", help="판독자가 열 PDF의 경로. 묶음 파일에 적는다")
    p.add_argument("--kind", help='읽을 종(예: "2종"). 이 종이 아닌 조각과 세부보장을 빼고 묶음 파일에 "읽을종"을 적는다')
    p.add_argument("--stage", action="append", default=[],
                   help='읽을 계약 단계(예: 최초계약). 여러 번 줄 수 있다. 적용범위가 다른 계약 단계인 세부보장을 빼고 '
                        '배치 파일에 "읽을단계"를 적는다')
    p.add_argument("--twin", nargs=2, default=[], metavar=("표시", "짝"),
                   help='급부가 같은 두 특약 가운데 이름에 앞의 표시가 있는 것을 뺀다(예: --twin "(L2)" "(L1)"). 동양생명 대상 설정의 제외특약표시와 같은 값')
    p.add_argument("--numbers", nargs="+", default=[], help="이 번호의 세부보장만 담는다(예: R254-1 R523-13)")
    args = p.parse_args(argv)

    data = json.loads(args.pieces.read_text(encoding="utf-8"))
    name = args.name or ((data.get("출처") or {}).get("문서", "") or args.pieces.stem).split("_")[0]
    dropped = Dropped()
    bundles = split(data, name, args.pages, args.segment, args.pdf, args.kind, dropped, args.stage,
                    args.numbers, args.gap, args.twin)
    args.out.mkdir(parents=True, exist_ok=True)
    index: list[dict[str, Any]] = []
    for b in bundles:
        path = args.out / f"{b['묶음']}.json"
        path.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
        index.append({"파일": str(path), "묶음": b["묶음"], "쪽": b["쪽"], "조각수": b["조각수"], "세부보장수": b["세부보장수"]})
        print(f"{b['묶음']}  {b['쪽'][0]}~{b['쪽'][1]}쪽  조각 {b['조각수']}  세부보장 {b['세부보장수']}")
    if args.kind or args.stage or args.twin:
        chosen: dict[str, Any] = {"읽을종": args.kind} if args.kind else {}
        if args.stage:
            chosen["읽을단계"] = args.stage
        if args.twin:
            chosen["뺀 표시"] = args.twin[0]
        index.append({**chosen, "뺀 조각": dropped.pieces, "뺀 세부보장": dropped.covers})
    (args.out / f"{name}_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"묶음 {len(bundles)}, 조각 {sum(b['조각수'] for b in bundles)}, 세부보장 {sum(b['세부보장수'] for b in bundles)}")
    if args.kind or args.stage or args.twin:
        what = [f"읽을 종 {args.kind}"] if args.kind else []
        if args.stage:
            what.append(f"읽을 단계 {', '.join(args.stage)}")
        if args.twin:
            what.append(f"뺀 표시 {args.twin[0]}")
        print(f"{', '.join(what)}: 뺀 조각 {len(dropped.pieces)}, 뺀 세부보장 {len(dropped.covers)}"
              f"(통째로 뺀 조각의 줄 포함)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
