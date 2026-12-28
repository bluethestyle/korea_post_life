"""흥국화재 요약서의 추출 단위에 붙이는 회사 기준: 표 밖의 면책 날수와 감액 목록, 기계 검사가 볼 글자.

회사 형식(tables.Layout)의 start_lists가 켜진 회사에서만 붙이고(with_rules), 다른 회사의 추출 단위는 받은 그대로 돌려준다. 붙인
값(PieceView.house)은 추출 단위의 지문에 들어가지 않는다. 교차 검증(scripts/compare_readers.py)과 적재(scripts/load_reader_product.py)가 함께
쓰고, 기계 검사(reader_rows.machine_checks)는 이 값이 있으면 면책 검사를 HouseRules.check로 바꾼다.

이 회사 문서에서 다른 것
- 급부 표의 지급사유는 이름 없이 "보장개시일 이후"라고만 적고 날수를 적지 않는다. 날수는 특약 이름을 쉼표로 늘어놓은 문단에 있다. 문단은 요약서
  앞쪽의 문답과 급부 표 뒤의 지급제한 절에 하나씩 있고(4565 2~4쪽과 89~91쪽, 3N5 2~4쪽과 115~117쪽), 두 문단에 적힌 특약이 조금씩 다르다.
- 문단은 "가나특약 中 [다라, 마바]"처럼 특약의 세부보장 일부만 적기도 하고, 닫는 대괄호가 빠진 곳도 있다.
- 앞쪽의 가입 안내에도 특약별 항목이 있고, 재발암 및 잔여암진단비(4565 35쪽 9)번)의 첫 번째 암에 걸리는 날수는 이 안내에만 있다.
- 한 특약의 날수를 두 곳이 다르게 적거나, 지급사유는 보장개시일을 가리키는데 어느 문단에도 그 특약이 없으면 확정하지 않는다(권고로 정함,
  실무자 미확인. 약관을 받으면 다시 정한다). 앞선 진단확정일부터 세는 1년, 2년은 계약일부터의 면책 날수로 받지 않는다.
- 지급제한 절에는 감액하는 특약의 목록도 있다. 급부 표에 감액이 없는데 목록에 있거나 구간이 다른 특약을 표시한다(감액 값은 급부 표에서 읽는다).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from typing import Any, Iterable, Mapping, Sequence

from . import table_rules
from .reader_rows import RATIO, CoverView, PieceView, _squash, _word

UNNAMED = "보장개시일"                        # 급부 표가 이름 없이 적는 보장개시일. 판독 값의 보장개시일 칸에도 이 글자를 적는다
PAIR_KEY = "면책문단특약명짝"                   # 대상 설정의 상품 항목. 급부 표와 문단이 이름을 다르게 적은 특약

_DOTS = str.maketrans(dict.fromkeys("․‧ㆍ∙・", "·"))      # 두 곳이 서로 다른 글자로 적는 가운뎃점
_TAGS = re.compile(r"\(건강고지형\)|\(갱신형_\d+년\)")         # 문단과 표가 한쪽에만 적기도 하는 꼬리표


def flat(text: str | None) -> str:
    """빈칸을 떼고 로마 숫자(Ⅲ와 III)와 가운뎃점의 글자를 하나로 맞춘 글."""
    return re.sub(r"\s", "", unicodedata.normalize("NFKC", (text or "").translate(_DOTS)))


def name_key(name: str) -> str:
    """특약 이름을 문단의 이름과 비교할 열쇠. 갱신형 표시는 문단이 자주 빠뜨려 떼고 비교한다(면책은 갱신형의 최초계약에도 걸린다)."""
    return re.sub(r"^무배당|특별약관$", "", _TAGS.sub("", flat(name)))


def _item_key(name: str) -> str:
    """문단의 대괄호 안에 적힌 세부보장 이름의 열쇠. 표는 "가나치료비(4기암)", 문단은 "가나치료[4기암]"으로 적는다."""
    text = name_key(name).replace("[", "(").replace("]", ")")
    return re.sub(r"(?<=[가-힣])비(?=\(|$)", "", text)


# ---------------------------------------------------------------------------
# 문단 읽기
# ---------------------------------------------------------------------------

_WAIT_OPEN = (re.compile(r"보장개시일은 회사가"), re.compile(r"^◇\s*특정보장의 책임개시일"))
_CUT_OPEN = (re.compile(r"^◇\s*가입 후 1년\s?미만 보험사고"),)
_CUT_CLOSE = re.compile(r"^◇\s*계약의 무효")
_NEW_SECTION = re.compile(r"^(?:◇|\uf000)")                  # \uf000은 문답의 머리 글머리표가 글자로 풀린 것이다
_BULLET = re.compile(r"^\s*(?:ㆍ|-\s|\*{2,}\s|단,)")
_SENTENCE = re.compile(r"니다\.(?!\))")                         # "(갱신계약을 포함합니다.)"는 문장 끝이 아니다
_PAREN_LEAD = re.compile(r"^\((?:단,|갱신형보장의)[^()]*(?:\([^()]*\)[^()]*)*\)")   # 앞 문장에 붙은 괄호 풀이가 다음 문장 앞에 온 것
_FROM_CONTRACT = re.compile(r"보험기간의첫날(?:\([^()]*\([^()]*\)[^()]*\))?부터그날을포함하여(\d+)(일|개월|년)(?:\([^()]*니다\.\))?이지난날의다음날")
_FROM_DIAGNOSIS = re.compile(r"진단확정일부터")
_FIRST_CANCER = re.compile(r"^(.+?)보장(?:\([^()]*\))?의경우,“첫번째암”은[가-힣]*보장의(\d+)(일|개월|년)면책기간을적용")
_HEAD_TAIL = re.compile(r"(?:보장)?(?:\(갱신형보장(?:의최초계약)?포함\))?(?:등)?(?:의경우,?|의보장개시일)?(?:의?“첫번째암”)?(?:은|는)?$")
_MINOR = re.compile(r"갑상선암,기타피부암,제자리암(?:\([^()]*\))?(?:,|및)경계성종양")     # "단, …은 첫날부터", "(단, … 제외)"의 대상
_STEP = re.compile(r"(\d+)(일|개월|년)미만(?:보험사고)?발생시(?:보험)?가입금액의(\d+)%")
_CLAUSE = re.compile(r"\(단,((?:[^()]|\([^()]*(?:\([^()]*\)[^()]*)*\))*)\)")      # 감액 목록의 특약 이름 뒤에 붙은 괄호 단서
_CLAUSE_STEP = re.compile(r"(\d+)(일|개월|년)미만(?:(?:보험사고)?발생시)?(?:(?:보험)?가입금액의)?(\d+)%")      # 단서는 "가나의 경우 … 미만 …%"로 줄여 적는다


@dataclass(frozen=True)
class Listed:
    """문단에 적힌 특약 하나. name은 name_key의 열쇠다."""
    name: str
    items: tuple[str, ...]                    # "中 [ … ]"에 적힌 세부보장 이름(빈칸을 뗀 글). 없으면 특약 전체다
    days: int | None = None                   # 계약일부터의 면책 날수. 앞선 진단확정일부터 세는 문장만 있으면 None
    later: bool = False                       # 앞선 진단확정일부터 세는 보장개시일이 함께 적혔는가
    steps: tuple[tuple[int, str, int], ...] = ()      # 감액 목록의 (기간, 단위, 받는 비율 %)


def _lines_between(pages: Mapping[int, str], opens: Sequence[re.Pattern[str]], close: re.Pattern[str]) -> list[list[str]]:
    """여는 줄부터 닫는 줄 전까지의 줄들. 쪽을 넘어도 잇는다."""
    out: list[list[str]] = []
    on = False
    for n in sorted(pages):
        for line in (pages[n] or "").split("\n"):
            if any(p.search(line) for p in opens):
                on = True
                out.append([line])
            elif close.search(line):
                on = False
            elif on:
                out[-1].append(line)
    return out


def _pieces_of(lines: Iterable[str], bullet: re.Pattern[str], sentences: bool) -> list[str]:
    """줄들을 글머리표마다(sentences면 문장마다도) 나눈 토막(flat한 글). "- "로 시작한 토막은 첫 글자 "-"를 남긴다."""
    out, now = [], ""
    for line in lines:
        mark = bullet.match(line)
        if mark:
            out.append(now)
            now = "-" if line.lstrip().startswith("-") else ""
            line = line[mark.end():]
        now += flat(line)
        while sentences and (end := _SENTENCE.search(now)):
            out.append(now[:end.end()])
            now = now[end.end():]
    return [x for x in [*out, now] if x]


def _outer_split(text: str) -> list[str]:
    """괄호 밖의 쉼표와 마침표(원문이 쉼표 자리에 잘못 적은 것)에서 가른다."""
    out, depth, now = [], 0, ""
    for ch in text:
        depth = max(0, depth + (ch in "([") - (ch in ")]"))
        if not depth and ch in ",.":
            out.append(now)
            now = ""
        else:
            now += ch
    return [x for x in [*out, now] if x]


def listed_names(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """이름을 늘어놓은 글(flat)의 [(특약 이름의 열쇠, 세부보장 이름들)].

    "가나中[다라,마바]"는 (가나, (다라, 마바))이고 "가나中다라", "가나(사)중다라"는 (가나, (다라,))다. 닫는 대괄호가 빠진 묶음("가나中[다라,마바,사아中[…]")은
    다음 "中[" 앞의 특약에서 끝난 것으로 보고, 그 안의 이름은 세부보장으로도 특약으로도 돌려준다. 어디서 묶음이 끝나는지 글자로 알 수 없지만 같은
    문단의 이름이라 날수는 같다."""
    heads = re.split(r"中(?=\[)", text)
    out: list[tuple[str, tuple[str, ...]]] = []
    carried = heads[0]                                  # 아직 가르지 않은 글. 마지막 이름이 다음 "中["의 특약이다
    for at_head, body in enumerate(heads[1:], 1):
        *before, head = _outer_split(carried) or [""]
        out += [_single(x) for x in before]
        depth = end = 0
        for at, ch in enumerate(body):
            depth += (ch == "[") - (ch == "]")
            if not depth:
                end = at
                break
        if depth:                                       # 닫는 대괄호가 없다
            items = _outer_split(body[1:])
            inside, carried = (items[:-1], items[-1]) if at_head < len(heads) - 1 else (items, "")
            out += [(name_key(head), tuple(inside)), *(_single(x) for x in inside)]
        else:
            out.append((name_key(head), tuple(_outer_split(body[1:end]))))
            carried = body[end + 1:].lstrip(",.")
    return out + [_single(x) for x in _outer_split(carried)]


def _single(text: str) -> tuple[str, tuple[str, ...]]:
    part = re.match(r"(.+?)(?:中|(?<=[)가-힣])중(?=암$)|(?<=\))중(?=[가-힣]))(.+)$", text)
    return (name_key(part.group(1)), (part.group(2),)) if part else (name_key(text), ())


_GUIDE_HEAD = re.compile(r"^\s*\d+\)\s*(\S.*)$")
_GUIDE_BODY = re.compile(r"^\s*가\)\s*(\S.*)$")
_GUIDE_NEXT = re.compile(r"^\s*(?:나|\d+)\)")
_GUIDE_FIRST = re.compile(r"“첫번째암”은암관련보장의(\d+)(일|개월|년)면책기간을적용")
_GUIDE_LINES = 4                                     # 안내 제목과 첫 항목이 이어질 수 있는 줄 수


def guided_waits(pages: Mapping[int, str]) -> list[Listed]:
    """가입 안내의 특약별 항목("9) 가나진단비" 아래 첫 항목 "가)")이 정한 첫 번째 암의 면책 날수. 앞선 진단확정일부터 세는 보장개시일이 함께 있는
    특약의 안내라 later를 켠다. 첫 항목에 날수가 없거나 제목이 특약 이름 하나가 아니면 읽지 않는다."""
    lines = [x for n in sorted(pages) for x in (pages[n] or "").split("\n") if x.strip()]
    out = []
    for at, line in enumerate(lines):
        head = _GUIDE_HEAD.match(line)
        if not head:
            continue
        title, i = head.group(1), at + 1
        while i < len(lines) and i <= at + _GUIDE_LINES and not (_GUIDE_BODY.match(lines[i]) or _GUIDE_NEXT.match(lines[i])):
            title, i = title + lines[i], i + 1
        first = _GUIDE_BODY.match(lines[i]) if i < len(lines) else None
        if not first:
            continue
        said = first.group(1)
        for more in lines[i + 1:i + _GUIDE_LINES]:
            if _GUIDE_NEXT.match(more):
                break
            said += more
        found, names = _GUIDE_FIRST.search(flat(said)), _outer_split(flat(title))
        if found and len(names) == 1:
            out.append(Listed(name_key(names[0]), (), _days(found), True))
    return out


def listed_waits(pages: Mapping[int, str]) -> tuple[list[Listed], bool]:
    """보장개시일이 따로 있는 특약의 문단(요약서 앞쪽의 문답과 지급제한 절)과 가입 안내(guided_waits)에 적힌 특약들, 갑상선암 따위는 첫날부터
    보장한다는 단서가 있는지."""
    out: list[Listed] = []
    minor = False
    for lines in _lines_between(pages, _WAIT_OPEN, _NEW_SECTION):
        above = None                                    # "아래 보장은 …" 문장의 날수. 바로 아래 "- " 토막의 이름들에 걸린다
        for text in _pieces_of(lines, _BULLET, True):
            minor = minor or _MINOR.search(text) is not None
            text = _PAREN_LEAD.sub("", text)
            counted, first = _FROM_CONTRACT.search(text), _FIRST_CANCER.match(text)
            if text.startswith("-"):
                out += [Listed(n, items, above) for n, items in listed_names(text[1:])] if above else []
            elif text.startswith("아래보장은"):
                above = _days(counted) if counted else None
            elif first:
                out.append(Listed(name_key(first.group(1)), (), table_rules._days(int(first.group(2)), first.group(3)), True))
            elif counted:
                head = _HEAD_TAIL.sub("", text[:counted.start()].removesuffix("보험증권에기재된"))
                later = _FROM_DIAGNOSIS.search(text) is not None
                out += [Listed(n, items, _days(counted), later) for n, items in listed_names(head)]
            elif _FROM_DIAGNOSIS.search(text) and "보장" in text:
                out.append(Listed(name_key(text.split("보장", 1)[0]), (), None, True))
    return out + guided_waits(pages), minor


def _days(found: re.Match[str]) -> int:
    return table_rules._days(int(found.group(1)), found.group(2))


def _clause_steps(text: str) -> dict[str, tuple[tuple[int, str, int], ...]]:
    """감액 목록의 토막(flat)에서 괄호 단서에 구간이 있는 특약의 {이름의 열쇠: 단서의 구간}. 단서가 특약 이름을 적었으면 그 특약, 적지 않았으면 단서
    바로 앞의 특약이다."""
    out = {}
    for m in _CLAUSE.finditer(text):
        steps = tuple((int(n), unit, int(value)) for n, unit, value in _CLAUSE_STEP.findall(m.group(1)))
        named, said, _ = m.group(1).partition("의경우")
        before = listed_names(_CLAUSE.sub("", text[:m.start()]))
        if steps and (said or before):
            out[name_key(named) if said else before[-1][0]] = steps
    return out


def _with_clause(steps: tuple[tuple[int, str, int], ...], more: tuple[tuple[int, str, int], ...]) -> tuple[tuple[int, str, int], ...]:
    """목록의 구간에 단서의 구간을 더해 짧은 기간부터 늘어놓는다. 기간이 같으면 단서의 비율을 쓴다."""
    both = {(n, unit): value for n, unit, value in (*steps, *more)}
    return tuple(sorted(((n, unit, value) for (n, unit), value in both.items()), key=lambda x: table_rules._days(x[0], x[1])))


def listed_cuts(pages: Mapping[int, str]) -> list[Listed]:
    """지급제한 절의 감액 목록에 적힌 특약들과 그 구간. 특약 이름 뒤 괄호 단서의 구간은 그 특약에만 더한다."""
    out: list[Listed] = []
    for lines in _lines_between(pages, _CUT_OPEN, _CUT_CLOSE):
        above: tuple[tuple[int, str, int], ...] = ()
        for text in _pieces_of(lines, re.compile(r"^\s*(?:(?=◇)|ㆍ|\*{2,}\s)"), False):
            steps = tuple((int(n), unit, int(value)) for n, unit, value in _STEP.findall(text))
            head = re.match(r"◇가입후.*?아래와같습니다\.(?:\(갱신형보장의최초계약포함\))?", text)
            if head:                                    # 구간을 정하고 이름은 이 토막의 나머지나 다음 토막에 늘어놓는다
                above, text = steps, text[head.end():]
            elif steps:                                 # "가나, 다라의 경우 … 미만 발생 시 …" 한 문장
                text = re.sub(r"의경우(?:가입후|보험계약일).*$", "", text.lstrip("◇"))
            steps = steps or above
            text = re.sub(r"(?:보장)?\(갱신형보장의최초계약포함\)$", "", text)
            more = _clause_steps(text)
            names = listed_names(_CLAUSE.sub("", text)) if steps else []
            out += [Listed(n, items, steps=_with_clause(steps, more[n]) if n in more else steps) for n, items in names]
    return out


# ---------------------------------------------------------------------------
# 기계 검사
# ---------------------------------------------------------------------------

_IN_CELL = re.compile(r"보장개시일(?:은|:)보험계약일(?:로)?부터(?:그날을포함하여)?(\d+)(일|개월|년)이지난날의다음날")     # 지급사유 칸의 "* 보장개시일 : …"
_IN_CELL_SHORT = re.compile(r"(?<!\d)(\d+)(일|개월|년)면책")                                             # "(…, 90일면책)"
_MISPRINT = re.compile(r"가밉(?=금액)")                       # 원문이 "가입금액"을 잘못 적은 칸(3N5 67쪽과 95쪽)
_NAME_TAG = re.compile(r"\(\d+년간\s*매월\s*지급\)|\(\d+년\s*미만\s*\d+%\s*감액\s*지급\)")      # 이름에 괄호로 붙인 지급 방식
_ONLY_NAMED = re.compile(r"^[*※]?\s*(?:\*\s*)?유사암\s*[:：]")               # 유사암의 뜻을 푸는 줄. 그 줄의 병 이름은 보장 대상이 아니다
_EXCLUDED = re.compile(r"\([^()]*(?:\([^()]*\)[^()]*)*제외\)")                 # "암(유사암 제외)"
_MINOR_CANCER = re.compile(r"(?<!중증)갑상선암|기타피부암|제자리암|경계성종양|유사암|3대질병")   # 첫날부터 보장하는 대상(3대질병은 뇌와 심장 질환)
_SICK_ONLY = re.compile(r"질병(?:의경우|으로인해발생시)?\d+(?:일|개월|년)미만")
_SOME_ONLY = re.compile(r"보장의경우\d+(?:일|개월|년)미만")
_TOTAL_CAP = re.compile(r"최대\d+년간|최대\d+회|진단후\d+년")                  # 연간 한도에 붙은 총 횟수나 지급기간
_WHOLE_PERIOD = re.compile(r"차년도별지급금액은(?:보험)?가입금액의\d+%")                 # 감액이 지급기간 내내 이어진다는 문장
_LATER_START = re.compile(r"첫번째(?:암)?이후암")                            # 앞선 진단확정일부터 세는 보장개시일이 따로 있는 특약(5회지급형)
_AFTER_ACCIDENT = re.compile(r"사고일로부터\s*\d+\s*년\s*이내")               # 흉터복원수술을 받아야 하는 기간. 계약일부터 세는 감액 기간이 아니다
_PASSED = re.compile(r"(?<!\d)(\d+)(일|개월|년)이(?:지난|지나(?!지않|기전)|경과(?!하지않|되지않|하기전|되기전|전))"            # 보장개시일이라는 말 없이 날수만 적은 지급사유
                     r"|(?:계약일|가입일|가입후|첫날)(?:로?부터)?(?:그날을포함하여)?(\d+)(일|개월|년)이후(?!에해당)")      # "…년 이후에 해당"은 감액이 지급기간 내내 이어진다는 풀이다
_UNITS = {"1회당": r"매\s*내원\s*시\s*마다|(?<![가-힣])수술\s*당\s*1\s*회", "1사고당": r"(?<![가-힣\d])사고\s*당"}      # 이 회사의 지급단위 표기
_STAY_RANGE = re.compile(r"\(\d+일[-~∼](\d+)일\)")                            # 일수 한도를 이름이나 지급사유에 범위로만 적은 것: "가나입원비(1일-30일)"
_DAY_CAP = re.compile(r"(?<!\d)(\d+)일한도")
_STAY_NAME = re.compile(r"입원비")                                             # 날마다 주는지 원문이 말하지 않으면 지급단위를 모름으로 둘 이름
_PARTIAL_DISABILITY = re.compile(r"후유장해\(\d+[~∼-]100%\)")                 # 장해지급률을 곱하는지 원문이 말하지 않으면 지급률곱을 모름으로 둘 이름
_CANNOT_HOLD = re.compile(r"연간보장한도에따라|개수당|종수술동반입원비")            # 급부의 항목에 담을 수 없는 한도나 단위(해마다 달라지는 한도, 용종 수, 종별 일수)
MISSED = "빠진 값"


@dataclass(frozen=True)
class HouseRules:
    """추출 단위 하나의 기준. 날수는 모두 계약일부터 센다."""
    waits: tuple[Listed, ...] = ()            # 면책 문단에 적힌 이 특약
    cuts: tuple[Listed, ...] = ()             # 감액 목록에 적힌 이 특약
    minor: bool = False                       # 유사암 네 가지는 첫날부터 보장한다는 단서가 있는 문서
    names: tuple[str, ...] = ()               # 추출 단위의 세부보장 이름의 열쇠들(_item_key)

    # 기계 검사(reader_rows)가 부르는 함수 --------------------------------------------------

    def view(self, cover: CoverView) -> CoverView:
        """기계 검사가 볼 세부보장. 지급금액 칸의 잘못 적은 글자를 바로잡고, 흉터복원수술을 받아야 하는 기간을 뗀다(감액 기간으로 읽으면 걸리게).
        원문 구절 자르기와 지문은 원래 글을 쓴다."""
        return replace(cover, amount=_MISPRINT.sub("가입", cover.amount), reason=_AFTER_ACCIDENT.sub("", cover.reason))

    def plain_name(self, name: str) -> str:
        """이름 검사(reader_rows.name_problem)가 볼 이름. 지급 방식을 적은 괄호를 뗀다."""
        return _NAME_TAG.sub("", name)

    def limit_patterns(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        """한도의 이 회사 표기: "(최초진단확정 1회한)"과, 일수를 범위로만 적은 "(1일-180일)". 기본 규칙으로 찾지 못했을 때만 쓴다(reader_rows.limit_phrase)."""
        if x["앞말"] == "최초" and x["단위"] == "회":
            return [re.compile(rf"최초\s*진단\s*확정\s*(?<!\d){x['수']}\s*회(?:\s*한)?")]
        if x["앞말"] == "없음" and x["단위"] == "일":
            return [re.compile(rf"(?<=\()\d+\s*일\s*[-~∼]\s*{x['수']}\s*일(?=\))")]
        return []

    def limit_first(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        """수술이나 시술 하나마다 세는 연간 한도(1~8종 수술비). 앞말을 빼고 자르면 해마다 한 번만 주는 급부로 읽힌다."""
        return [re.compile(rf"하나의\s*「[^」]{{1,20}}」\s*당\s*연간\s*{x['수']}\s*회에\s*한하여")] if x["앞말"] == "연간" and x["단위"] == "회" else []

    def unit_patterns(self, unit: str) -> list[re.Pattern[str]]:
        """지급단위의 이 회사 표기("매 내원시마다", "(사고당)", "수술당 1회"). 기본 표기를 찾지 못했을 때만 쓴다(reader_rows.unit_phrase)."""
        return [re.compile(_UNITS[unit])] if unit in _UNITS else []

    def cut_ratio(self, c: Mapping[str, Any], cover: CoverView) -> bool:
        """금액 둘로 감액 비율을 확인하는 표가 이 회사에는 없다. 비율은 언제나 칸의 글자에서 찾는다."""
        return False

    def candidates(self, cover: CoverView) -> tuple[set[int], bool, bool]:
        """이 세부보장의 (면책 날수들, 급부 표의 칸에 적힌 날수인가, 일부 대상에만 걸리는가). 칸에 날수가 있으면 그 날수가 먼저다."""
        said = _squash(cover.reason)
        cell = {_days(m) for p in (_IN_CELL, _IN_CELL_SHORT) for m in p.finditer(said)}
        if cell:
            return cell, True, False
        days: set[int] = set()
        partial = False
        for x in self.waits:
            if x.days is None:
                continue
            if x.items and len(set(self.names)) > 1:          # 세부보장마다 이름이 따로인 특약: 문단에 적힌 세부보장만
                if _item_key(cover.name) in {_item_key(i) for i in x.items}:
                    days.add(x.days)
                continue
            partial = partial or bool(x.items)
            days.add(x.days)
        return days, False, partial

    def check(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        """면책일수와 보장개시일의 근거, 감액 목록과의 차이, 두 판독이 함께 빠뜨리기 쉬운 값."""
        self._check_wait(cover, v, unknown, problems, marks)
        self._check_cut(cover, v, unknown, marks)
        self._check_basis(cover, v, unknown, marks)
        notices = v.get("주의") or []
        said = _squash(cover.reason)
        if "주의" not in unknown:
            if _TOTAL_CAP.search(said + _squash(cover.name)) and "그밖" not in notices:
                marks.append(f"{MISSED}: 연간 한도에 붙은 총 횟수나 지급기간의 상한이 있는데 주의에 그밖이 없음")
            if _CANNOT_HOLD.search(said + _squash(cover.name)) and "그밖" not in notices:
                marks.append(f"{MISSED}: 급부에 담을 수 없는 한도나 단위가 있는데 주의에 그밖이 없음")
            if _WHOLE_PERIOD.search(said) and "지급기간중감액" not in notices:
                marks.append(f"{MISSED}: 감액이 지급기간 내내 이어진다는 문장이 있는데 주의에 지급기간중감액이 없음")

    def _check_basis(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        """일수 한도와, 원문이 말하지 않는 지급 방식. 3N5의 급부 표는 지급금액 칸에 "가입금액"만 적은 곳이 많아, 날마다 주는 급부나 장해지급률을 곱하는
        급부가 가입금액 전액을 한 번 주는 급부로 확정될 수 있다."""
        said, name = _squash(cover.reason), _squash(cover.name)
        if "한도" not in unknown:
            mine = {x["수"] for x in v.get("한도") or [] if x["단위"] == "일"}
            cell = {int(n) for n in _DAY_CAP.findall(said + _squash(cover.amount))}
            wide = {int(n) for n in _STAY_RANGE.findall(said + name)}
            if not cell and not mine and wide:
                marks.append(f"{MISSED}: 일수 한도가 범위로 적혀 있는데 한도에 없음")
            elif cell and mine - cell:
                marks.append("일수 한도가 지급사유 칸의 일수와 다름")
        if v.get("꼴") != RATIO:
            return
        if "지급단위" not in unknown and not v.get("지급단위") and _STAY_NAME.search(name):
            marks.append(f"{MISSED}: 입원비인데 지급단위가 비어 있고 모름에도 없음")
        if "지급률곱" not in unknown and not v.get("지급률곱") and _PARTIAL_DISABILITY.search(name):
            marks.append(f"{MISSED}: 장해지급률의 범위가 이름에 있는데 지급률곱이 거짓이고 모름에도 없음")

    def _check_wait(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        if "면책일수" in unknown:
            return
        days, name = v.get("면책일수", 0), _word(v.get("보장개시일", ""))
        found, in_cell, partial = self.candidates(cover)
        points = UNNAMED in _squash(cover.reason)
        shown = ", ".join(map(str, sorted(found)))
        if name and "보장개시일" not in unknown and name != UNNAMED and name not in _word(cover.reason):
            problems.append("낱말없음: 보장개시일")
        if not days:
            if found:
                marks.append(f"이 특약의 면책 날수가 {'지급사유 칸' if in_cell else '특정보장 문단'}에 있는데 면책일수가 0 ({shown}일)")
            elif points:
                marks.append("지급사유가 보장개시일을 가리키는데 특정보장 문단에 이 특약의 날수가 없고 면책일수가 0")
            elif passed := {table_rules._days(int(a or c), b or d) for a, b, c, d in _PASSED.findall(_squash(cover.reason))}:
                marks.append(f"지급사유에 며칠이 지난 뒤라는 날수가 있는데 면책일수가 0 ({', '.join(map(str, sorted(passed)))}일)")
            return
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if not found:
            problems.append(f"숫자없음: 면책일수 {days} (지급사유 칸과 특정보장 문단에 이 특약의 날수가 없음)")
        elif len(found) > 1:
            problems.append(f"숫자없음: 면책일수 {days} (이 특약의 세부보장마다 날수가 다름: {shown}일)")
        elif days not in found:
            problems.append(f"숫자없음: 면책일수 {days} (문서의 이 특약 날수는 {shown}일)")
        elif not in_cell and not points:
            marks.append(f"특정보장 문단에는 {shown}일이 있는데 급부 표의 지급사유가 보장개시일을 가리키지 않음")
        notices = v.get("주의") or []
        if "주의" in unknown:
            return
        if "면책예외" not in notices and (partial or (self.minor and not in_cell and self._mixed(cover))):
            marks.append(f"{MISSED}: 첫날부터 보장하는 대상이 함께 있는데 주의에 면책예외가 없음")
        if "그밖" not in notices and (any(x.later for x in self.waits) or _LATER_START.search(_word(cover.reason))):
            marks.append(f"{MISSED}: 앞선 진단확정일부터 세는 보장개시일이 있는데 주의에 그밖이 없음")

    @staticmethod
    def _mixed(cover: CoverView) -> bool:
        """지급사유가 첫날부터 보장하는 대상(유사암 네 가지)도 적었는가. "제외" 괄호와 유사암의 뜻풀이 줄은 뺀다."""
        body = "\n".join(line for line in cover.reason.split("\n") if not _ONLY_NAMED.match(line.strip()))
        return _MINOR_CANCER.search(_squash(_EXCLUDED.sub("", body))) is not None

    def _check_cut(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        if {"감액", "꼴"} & unknown or v.get("꼴") == "모름":
            return
        cut, said = v.get("감액") or [], _squash(cover.reason)
        listed = self.cuts
        if len(set(self.names)) > 1:                    # 세부보장마다 이름이 따로인 특약: 목록에 적힌 세부보장만 본다
            listed = tuple(x for x in listed if not x.items or _item_key(cover.name) in {_item_key(i) for i in x.items})
        if not cut and listed:
            some = "(세부보장 일부)" if len(set(self.names)) == 1 and all(x.items for x in listed) else ""
            marks.append(f"지급제한 절의 감액 목록에 이 특약{some}이 있는데 감액이 비어 있음")
        mine = {(c["기간"], c["단위"]) for c in cut}
        whole = [{(n, unit) for n, unit, _ in x.steps} for x in listed if not x.items]
        if cut and whole and mine not in whole:
            marks.append("감액 구간이 지급제한 절의 감액 목록과 다름")
        if cut and not v.get("감액대상") and "감액대상" not in unknown and (_SICK_ONLY.search(said) or _SOME_ONLY.search(said)):
            marks.append(f"{MISSED}: 감액이 질병이나 일부 보장에만 걸린다는 말이 있는데 감액대상이 비어 있음")


# ---------------------------------------------------------------------------
# 추출 단위에 붙이기
# ---------------------------------------------------------------------------

class PairedPage(str):
    """대상 설정의 이름 짝을 함께 나르는 쪽 글자(with_pairs). 글자는 원래 쪽과 같다."""
    pairs: tuple[tuple[str, str], ...] = ()


def with_pairs(pages: Mapping[int, str], layout: Any, product: Mapping[str, Any], names: Iterable[str]) -> dict[int, str]:
    """대상 설정 상품 항목의 면책문단특약명짝([{"요약서특약명", "문단특약명", "근거"}])을 쪽 글자에 붙인다. 다른 회사 형식은 그대로다.

    급부 표와 문단이 한 특약의 이름을 다르게 적은 곳에만 쓴다. 한 특약에 문단의 이름이 둘 이상일 수 있다. names는 추출 단위의 특약 이름들이다.
    급부 표의 이름이 추출 단위에 없거나 문단의 이름이 어느 문단에도 없으면 ValueError다(문서가 바뀌면 짝을 다시 확인하게 한다)."""
    entries = product.get(PAIR_KEY) or [] if getattr(layout, "start_lists", False) else []
    if not entries:
        return dict(pages)
    known, listed = {_squash(n) for n in names}, {x.name for x in listed_waits(pages)[0]}
    lost = [x["요약서특약명"] for x in entries if _squash(x["요약서특약명"]) not in known]
    lost += [x["문단특약명"] for x in entries if name_key(x["문단특약명"]) not in listed]
    if lost:
        raise ValueError(f"{PAIR_KEY}의 이름이 추출 단위나 특정보장 문단에 없음: {', '.join(lost)}")
    out: dict[int, str] = dict(pages)
    first = min(out)
    page = PairedPage(out[first])
    page.pairs = tuple((name_key(x["요약서특약명"]), name_key(x["문단특약명"])) for x in entries)
    out[first] = page
    return out


def with_rules(pieces: Sequence[PieceView], layout: Any, pages: Mapping[int, str] | None) -> list[PieceView]:
    """추출 단위마다 문단에서 읽은 날수와 감액 목록을 붙인다. 다른 회사 형식은 그대로다. pages가 없으면 날수가 하나도 붙지 않아, 면책일수를 적은
    판독이 모두 기계 검사에 걸린다."""
    if not getattr(layout, "start_lists", False):
        return list(pieces)
    waits, minor = listed_waits(pages or {})
    cuts = listed_cuts(pages or {})
    pairs = [x for page in (pages or {}).values() for x in getattr(page, "pairs", ())]
    out = []
    for p in pieces:
        mine = {name_key(n) for n in (p.names or (p.title,))}
        wanted = mine | {listed for name, listed in pairs if name in mine}
        out.append(replace(p, house=HouseRules(tuple(dict.fromkeys(x for x in waits if x.name in wanted)),
                                               tuple(dict.fromkeys(x for x in cuts if x.name in mine)),
                                               minor, tuple(_item_key(c.name) for c in p.covers))))
    return out
