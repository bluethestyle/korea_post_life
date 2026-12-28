"""롯데손해보험 요약서의 추출 단위에 붙이는 회사 기준: 면책 날수의 근거, 경과기간별 지급 비율, 이 회사 표기의 한도와 지급률.

회사 형식(tables.Layout)의 column_lists가 켜진 회사에서만 붙이고(with_rules), 다른 회사의 추출 단위는 받은 그대로 돌려준다. 붙인 값
(PieceView.house)은 추출 단위의 지문에 들어가지 않는다. 교차 검증(scripts/compare_readers.py)과 적재(scripts/load_reader_product.py)가 함께 쓴다.

이 회사 문서에서 다른 것
- 면책 날수를 내용 셀의 풀이 줄에 적는다. 계약일을 첫날로 세어 정한 날수가 지난 뒤에 보장을 시작한다는 뜻이다. "보장개시일"이라는 낱말이
  없는 셀이 많고, "가암에 대한 보장은"처럼 일부 대상에만 걸기도 한다. 셀에 날수가 없는 특약은 급부 절 다음의 "보험금 지급제한 사항"에 두 단으로 늘어놓은
  특약 목록과 그 아래 보장개시일 문단에 있다(with_start_lists가 PDF에서 단마다 읽는다). 그 목록에도 없는 특약은 앞쪽 문답의 보장 시기 표(10~11쪽)에서
  읽는다(guided_starts). 표가 특약 이름마다 보장이 시작하는 때를 기호로 적고 기호의 뜻을 표 아래에 풀므로, 대상을 나누지 않은 칸의 이름만 받는다.
- 지급사유가 "보장개시일 이후"를 가리키는데 셀에도 목록에도 날수가 없는 특약이 있다. 0으로 적은 값을 표시한다(권고로 정함, 실무자 미확인).
- 감액을 "∎ 가입 후 경과기간 …" 줄 아래의 금액 줄이나 금액표의 경과기간 열로 적는다. 구간이 셋인 특약은 감액 두 칸에 담을 수 없다.
- 앞쪽 문답 표(2~9쪽)에도 특약마다 감액이 있다. 급부 표와 어긋나는 세부보장(_DISPUTED)은 주의에 그밖이 없으면 표시한다.
- 수술은 회당, 다른 치료는 연간 1회인 특약의 세부보장이 지급사유 문장 하나를 함께 쓴다. "수술(매회)" 세부보장은 그 횟수를 빼고 검사한다(view).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from . import benefits as B
from . import tables
from .reader_rows import NO_ROW, RATIO, CoverView, PieceView, _num, _squash, _word

START = "보장개시일"
_FROM_CONTRACT = r"계약(?:\(부활\(효력회복\)\))?일의?첫날로?부터그날을?포함(?:하여|해)(\d+)(일|개월|년)이?지난날의?다음날"
# 셀의 풀이 줄(빈칸을 뗀 글). "(대상에 대한) 보장은 계약일의 …에 시작". 대상이 특약 이름이면 특약 전체에 걸린다
_CELL_START = re.compile(r"^※(?:단,)?(?:(.+?)에대한)?보장(?:개시일)?은" + _FROM_CONTRACT + "에시작")
_LIST_START = re.compile(r"^(?:[가-힣]+에의한)?(?:회사의보장은)?" + _FROM_CONTRACT + "에회사의보장이개시")
_LIST_NAME = re.compile(r"특별약관(\((?:비갱신형/갱신형|갱신형)\))?$")
_LIST_TITLE = re.compile(r"^[□\uf000]?\s*보험금\s*지급제한\s*사항")
# 앞쪽 문답의 보장 시기 표 아래에서 기호(A, B)마다 보장이 시작하는 때를 푸는 줄(빈칸을 뗀 글)
_GUIDE_NOTE = re.compile(r"^(?:주\))?([A-Z]):회사의보장은(?:" + _FROM_CONTRACT + r"|(계약일의?첫날))에시작")
_GUIDE_HEAD = "회사의보장시기"

_PERIOD = re.compile(r"(\d+)\s*(일|개월|년)\s*미만")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_MONEY = re.compile(r"\d[\d,.]*(?:억|천만|백만|만|천|백)?(?:\d+천)?원")      # 금액표 칸 하나의 금액("500만원", "2만5천원")
_TABLE_LINE = re.compile(r"^· ([^:]*): (.*)$")
_NOTE_LINE = re.compile(r"^(?:※|주\s*\d*\))")             # 풀이 줄
_EACH_TIME = re.compile(r"^수술\s*\(매회\)$")
# 세부보장이 함께 쓰는 지급사유 문장의 횟수. 수술(매회) 세부보장에는 걸리지 않는다
_OTHER_LIMITS = re.compile(r"\([^()]*연간\s*1회한[.,]\s*(?:단,\s*)?(수술은\s*(?:수술\s*)?1회당)[^()]*\)")
_EACH_SUM = re.compile(r"각보장의보험가입금액|\d종\)[^:]*보장의보험가입금액")       # 종마다 가입금액이 따로인 1~5종, 1~8종 수술비
_UNIT_SAID = re.compile(r"1일당|수술1회당|1사고당|사고1회당")
_UNIT_WORDS = {"1일당": "1일당", "수술1회당": "1회당", "1사고당": "1사고당", "사고1회당": "1사고당"}
_PAY_YEARS = re.compile(r"진단후최대\d+년간")           # 진단 뒤 정한 햇수 안에서 해마다 주는 특약
_LIMIT_SAID = re.compile(r"\d+회한|\d+일한도|\d+회에한하여")
_TIMES = re.compile(r"장해분류표(?:에서|가|의)\s*(?:정한\s*)?지급률을\s*(?:보험가입금액|아래에\s*정한\s*금액)에\s*곱")
# 급부 표(127, 128쪽)와 앞쪽 문답 표(7쪽)의 감액이 서로 다른 세부보장: {특약 이름: 세부보장 이름}(빈칸을 뗀 글). 문답 표 전체를 급부 표와 대조해
# 찾은 것은 이 하나다. 한 문서 안에서 어긋나므로 자동 확정하지 않는다(권고로 정함, 실무자 미확인)
_DISPUTED = {"뇌혈관·허혈심장질환진단및치료지원비(간편맞춤형Ⅱ)": "종합병원뇌혈관·허혈심장질환치료지원(연간1회한)보장"}


# ---------------------------------------------------------------------------
# 지급제한 절의 특약 목록과 보장개시일 문단
# ---------------------------------------------------------------------------

def listed_starts(columns: Sequence[tuple[int, Sequence[str], Sequence[str]]]) -> list[tuple[str, int, int]]:
    """두 단으로 늘어놓은 특약 목록과 그 아래 보장개시일 문단의 (특약명, 날수, 날수가 적힌 쪽). 이름은 빈칸을 뗀 글이다.

    columns는 지급제한 절의 토막들이다: (쪽, 왼쪽 단의 줄들, 오른쪽 단의 줄들). 문단은 단을 나누지 않으므로 왼쪽에 넣고 오른쪽은 비운다
    (_columns). "∙"로 연 줄부터 다음 "∙" 앞까지가 이름 하나이고, 끝에 "특별약관"이나 "특별약관(갱신형)", "특별약관(비갱신형/갱신형)"이 붙은
    것만 받는다. 이름들은 바로 다음에 나오는 문단의 날수에 걸린다. 문단의 날수를 읽지 못하면 그 이름들은 버린다(다음 문단에 넘기지 않는다).
    """
    out: list[tuple[str, int, int]] = []
    waiting: list[str] = []
    for page, left, right in columns:
        body = _squash("".join(left)) if not right else ""
        if START in body and "∙" not in body:
            found = _LIST_START.search(body.split(START, 1)[1])
            if found:
                days = tables._days_of(found.group(1), found.group(2))
                out += [(name, days, page) for name in waiting]
            waiting = []
            continue
        for lines in (left, right):
            items: list[str] = []
            for line in lines:
                flat = _squash(line)
                if flat.startswith("∙"):
                    items.append(flat[1:])
                elif items and (flat.startswith("(") or not _LIST_NAME.search(items[-1])):      # 이름이 끝난 뒤의 줄(쪽 아래 글)은 잇지 않는다
                    items[-1] += flat
            for item in items:
                end = _LIST_NAME.search(item)
                if end:
                    name, mark = item[:end.start()], end.group(1) or ""
                    waiting += [name, f"{name}(갱신형)"] if "비갱신형" in mark else [name + mark]
    return out


def _columns(pdf: Path | str | bytes, pages: Mapping[int, str]) -> list[tuple[int, list[str], list[str]]]:
    """지급제한 절의 쪽들을 보장개시일 문단(테두리가 있는 상자)과 그 사이의 두 단 목록으로 자른 토막(listed_starts의 columns)."""
    first = next((n for n in sorted(pages) if any(_LIST_TITLE.match(l.strip()) for l in (pages[n] or "").split("\n"))), None)
    if first is None:
        return []
    out: list[tuple[int, list[str], list[str]]] = []
    with tables._open(pdf) as doc:
        for number in range(first, len(doc.pages) + 1):
            if START not in _squash(pages.get(number)):
                break                                       # 절이 끝났다
            page = doc.pages[number - 1]

            def text(box: tuple[float, float, float, float]) -> list[str]:
                return (page.crop(box).extract_text() or "").split("\n") if box[3] - box[1] > 1 else []
            boxes = sorted((t.bbox for t in page.find_tables() if START in _squash(page.crop(t.bbox).extract_text())), key=lambda b: b[1])
            half = (page.bbox[0] + page.bbox[2]) / 2
            # 두 단의 경계는 오른쪽 단 이름들의 "∙" 바로 앞이다. 왼쪽 단의 긴 이름은 쪽의 가운데를 조금 넘는다
            middle = min((c["x0"] for c in page.chars if c["text"] == "∙" and c["x0"] > half - 20), default=half) - 1
            top = page.bbox[1]
            for box in [*boxes, None]:
                bottom = box[1] if box else page.bbox[3]
                out.append((number, text((page.bbox[0], top, middle, bottom)), text((middle, top, page.bbox[2], bottom))))
                if box:
                    out.append((number, text(box), []))
                    top = box[3]
    return out


def guided_starts(found: Sequence[tuple[int, Sequence[Sequence[str | None]]]], pages: Mapping[int, str]) -> list[tuple[str, int, int]]:
    """앞쪽 문답의 보장 시기 표에서 읽은 (특약명, 날수, 표가 있는 쪽). 이름은 빈칸을 뗀 글이다.

    found는 (쪽, 표의 행들)이다. 이름 칸 하나에 "∙"로 연 이름을 여럿 적고, 그 칸에 딸린 행이 보장이 시작하는 때를 기호로 적는다. 이름 전체에
    한 날수가 걸리는 두 형식만 받는다: 기호 하나뿐인 행, 최초계약과 갱신후계약 두 행(최초계약의 기호를 쓰고, 갱신후계약의 기호는 계약일의 첫날이어야
    한다). 대상마다 기호가 다른 칸(일반암과 갑상선암)의 이름은 받지 않고, 그 이름이 다른 칸에도 있으면 그것도 받지 않는다. 기호의 뜻이 두 가지로
    적혀 있으면 아무 이름도 받지 않는다. 쪽을 넘어 이어지는 이름은 앞 토막과 뒤 토막을 모두 버린다.
    """
    meanings: dict[str, set[int]] = {}
    for number, _ in found:
        for m in filter(None, (_GUIDE_NOTE.match(_squash(line)) for line in (pages.get(number) or "").split("\n"))):
            meanings.setdefault(m.group(1), set()).add(0 if m.group(4) else tables._days_of(m.group(2), m.group(3)))
    if any(len(days) > 1 for days in meanings.values()):
        return []
    starts = {letter: days.pop() for letter, days in meanings.items()}
    out: list[tuple[str, int, int]] = []
    barred: set[str] = set()
    last = ""
    for number, rows in found:
        groups: list[tuple[str, list[tuple[str, ...]]]] = []
        for row in rows[1:]:
            cells = tuple(t for t in map(_squash, row[1:]) if t)
            if row[0] is not None:
                groups.append((_squash(row[0]), [cells]))
            elif groups:
                groups[-1][1].append(cells)
        for names, cells in groups:
            head, *items = names.split("∙")
            if head and last:
                barred.add(last)
            letter = cells[0][-1] if cells[0] else ""
            whole = cells == [(letter,)] or len(cells) == 2 and cells[0] == ("최초계약", letter) and len(cells[1]) == 2 \
                and cells[1][0] == "갱신후계약" and starts.get(cells[1][1]) == 0
            if whole and starts.get(letter):
                out += [(name, starts[letter], number) for name in items]
            else:
                barred.update(items)
            last = items[-1] if items else last
    return [x for x in out if x[0] not in barred]


def _guide_tables(pdf: Path | str | bytes, pages: Mapping[int, str]) -> list[tuple[int, list[list[str | None]]]]:
    """앞쪽 문답의 보장 시기 표들(guided_starts의 found). 머리행이 "특별약관"으로 시작하고 "회사의 보장 시기"가 있는 표다."""
    numbers = [n for n in sorted(pages) if _GUIDE_HEAD in _squash(pages[n])]
    if not numbers:
        return []
    out = []
    with tables._open(pdf) as doc:
        for number in numbers:
            for t in doc.pages[number - 1].find_tables():
                rows = t.extract()
                if rows and _squash(rows[0][0]) == "특별약관" and _squash(rows[0][-1]).startswith(_GUIDE_HEAD):
                    out.append((number, rows))
    return out


def with_start_lists(pdf: Path | str | bytes | None, pages: Mapping[int, str], names: Iterable[str], layout: Any) -> dict[int, str]:
    """지급제한 절의 목록에서 읽은 특약별 면책 날수를 붙인 쪽 글자(Layout.column_lists. 다른 형식은 그대로다).

    날수가 적힌 쪽의 글자를 tables.NotedPage로 바꾼다(riders). reader_rows.for_layout이 그 날수를 추출 단위에 붙인다(guide_days). names(추출 단위의
    특약명)와 빈칸만 빼고 같은 이름만 받고, 한 이름의 날수가 문단마다 다르면 받지 않는다. 목록에 없는 이름만 앞쪽 문답의 보장 시기 표에서 읽는다
    (guided_starts). pdf가 None이면 읽지 않는다.
    """
    if pdf is None or not getattr(layout, "column_lists", False):
        return dict(pages)
    known = {_squash(n) for n in names}
    listed = listed_starts(_columns(pdf, pages))
    found = [x for x in listed if x[0] in known]
    found += [x for x in guided_starts(_guide_tables(pdf, pages), pages) if x[0] in known - {n for n, _, _ in listed}]
    days = {name: {d for n, d, _ in found if n == name} for name, _, _ in found}
    out = dict(pages)
    for page in {p for _, _, p in found}:
        riders = list(dict.fromkeys((n, d) for n, d, p in found if p == page and len(days[n]) == 1))
        out[page] = tables.NotedPage.of(pages[page], (), riders, [f"{n} {d}일면책" for n, d in riders])
    return out


# ---------------------------------------------------------------------------
# 경과기간별 지급 비율
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Paid:
    """내용 셀에 적힌 경과기간 구간과 줄마다의 지급 비율이나 금액(만원). periods는 감액 구간의 끝("1년 미만" → (1, "년"))을 적힌 차례로 담는다.
    rows는 (이름, 구간마다의 값들. 마지막이 감액이 끝난 뒤의 값)이다. 구간의 수와 값의 수가 다른 줄은 담지 않는다."""
    periods: tuple[tuple[int, str], ...] = ()
    rows: tuple[tuple[str, tuple[float, ...]], ...] = ()
    money: bool = False


def paid_in(reason: str) -> Paid:
    """지급사유 글에서 경과기간 구간과 지급 비율을 읽는다. 세 가지로 적는다.

    - "∎ 가입 후 경과기간 1년 미만 …" 줄과 그 아래의 "⦁ 지급금액 : 보험가입금액의 N%" 줄
    - "∎" 줄 아래의 금액표("· 가암: 보험가입금액의 N%")
    - 경과기간이 열인 금액표("· 구분: 1년미만 1년이상" 다음의 "· 지급금액: 보험가입금액의 N% 보험가입금액의 M%"). 갱신후계약 열은 뺀다
    그 밖의 줄("※", "주)" 풀이 따위)은 보지 않는다. 구간이 표마다 다르면(함께 쓰는 표가 둘 이상) 뒤의 표를 따른다.
    """
    periods: list[tuple[int, str]] = []
    marked: dict[str, list[float]] = {}
    rows: list[tuple[str, tuple[float, ...]]] = []
    under_mark = money = False
    for line in (reason or "").split("\n"):
        flat = line.strip()
        ends = [(int(n), unit) for n, unit in _PERIOD.findall(flat)]
        cell = _TABLE_LINE.match(flat)
        if flat.startswith("∎"):
            under_mark = True
            periods += [p for p in ends[-1:] if p not in periods]
        elif cell and ends and not _PERCENT.search(cell.group(2)) and "원" not in cell.group(2):
            under_mark, periods = False, list(dict.fromkeys(ends))
        elif cell or flat.startswith("⦁"):
            label, text = cell.groups() if cell else ("", flat)
            values = [float(x) for x in _PERCENT.findall(text)]
            if not values and cell and periods:
                values = [B.parse_money(word) or 0.0 for word in text.split() if _MONEY.fullmatch(word)]
                money = money or bool(values)
            if under_mark or not periods:
                marked.setdefault(label, []).extend(values)
            elif len(values) > len(periods):
                rows.append((label, tuple(values[:len(periods) + 1])))
    rows += [(label, tuple(values)) for label, values in marked.items() if len(values) == len(periods) + 1]
    return Paid(tuple(periods), tuple(rows), money)


# ---------------------------------------------------------------------------
# 추출 단위의 기준
# ---------------------------------------------------------------------------

def cell_start(reason: str, title: str) -> tuple[int, bool]:
    """셀의 풀이 줄에 적힌 (면책 날수, 일부 대상에만 걸리는가). 없으면 (0, False). 날수가 둘 이상이면 (-1, False)다."""
    found = [m for m in (_CELL_START.match(_squash(line)) for line in (reason or "").split("\n")) if m]
    days = {tables._days_of(m.group(2), m.group(3)) for m in found}
    if len(days) != 1:
        return (-1, False) if days else (0, False)
    targets = [m.group(1) for m in found]
    return days.pop(), all(t and not _squash(title).startswith(t) for t in targets)


@dataclass(frozen=True)
class LotteRules:
    """추출 단위 하나의 기준."""
    title: str = ""                 # 특약 이름. 풀이 줄의 대상이 특약 전체인지 본다
    listed: int = 0                 # 지급제한 절의 목록(없으면 앞쪽 문답의 보장 시기 표)에 적힌 그 특약의 면책 날수. 없으면 0

    def view(self, cover: CoverView) -> CoverView:
        """기계 검사가 볼 세부보장. 수술(매회) 세부보장에서 다른 치료의 횟수(연간 1회)를 뗀다. 원문 구절은 원래 글에서 자른다."""
        if not _EACH_TIME.match(cover.name):
            return cover
        return replace(cover, reason=_OTHER_LIMITS.sub(r"(\1)", cover.reason))

    def each_time(self, cover: CoverView) -> bool:
        """이름의 "연간1회한"이 그 줄의 한도가 아닌 세부보장인가. "…(치료별연간1회한,수술매회)" 특약의 "수술(매회)"와, 수술과 다른 치료를 금액표
        하나에 적어 세부보장이 나뉘지 않은 같은 이름의 특약이다(항목마다 횟수가 달라 한도를 비운다)."""
        return _EACH_TIME.match(cover.name) is not None or "수술매회" in _squash(cover.name)

    def limit_patterns(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        """1회 입원당 한도의 이 회사 표기. 보장을 시작하는 날수("N일이상")가 한도 앞에 함께 있거나, 입원 앞에 간병인사용 수술이라는 말이 붙는다."""
        if x["앞말"] != "1회입원당":
            return []
        return [re.compile(rf"1회\s*(?:간병인사용\s*수술)?입원당\s*(?:\d+일\s*이상\s*)?(?<![\d.]){x['수']}\s*{x['단위']}\s*한도")]

    def times(self, cover: CoverView) -> str | None:
        """장해분류표의 지급률을 가입금액에 곱해 주는 후유장해의 지급률 구절."""
        return "× 장해지급률" if _TIMES.search(cover.reason) and "장해지급률" in _squash(cover.reason) else None

    def cut_ratio(self, c: Mapping[str, Any], cover: CoverView) -> bool:
        """금액 없는 급부(행없음)의 감액 항목(보험금에 대한 비율)을 금액표로 확인한다. 모든 줄에서 그 구간의 값이 마지막 값의 그 비율이어야 한다."""
        paid = paid_in(cover.reason)
        at = (c.get("기간"), c.get("단위"))
        if c.get("값기준") != "보험금" or at not in paid.periods or not paid.rows:
            return False
        k = paid.periods.index(at)
        return all(row[-1] and abs(row[k] / row[-1] * 100 - float(c["값"])) < 0.01 for _, row in paid.rows)

    def check(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        self._check_wait(cover, v, unknown, problems, marks)
        self._check_paid(cover, v, unknown, marks)
        self._check_missed(cover, v, unknown, marks)

    def _check_wait(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        """면책일수의 근거는 셀의 풀이 줄이고, 셀에 없을 때만 지급제한 절의 목록이나 앞쪽 문답의 보장 시기 표다. 감액 구간의 날수("90일 미만")나 입원 일수는 근거로 받지 않는다."""
        if "면책일수" in unknown:
            return
        days = v.get("면책일수", 0)
        written, partly = cell_start(cover.reason, self.title)
        stated = written or self.listed
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if days and days != stated:
            where = f"문서의 그 특약은 {stated}일" if stated > 0 else "셀의 풀이와 지급제한 절의 목록에 그 특약의 날수가 없음"
            problems.append(f"숫자없음: 면책일수 {days} ({where})")
        if not days and stated:
            marks.append("문서가 이 특약의 보장이 계약일부터 날수가 지난 뒤에 시작한다고 정하는데 면책일수가 0"
                         + (f" ({stated}일)" if stated > 0 else ""))
        elif not days and START in _squash(cover.reason):
            marks.append("지급사유가 보장개시일을 가리키는데 셀의 풀이와 지급제한 절의 목록에 날수가 없고 면책일수가 0")
        if "보장개시일" not in unknown and v.get("보장개시일") and _word(v["보장개시일"]) != START:
            problems.append("낱말없음: 보장개시일")
        if days and "주의" not in unknown and partly != ("면책예외" in (v.get("주의") or [])):
            marks.append("빠진 값: 풀이 줄이 일부 대상의 보장만 늦게 시작한다고 정하는데 주의에 면책예외가 없음" if partly
                         else "주의에 면책예외가 있는데 풀이 줄이 특약 전체의 보장개시일을 정함")

    def _check_paid(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        """감액 구간과 비율이 내용 셀의 구간과 맞는가, 지급률 하나로 담을 수 없는 줄을 가입금액비율로 적지 않았는가."""
        paid = paid_in(cover.reason)
        form, cuts = v.get("꼴"), v.get("감액") or []
        finals = {row[-1] for _, row in paid.rows} if not paid.money else set()
        if form == RATIO and "지급률" not in unknown and _num(v.get("지급률")) and finals - {float(v["지급률"])}:
            marks.append("지급률이 줄마다 다르거나 마지막 구간의 비율과 다름: " + ", ".join(f"{x:g}%" for x in sorted(finals)))
        if form == RATIO and (len({label for label, _ in paid.rows}) > 1 or _EACH_SUM.search(_squash(cover.reason))):
            marks.append("이름이나 종마다 줄이 나뉜 금액표나 종마다 가입금액이 따로인 급부를 지급률 하나로 적음")
        if form == RATIO and len(paid.periods) > 2:
            marks.append(f"감액 구간이 {len(paid.periods)}개라 지급률 하나와 감액 두 칸에 담을 수 없음")
        one = finals == {100.0} and len({label for label, _ in paid.rows}) == 1 or not paid.rows and "\n· " not in cover.reason \
            and re.search("보험가입금액을?지급", _squash(cover.reason))
        if form == NO_ROW and one and len(paid.periods) <= 2 and not _EACH_SUM.search(_squash(cover.reason)):
            marks.append("지급률 하나와 감액 두 칸에 담을 수 있는 급부를 행없음으로 적음")
        if "감액" in unknown or form not in (RATIO, NO_ROW):
            return
        if len(paid.periods) > 2:
            if cuts and form == NO_ROW:
                marks.append(f"감액 구간이 {len(paid.periods)}개라 감액 두 칸에 담을 수 없음")
            return
        if {(c["기간"], c["단위"]) for c in cuts} != set(paid.periods):
            marks.append(f"빠진 값: 감액 구간이 내용 셀의 구간({len(paid.periods)}개)과 다름")
            return
        for c in cuts:
            k = paid.periods.index((c["기간"], c["단위"]))
            shown = {row[k] / row[-1] * 100 if c["값기준"] == "보험금" else row[k] for _, row in paid.rows if row[-1]}
            if shown and not any(abs(x - float(c["값"])) < 0.01 for x in shown):
                marks.append(f"감액 {c['기간']}{c['단위']}의 비율이 내용 셀의 그 구간과 다름")

    def _check_missed(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        """기본 검사(reader_rows._check_missed)가 이 회사 표에서 보지 않는 빠진 값: 지급사유의 지급단위, 금액표 줄 전체에 걸리는 한도, 한도의 앞말
        (최초, 연간), 후유장해의 지급률곱, 진단 뒤 정한 햇수 안에서만 주는 특약의 주의. 감액이 급부 표와 문답 표에서 다른 줄(_DISPUTED)의
        주의도 함께 본다."""
        said = "\n".join(line for line in _OTHER_LIMITS.sub("", cover.reason).split("\n") if not (_NOTE_LINE.match(line) or line.startswith("· ")))
        if v.get("꼴") == RATIO and "지급단위" not in unknown and not v.get("지급단위") and _UNIT_SAID.search(_squash(said)):
            marks.append("빠진 값: 지급사유에 지급단위가 있는데 지급단위가 비어 있음")
        units = {_UNIT_WORDS[x] for x in _UNIT_SAID.findall(_squash(said))}
        if "지급단위" not in unknown and v.get("지급단위") and units and v["지급단위"] not in units:
            marks.append(f"지급단위가 지급사유의 단위({', '.join(sorted(units))})와 다름")
        if v.get("꼴") == RATIO and "지급률곱" not in unknown and not v.get("지급률곱") and self.times(cover):
            marks.append("빠진 값: 장해지급률을 가입금액에 곱하는데 지급률곱이 false")
        if "주의" not in unknown and _PAY_YEARS.search(_squash(said)) and not {"지급기간중감액", "그밖"} <= set(v.get("주의") or []):
            marks.append("빠진 값: 진단 뒤 정한 햇수 안에서만 주고 감액도 진단 시점으로 정하는데 주의에 지급기간중감액과 그밖이 없음")
        if "주의" not in unknown and _DISPUTED.get(_squash(self.title)) == _squash(cover.name) and "그밖" not in (v.get("주의") or []):
            marks.append("급부 표와 문답 표의 감액이 서로 다른 줄인데 주의에 그밖이 없음")
        for x in [] if "한도" in unknown else v.get("한도") or []:
            if x["앞말"] == "1회입원당" and re.search(rf"(?<!\d){x['수']}{x['단위']}(?:이상|째)", _squash(said)) and not re.search(rf"(?<!\d){x['수']}{x['단위']}한도", _squash(said)):
                marks.append(f"한도 {x['수']}{x['단위']}은 보장을 시작하는 날수이고 한도의 날수가 아님")
            if x["앞말"] == "없음" and (named := re.search(rf"(최초|연간){x['수']}{x['단위']}(?=에?한)", _squash(said))) \
                    and not re.search(rf"(?<!최초)(?<!연간)(?<!\d){x['수']}{x['단위']}한", _squash(said)):
                marks.append(f"한도의 앞말이 지급사유의 {named.group(1)}와 다름")
        if v.get("행없음사유") in ("항목별금액표", "가입금액구간별금액표") and "한도" not in unknown and not v.get("한도") and not self.each_time(cover) \
                and _LIMIT_SAID.search(_squash(said)):
            marks.append("빠진 값: 지급사유에 줄 전체에 걸리는 한도가 있는데 한도가 비어 있음")


def with_rules(pieces: Sequence[PieceView], layout: Any) -> list[PieceView]:
    """추출 단위마다 이 회사의 기준을 붙인다. 지급제한 절의 날수는 reader_rows.for_layout이 붙인 guide_days를 쓴다. 다른 회사 형식은 그대로다."""
    if not getattr(layout, "column_lists", False):
        return list(pieces)
    return [replace(p, house=LotteRules(p.title, p.guide_days)) for p in pieces]
