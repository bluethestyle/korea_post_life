"""미래에셋생명 요약서: 본문이 그림인 PDF를, 따로 확정해 둔 쪽별 글자로 읽는다.

이 회사 요약서는 본문 글자가 쪽마다 수백 개의 작은 그림으로 들어 있어 pdfplumber로 글자를 뽑을 수 없다(표의 선만 있다). 그래서 쪽 그림을
두 모델이 따로 읽고 어긋난 곳을 사람이 확인한 확정본(쪽마다 글 하나. 저장소에는 넣지 않는다)을 원문 글자로 쓴다. 확정본에서 표의 한 행은
"칸 | 칸 | 칸" 한 줄이고, 위 행과 병합된 칸은 비어 있다.

read_events는 확정본을 blocks.pieces가 받는 표 밖 글 줄(Text)과 표(Table)의 차례로 바꾼다. 회사 형식(blocks.LifeLayout)의 page_text가
켜진 회사에서만 쓰고, 다른 회사는 지금처럼 PDF에서 바로 읽는다. 표를 읽는 규칙은 아래와 같다.

- 표에 이름 칸이 없다. 표 위의 "◈ 급부명" 줄(LifeLayout.cover_head)이 그 표의 세부보장 이름이다. 다만 칸의 글이 모두 급부 이름인 칸
  ("1-5종수술보험금(1종)")이 있으면 그 칸이 세부보장 이름이다.
- 머리행 아래의 경과기간 줄("계약일로부터 1년 미만 | …"), 계약 단계 줄("최초계약 | 갱신계약"), 간병인 사용금액 구간 줄은 지급금액 칸의 머리다.
- 쪽마다 머리행을 다시 적는다. 다음 쪽 첫 행은 칸마다 따로 본다. 빈칸은 앞 쪽 칸이 이어지는 것이고, 글이 있는 칸은 앞 쪽 칸의 잘린
  뒷부분인지 새 칸인지 가른다(_is_rest). 병합된 지급사유 칸만 쪽을 넘고 치료행위 칸은 새 행이 시작하는 표가 있기 때문이다.
- 갱신형 특약의 지급금액 칸은 최초계약(감액 기간마다 한 칸)과 갱신계약으로 나뉜다. LifeLayout.first_contract가 켜져 있으면 가입할 때의
  값인 최초계약 칸만 읽고 머리의 "최초계약"을 뗀다. 갱신계약 칸의 값이 최초계약의 감액이 끝난 값과 다르면 misses에 적는다.
- 표 위의 이름 줄이 급부 이름 여럿을 "/"로 이은 것("◈ 가나 치료/다라 치료보험금")이고 표의 행마다 그 이름 하나의 지급사유가 차례로 있으면 이름을
  행마다 나눈다(split_cover_name).
- 지급사유와 지급금액 사이에 구분 칸(수술 종, 대상 질병, 치료행위와 연간 지급 한도)이 있으면, 같은 지급사유와 같은 지급금액 칸을 함께 쓰는
  행들이 세부보장 하나다. 구분 칸의 글은 지급사유 아래에 "· 구분: 한도" 줄로 적는다. 지급금액 칸이 구분마다 따로 있으면 세부보장도 따로다
  (이름이 같은 세부보장이 되고, 추출자가 대상을 적는다).

기계 검사와 적재에 붙이는 것(면책 날수, 재해 예외)은 이 파일의 끝(attach)에 있다.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Sequence

from . import tables as T
from .segment import pages_from_text

_HEADS = ("지급사유", "급사유", "구분")          # 급부 표 머리행의 첫 칸. "급사유"는 원문에서 첫 글자가 빠진 머리행이다
_LABEL = re.compile(r"^(?:(?:최초\s?)?계약일로부터\s?\d+\s?(?:년|일|개월)\s?(?:미만|이후|이내|초과(?:\s?\d+\s?(?:년|일|개월)\s?미만)?)|최초계약|갱신계약"
                    r"|간병인 사용금액이.*경우)$")
_CONDITION = re.compile(r"^간병인 사용금액이.*경우$")
_FIRST = re.compile(r"^최초계약\s*")
_JOINED_END = re.compile(r"(?:\s*보험금)+$")
_SHARED = 4                                     # "/"로 이은 이름 하나와 그 행의 지급사유가 함께 쓰는 글자 수의 하한
_BENEFIT_NAME = re.compile(r"(?:보험금|급여금)\s*[ⅠⅡⅢ]*\s*(?:\(.*\))?$")
_SUBJECT = re.compile(r"보험자가")               # 지급사유 문장의 주어. 원문에 첫 글자가 빠진 "보험자가"도 있다
_REASON_END = re.compile(r"(?:경우|때|[)）.]|한도|한함)$")
_AMOUNT_END = re.compile(r"%|\d\s?만?원")
_ADDED = re.compile(r"^[(※]")                   # 앞 칸에 이어지는 단서("(다만, …)", "※ 다만, …")
# 쪽 그림에서 숫자와 한글 사이가 벌어져 보이는 것은 글꼴이 바뀌는 자리의 간격이다. 확정본은 이 간격을 빈칸으로 적은 쪽과 적지 않은 쪽이 섞여 있어 뗀다
_DIGIT_GAP = re.compile(r"(?<=\d) (?=(?:년|회|일|종|차|개월|만|천|원|인실|대|세|시간|기\)))")
_NAME_GAP = re.compile(r"\s+(?=\()|(?<=\d) (?=[가-힣])|(?<=특약) (?=S)|(?<=연간|최초) (?=\d+(?:회|일한도))")
_ROMAN = re.compile(r"(?<![A-Za-z])(III|II|I)(?![A-Za-z])")
_ROMAN_OF = {"I": "Ⅰ", "II": "Ⅱ", "III": "Ⅲ"}


def load_pages(path: Path | str) -> dict[int, str]:
    """확정본 파일의 쪽별 글자. JSON 목록(첫 항목이 1쪽)이나 {쪽: 글} JSON, 쪽 구분선이 있는 글자 파일을 받는다."""
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix != ".json":
        return pages_from_text(text)
    data = json.loads(text)
    return {i: t for i, t in enumerate(data, 1)} if isinstance(data, list) else {int(k): t for k, t in data.items()}


def tidy_line(text: str) -> str:
    """확정본의 한 줄. 글꼴 간격으로 생긴 숫자 뒤 빈칸을 떼고, 글자 하나로 찍힌 로마 숫자를 "I" 여럿으로 적은 것을 되돌린다."""
    flat = re.sub(r"[ \t]+", " ", text).strip()
    return _ROMAN.sub(lambda m: _ROMAN_OF[m.group(1)], _DIGIT_GAP.sub("", flat))


def tidy_name(name: str) -> str:
    """특약 이름과 세부보장 이름. 숫자 앞뒤, 특약 뒤의 S 앞, 여는 괄호 앞의 빈칸도 글꼴 간격이라 뗀다(_NAME_GAP. 같은
    이름이 상품 구성 목록이나 다른 쪽에는 붙여 적혀 있다). 빈칸은 특약ID와 급부ID에 영향이 없다."""
    return T.tidy_slash(_NAME_GAP.sub("", tidy_line(name)))


class Glue:
    """쪽 끝이나 줄 끝에서 갈린 두 토막을 잇는다. 낱말 사이였는지는 같은 문서의 다른 자리에서 두 낱말이 띄어 적혔는지로 정하고, 다른 자리가
    없으면 뒤 토막의 첫 글자들이 낱말 첫머리로 더 많이 나오는지로 정한다("…수술보"와 "험금은"은 붙인다)."""

    def __init__(self, pages: Mapping[int, str]):
        self.text = "\n".join(tidy_line(l) for n in sorted(pages) for l in pages[n].split("\n"))

    def __call__(self, a: str, b: str) -> str:
        if not a or not b:
            return a or b
        return a + (" " if self.apart(a, b) else "") + b

    def apart(self, a: str, b: str) -> bool:
        if _ADDED.match(b) or a[-1] in ",." or b.startswith("보험가입금액"):
            return True
        left, right = a.split(" ")[-1][-8:], b.split(" ")[0][:8]
        spaced, joined = self.text.count(f"{left} {right}"), self.text.count(left + right)
        if spaced != joined:
            return spaced > joined
        head = right[:3]
        starts = len(re.findall(rf"(?<![가-힣A-Za-z0-9]){re.escape(head)}", self.text)) - 1        # 지금 잇는 자리(줄이나 칸의 첫머리)는 뺀다
        return starts * 2 > self.text.count(head) - 1


@dataclass
class _Cell:
    text: str


@dataclass
class _Line:
    """표의 한 행. 위 행과 병합된 칸은 위 행의 칸을 그대로 가리킨다(is로 견준다)."""
    cells: list[_Cell]
    page: int
    last: int


@dataclass
class _Grid:
    """쪽을 넘어 이어진 표 하나."""
    head: list[str]
    name: str
    page: int                   # 마지막으로 읽은 쪽
    labels: list[list[str]] = field(default_factory=list)
    lines: list[_Line] = field(default_factory=list)
    width: int = 0

    def leaves(self) -> list[str]:
        """지급금액 하위 칸의 머리들. 없으면 [""]. 계약 단계 줄과 경과기간 줄이 겹치면 단계 이름을 앞에 붙인다."""
        rows = [[x for x in row if x] for row in self.labels]
        if not rows:
            return [""]
        if len(rows) == 1:
            return rows[0]
        first, *rest = rows[0]
        return [f"{first} {x}" for x in rows[-1]] + rest


def _is_rest(grid: _Grid, k: int, text: str, before: _Cell, alone: bool) -> bool:
    """다음 쪽 첫 행의 k번째 칸 글이 앞 쪽 칸(before)의 잘린 뒷부분인가. alone은 지급사유 말고 글이 있는 칸이 이것뿐인가."""
    prev = before.text
    if T._unclosed(prev) > 0 or _ADDED.match(text) or prev.endswith(","):
        return True
    if k >= grid.width - len(grid.leaves()):
        return not _AMOUNT_END.search(prev)
    if _SUBJECT.search(prev):
        return not _REASON_END.search(prev)
    return alone


def _add_row(grid: _Grid, cells: list[str], page: int, glue: Glue, misses: list[dict[str, Any]]) -> None:
    while cells and not cells[-1] and (not grid.width or len(cells) > grid.width):
        cells = cells[:-1]
    if not grid.width:
        grid.width = len(cells)
    if len(cells) > grid.width:
        misses.append({"쪽": page, "이유": f"표의 칸 수가 앞 행과 다름({len(cells)}칸, 앞 행 {grid.width}칸)"})
        cells = cells[:grid.width]
    cells = cells + [""] * (grid.width - len(cells))
    resumed, grid.page = page != grid.page, page
    if not grid.lines:
        grid.lines.append(_Line([_Cell(c) for c in cells], page, page))
        return
    above = grid.lines[-1]
    amounts = range(grid.width - len(grid.leaves()), grid.width)
    filled = [k for k, c in enumerate(cells) if c]
    if not resumed:
        if filled and all(k in amounts and _ADDED.match(cells[k]) for k in filled):
            for k in filled:                    # 지급금액 칸 아래에 단서만 적은 칸
                above.cells[k].text = glue(above.cells[k].text, cells[k])
            return
        rest: list[int] = []
    else:
        others = [k for k in filled if not _SUBJECT.search(above.cells[k].text)]
        rest = [k for k in filled if _is_rest(grid, k, cells[k], above.cells[k], others == [k])]
        for k in rest:
            above.cells[k].text = glue(above.cells[k].text, cells[k])
        if len(rest) == len(filled):
            above.last = page
            return
    grid.lines.append(_Line([above.cells[k] if not c or k in rest else _Cell(c) for k, c in enumerate(cells)], page, page))


def split_cover_name(name: str, reasons: Sequence[str]) -> list[str] | None:
    """"/"로 이은 급부 이름을 표의 행마다 하나씩 나눈 이름들. 나눌 수 없으면 None.

    이름의 수와 행의 수가 같고, 이름마다 가장 길게 겹치는 지급사유가 같은 차례의 행 하나일 때만 나눈다(심혈관질환 경증치료와 중증치료, 뇌와
    심장질환 신의료치료 특약). 끝의 "보험금"은 이름들이 함께 쓰는 말이라 나눈 이름마다 붙인다."""
    parts = [_JOINED_END.sub("", p).strip() for p in name.split("/")]
    if len(parts) < 2 or len(parts) != len(reasons) or not all(parts) or not _JOINED_END.search(name):
        return None
    texts = [T.squash(r) for r in reasons]
    for i, part in enumerate(parts):
        key = T.squash(part)
        shared = [SequenceMatcher(None, key, t, autojunk=False).find_longest_match(0, len(key), 0, len(t)).size for t in texts]
        if shared[i] < _SHARED or any(n >= shared[i] for j, n in enumerate(shared) if j != i):
            return None
    return [f"{p}보험금" for p in parts]


def _first_only(leaves: Sequence[str]) -> list[int]:
    """지급금액 하위 칸 가운데 최초계약 칸의 순번. 최초계약과 갱신계약으로 나뉘지 않은 표는 모든 칸이다."""
    if "갱신계약" not in leaves or not any(_FIRST.match(x) for x in leaves):
        return list(range(len(leaves)))
    return [j for j, x in enumerate(leaves) if _FIRST.match(x)]


def _to_table(grid: _Grid, first_contract: bool = False, misses: list[dict[str, Any]] | None = None) -> Any:
    from .blocks import Row, Table

    leaves = grid.leaves()
    paid = _first_only(leaves) if first_contract else list(range(len(leaves)))
    left = range(grid.width - len(leaves))
    texts = {k: [line.cells[k].text for line in grid.lines] for k in left}
    reason = next((k for k in left if any(_SUBJECT.search(t) for t in texts[k])), None)
    named = next((k for k in left if k != reason and all(_BENEFIT_NAME.search(t) for t in texts[k])), None)
    kinds = [k for k in left if k not in (reason, named)]
    condition = next((k for k in kinds if all(_CONDITION.match(t) for t in texts[k])), None)
    kinds = [k for k in kinds if k != condition]

    groups: list[list[_Line]] = []
    for line in grid.lines:
        keep = [k for k in (reason, named) if k is not None] + (list(range(len(left), grid.width)) if condition is None else [])
        if groups and all(line.cells[k] is groups[-1][-1].cells[k] for k in keep):
            groups[-1].append(line)
        else:
            groups.append([line])

    if len(paid) < len(leaves) and misses is not None:
        renewed, last = len(left) + leaves.index("갱신계약"), len(left) + paid[-1]
        if any(T.squash(line.cells[renewed].text) != T.squash(line.cells[last].text) for line in grid.lines):
            misses.append({"쪽": grid.page, "이유": "갱신계약의 지급금액이 최초계약의 감액이 끝난 지급금액과 다름(최초계약만 읽음)"})
    split = split_cover_name(grid.name, [g[0].cells[reason].text for g in groups]) if reason is not None and named is None else None
    rows = []
    for i, group in enumerate(groups):
        first = group[0]
        parts = [first.cells[reason].text.replace(" ※", "\n※")] if reason is not None else []
        for line in group if kinds else []:
            head, *more = [line.cells[k].text for k in kinds]
            parts.append(f"· {head}: {' '.join(more)}" if more else f"· {head}")
        amounts = [(", ".join(x for x in (line.cells[condition].text if condition is not None else "", leaf) if x),
                    line.cells[len(left) + j].text)
                   for line in (group if condition is not None else group[:1])
                   for j, leaf in ((j, _FIRST.sub("", leaves[j]) if len(paid) < len(leaves) else leaves[j]) for j in paid)]
        name = tidy_name(first.cells[named].text) if named is not None else split[i] if split else (grid.name or None) if i == 0 else None
        rows.append(Row(first.page, name, "\n".join(parts), tuple(amounts), last=group[-1].last))
    return Table(rows[0].page, tuple(rows), mode="급부")


def read_events(pages: Mapping[int, str], first_page: int, last_page: int, layout: Any,
                misses: list[dict[str, Any]] | None = None) -> list[Any]:
    """확정본의 쪽 범위(양 끝 포함)에서 표 밖 글 줄과 급부 표를 차례로 읽는다. 급부 절 제목 줄부터 다음 절 제목 줄까지만 본다.

    misses를 주면 읽지 않은 표와 표가 없는 쪽을 {"쪽", "이유"}로 적는다(blocks.read_events와 같은 형식)."""
    from .blocks import Text

    misses = misses if misses is not None else []
    glue = Glue(pages)
    items: list[Any] = []
    grid: _Grid | None = None
    in_table = skipping = started = False
    name = ""

    def close() -> None:
        nonlocal grid
        if grid is not None and grid.lines:
            items.append(_to_table(grid, layout.first_contract, misses))
        elif grid is not None:
            misses.append({"쪽": grid.page, "이유": "머리행만 있고 본문이 없는 표"})
        grid = None

    for number in range(first_page, last_page + 1):
        if number not in pages:
            raise ValueError(f"확정본에 {number}쪽이 없습니다")
        tables = texts = 0
        for raw in pages[number].split("\n"):
            line = tidy_line(raw)
            if not line or layout.footer.match(line):
                continue
            if not started:
                started = bool(layout.section_start.match(line))
                continue
            if "|" in line:
                cells = [c.strip() for c in line.split("|")]
                words = [T.squash(c) for c in cells]
                if words[0] in _HEADS and "지급금액" in words:
                    tables += 1
                    skipping = False
                    if grid is None or name or grid.page == number or [w for w in words if w] != [w for w in grid.head if w]:
                        close()                 # 앞 쪽에서 이어진 표의 되풀이한 머리행이 아니다. 새 표를 연다
                        grid, name = _Grid(words, name, number), ""
                    in_table = True
                    continue
                if grid is None or skipping:
                    if not skipping:
                        misses.append({"쪽": number, "이유": f"급부 표가 아닌 표(머리 {' | '.join(c for c in cells if c)})"})
                    skipping = True
                    continue
                if all(_LABEL.match(c) for c in cells if c):
                    if not grid.lines:
                        grid.labels.append(cells)
                    elif [c for c in cells if c] not in [[x for x in row if x] for row in grid.labels]:
                        misses.append({"쪽": number, "이유": "앞 쪽에서 이어진 표의 지급금액 머리가 앞 쪽과 다름"})
                    continue
                _add_row(grid, cells, number, glue, misses)
                continue
            skipping = False
            found = layout.cover_head.match(line)
            marked = found or layout.note_start.match(line) or layout.section_end.match(line) \
                or (layout.variant is not None and layout.variant.match(line)) or any(p.pattern.match(line) for p in layout.parts)
            if in_table and grid is not None and not marked:
                _add_row(grid, [line], number, glue, misses)      # 지급금액 칸이 위 행과 병합되어 지급사유만 적힌 행
                continue
            close()
            in_table = False
            if found:
                name = tidy_name(found.group(1))
                continue
            texts += 1
            last = items[-1] if items and isinstance(items[-1], Text) else None
            if any(p.pattern.match(line) for p in layout.parts):
                line = tidy_name(line)
            elif last is not None and not marked and not T._PARAGRAPH.match(line) \
                    and not any(p.pattern.match(last.text) for p in layout.parts):
                items[-1] = Text(last.page, glue(last.text, line))        # 풀이 문단의 이어진 줄. 줄 끝이 낱말 사이인지는 Glue가 정한다
                continue
            items.append(Text(number, line))
            if layout.section_end.match(line):
                break
        if not tables and started:
            misses.append({"쪽": number, "이유": "급부 표 없음(앞 표의 풀이 문단이나 제도성 특약 설명이 이어지는 쪽)" if texts
                           else "급부 표 없음(급부 절 제목만 있는 쪽)"})
    close()
    return items


# ---------------------------------------------------------------------------
# 추출 단위에 붙이는 것: 면책 날수의 근거와 재해 예외 (nhlife.with_starts가 부른다)
# ---------------------------------------------------------------------------

# 풀이 문단이 이름 붙은 보장개시일의 날수를 정하는 문장. NH농협생명과 달리 "계약일 또는 부활(효력회복)일부터"로 적고, "이 특약의"가 끼기도 한다.
# 이름은 "가나보장개시일", "가나 보장개시일", "가나(다라 제외)에 대한 보장개시일"이다. 갱신계약과 연장형 계약의 보장개시일(갱신일, 전환일)은 날수가
# 없어 걸리지 않는다. 이름 없는 "보장개시일"과 "가나의 보장개시일"은 읽지 않는다
_START = re.compile(r"(?<![가-힣])(?P<name>[가-힣]+\([^()]{1,30}\)에 대한 보장개시일|[가-힣]*[가-힣](?<!의)(?<!대한) ?보장개시일)[’'‘”\"]?\s*은\s*"
                    r"(?:이 특약의 )?계약일 또는 부활\(효력회복\)일부터 그 ?날을 포함하여 (?P<n>\d+)\s*(?P<unit>일|개월|년)이 지난 날의 다음 ?날")


def defined_starts(notes: Sequence[str]) -> tuple[tuple[str, int], ...]:
    """풀이 문단들이 정한 (보장개시일 이름, 계약일부터의 날수). 한 이름에 날수가 둘 이상이면 넣지 않는다."""
    from . import table_rules

    found: dict[str, set[int]] = {}
    for note in notes:
        for m in _START.finditer(note or ""):
            found.setdefault(m.group("name"), set()).add(table_rules._days(int(m.group("n")), m.group("unit")))
    return tuple(sorted((name, next(iter(days))) for name, days in found.items() if len(days) == 1))


def attach(pieces: Sequence[Any]) -> list[Any]:
    """추출 단위(reader_rows.PieceView)마다 그 풀이 문단이 정한 보장개시일(starts)을 붙이고 재해 예외 읽기(accident_full)를 켠다.
    정한 것이 없는 추출 단위의 starts는 빈 튜플이다. 다른 특약의 풀이에 있는 날수는 쓰지 않는다."""
    return [replace(p, starts=defined_starts(p.notes), accident_full=True) for p in pieces]
