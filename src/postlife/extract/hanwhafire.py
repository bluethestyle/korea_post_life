"""한화손해보험 상품요약서의 급부 표를 특약으로 묶고, 추출 단위에 이 회사의 기준을 붙인다(tables.Layout.form_names가 켜진 형식만).

표의 선과 셀의 글자는 tables.py가 읽는다. 여기서는 읽은 행(PageTable)을 특약과 세부보장으로 묶는다(riders). 아래쪽의 "급부 표 밖의 면책과 감액 표"부터는
적재(scripts/load_reader_product.py)와 교차 검증(scripts/compare_readers.py)이 함께 쓴다: 표 밖의 면책과 감액 표(with_guides), 기계 검사의 기준(with_rules),
세만기 종형에 넣을 특약 이름(pick_names). 다른 회사의 추출 단위는 받은 그대로 돌려준다. PDF는 with_guides만 연다.

이 표가 다른 손해보험사의 3열 표와 다른 것
- 이름만 적은 행이 표 너비를 다 차지하고, 그 아래에 세부보장 행을 조금 들여 적는다(왼쪽에 좁은 빈 칸이 생긴다). 세부보장 행이 끝나면 "※ 각 세부보장별 …"
  풀이가 이름 칸부터 표 끝까지 걸쳐 있다.
- 지급금액이 조건마다 다른 특약은 첫 행에 지급사유와 "입원 1일당", "아래 금액 지급"을, 다음 행부터 조건("• …인 경우", "“가나암”으로 …")과 금액을 적는다.
  조건 행은 세부보장이 아니다. 조건과 금액이 짝을 잃지 않게 그 세부보장의 지급사유에 "· 조건: 금액" 줄로 적는다(tables._INNER와 같은 형식).
- 종마다 가입금액이 따로인 수술비는 지급사유 칸이 이름("1종")과 지급사유로 갈린다. 첫 행의 글은 종마다의 행에 함께 적용되므로 세부보장마다 앞에 붙인다.
- 3N5 더간편 요약서는 간편고지형 특약("가나진단비(간편)")과 일반고지형 특약("가나진단비")의 급부가 같으면 이름을 한 칸에 줄만 바꿔 적고, 다르면 행을 따로 둔다.
  한 칸에 적은 이름은 고지형마다 특약 하나로 나누고 세부보장의 적용범위에 고지형을 적는다. 배치 나누기와 적재가 읽을단계(reader_rows.for_stages)로 한쪽만
  고른다. "(간편)" 짝이 없는 특약(운전자, 법률비용)은 두 고지형이 함께 쓰므로 적용범위를 비운다.
- 이름 끝의 "(갱신형포함)"은 비갱신형 특약과 갱신형 특약을 한 번에 적은 표시다. 사업방법서는 "가나진단비(간편)"과 "가나진단비(간편,갱신형)"으로 따로 적는다.
  이름은 원문 그대로 두고 특약명들에 두 이름을 적는다(DB손해보험의 "(비갱신형/갱신형)"과 같은 방식).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from . import tables as T
from .reader_rows import NO_ROW, RATIO, CoverView, PieceView, _num, _squash, _word, is_renewal, target_key

SIMPLE, PLAIN = "간편고지형", "일반고지형"            # 사업방법서의 보험종목 세목이 쓰는 이름

_SIMPLE = re.compile(r"\((?:[^()]*,)?간편(?:,[^()]*)?\)")      # "(간편)", "(간편,갱신형)", "(간편,1회한)"
_WITH_RENEWAL = "(갱신형포함)"
_OTHER_STEM = "나눔의행복("                       # 사망 특약과 한 칸에 적히지만 앞부분이 다른 특약
_STEM = 4                                    # 한 칸의 이름들은 앞부분이 같다. 이만큼 같으면 새 이름의 시작으로 본다
_OWN_SUM = re.compile(r"가입금액|만원|지급률")        # 지급금액 칸에 금액이나 비율이 적혀 있는가
_GRADE = re.compile(r"\n(?=\d+(?:[~∼-]\d+)?급\s*:)")
_STEP = re.compile(r"(?<=금액|한도) ?\n(?=\d+일\s*[이~]|비급여\()")
_SUM_LABEL = re.compile(r"\s*보험가입금액\s*\n+\s*(\d[\d,]*만원\s*:)")
_BULLET = re.compile(r"^•\s*")
_ENDED = ("경우", ")", ".", "지급", "함")


@dataclass
class _Row:
    page: int
    top: bool                   # 쪽의 첫 표에서 머리행 바로 다음 행인가
    label: str
    segment: str
    rider: str                  # 맨 왼쪽 이름 칸의 글
    cover: str                  # 들여 적은 세부보장 이름 칸의 글
    kind: str                   # 지급사유 칸이 이름과 지급사유로 갈린 행의 이름("1종")
    reason: str
    amount: str
    titled: bool                # 지급사유 칸이 따로 없다(이름 칸이 표 너비를 다 차지한 행)
    inner: bool                 # 지급사유가 지급사유 칸의 왼쪽 끝이 아니라 안쪽 칸에 있다
    amounts: bool               # 지급사유 칸이 위 행과 병합되고 지급금액 칸만 따로 있는 행


@dataclass
class _Part:
    """세부보장 지급사유의 한 토막. amount가 None이면 글이고, 아니면 조건과 그 금액이다."""
    reason: list[str]
    amount: list[str] | None = None


@dataclass
class _Cover:
    name: list[str]
    page: int
    by: str                     # 이름이 온 곳: ""(이름 없음), "cover"(들여 적은 이름 칸), "kind"(지급사유 칸 안의 이름)
    parts: list[_Part] = field(default_factory=list)
    amount: list[str] = field(default_factory=list)
    boxed: bool = False         # 조건 행이 지급사유 칸의 안쪽 칸에 있다

    def last_reason(self) -> str:
        return self.parts[-1].reason[-1] if self.parts and self.parts[-1].reason else ""


@dataclass
class _Open:
    name: list[str]
    label: str
    segment: str
    covers: list[_Cover] = field(default_factory=list)
    noted: list[_Cover] = field(default_factory=list)      # 마지막 풀이가 붙은 세부보장들
    remark: bool = False                                    # 바로 앞 행이 풀이였는가
    before: int = 0                                         # 여러 세부보장에 걸린 마지막 풀이가 덮은 세부보장 수
    page: int = 0
    last_page: int = 0


def _text(cells: Sequence[str | None]) -> tuple[int, str]:
    return next(((i, c) for i, c in enumerate(cells) if c is not None and c.strip()), (-1, ""))


def _rows(tables: Iterable[T.PageTable], layout: T.Layout) -> list[_Row]:
    """표의 행을 역할별로 읽는다. 머리행과 글자가 없는 행은 뺀다."""
    out: list[_Row] = []
    for table in tables:
        found = table.head or T._columns(table.rows, layout)
        if found is None:
            continue
        count, reason, amount = found
        for i, cells in enumerate(table.rows[count:]):
            row = list(cells) + [None] * (amount + 1 - len(cells))
            names, middle, last = row[:reason], row[reason:amount], T._first(row[amount:])
            rider = names[0] or ""
            filled = [(k, c) for k, c in enumerate(middle) if c is not None and c.strip()]
            kind = "".join(filled[0][1].split()) if len(filled) > 1 else ""
            where, text = filled[-1] if filled else (0, "")
            if not any((c or "").strip() for c in row):
                continue
            out.append(_Row(
                page=table.page, top=i == 0, label=table.label, segment=table.segment,
                rider=rider if rider.strip() else "", cover=_text(names[1:])[1], kind=kind,
                reason=text, amount=last or "",
                titled=all(c is None for c in middle), inner=where > 0 and not kind,
                amounts=all(c is None for c in middle) and bool((last or "").strip())))
    return out


# ---------------------------------------------------------------------------
# 한 칸에 적힌 이름들
# ---------------------------------------------------------------------------

def split_stacked(cell: str) -> list[str]:
    """이름 칸 하나에 적힌 특약 이름들.

    이름들은 줄만 바꾸거나("가나진단비(간편)" 다음 줄에 "가나진단비"), 쉼표로 잇거나, 둘을 섞어 적는다. 이름 하나가 칸 너비 때문에 여러 줄로 갈리기도
    하므로, 줄이 바뀐 자리와 쉼표 뒤의 글이 첫 이름과 같은 글자로 시작할 때 새 이름으로 본다. 괄호 밖의 쉼표 뒤에 빈칸이나 줄 바꿈이 있으면
    앞부분이 달라도 새 이름이다. 빈칸 없이 이어지는 쉼표("종합병원1인실,2-3인실입원비")는 이름의 일부다.
    """
    stem = T.squash(cell)[:_STEM]
    out: list[str] = []
    depth, start = 0, 0
    for i, ch in enumerate(cell):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch in ",\n" and cell[start:i].strip():
            rest = T.squash(cell[i + 1:])
            same = len(stem) == _STEM and rest.startswith(stem)
            gap = cell[i + 1:i + 2].isspace()
            # 괄호가 하나 덜 닫힌 이름 뒤에서도 쉼표와 줄 바꿈이 함께 있으면 새 이름이다(3N5 더간편 85쪽)
            if ch == "," and rest and ((depth <= 0 and (gap or same)) or (depth == 1 and gap and same)):
                pass
            elif ch == "\n" and depth <= 0 and (same or rest.startswith(_OTHER_STEM)):
                pass
            else:
                continue
            out.append(cell[start:i])
            start, depth = i + 1, 0
    out.append(cell[start:])
    names = [T.join_name(name) for name in out]
    return [n for n in names if n]


def with_renewal(name: str) -> tuple[str, ...]:
    """이름 하나가 가리키는 특약 이름들. "가나진단비(간편)(갱신형포함)" → "가나진단비(간편)", "가나진단비(간편,갱신형)". 표시가 없으면 그 이름 하나다."""
    if _WITH_RENEWAL not in name:
        return (name,)
    base = name.replace(_WITH_RENEWAL, "")
    return base, base[:-1] + ",갱신형)" if base.endswith("(간편)") else base + "(갱신형)"


def _by_form(names: Sequence[str]) -> list[tuple[str, list[str]]]:
    """이름들을 고지형으로 나눈다. 간편고지형 이름이 하나도 없으면 나누지 않는다(적용범위 "")."""
    simple = [n for n in names if _SIMPLE.search(n)]
    if not simple:
        return [("", list(names))]
    plain = [n for n in names if n not in simple]
    groups = [(SIMPLE, simple)] + ([(PLAIN, plain)] if plain else [])
    return groups if names[0] in simple else groups[::-1]


def form_key(name: str) -> str:
    """고지형 표시를 뗀 이름. "가나수술비(간편,갱신형)"과 "가나수술비(갱신형)"이 같은 값이 된다."""
    return re.sub(r",간편(?=[,)])", "", T.squash(name).replace("(간편)", "").replace("(간편,", "("))


# ---------------------------------------------------------------------------
# 행 → 특약
# ---------------------------------------------------------------------------

def _ended(text: str) -> bool:
    """지급사유가 문장으로 끝났는가. 괄호나 따옴표가 열린 채 끝났으면 문장 가운데서 쪽이 바뀐 것이다."""
    return text.rstrip().endswith(_ENDED) and T._unclosed(text) <= 0 and text.count("“") <= text.count("”")


def _continues(current: _Open | None, row: _Row) -> bool:
    """쪽의 첫 행이 앞 쪽 마지막 행의 뒷부분인가.

    행마다 지급금액 칸이 따로 있는 표라 잘린 행의 뒷부분은 대개 지급금액이 비어 있다. 지급금액이 있어도 지급사유가 없거나(지급금액 글의 뒷부분), 이름이
    없고 앞 행의 지급사유가 문장으로 끝나지 않았거나 이 행이 번호 매김("2. …")으로 시작하면 뒷부분이다.
    """
    if current is None or not row.top or row.page == current.last_page or row.label != current.label or not current.covers:
        return False
    named = row.rider or row.cover or row.kind
    prev = current.covers[-1]
    said = "" if current.remark else prev.last_reason()
    if row.titled and not row.amounts:
        return not row.rider and not row.cover.strip().startswith("※")
    if not row.reason.strip():
        return True
    if named and (T._unopened(row.rider or row.cover) or T._unclosed("".join((prev.name or current.name)[-1:])) > 0
                  or T._unclosed("".join(current.name)) > 0 and not row.cover):
        return True
    if not row.amount.strip():
        return not named or not _ended(said) or row.reason.lstrip().startswith("※")
    if named:
        return False
    return not _ended(said) or bool(re.match(r"\(|\d+[.)]\s", row.reason.lstrip()))


def _join(current: _Open, row: _Row) -> None:
    """앞 쪽 마지막 행의 뒷부분을 이름, 지급사유, 지급금액에 잇는다. 풀이가 쪽을 넘었으면 그 풀이가 붙은 세부보장 모두에 잇는다."""
    last = current.covers[-1]
    if row.rider:
        current.name.append(row.rider)
    if row.cover and not row.titled:
        last.name.append(row.cover)
    if row.kind:
        last.name.append(row.kind)
    text = row.cover if row.titled and not row.amounts else row.reason
    if text.lstrip().startswith("※") and not current.remark:
        _note(current, text, not last.by)
    elif text.strip():
        for cover in (current.noted if current.remark else [last]):
            cover.parts[-1].reason.append(text)
    if row.amount.strip():
        part = last.parts[-1] if last.parts else None
        (part.amount if part is not None and part.amount is not None else last.amount).append(row.amount)


def _note(current: _Open, text: str, whole: bool) -> None:
    """풀이 행을 세부보장에 붙인다. whole이면 앞의 여러 세부보장에 걸린 풀이로, 앞서 그런 풀이가 붙은 다음에 나온 세부보장들(없으면 앞 풀이와 같은 세부보장들)에
    붙인다. 아니면 마지막 세부보장에만 붙인다."""
    if whole:
        fresh = [c for c in current.covers[current.before:] if c.by or not current.covers[-1].by]     # 함께 걸리는 첫 행은 뺀다
        targets = fresh or current.noted or current.covers[-1:]
        current.before = len(current.covers)
    else:
        targets = current.covers[-1:]
    for cover in targets:
        cover.parts.append(_Part([text]))
    current.noted, current.remark = list(targets), True


def _is_condition(current: _Open, row: _Row) -> bool:
    """이름 없는 행이 앞 세부보장의 조건 행인가. 안쪽 칸에 들여 적었거나, 앞 행이 조건 표시("•")로 시작하지 않는데 이 행이 "•"로 시작하거나, 앞 행의
    지급금액에 금액이 없다("입원 1일당", "아래 금액 지급")."""
    lead = current.covers[-1]
    if row.inner:
        return True
    if lead.boxed:                                      # 안쪽 칸의 조건이 끝나고 다음 지급사유가 시작했다
        return False
    bullet = "•"
    if row.reason.lstrip().startswith(bullet):
        return not lead.parts[0].reason[0].lstrip().startswith(bullet)
    return not _OWN_SUM.search("".join(lead.amount))


def _add(current: _Open, row: _Row) -> None:
    """특약의 행 하나를 세부보장, 조건, 풀이 가운데 하나로 더한다."""
    name, by = (row.cover, "cover") if row.cover else (row.kind, "kind") if row.kind else ("", "")
    if not name and current.covers:
        last = current.covers[-1]
        if row.amounts:                                 # 지급사유는 위 행과 병합되고 금액만 따로 적은 행
            last.amount += ["", row.amount]
            return
        if not row.amount.strip():
            _note(current, row.reason, last.by == "" or (last.by == "kind" and not row.inner))
            return
        if _is_condition(current, row):
            last.parts.append(_Part([row.reason], [row.amount]))
            last.boxed = last.boxed or row.inner
            current.remark = False
            return
    current.covers.append(_Cover([name] if name else [], row.page, by, [_Part([row.reason])], [row.amount]))
    current.remark = False


def _paragraphs(cells: Sequence[str]) -> str:
    """tables.join_text와 같되 부상등급별 금액 줄("2급 : …")도 새 문단으로 둔다."""
    return T.join_text(_GRADE.sub("\n\n", "\n".join(cells)))


def _amount(cells: Sequence[str]) -> str:
    """지급금액 글. 줄마다 다른 기간이나 항목의 금액을 적은 칸("22일 ~ 28일 : …", "비급여(…) …")은 줄마다 새 문단으로 둔다. 가입금액마다 금액이 다른
    칸은 "보험가입금액 4,000만원 : …"을 한 문단으로 둔다(줄이 "보험가입금액" 뒤에서 바뀌어 있다)."""
    text = _STEP.sub("\n\n", "\n".join(cells))
    text = _SUM_LABEL.sub(r"\n\n보험가입금액 \1", text)
    text = re.sub(r"(제\s*\d+호,)\s*\n+(?=제\s*\d+호)", r"\1 ", text)
    return T.join_text(re.sub(r"(?<=1일당)\n(?=보험가입금액)", " ", text)).strip()


def _condition(part: _Part) -> str:
    """조건 행을 "· 조건: 금액" 줄로 적는다. 조건 칸에 "※" 풀이가 이어지면 다음 줄에 둔다."""
    lines = _paragraphs(part.reason).split("\n")
    at = next((i for i, line in enumerate(lines) if i and line.startswith("※")), len(lines))
    head = _BULLET.sub("", " ".join(lines[:at]))
    amount = _BULLET.sub("", _amount(part.amount or []).replace("\n", " "))
    return "\n".join([f"· {head}: {amount}", *lines[at:]])


def _render(cover: _Cover) -> tuple[str, str]:
    said = [_condition(p) if p.amount is not None else _paragraphs(p.reason) for p in cover.parts]
    return "\n".join(s for s in said if s), _amount(cover.amount)


def _close(current: _Open, layout: T.Layout) -> list[T.Rider]:
    """모은 행으로 특약을 만든다. 고지형 둘을 함께 적은 특약은 둘로 나눈다."""
    covers = current.covers
    if not covers:
        return []
    named = next((i for i, c in enumerate(covers) if c.by), None)
    # 이름이 있는 세부보장이 뒤따르는 첫 행은 세부보장이 아니라 그 행들에 함께 걸리는 글이다
    lead = covers[:named] if named else []
    before = [_render(c) for c in lead]
    out = []
    for form, titles in _by_form(split_stacked("\n".join(current.name))):
        parts = tuple(n for title in titles for n in with_renewal(title))
        parts = parts if len(parts) > 1 else ()
        title = ", ".join(titles)
        plain = T.plain_name(parts) if parts else title
        rows = []
        for cover in covers[len(lead):]:
            reason, amount = _render(cover)
            name = plain
            if cover.by == "kind":
                name = "".join(cover.name)
            elif cover.by:
                names = split_stacked("\n".join(cover.name))
                mine = next((g for f, g in _by_form(names) if f == form), names)
                name = T.plain_name([n for m in mine for n in with_renewal(m)])
            rows.append(T.Cover(name, "\n".join([*(r for r, _ in before if r), reason]).strip(),
                                "\n".join([*(a for _, a in before if a), amount]).strip(), cover.page, form))
        main = T.squash(current.label) == T.squash(layout.main_label)
        out.append(T.Rider(title, tuple(rows), current.page, current.last_page, current.label, "", current.segment, main, parts))
    return out


def riders(tables: Iterable[T.PageTable], layout: T.Layout) -> list[T.Rider]:
    """쪽 순서로 읽은 표들을 특약으로 묶는다."""
    out: list[T.Rider] = []
    current: _Open | None = None
    for row in _rows(tables, layout):
        if _continues(current, row):
            _join(current, row)
        elif current is not None and (row.cover if row.titled and not row.rider else row.rider if row.titled else "").lstrip().startswith("※"):
            _note(current, row.rider or row.cover, True)            # 이름 칸부터 걸친 풀이
        else:
            if row.rider or current is None or row.label != current.label:
                if current is not None:
                    out += _close(current, layout)
                current = _Open([row.rider], row.label, row.segment, page=row.page)
            if not row.titled or row.amounts:
                _add(current, row)
        current.last_page = row.page
    if current is not None:
        out += _close(current, layout)
    return shared_forms(out)


def shared_forms(found: Sequence[T.Rider]) -> list[T.Rider]:
    """간편고지형 이름과 짝이 되는 특약의 적용범위에 일반고지형을 적는다. 짝이 없는 특약은 두 고지형이 함께 쓰므로 비워 둔다."""
    keys = {form_key(name) for r in found if r.covers[0].only == SIMPLE for name in (r.parts or (r.title,))}
    out = []
    for r in found:
        if not r.covers[0].only and keys & {form_key(name) for name in (r.parts or (r.title,))}:
            r = replace(r, covers=tuple(replace(c, only=PLAIN) for c in r.covers))
        out.append(r)
    return out


# ---------------------------------------------------------------------------
# 급부 표 밖의 면책과 감액 표
# ---------------------------------------------------------------------------
# 한아름종합: "나-2. 보험금 지급제한 사항" 1)의 보장명과 보장개시일 표(122~126쪽)와 2)~4)의 문장(127쪽).
# 3N5 더간편: 앞쪽 문답의 암보장 표(2~11쪽). 지급 비율, 면책기간("90일"이나 "X"), 1년 미만 50% 감액("O"나 "X") 칸이 있다.

START = "보장개시일"
_FROM = r"(?:보험)?계약일(?:로)?부터(?:그날을포함하여)?"
_SAYS_DAYS = _FROM + r"(?:계약일부터그날을포함하여)?(\d+)(일|개월|년)이지난날의다음날"      # 3N5 116쪽은 "계약일부터 그 날을 포함하여"를 두 번 적었다
_TABLE_DAYS = re.compile(rf"^(?:{_SAYS_DAYS}|(\d+)(일|개월|년)|(계약일|X))$")
_SENTENCE = re.compile(rf"^\d+\)(?:\(독립특별약관\))?(.{{4,80}}?)(?:특별약관)?의{START}은{_SAYS_DAYS}")
_SPLIT = re.compile(r"\(독립특별약관\)|\(갱신형포함\)|특별약관|,(?=\(독립특별약관\))|,$")
_NAMED = 6                                   # 이보다 짧은 세부보장 이름("1종", "치핵")은 표에서 찾지 않는다


def _key(name: str) -> str:
    """표의 이름과 비교할 열쇠. 원문이 괄호 하나를 빠뜨린 곳이 있어(3N5 7쪽, 한아름종합 126쪽) 괄호를 떼고, 급부 표만 붙인 "특별약관"도 뗀다."""
    return re.sub(r"[()]", "", re.sub(r"특별약관$", "", _squash(name)))


@dataclass(frozen=True)
class GuideRow:
    """표의 한 행. names와 covers는 특약과 세부보장 이름의 열쇠(_key), items는 이름이 아닌 구분 칸("비급여(…) 다빈치로봇수술")의 글이다."""
    page: int
    names: tuple[str, ...]
    covers: tuple[str, ...]
    items: tuple[str, ...]
    target: str                     # 대상 암 칸
    days: int                       # 면책 날수. 계약일부터 보장하면 0
    cut: bool | None = None         # 1년 미만 50% 감액. 그 칸이 없는 표는 None
    percent: tuple[float, ...] = ()  # 보험가입금액 대비 지급금액


def split_names(cell: str, riders: Iterable[str], covers: Iterable[str]) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
    """이름 칸의 글을 특약 이름과 세부보장 이름들(열쇠)로 나눈다. 칸은 이름을 줄만 바꿔 이어 적는다. 앞에서부터 아는 이름 가운데 가장 긴 것을 잘라 내고, 모르는
    글이 조금이라도 남으면 None이다(이름의 일부만 맞는 다른 특약의 날수를 붙이지 않는다)."""
    kinds = {**{k: 1 for k in covers}, **{k: 0 for k in riders}}
    order = sorted(kinds, key=len, reverse=True)
    found: tuple[list[str], list[str]] = ([], [])
    for part in _SPLIT.split(_squash(cell)):
        rest = _key(part).lstrip("-,")
        while rest:
            name = next((k for k in order if rest.startswith(k)), None)
            if name is None:
                return None
            found[kinds[name]].append(name)
            rest = rest[len(name):].lstrip("-,")
    return (tuple(found[0]), tuple(found[1])) if found[0] or found[1] else None


def guide_rows(found: Sequence[tuple[int, Sequence[Sequence[str | None]]]], pages: Mapping[int, str], riders: Iterable[str],
               covers: Iterable[str]) -> tuple[list[GuideRow], list[str]]:
    """(쪽, 표의 행들)에서 읽은 표의 행과, 이름을 알아보지 못해 쓰지 않은 이름 칸들. riders와 covers는 추출 단위의 이름들이다.

    칸이 위 행과 병합되어 있으면(None) 같은 이름 칸 안에서 위 행의 값을 쓴다. 한아름종합 127쪽의 문장도 이름 하나짜리 행으로 읽는다."""
    riders = {_key(n) for n in riders}
    covers = {_key(n) for n in covers} - riders
    covers = {k for k in covers if len(k) >= _NAMED}
    out: list[GuideRow] = []
    lost: list[str] = []
    for page, rows in found:
        heads = [_squash(c) for c in rows[0]]
        at = next(i for i, h in enumerate(heads) if h == START or h.endswith("면책기간"))
        pay = next((i for i, h in enumerate(heads) if h.endswith("지급금액")), at)
        above: list[str] = []
        names: tuple[tuple[str, ...], tuple[str, ...]] | None = None
        for row in rows[1:]:
            fresh = row[0] is not None
            cells = [_squash(c) if c is not None or fresh or not above else above[i] for i, c in enumerate(row)]
            above = cells
            if fresh:
                names = split_names(row[0] or "", riders, covers)
                if names is None:
                    lost.append(cells[0])
            said = _TABLE_DAYS.match(cells[at])
            if names is None or not said:
                continue
            middle = [c for c in cells[1:pay] if c]
            named, items = list(names[1]), []
            for i, c in enumerate(middle):
                inside = split_names(c, (), covers)
                named += inside[1] if inside else ()
                items += [c] if not inside and i < len(middle) - 1 else []         # 맨 끝은 대상 암 칸이다
            days = 0 if said.group(5) else T._days_of(said.group(1) or said.group(3), said.group(2) or said.group(4))
            out.append(GuideRow(page, names[0], tuple(named), tuple(items), middle[-1] if middle else "", days,
                                {"O": True, "X": False}.get(cells[-1]) if at + 1 < len(cells) else None,
                                tuple(float(x) for x in re.findall(r"(\d+)%", cells[pay])) if pay != at else ()))
    for page, text in pages.items():
        lines = (text or "").split("\n")
        for i, line in enumerate(lines):
            said = _SENTENCE.match(_squash(line + "".join(lines[i + 1:i + 2])))
            if said and _key(said.group(1)) in riders:
                out.append(GuideRow(page, (_key(said.group(1)),), (), (), "", T._days_of(said.group(2), said.group(3))))
    return out, lost


class GuidePage(str):
    """표의 행을 함께 나르는 쪽 글자(with_guides). 글자는 원래 쪽과 같다."""
    rows: tuple[GuideRow, ...] = ()


def _guide_tables(pdf: Path | str | bytes, pages: Mapping[int, str]) -> list[tuple[int, list[list[str | None]]]]:
    """보장명으로 시작하고 보장개시일이나 면책기간 칸이 있는 표들."""
    numbers = [n for n in sorted(pages) if "보장명" in (flat := _squash(pages[n])) and ("보장명보장개시일" in flat or "면책기간50%감액지급" in flat)]
    out = []
    if numbers:
        with T._open(pdf) as doc:
            for number in numbers:
                for table in doc.pages[number - 1].find_tables():
                    rows = table.extract()
                    heads = [_squash(c) for c in rows[0]] if rows else []
                    if len(rows) > 1 and heads[0] == "보장명" and any(h == START or h.endswith("면책기간") for h in heads):
                        out.append((number, rows))
    return out


def with_guides(pdf: Path | str | bytes | None, pages: Mapping[int, str], pieces: Sequence[PieceView], layout: Any) -> dict[int, str]:
    """급부 표 밖의 면책과 감액 표를 읽어 첫 쪽 글자에 붙인 쪽 글자들. with_rules가 꺼내 쓴다. 다른 회사 형식이거나 pdf가 None이면 그대로다.

    pieces는 그 요약서의 추출 단위 전부다(두 고지형의 이름이 한 칸에 함께 있어 한쪽 이름만 알면 칸을 나누지 못한다)."""
    if pdf is None or not getattr(layout, "form_names", False) or not pages:
        return dict(pages)
    riders = [n for p in pieces for n in (p.title, *p.names)]
    rows, _ = guide_rows(_guide_tables(pdf, pages), pages, riders, [c.name for p in pieces for c in p.covers])
    out: dict[int, str] = dict(pages)
    first = min(out)
    page = GuidePage(out[first])
    page.rows = tuple(rows)
    out[first] = page
    return out


# ---------------------------------------------------------------------------
# 기계 검사의 기준
# ---------------------------------------------------------------------------

_CELL_DAYS = re.compile(rf"{START}은[^.※]{{0,40}}?{_SAYS_DAYS}")
_POINTS = f"{START}이후"
# 한 줄에 계약일부터 보장하는 대상이 함께 있다는 말: 대상 암의 단서, 누수사고 단서, 번호로 나눈 치료의 단서
_CELL_MIXED = re.compile(r"계약일부터보장이개시|아닌경우에는계약일로|제\d+호내지제\d+호의보장개시일은계약일로")
_AGED = re.compile(r"15세미만인경우에는계약일")
_CUT = re.compile(r"(?<!\d)(?<!\d,)(\d+)(일|개월|년)(?:미만|만(?=시))(?:시|인경우에는|의경우)[^%]{0,45}?(?<![\d.])(\d+)%")      # "1년만시"는 원문의 오기(3N5 121쪽)
_BUT = re.compile(r"단,?\s*([^\s,]+?)를?\s*제외한\s*세부보장은[^\n]*")            # "단, 통합가나진단비(다라)를 제외한 세부보장은 … 50% 지급"
_SICK = re.compile(r"질병(?:의경우|으로인한경우),?(?:최초)?계약일")
# 같은 사고나 질병으로 여러 번 수술, 진단받아도 한 번만 준다는 말. 지급 횟수의 한도가 아니다. 급여 요실금수술과 하루 한 번 주는 치료의 횟수도 그 줄의 한도가 아니다
_SAME_CAUSE = re.compile(r"(?:같은|동일한|동일부위)\s[^\n]*?1\s*회(?:에\s*한하여|한\s*지급)|요실금수술[^\n]*?연간\s*1\s*회에\s*한하여")
_DAILY = re.compile(r"(?<!\d)1\s*일\s*(?:통원당\s*)?1\s*회(?:에\s*한하(?:여|며)|한)?(?!\s*당)")
_NOT_A_CUT = re.compile(r"사고일부터\s*\d+\s*년\s*이내|\d+\s*일\s*미만\s*치료")      # 수술을 받아야 하는 기간, 피해자의 치료 일수
_LIMIT_SAID = re.compile(r"(?:최초|연간|월간)\d+회|\d+회한|\d+일한도")
_DAY_CAP = re.compile(r"(?<!\d)(\d+)일한도")
_YEAR_DAYS = re.compile(r"연간(\d+)일한(?!도)")                               # 이름의 "(1일1회,연간30일한)"
_EACH_NAMED = re.compile(r"(?:수술|치료)1회당")
_PAY_YEARS = "보험금지급기간"                                              # 진단 뒤 정한 햇수 안에서만 주는 특약
_LINES = re.compile(r"^(?:· |- )[^:\n]*:\s*(.+)$", re.M)                    # 조건이나 구간마다의 금액 줄
_KINDS = re.compile(r"각수술종류에해당하는|수술및시술별|차등지급|시간에따른|진료행위별|세부보장별보험가입금액\(단")
_INDEMNITY = re.compile(r"실손|실제부담한|한도보상")
_STAGED_NAME = re.compile(r"(?<=\d일면책,)(연간\d+회한),\d+년감액지급(?=\))")      # 이름 괄호에 적은 감액 안내
# 원문의 괄호 하나가 틀린 세부보장 이름(3N5 85쪽, 120쪽. PDF 그림으로 확인). 급부ID는 괄호를 떼고 만들어 바른 이름과 같다(권고로 정함, 실무자 미확인)
_ODD_BRACKETS = frozenset({
    "통합암(4대유사암제외,전이암포함)진단비Ⅱ(입술,구강및인두암(간편)",
    "주요순환계질환Ⅰ특정치료비(혈전제거술))(상급종합병원,권역심뇌혈관질환센터)(연간1회한)(간편)",
    "주요순환계질환Ⅰ특정치료비(혈전용해치료))(상급종합병원,권역심뇌혈관질환센터)(연간1회한)(간편)",
    "주요순환계질환Ⅰ특정치료비(중환자실치료))(상급종합병원,권역심뇌혈관질환센터)(연간1회한)(간편)"})
_MINOR = re.compile(r"특정유사암|4대유사암|기타피부암|갑상선암|제자리암|경계성종양")
_QUOTED = re.compile(r"[“\"]([^”“\"\n]+)[”\"]")
_OWN_PAY = re.compile(r"^비급여\(전액본인부담급여포함\)\s*")
_WITHOUT = re.compile(r"\([^()]*제외\)")
_KIND_EACH = re.compile(r"수술1회당수술종류에따라")                              # 종별 수술비(수술1회당)의 지급사유. 세부보장 이름은 "1종"뿐이다
_HURT_FULL = re.compile(r"상해로인한경우보험가입금액(?:의)?100%지급")              # 감액하지 않는 경우(통합근골격계). "감액"이라는 말이 없다
_OR = re.compile(r"\s*또는\s*")
MISSED = "빠진 값"


@dataclass(frozen=True)
class Wait:
    """문서가 정하는 그 세부보장의 면책. days가 None이면 문서에서 정할 수 없다(why가 까닭이다)."""
    days: int | None = 0
    mixed: bool = False             # 계약일부터 보장하는 대상이 함께 있다
    clash: str = ""                 # 급부 표와 표 밖의 표가 어긋난다
    why: str = ""


@dataclass(frozen=True)
class HouseRules:
    """추출 단위 하나의 기준. rows는 표 밖의 표에서 이 특약이나 이 특약의 세부보장 이름이 적힌 행이다."""
    rows: tuple[GuideRow, ...] = ()
    covers: tuple[CoverView, ...] = ()

    # 기계 검사(reader_rows)가 부르는 함수 --------------------------------------------------

    def view(self, cover: CoverView) -> CoverView:
        """기계 검사가 볼 세부보장. 그 줄의 한도가 아닌 횟수, 감액 기간이 아닌 날수, 이 세부보장을 뺀 나머지에만 걸리는 감액을 뗀다. 원문 구절은 원래 글에서 자른다."""
        def tidy(text: str) -> str:
            but = _BUT.search(text)
            if but and _key(but.group(1)) == _key(cover.name.replace("(간편)", "")):
                text = text.replace(but.group(0), "")
            return _NOT_A_CUT.sub("", _DAILY.sub("", _SAME_CAUSE.sub("", text)))
        return replace(cover, reason=tidy(cover.reason), amount=tidy(cover.amount))

    def plain_name(self, name: str) -> str:
        """이름 검사가 볼 이름. 괄호 안에 적은 감액 안내를 뗀다."""
        return _STAGED_NAME.sub(r"\1", name)

    def odd_brackets(self, name: str) -> bool:
        """원문의 괄호가 틀린 것을 PDF 그림으로 확인한 이름인가."""
        return _squash(name) in _ODD_BRACKETS

    def target_in(self, target: str, cover: CoverView) -> bool:
        """쉼표로 이은 두 낱말("가나암, 다라치료")이 모두 지급사유에 따옴표로 적힌 말인가. 비급여 암 특정주요치료비는 세부보장 여덟이 이름이 같고, 대상 암과 치료를
        함께 적어야 서로 갈린다. 두 낱말 사이의 글이 길어 한 낱말로는 적을 수 없다. 치료 이름 앞의 "비급여(전액본인부담급여포함)"은 뺄 수 있다. 대상 암이 둘이면
        지급사유대로 "가나암 또는 다라암"이라고 적는다. 둘 가운데 하나만 적으면 거짓이다."""
        said = {target_key(q) for m in _QUOTED.finditer(cover.reason) for q in (m.group(1), _OWN_PAY.sub("", m.group(1)))}
        parts = re.split(r",\s+", target)
        if len(parts) != 2 or not all(w and w in said for p in parts for w in map(target_key, _OR.split(p))):
            return False
        sick, flat = _word(parts[0]), _word(cover.reason)
        return bool(re.search(rf"(?<!또는){re.escape(sick)}(?!또는)", flat))         # "또는"으로 이은 암 하나를 빠뜨리지 않았는가

    def limit_patterns(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        return []

    def limit_first(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        """"최초 1회에 한하며, …"로 이어지는 한도. 먼저 찾지 않으면 "최초 1회에 한"에서 끊긴다."""
        return [re.compile(rf"{x['앞말']}\s*(?<!\d){x['수']}\s*{x['단위']}에\s*한하며")] if x["앞말"] in ("최초", "연간") else []

    def cut_ratio(self, c: Mapping[str, Any], cover: CoverView) -> bool:
        return False

    @property
    def except_need(self) -> re.Pattern[str]:
        """감액예외의 구절로 볼 문장. 이 회사는 "상해로 인한 경우 보험가입금액 100% 지급"이라고 적는다(두 상품의 통합근골격계질환진단및치료비)."""
        return _HURT_FULL

    def guided(self, cover: CoverView) -> list[GuideRow]:
        """표 밖의 표에서 이 세부보장에 걸리는 행. 세부보장 이름이 적힌 행이 먼저이고, 없으면 세부보장을 나누지 않은 특약의 행이다. 구분 칸(치료 이름)이 있는 행은 그
        글이 지급사유에 있는 것만 고른다. 어느 구분도 지급사유에 없으면 다른 세부보장이 가져가지 않은 행이다("암 진단")."""
        mine = {_key(c.name) for c in self.covers}
        rows = [r for r in self.rows if _key(cover.name) in r.covers] or [r for r in self.rows if not mine & set(r.covers)]

        def said(c: CoverView, r: GuideRow) -> bool:
            return any(_word(item) in _word(c.reason) for item in r.items)
        if any(r.items for r in rows):
            rows = [r for r in rows if said(cover, r)] or [r for r in rows if not any(said(c, r) for c in self.covers)] or rows
        return rows

    def wait(self, cover: CoverView) -> Wait:
        """급부 표의 셀과 표 밖의 표로 정한 면책.

        - 지급사유가 "보장개시일 이후"를 가리키면 셀의 풀이에 적힌 날수, 없으면 표의 날수다. 둘 다 없으면 정할 수 없다(약관이 없다).
        - 가리키지 않으면 계약일부터 보장한다. 풀이가 표 전체에 걸려 붙은 특정유사암 줄이 그렇다. 표가 그 세부보장을 면책으로 정한 곳(3N5 118쪽,
          122쪽)만 표의 날수를 쓰고, 풀이에 날수가 있는데 표에 이 세부보장이 없으면 정할 수 없다.
        - 대상마다 날수가 다른 표는 지급사유의 대상으로 고르고, 두 대상을 함께 보장하는 줄은 면책이 걸리는 쪽의 날수와 mixed다."""
        reason = _squash(cover.reason)
        cell = {T._days_of(n, unit) for n, unit in _CELL_DAYS.findall(reason)}
        rows = self.guided(cover)
        table = {r.days for r in rows}
        mixed = bool(_CELL_MIXED.search(reason)) or self._listed(cover)
        if len(table) > 1:
            body = _squash(_WITHOUT.sub("", "\n".join(x for x in cover.reason.split("\n") if not x.lstrip().startswith("※"))))
            minor, major = bool(_MINOR.search(body)), bool(re.search(r"[“\"]암[”\"]", body)) or "유사암포함)" in body
            if minor and not major or major and not minor:
                table = {r.days for r in rows if r.target.startswith("암") == major} or table
            mixed = mixed or len(table) > 1
        if len({d for d in table if d}) > 1:
            # 대상으로 가리지 못한 채 0이 아닌 날수가 둘 이상이면 큰 쪽을 고르지 않는다(틀린 날수가 표시 없이 통과하지 않게)
            return Wait(None, why="표 밖의 표에 이 세부보장의 면책 날수가 둘 이상이고 대상으로 가릴 수 없음")
        listed = max(table, default=None)
        if len(cell) > 1:
            return Wait(None, why="셀에 날수가 둘 이상임")
        if _POINTS not in reason:
            if cell and listed is None:
                return Wait(None, why="풀이에는 날수가 있는데 지급사유가 보장개시일을 가리키지 않고 표에도 이 세부보장이 없음")
            return Wait(listed or 0, mixed and bool(listed))
        if not cell and listed is None:
            return Wait(None, why="지급사유가 보장개시일을 가리키는데 셀과 표에 이 특약의 날수가 없음")
        days = next(iter(cell)) if cell else listed
        clash = f"급부 표는 {days}일, 표 밖의 표는 {listed}일" if listed is not None and listed != days else ""
        return Wait(days, mixed and bool(days), clash)

    @staticmethod
    def _listed(cover: CoverView) -> bool:
        """"▷"로 늘어놓은 보험사고 가운데 보장개시일을 가리키는 것과 가리키지 않는 것이 함께 있는가(납입면제지원 특약)."""
        items = [_squash(x) for x in cover.reason.split("\n") if x.startswith("▷")]
        return len({_POINTS in x for x in items}) > 1

    def cuts(self, cover: CoverView) -> list[tuple[int, str, float]]:
        """셀에 적힌 감액의 (기간, 단위, 비율 %). 금액 조건("7만원 미만")이나 치료 일수는 넣지 않는다. cover는 view를 거친 것이다."""
        return [(int(n), unit, float(p)) for n, unit, p in _CUT.findall(_squash(cover.reason) + "\n" + _squash(cover.amount))]

    def check(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        self._check_wait(cover, v, unknown, problems, marks)
        self._check_cut(cover, v, unknown, problems, marks)
        self._check_paid(cover, v, unknown, marks)
        self._check_limit(cover, v, unknown, marks)

    def _check_wait(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        if "면책일수" in unknown:
            return
        days, name, notices, found = v.get("면책일수", 0), _word(v.get("보장개시일", "")), v.get("주의") or [], self.wait(cover)
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if found.days is None:
            (problems if days else marks).append(f"숫자없음: 면책일수 {days} ({found.why})" if days else f"{found.why}, 면책일수가 0")
        elif days and days != found.days:
            problems.append(f"숫자없음: 면책일수 {days} (문서의 이 세부보장은 " + (f"{found.days}일)" if found.days else "계약일부터 보장함)"))
        elif not days and found.days:
            marks.append(f"문서가 정한 이 세부보장의 면책이 있는데 면책일수가 0 ({found.days}일)")
        if found.clash:
            marks.append(f"한 문서의 두 표가 다름: {found.clash}")
        if "보장개시일" not in unknown:
            if name and name != START:
                problems.append("낱말없음: 보장개시일")
            elif bool(name) != bool(days):
                marks.append("면책일수와 보장개시일 가운데 하나만 있음")
        if "주의" in unknown or found.days is None:
            return
        if days and found.mixed != ("면책예외" in notices):
            marks.append(f"{MISSED}: 계약일부터 보장하는 대상이 함께 있는데 주의에 면책예외가 없음" if found.mixed
                         else "주의에 면책예외가 있는데 계약일부터 보장하는 대상이 없음")
        if bool(_AGED.search(_squash(cover.reason))) != ("나이별보장개시일" in notices):
            marks.append("나이에 따라 보장개시일이 다르다는 말과 주의의 나이별보장개시일이 맞지 않음")

    def _check_cut(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        if "감액" in unknown:
            return
        said, mine = self.cuts(cover), v.get("감액") or []
        periods, own = {(n, unit) for n, unit, _ in said}, {(c["기간"], c["단위"]) for c in mine}
        if own - periods:
            problems.append("숫자없음: 감액 기간이 셀의 감액 문장에 없음")
        elif periods - own:
            marks.append(f"{MISSED}: 셀에 적힌 감액 기간 가운데 감액에 없는 것이 있음")
        if any((c["기간"], c["단위"]) in periods and float(c["값"]) not in {p for n, unit, p in said if (n, unit) == (c["기간"], c["단위"])} for c in mine):
            marks.append("감액 비율이 셀의 그 기간 비율과 다름")
        listed = {r.cut for r in self.guided(cover)} - {None}
        if len(listed) == 1 and listed != {bool(said)}:
            marks.append("한 문서의 두 표가 다름: 급부 표에는 감액이 " + ("있고" if said else "없고") + " 표 밖의 표에는 " + ("없음" if said else "있음"))
        if mine and v.get("꼴") == NO_ROW and any(c["값기준"] != "보험금" for c in mine):
            marks.append("행없음의 감액은 받을 금액에 대한 비율(보험금)로 적어야 함")
        if v.get("꼴") == RATIO and _num(v.get("지급률")) and any(p >= v["지급률"] for _, _, p in said):
            marks.append("감액 문장의 비율이 지급률보다 작지 않아 줄어드는 금액을 정할 수 없음")
        if mine and "감액대상" not in unknown and bool(_SICK.search(_squash(cover.reason))) != ("질병" in (v.get("감액대상") or "")):
            marks.append(f"{MISSED}: 감액이 질병일 때만 걸린다는 말과 감액대상이 맞지 않음")
        if mine and "감액예외" not in unknown and _HURT_FULL.search(_squash(cover.reason)) and not any("상해" in (e.get("대상") or "") for e in v.get("감액예외") or []):
            marks.append(f"{MISSED}: 상해면 감액하지 않는다는 말이 있는데 감액예외에 상해가 없음")

    def _check_paid(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        """지급률 하나로 담을 수 없는 줄을 가입금액비율로 적었는가, 담을 수 있는 줄을 행없음으로 적었는가."""
        amount, reason = _squash(cover.amount), _squash(cover.reason)
        tiers = _LINES.findall(cover.reason)
        many = bool(tiers) or "이상인경우" in amount or len(set(re.findall(r"(\d+)%", self._without_cuts(amount)))) > 1 or "\n" in cover.amount.strip() and "수술비주" not in amount \
            and "수술1회당" not in amount and "※" not in amount
        whole = not (many or _KINDS.search(amount) or _INDEMNITY.search(amount) or "체증" in reason + amount)
        shown = {p for r in self.guided(cover) for p in r.percent}
        if v.get("꼴") == RATIO:
            if not whole:
                marks.append("조건, 구간, 종류마다 금액이 다르거나 실제 손해를 보상하는 급부를 지급률 하나로 적음")
            elif "가입금액" not in amount and v.get("지급률") not in shown and "지급률" not in unknown:
                marks.append("지급금액 칸에 가입금액이 적혀 있지 않은데 지급률을 적음")
            if shown and _num(v.get("지급률")) and "지급률" not in unknown and v["지급률"] not in shown:
                marks.append("지급률이 표 밖의 표에 적힌 비율과 다름")
            if "지급단위" not in unknown and not v.get("지급단위"):
                if _EACH_NAMED.search(_squash(cover.name)):
                    marks.append(f"{MISSED}: 이름에 1회당이 있는데 지급단위가 비어 있음")
                elif _KIND_EACH.search(reason):
                    marks.append(f"{MISSED}: 지급사유에 수술 1회당 준다는 말이 있는데 지급단위가 비어 있음")
                elif any(x["단위"] == "일" for x in v.get("한도") or []):
                    marks.append(f"{MISSED}: 일수 한도가 있는데 지급단위가 비어 있고 모름에도 없음")
        elif v.get("꼴") == NO_ROW and whole and "가입금액" in amount:
            marks.append("지급률 하나로 담을 수 있는 급부를 행없음으로 적음")

    @staticmethod
    def _without_cuts(amount: str) -> str:
        return _CUT.sub("", amount)

    def _check_limit(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        said, name = _squash(cover.reason) + "\n" + _squash(cover.amount), _squash(cover.name)
        if "주의" not in unknown and _PAY_YEARS in said and "그밖" not in (v.get("주의") or []):
            marks.append(f"{MISSED}: 진단 뒤 정한 햇수 안에서만 주는데 주의에 그밖이 없음")
        if "한도" in unknown:
            return
        limits = v.get("한도") or []
        tables = v.get("행없음사유") in ("가입금액구간별금액표", "항목별금액표")     # 항목마다 횟수가 다른 줄은 지급금액 칸의 횟수만 본다
        if not limits and _LIMIT_SAID.search(_squash(cover.amount) if tables else said):
            marks.append(f"{MISSED}: 셀에 지급 횟수나 일수의 한도가 있는데 한도가 비어 있음")
        for x in limits:
            leads = {m.group(1) for m in re.finditer(rf"(최초|연간|월간|입원당|통원당)?(?<!\d){x['수']}{x['단위']}(?=한|에한|지급|도|\))", said)}
            if x["앞말"] == "없음" and leads and "" not in {y or "" for y in leads} and leads != {"통원당"}:
                marks.append(f"한도의 앞말이 셀({', '.join(sorted(leads))})과 다름")
        cell = {int(n) for n in _DAY_CAP.findall(said)}
        own = {x["수"] for x in limits if x["단위"] == "일"}
        if cell and own - cell:
            marks.append("일수 한도가 셀에 적힌 일수와 다름")
        yearly = _YEAR_DAYS.search(name)
        if yearly and f"연간{yearly.group(1)}일" not in said:
            marks.append("이름의 연간 일수 한도가 셀에 없음")


def with_rules(pieces: Sequence[PieceView], layout: Any, pages: Mapping[int, str] | None) -> list[PieceView]:
    """추출 단위마다 이 회사의 기준을 붙인다. 표 밖의 표는 with_guides가 쪽 글자에 붙여 둔 것을 쓴다. 다른 회사 형식은 그대로다."""
    if not getattr(layout, "form_names", False):
        return list(pieces)
    rows = [r for page in (pages or {}).values() for r in getattr(page, "rows", ())]
    out = []
    for p in pieces:
        mine, covers = {_key(n) for n in (p.title, *p.names)}, {_key(c.name) for c in p.covers}
        near = tuple(r for r in rows if mine & set(r.names) or not r.names and covers & set(r.covers))
        out.append(replace(p, house=HouseRules(near, p.covers)))
    return out


def pick_names(pieces: Sequence[PieceView], renewal: bool) -> list[PieceView]:
    """비갱신형 특약과 갱신형 특약을 한 칸에 함께 적은 추출 단위에서 종형이 가입하는 쪽의 이름만 남긴다. 세만기 종형(renewal 거짓)은 비갱신형 이름들이다.
    한쪽 이름만 있는 추출 단위("(갱신형)"만 적은 특약)는 그대로다. 세부보장 이름이 뺀 특약의 이름이면 남은 첫 이름으로 바꾼다. 행을 만들기 직전에만 쓴다
    (추출 단위의 지문은 원래 이름으로 맞춘다)."""
    out = []
    for p in pieces:
        kept = tuple(n for n in p.names if is_renewal(n) == renewal)
        if kept and len(kept) < len(p.names):
            gone = {_squash(n) for n in p.names} - {_squash(n) for n in kept}
            p = replace(p, names=kept, covers=tuple(replace(c, name=kept[0]) if _squash(c.name) in gone else c for c in p.covers))
        out.append(p)
    return out
