"""보험료 적재: 보험료 값 파일의 줄을 스냅샷(또는 시트)의 특약에 잇고 sys_보험료예시 행을 만들어 행 패키지로 남긴다.

값 파일(data/crosscheck/<회사>_premium_*.jsonl)은 한 줄이 보험료 한 건이다. 우체국은 상품 안내장의 특약별 보험료 예시표를 두 모델이
따로 읽어 일치한 값, 교보생명과 현대해상은 공시실 가격공시 화면에서 조회한 값이다. 값 파일에는 특약 이름과 숫자, 짧은 출처와 비고만
있고 공시 문서의 문장은 없다.

특약 연결(Linker.link). 느슨한 추측으로 잇지 않는다. 이어지지 않거나 여럿에 이어지는 줄은 적재하지 않고 사유와 함께 남긴다.
1. 종형: 대응표(data/crosscheck/premium_name_map.json)의 "종형"에 (회사, 공시상품코드, 종형명)이 있으면 그 종형ID(null 이면 적재하지
   않음, 사유는 대응표의 것). 없으면 스냅샷에서 공시상품코드와 종형명이 글자 그대로 같은 종형(꼭 하나여야 한다).
2. 특약(그 종형 안에서만 찾는다):
   a. 대응표의 "특약"에 (회사, 공시상품코드, 종형명, 특약명, 유형)이 있으면 그 원시특약명과 글자 그대로 같은 특약(null 이면 적재하지
      않음). 유형을 적지 않은 대응은 유형과 상관없이 맞는다.
   b. 정확 일치: 원시특약명이 특약명과 글자 그대로 같은 특약.
   c. 정규화 일치: 특약계보키(ids.rider_lineage_key: 배당 표기, 개정 연월, 전각과 공백 차이를 없앤 이름)가 같은 특약. 그 전에 자료의
      표기에서 세 가지를 뗀다(clean_name): 이름 앞의 화면 분류 표시("[진단] "), 이름 끝의 "담보", 이름 끝에 붙은 그 줄의 종형명.
   특약계보키는 한 종형 안에서 겹치지 않으므로(특약ID 가 종형ID 와 특약계보키로 만들어진다) 정규화 일치는 많아야 하나다.
3. 같은 특약, 같은 나이, 성별, 보험기간, 납입기간, 출처구분의 줄(보험료행ID 가 같은 줄)이 둘 이상이면, 값까지 같을 때 첫 줄만 쓰고,
   값이 다르면 모두 쓰지 않는다.

행 패키지(data/backfill_rows/<회사>_premiums.json). 급부와 가입조건의 행 패키지(row_package.py)를 본떴다. 시트에 들어갈 행 그대로와,
행마다 값 파일의 몇째 줄에서 왔는지(연결), 적재하지 않은 줄과 사유(제외), 대응표와 값 파일의 sha256, 행 수를 담는다. 읽을 때는
체크아웃된 저장소의 대응표와 값 파일의 해시가 같아야 하고, 행이 그 줄의 값과 같아야 하며, 보험료행ID 를 다시 만들어 같아야 한다.
"""
from __future__ import annotations

import collections
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .. import ids
from ..validate import check_rows
from . import row_package as P

FORMAT = "postlife.premium_rows/1"
KIND = "보험료"
TAB = "sys_보험료예시"
NAME_MAP = "data/crosscheck/premium_name_map.json"
VALUE_FILES = {
    "epost": "data/crosscheck/epost_premium_guide.jsonl",
    "kyobo": "data/crosscheck/kyobo_premium_calculator.jsonl",
    "hyundai": "data/crosscheck/hyundai_premium_calculator.jsonl",
}
SOURCE_KIND = {"epost": "안내장", "kyobo": "계산기", "hyundai": "계산기"}
ORGS = tuple(VALUE_FILES)
SEX = {"남": "M", "여": "F"}
VALUE_KEYS = ("공시상품코드", "종형명", "특약명", "유형", "가입나이", "성별", "보험기간구분", "납입기간구분",
              "기준가입금액만원", "월납보험료원", "출처", "비고")

# 연결 방법
HOW_MAP, HOW_EXACT, HOW_NORM = "대응표", "정확 일치", "정규화 일치"
# 적재하지 않은 줄의 분류(사유의 앞머리)
R_MAP = "대응표에서 제외"
R_NO_VARIANT = "종형을 찾지 못함"
R_MANY_VARIANTS = "종형이 여럿"
R_MAP_VARIANT = "대응표의 종형이 스냅샷에 없음"
R_NO_RIDER = "이어지는 특약 없음"
R_MANY_RIDERS = "특약이 여럿에 이어짐"
R_MAP_RIDER = "대응표의 특약이 스냅샷에 없음"
R_DUP_SAME = "같은 조건의 같은 값이 앞 줄에 있음(한 번만 적재)"
R_DUP_DIFF = "같은 조건에 값이 다른 줄이 있음"
R_BAD = "값 형식 오류"

_SCREEN_TAG = re.compile(r"^\s*\[[^\]]{1,8}\]\s*")
_TAIL_WORD = re.compile(r"담보\s*$")


# ---------- 값 파일 ----------
def num(x: Any) -> int | float:
    f = float(x)
    return int(f) if f.is_integer() else f


def value_line(row: Mapping[str, Any], source: str, note: str, kind: str | None) -> dict[str, Any]:
    """로컬 행 하나를 값 파일 줄로. 특약 이름과 숫자, 짧은 출처와 비고만 담는다."""
    premium = row.get("월납보험료원")
    return {"공시상품코드": str(row["공시상품코드"]), "종형명": row.get("종형명") or "", "특약명": row["특약명"],
            "유형": kind, "가입나이": int(row["가입나이"]), "성별": row["성별"], "보험기간구분": row["보험기간구분"],
            "납입기간구분": row["납입기간구분"], "기준가입금액만원": num(row["기준가입금액만원"]),
            "월납보험료원": None if premium is None else int(premium), "출처": source, "비고": note}


def line_problems(line: Mapping[str, Any]) -> list[str]:
    out = []
    if tuple(line) != VALUE_KEYS:
        out.append(f"열이 정해 둔 차례와 다름: {list(line)}")
    if not isinstance(line.get("가입나이"), int) or isinstance(line.get("가입나이"), bool):
        out.append("가입나이가 정수가 아님")
    if line.get("성별") not in SEX:
        out.append(f"성별이 남, 여가 아님: {line.get('성별')!r}")
    base, premium = line.get("기준가입금액만원"), line.get("월납보험료원")
    if not isinstance(base, (int, float)) or isinstance(base, bool) or base <= 0:
        out.append("기준가입금액만원이 양수가 아님")
    if not isinstance(premium, int) or isinstance(premium, bool) or premium <= 0:
        out.append("월납보험료원이 양의 정수가 아님")
    for key in ("공시상품코드", "특약명", "보험기간구분", "납입기간구분", "출처"):
        if not isinstance(line.get(key), str) or not line[key].strip():
            out.append(f"{key}이 비어 있음")
    return out


def read_values(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


# ---------- 대응표 ----------
@dataclass
class NameMap:
    variants: dict[tuple, dict[str, Any]] = field(default_factory=dict)    # (공시상품코드, 종형명) → 대응
    riders: dict[tuple, dict[str, Any]] = field(default_factory=dict)      # (공시상품코드, 종형명, 특약명, 유형) → 대응


def load_name_map(path: Path, org: str) -> NameMap:
    """대응표에서 그 회사의 줄만. 같은 열쇠가 두 번 나오면 멈춘다."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    out = NameMap()
    for x in raw.get("종형") or []:
        if x["회사"] != org:
            continue
        key = (x["공시상품코드"], x["종형명"])
        if key in out.variants:
            raise ValueError(f"대응표의 종형 대응이 두 번 있음: {org} {key}")
        out.variants[key] = x
    for x in raw.get("특약") or []:
        if x["회사"] != org:
            continue
        key = (x["공시상품코드"], x["종형명"], x["특약명"], x.get("유형"))
        if key in out.riders:
            raise ValueError(f"대응표의 특약 대응이 두 번 있음: {org} {key}")
        out.riders[key] = x
    return out


def clean_name(name: str, variant_name: str = "") -> str:
    """정규화 일치 전에 자료의 표기에서 떼는 것: 화면 분류 표시("[진단] "), 끝의 "담보", 끝에 붙은 그 줄의 종형명."""
    text = _SCREEN_TAG.sub("", str(name)).strip()
    if variant_name and text.endswith(variant_name) and len(text) > len(variant_name):
        text = text[: -len(variant_name)].strip()
    return _TAIL_WORD.sub("", text).strip()


@dataclass
class Got:
    종형ID: str | None = None
    특약ID: str | None = None
    방법: str | None = None
    분류: str | None = None          # 적재하지 않을 때의 분류
    사유: str | None = None
    비고: str = ""                   # 대응표의 비고(L형을 LH 특약에 붙임 따위)


class Linker:
    def __init__(self, name_map: NameMap, variant_rows: Iterable[Mapping[str, Any]], rider_rows: Iterable[Mapping[str, Any]]):
        self.nm = name_map
        self.variants = {r["종형ID"]: r for r in variant_rows}
        self.by_code: dict[str, list[str]] = collections.defaultdict(list)
        for vid, r in self.variants.items():
            self.by_code[str(r["공시상품코드"])].append(vid)
        self.riders = {r["특약ID"]: r for r in rider_rows}
        self.riders_of: dict[str, list[dict]] = collections.defaultdict(list)
        for r in self.riders.values():
            self.riders_of[r["종형ID"]].append(r)

    def variant(self, line: Mapping[str, Any]) -> Got:
        code, vname = str(line["공시상품코드"]), line.get("종형명") or ""
        entry = self.nm.variants.get((code, vname))
        if entry is not None:
            vid = entry.get("종형ID")
            if vid is None:
                return Got(분류=R_MAP, 사유=f"{R_MAP}: {entry.get('사유') or ''}".strip())
            if vid not in self.variants:
                return Got(분류=R_MAP_VARIANT, 사유=f"{R_MAP_VARIANT}: {vid}")
            return Got(종형ID=vid)
        found = [v for v in self.by_code.get(code, []) if self.variants[v]["종형명"] == vname]
        if not found:
            return Got(분류=R_NO_VARIANT, 사유=f"{R_NO_VARIANT}: {code} {vname or '(종형명 없음)'}")
        if len(found) > 1:
            return Got(분류=R_MANY_VARIANTS, 사유=f"{R_MANY_VARIANTS}: {', '.join(sorted(found))}")
        return Got(종형ID=found[0])

    def link(self, line: Mapping[str, Any]) -> Got:
        got = self.variant(line)
        if got.종형ID is None:
            return got
        vid, name = got.종형ID, line["특약명"]
        mine = self.riders_of.get(vid, [])
        code, vname, kind = str(line["공시상품코드"]), line.get("종형명") or "", line.get("유형")
        entry = self.nm.riders.get((code, vname, name, kind)) or (self.nm.riders.get((code, vname, name, None))
                                                                   if kind is not None else None)
        if entry is not None:
            target = entry.get("원시특약명")
            if target is None:
                return Got(종형ID=vid, 분류=R_MAP, 사유=f"{R_MAP}: {entry.get('사유') or ''}".strip())
            hit = [r for r in mine if r["원시특약명"] == target]
            if len(hit) != 1:
                return Got(종형ID=vid, 분류=R_MAP_RIDER if not hit else R_MANY_RIDERS,
                           사유=f"{R_MAP_RIDER if not hit else R_MANY_RIDERS}: {target}")
            return Got(vid, hit[0]["특약ID"], HOW_MAP, 비고=entry.get("비고") or "")
        exact = [r for r in mine if r["원시특약명"] == name]
        if len(exact) == 1:
            return Got(vid, exact[0]["특약ID"], HOW_EXACT)
        if len(exact) > 1:
            return Got(종형ID=vid, 분류=R_MANY_RIDERS, 사유=f"{R_MANY_RIDERS}: 원시특약명이 같은 특약 {len(exact)}개")
        key = ids.rider_lineage_key(clean_name(name, vname))
        norm = [r for r in mine if r.get("특약계보키") == key]
        if len(norm) == 1:
            return Got(vid, norm[0]["특약ID"], HOW_NORM)
        if len(norm) > 1:
            return Got(종형ID=vid, 분류=R_MANY_RIDERS, 사유=f"{R_MANY_RIDERS}: 특약계보키가 같은 특약 {len(norm)}개")
        return Got(종형ID=vid, 분류=R_NO_RIDER, 사유=f"{R_NO_RIDER}: {vid}")


# ---------- 행 ----------
def build_row(tid: str, line: Mapping[str, Any], source_kind: str) -> dict[str, Any]:
    sex = SEX[line["성별"]]
    return {"보험료행ID": ids.premium_id(tid, int(line["가입나이"]), sex, line["보험기간구분"], line["납입기간구분"], source_kind),
            "특약ID": tid, "가입나이": int(line["가입나이"]), "성별": sex, "보험기간구분": line["보험기간구분"],
            "납입기간구분": line["납입기간구분"], "기준가입금액만원": num(line["기준가입금액만원"]),
            "월납보험료원": int(line["월납보험료원"]), "출처구분": source_kind}


@dataclass
class Built:
    rows: list[dict[str, Any]] = field(default_factory=list)
    links: list[dict[str, Any]] = field(default_factory=list)       # 행마다 {줄, 보험료행ID, 방법, 비고}
    excluded: list[dict[str, Any]] = field(default_factory=list)    # 적재하지 않은 줄 {줄, 분류, 사유, 공시상품코드, 종형명, 특약명, 유형}


def _excluded(n: int, line: Mapping[str, Any], kind: str, why: str) -> dict[str, Any]:
    return {"줄": n, "분류": kind, "사유": why, "공시상품코드": str(line.get("공시상품코드")), "종형명": line.get("종형명") or "",
            "특약명": line.get("특약명"), "유형": line.get("유형")}


def build(org: str, lines: Sequence[Mapping[str, Any]], linker: Linker) -> Built:
    """값 파일의 줄(1부터 센 줄 번호)로 행을 만든다. 행과 연결은 보험료행ID 차례, 제외는 줄 차례."""
    source = SOURCE_KIND[org]
    out = Built()
    made: dict[str, list[tuple[int, dict, dict]]] = collections.defaultdict(list)
    for n, line in enumerate(lines, 1):
        bad = line_problems(line)
        if bad:
            out.excluded.append(_excluded(n, line, R_BAD, f"{R_BAD}: {'; '.join(bad)}"))
            continue
        got = linker.link(line)
        if got.특약ID is None:
            out.excluded.append(_excluded(n, line, got.분류 or R_NO_RIDER, got.사유 or ""))
            continue
        row = build_row(got.특약ID, line, source)
        made[row["보험료행ID"]].append((n, row, {"줄": n, "보험료행ID": row["보험료행ID"], "방법": got.방법, "비고": got.비고}))
    for key in sorted(made):
        group = made[key]
        values = {(r["기준가입금액만원"], r["월납보험료원"]) for _, r, _ in group}
        if len(values) > 1:
            for n, _, _ in group:
                out.excluded.append(_excluded(n, lines[n - 1], R_DUP_DIFF, f"{R_DUP_DIFF}: 줄 {', '.join(str(g[0]) for g in group)}"))
            continue
        first = group[0]
        out.rows.append(first[1])
        out.links.append(first[2])
        for n, _, _ in group[1:]:
            out.excluded.append(_excluded(n, lines[n - 1], R_DUP_SAME, f"{R_DUP_SAME}: 줄 {first[0]}"))
    out.excluded.sort(key=lambda x: x["줄"])
    return out


# ---------- 패키지 ----------
def default_path(root: Path, org: str) -> Path:
    return Path(root) / P.FOLDER / f"{org}_premiums.json"


def counts_of(built_rows: Sequence[Any], excluded: Sequence[Any], lines: int) -> dict[str, int]:
    return {TAB: len(built_rows), "제외": len(excluded), "값파일줄": lines}


def package_of(org: str, built: Built, lines: int, root: Path, snapshot_at: str | None = None,
               name_map: Path | None = None, values: Path | None = None) -> dict[str, Any]:
    name_map = Path(root) / NAME_MAP if name_map is None else Path(name_map)
    values = Path(root) / VALUE_FILES[org] if values is None else Path(values)
    by = collections.Counter(x["분류"] for x in built.excluded)
    return {
        "형식": FORMAT, "종류": KIND, "회사": org,
        "대상설정": {"경로": P.repo_path(name_map, root), "sha256": P.sha256_of(name_map)},
        "값파일": [{"경로": P.repo_path(values, root), "sha256": P.sha256_of(values)}],
        "스냅샷시각": snapshot_at,
        "행수": counts_of(built.rows, built.excluded, lines),
        "연결방법": dict(sorted(collections.Counter(x["방법"] for x in built.links).items())),
        "제외분류": dict(sorted(by.items())),
        "특약": sorted({r["특약ID"] for r in built.rows}),
        "행": {TAB: built.rows},          # 급부, 가입조건 패키지처럼 탭별 행
        "연결": built.links,
        "제외": built.excluded,
    }


def rows_of(package: Mapping[str, Any]) -> list[dict[str, Any]]:
    """패키지의 sys_보험료예시 행. 형식이 틀리면 PackageError."""
    rows = package.get("행")
    if not isinstance(rows, dict) or set(rows) != {TAB} or not isinstance(rows[TAB], list):
        raise P.PackageError(f"행 패키지의 행이 {{{TAB}: [...]}}가 아님")
    return rows[TAB]


def _lines(items: Sequence[Any], indent: str) -> str:
    body = ",\n".join(indent + json.dumps(x, ensure_ascii=False) for x in items)
    return "[" + (f"\n{body}\n{indent[:-1]}]" if items else "]")


def dumps(package: Mapping[str, Any]) -> str:
    """머리는 들여쓰고 행, 연결, 제외는 한 줄에 하나씩 적는다(같은 입력이면 같은 바이트)."""
    head = {k: v for k, v in package.items() if k not in ("행", "연결", "제외")}
    text = json.dumps(head, ensure_ascii=False, indent=1)[:-2]
    text += f',\n "행": {{\n  "{TAB}": ' + _lines(rows_of(package), "   ") + "\n }"
    for key in ("연결", "제외"):
        text += f',\n "{key}": ' + _lines(package.get(key) or [], "  ")
    return text + "\n}\n"


def write(path: Path, package: Mapping[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(package), encoding="utf-8")


def read(path: Path, org: str, root: Path) -> dict[str, Any]:
    """패키지를 읽고 체크아웃된 저장소와 맞춰 본다. 맞지 않으면 PackageError(row_package 와 같은 예외).

    - 형식, 종류, 회사가 같아야 한다.
    - 대상설정(대응표)과 값 파일의 sha256 이 저장소의 파일과 같아야 하고, 값 파일은 그 회사의 값 파일 하나여야 한다.
    - 행수가 실제 행, 제외, 값 파일 줄 수와 같아야 한다. 연결과 제외의 줄 번호가 값 파일의 줄을 꼭 한 번씩 덮어야 한다.
    - 행이 형식 검사를 통과하고, 그 줄의 값(나이, 성별, 기간, 금액, 보험료)과 같고, 보험료행ID 를 다시 만들어 같아야 한다.
    """
    path, root = Path(path), Path(root)
    if org not in VALUE_FILES:
        raise P.PackageError(f"보험료 값 파일이 없는 회사: {org}")
    if not path.exists():
        raise P.PackageError(f"행 패키지가 없음: {path}")
    try:
        package = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise P.PackageError(f"행 패키지를 읽지 못함: {e}") from None
    if not isinstance(package, dict) or package.get("형식") != FORMAT:
        raise P.PackageError(f"행 패키지의 형식이 {FORMAT}가 아님")
    if package.get("종류") != KIND:
        raise P.PackageError(f"행 패키지의 종류가 '{package.get('종류')}'임('{KIND}' 패키지가 필요함)")
    if package.get("회사") != org:
        raise P.PackageError(f"행 패키지의 회사가 '{package.get('회사')}'임(--org {org})")
    target = package.get("대상설정") or {}
    if target.get("경로") != NAME_MAP:
        raise P.PackageError(f"대상설정이 {NAME_MAP}가 아님: {target.get('경로')}")
    if not (root / NAME_MAP).exists() or P.sha256_of(root / NAME_MAP) != target.get("sha256"):
        raise P.PackageError(f"대응표({NAME_MAP})의 sha256이 패키지를 만들 때와 다름. 로컬에서 패키지를 다시 만들어야 함")
    files = package.get("값파일") or []
    if [x.get("경로") for x in files] != [VALUE_FILES[org]]:
        raise P.PackageError(f"값 파일이 {VALUE_FILES[org]} 하나가 아님: {[x.get('경로') for x in files]}")
    values = root / VALUE_FILES[org]
    if not values.exists() or P.sha256_of(values) != files[0].get("sha256"):
        raise P.PackageError(f"값 파일({VALUE_FILES[org]})의 sha256이 패키지를 만들 때와 다름. 로컬에서 패키지를 다시 만들어야 함")
    rows, links, excluded = rows_of(package), package.get("연결"), package.get("제외")
    if not all(isinstance(x, list) for x in (links, excluded)):
        raise P.PackageError("행 패키지에 행, 연결, 제외 목록이 없음")
    lines = read_values(values)
    P.check_counts(package, counts_of(rows, excluded, len(lines)))
    if len(links) != len(rows):
        raise P.PackageError(f"연결 수({len(links)})가 행 수({len(rows)})와 다름")
    covered = collections.Counter([x.get("줄") for x in links] + [x.get("줄") for x in excluded])
    if set(covered) != set(range(1, len(lines) + 1)) or any(n != 1 for n in covered.values()):
        raise P.PackageError("연결과 제외의 줄 번호가 값 파일의 줄을 한 번씩 덮지 않음")
    errors = check_rows(TAB, rows)
    if errors:
        first = next(iter(errors.items()))
        raise P.PackageError(f"형식 검사에 걸린 행 {len(errors)}개(예: {first[0]} {first[1]})")
    source = SOURCE_KIND[org]
    for row, link in zip(rows, links):
        if link.get("보험료행ID") != row.get("보험료행ID"):
            raise P.PackageError(f"연결의 보험료행ID 가 행과 다름: {row.get('보험료행ID')}")
        n = link["줄"]
        line = lines[n - 1]
        if line_problems(line):
            raise P.PackageError(f"값 파일 {n}째 줄이 형식 검사에 걸림")
        want = build_row(row["특약ID"], line, source)
        if want != row:
            raise P.PackageError(f"행 {row['보험료행ID']}이 값 파일 {n}째 줄로 만든 행과 다름")
    if package.get("특약") != sorted({r["특약ID"] for r in rows}):
        raise P.PackageError("패키지의 특약 목록이 행의 특약ID 와 다름")
    return package


# ---------- 시트에 맞추기 ----------
def merge(existing: Sequence[Mapping[str, Any]], rows: Sequence[Mapping[str, Any]], riders: Iterable[str]
          ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """패키지에 든 특약(riders)의 기존 행을 제거하고 패키지의 행을 넣는다. 다른 특약의 행은 그대로 둔다.
    돌려주는 값: (합친 탭 전체, 제거한 행). 기본키가 겹치면 ValueError."""
    scope = set(riders)
    kept = [dict(r) for r in existing if r.get("특약ID") not in scope]
    removed = [dict(r) for r in existing if r.get("특약ID") in scope]
    merged = kept + [dict(r) for r in rows]
    counted = collections.Counter(r["보험료행ID"] for r in merged)
    dup = sorted(k for k, n in counted.items() if n > 1)
    if dup:
        raise ValueError(f"{TAB}: 기본키 중복 {dup[:5]}")
    return sorted(merged, key=lambda r: str(r["보험료행ID"])), removed
