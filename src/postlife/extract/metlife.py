"""메트라이프생명 요약서의 추출 단위에 붙이는 회사 기준: 면책 날수의 근거, 기준 가입금액, 기계 검사가 볼 글자.

회사 형식(blocks.LifeLayout)의 house_rules가 켜진 회사에서만 붙이고(with_rules), 다른 회사의 추출 단위는 받은 그대로 돌려준다.
붙인 값(PieceView.house)은 추출 단위의 지문에 들어가지 않는다. 교차 검증(scripts/compare_readers.py)과 적재(scripts/load_reader_product.py)가
함께 쓰고, 기계 검사(reader_rows.machine_checks)는 이 값이 있으면 면책 검사를 HouseRules.check로 바꾼다.

이 회사 문서에서 다른 것
- 면책 날수를 표 안에 적지 않고 특약마다 풀이 문단에서 정한다. 이름("암보장개시일")으로 정하기도 하고, 대상("“가나암”보장에 대한 보장개시일")으로
  정하고 지급사유에는 이름 없이 "보장개시일 이후"라고만 적기도 한다. 그래서 판독 값의 이름과 날수를 이름의 짝이나 대상의 짝과 대조한다.
  지급금액 칸의 "1년 미만"(감액)이나 지급사유의 "1일 이상"(입원 조건)은 근거로 받지 않는다.
- 앞선 진단일부터 세는 보장개시일("“둘째 가나 보장개시일”은 “첫째 가나”의 진단 확정일부터 …")은 계약일부터 세는 면책이 아니다. 그 특약의
  풀이 문단이 계약일부터의 날수를 따로 정했으면 그 날수, 정하지 않았으면 0만 받는다.
- 지급사유가 이름 없는 보장개시일을 가리키는데 풀이 문단에 날수가 없는 특약이 있다. 암이 아닌 특약도 0으로 보지 않는다(권고로 정함, 실무자 미확인.
  약관을 받으면 다시 정한다). 0으로 적은 값을 표시해 메인 세션이 보게 한다.
- 지급사유가 가리키는 보장개시일의 날수가 둘 이상으로 갈리거나 그 문장을 읽지 못한 때에도 0으로 적은 값을 표시한다(_zero_doubts).
- 1회 입원당 일수 한도와 갱신계약의 감액 예외를 풀이 문단에만 적은 특약이 있다. 두 판독이 함께 빠뜨린 값을 표시한다(_check_missed).
- 지급금액이 전환나이 전과 뒤로 갈리는 "더블" 특약은 제1보험기간(전환나이 전)의 금액으로 적재한다. 제2보험기간의 금액은 검사에서 뺀다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any, Mapping, Sequence

from . import benefits as B
from . import table_rules
from .reader_rows import CoverView, PieceView, _money_in, _num, _squash, _start_named, _word

UNNAMED = "보장개시일"            # 지급사유에 이름 없이 적힌 보장개시일. 판독 값의 이름 칸에도 이 글자를 적는다
_QUOTED = re.compile(r"[“\"]([^“”\"]+)[”\"]")

# 계약일부터 그날을 포함해 센 날수. "계약일", "최초계약일", "보험계약일(부활일)", "최초계약의 경우 계약일", "이 특약의 계약일 또는 부활일" 뒤에
# "부터"가 온다. 부활일부터만 센 날수는 "계약일"이 없어 걸리지 않는다
_FROM_CONTRACT = re.compile(
    r"^은(?:최초계약의경우)?(?:이특약의)?(?:보험|최초)?계약(?:의계약)?일(?:\(부활\(효력회복\)일\)|또는부활\(효력회복\)일)?(?:로)?부터"
    r"그날을포함하여만?(\d+)(일|개월|년)이지난날의다음날")
# 앞선 진단확정일부터 센 보장개시일
_FROM_DIAGNOSIS = re.compile(r"^은(?:다음각항을따릅니|“[^”]*”의?진단확정일부터)")
_AT_CONTRACT = re.compile(r"^은(?:최초계약의경우)?(?:이특약의)?(?:보험|최초)?계약(?:의계약)?일(?:로(?:합|하)|입니|이며)")        # 면책 없음
_AFTER_REVIVAL = re.compile(r"^은부활")                                  # 부활한 계약의 보장개시일. 계약일부터 세는 날수가 아니다
# 보장개시일을 정하는 것으로 보이는데 위 규칙이 읽지 못한 문장: 보장개시와 기간이 함께 있거나, 계약일부터 센 "지난날의 다음날"이 있다(빈칸을 뗀 글).
# 납입면제 단서는 "면제"라는 말이 있어 뺀다
_MAYBE_START = re.compile(r"보장개시.*\d+(?:일|개월|년)|\d+(?:일|개월|년).*보장개시|계약일(?:로)?부터.*\d+(?:일|개월|년)이지난날?의?다음날")
_SAME_AS_MAIN = re.compile(r"보장개시일은주계약(?:에정한|의)보장개시일과같")
_START_WORD = re.compile(r"보장개시일(”?)(?=은)")
_SENTENCE = re.compile(r"(?:다\.|\n|(?:^|(?<=\s))\d{1,2}\.)\s*")         # 문장의 경계(풀이 문단의 문장은 "다."로 끝나고 번호로 시작한다)
# 기준 줄. "기준 : 특약보험가입금액 <금액>", 괄호로 묶은 같은 줄, "기준 : <금액>"이 있다
_BASE = re.compile(r"^\(?기준:(?:(?:주계약|특약)?보험가입금액)?(.*?)\)?$")
_BASE_MONEY = re.compile(r"\d")

_SECOND_PERIOD = re.compile(r"^제\s*2\s*보험기간")                  # 전환나이 뒤 금액의 줄(blocks.METLIFE.amount_heads)
_WHOLE_AMOUNT = re.compile(r"\(\s*특약\s*보험가입금액의\s*100\s*%\s*\)|특약\s*보험가입금액의\s*100\s*%\s*해당액\s*:\s*(?=\d)")
_ONCE_A_DAY = re.compile(r"1\s*일\s*1\s*회에\s*한함")
_UP_TO = re.compile(r"최대\s*\d+\s*회\s*지급")                     # 앞말 없는 총 횟수("(다만, 최대 5회 지급)")
_ONLY_ONCE = re.compile(r"지급사유에\s*대하여\s*(\d+)\s*회만\s*지급")   # 두 지급사유 가운데 먼저 생긴 하나만 지급하는 급부(장기간병특약)의 총 횟수
# 아래 넷은 빈칸을 뗀 글에서 찾는다
_STAY_DAYS = re.compile(r"입원보험금은1회입원당(\d+)일을최고한도로")
_RENEWED_WHOLE = re.compile(r"갱신계약의경우(?:에는)?감액(?:\(삭감\))?없이")   # "적용하지 않"이라는 말 없이 적은 문장(간편 54대생활질환수술특약)
_VISIT = re.compile(r"통원1회당")
_NOT_ACCIDENT = re.compile(r"미만에재해이외의원인으로")
# 지급사유에 적힌 보장개시일의 이름: 따옴표 안의 이름("“둘째 가나 보장개시일”")과 앞말이 붙은 이름("가나보장개시일")
_QUOTED_START = re.compile(r"[“\"]([^“”\"]+보장\s*개시일)[”\"]")
_JOINED_START = re.compile(r"(?<![가-힣A-Za-z0-9])([가-힣A-Za-z0-9]+)보장개시일")
_NOT_NAME = re.compile(r"(?:의|한|중)$")                            # 빈칸 없이 이어진 앞말("정한보장개시일", "특약의보장개시일")
_NO_DAYS = "지급사유가 보장개시일을 가리키는데 그 특약의 풀이 문단에 날수가 없고 면책일수가 0"
_SPLIT_DAYS = "지급사유가 가리키는 보장개시일의 날수가 풀이 문단에 둘 이상인데 면책일수가 0"
_UNREAD_NAME = "지급사유가 가리키는 이름의 보장개시일을 정한 문장을 풀이 문단에서 읽지 못했는데 면책일수가 0"
_UNREAD_NOTE = "지급사유가 보장개시일을 가리키고 풀이 문단에 읽지 못한 보장개시일 문장이 있는데 면책일수가 0"


def _drop_brackets(text: str) -> str:
    """괄호와 그 안의 글(겹친 괄호까지)을 뗀다. 짝이 맞지 않으면 그대로 둔다."""
    out, depth = [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return text
        elif not depth:
            out.append(ch)
    return text if depth else "".join(out)


def _sentences(note: str) -> list[str]:
    """풀이 문단의 문장들(빈칸을 떼고 곧은 따옴표를 굽은 따옴표로 바꾼 글)."""
    out = []
    for part in _SENTENCE.split(note or ""):
        n = 0

        def turn(_: re.Match) -> str:
            nonlocal n
            n += 1
            return "“" if n % 2 else "”"
        out.append(re.sub('"', turn, _squash(part)))
    return [x for x in out if x]


def _subject(head: str) -> tuple[str, str]:
    """보장개시일 바로 앞까지의 글에서 (종류, 이름). 종류는 "대상"(“가나”에 대한 보장개시일)이나 "이름"(“가나보장개시일”). 읽지 못하면 ("", "")."""
    m = re.fullmatch(r"(.*?)(?:보장)?에대한", _drop_brackets(head))
    if m:
        # "“넷”중“가나”에 대한"은 지급사유가 가리키는 “넷”의 일부(가나)에만 걸린다. 지급사유의 글자인 “넷”을 대상으로 둔다
        part = re.search(r"“([^“”]+)”중“[^“”]+”$", m.group(1))
        if part:
            return "대상", part.group(1)
        quoted = re.search(r"“([^“”]+)”$", m.group(1))
        if quoted:
            return "대상", quoted.group(1)
        bare = re.search(r"([가-힣]+)$", m.group(1))
        return ("대상", re.sub(r"^이특약의", "", bare.group(1))) if bare else ("", "")
    opened = re.search(r"“([^“”]*)$", head)
    name = opened.group(1) if opened else re.sub(r"^.*특약의", "", head)
    return ("이름", name + UNNAMED) if re.fullmatch(r"[가-힣]+", name) else ("", "")


def _starts_in(reason: str) -> tuple[set[str], bool]:
    """지급사유가 가리키는 보장개시일의 이름들(빈칸을 뗀 글)과, 이름 없는 보장개시일이 있는지."""
    names = {_squash(q) for q in _QUOTED_START.findall(reason)} - {UNNAMED}
    rest = _QUOTED_START.sub(lambda m: m.group() if _squash(m.group(1)) == UNNAMED else "", reason)
    joined = {x for x in _JOINED_START.findall(rest) if not _NOT_NAME.search(x)}
    unnamed = UNNAMED in _squash(_JOINED_START.sub(lambda m: "" if m.group(1) in joined else m.group(), rest))
    return names | {x + UNNAMED for x in joined}, unnamed


@dataclass(frozen=True)
class HouseRules:
    """추출 단위 하나의 기준. 날수는 모두 계약일부터 센다. 이름과 대상은 빈칸을 뗀 글이다."""
    named: tuple[tuple[str, int], ...] = ()        # 이름 붙은 보장개시일과 날수
    targets: tuple[tuple[str, int], ...] = ()      # 대상과 날수
    later: tuple[str, ...] = ()                    # 앞선 진단일부터 세는 보장개시일의 이름
    as_main: bool = False                          # 보장개시일이 주계약과 같다고 적은 특약(면책 없음)
    stay: int | None = None                        # 풀이 문단에만 적힌 1회 입원당 일수 한도
    renewed_whole: bool = False                    # 풀이 문단이 갱신계약에는 감액 없이 지급한다고 적은 특약
    split: tuple[str, ...] = ()                    # 날수가 둘 이상으로 적혀 named, targets에 넣지 않은 이름과 대상
    unread: bool = False                           # 보장개시일을 정하는 것으로 보이는데 규칙이 읽지 못한 문장이 있음
    base: str | None = None                        # 기준 줄의 금액 글자. 기준 줄이 없으면 None, 금액 없이 "특약보험가입금액"만 있으면 ""

    def view(self, cover: CoverView) -> CoverView:
        """기계 검사가 볼 세부보장. 담지 않기로 한 제2보험기간의 금액 줄, 금액 옆에 덧붙인 "특약보험가입금액의 100%", 한도에 적지 않는
        "1일 1회"를 뗀다. 이름, 원문 구절 자르기, 추출 단위의 지문은 원래 글을 쓴다."""
        lines = cover.amount.split("\n")
        kept = [x for x in lines if not _SECOND_PERIOD.match(x)]
        amount = "\n".join(kept or lines)
        if re.search(r"\d\s*(?:천\s*|만\s*)?원", amount):
            amount = _WHOLE_AMOUNT.sub("", amount)
        return replace(cover, amount=amount, reason=_ONCE_A_DAY.sub("", cover.reason))

    def limit_patterns(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        """앞말 없는 한도의 이 회사 표기("최대 5회 지급", "… 지급사유에 대하여 1회만 지급"). 다른 표기에서 구절을 찾지 못했을 때 쓴다
        (reader_rows.limit_phrase). 골절의 "동일한 재해로 … 1회만 지급"은 한도가 아니라 받지 않는다."""
        if x["앞말"] != "없음":
            return []
        return [re.compile(rf"최대\s*{x['수']}\s*{x['단위']}\s*지급"), re.compile(rf"지급사유에\s*대하여\s*{x['수']}\s*{x['단위']}만\s*지급")]

    def cut_ratio(self, c: Mapping[str, Any], cover: CoverView) -> bool:
        """나눠 주는 급부(행없음)의 감액 항목(보험금에 대한 비율)을 금액 둘로 확인한다. 해마다 주는 금액 뒤에 그 기간 미만이면 줄여 주는 금액을 이어 적은 칸이다.
        지급금액 칸에 금액이 꼭 둘이고, 둘째 금액 앞에 그 기간의 "미만"이 있고, 둘째가 첫째의 그 비율일 때만 참이다."""
        flat = B.squash(cover.amount or "")
        paid = [(m, value) for m, value in B._amounts(flat) if value]
        if c.get("값기준") != "보험금" or len(paid) != 2:
            return False
        (first, whole), (second, part) = paid
        return f"{c['기간']}{c['단위']}미만" in flat[first.end():second.start()] and abs(part / whole * 100 - float(c["값"])) < 0.01

    def candidates(self, reason: str) -> dict[str, set[int]]:
        """지급사유가 가리키는 보장개시일의 이름마다 풀이 문단이 정한 계약일부터의 날수(들). 이름이 없으면 UNNAMED다. 대상이 여럿이면 둘 이상일 수 있다."""
        later = [name for name in self.later if _start_named(name, reason)]
        found: dict[str, set[int]] = {name: {days} for name, days in self.named
                                      if _start_named(name, reason) and not any(x.endswith(name) for x in later)}
        said = {_squash(q) for q in _QUOTED.findall(reason)}
        for target, days in self.targets:
            if target in said:
                for name in (UNNAMED, target + UNNAMED):
                    if _start_named(name, reason):
                        found.setdefault(name, set()).add(days)
        for name in later:
            found[name] = {d for _, d in self.named if d} or {0}
        return found

    def _zero_doubts(self, reason: str, found: Mapping[str, set[int]]) -> list[str]:
        """지급사유가 가리키는 보장개시일이 있는데 면책 없음(0)이라고 볼 근거가 모자라는 까닭. found는 candidates의 결과이고 0이 아닌 날수가 없다."""
        if UNNAMED not in _squash(reason):              # 지급사유가 보장개시일을 가리키지 않으면 날수가 갈린 대상을 적었어도 의심하지 않는다
            return []
        rest = reason
        for x in found:                                 # 날수를 확인한 이름(앞선 진단일부터 세는 것, 계약일로 정한 것)은 뺀다. 더 긴 이름의 꼬리는 남긴다
            rest = re.sub(r"(?<![가-힣A-Za-z0-9])" + r"[\s“”\"]*".join(map(re.escape, x)), "", rest)
        names, unnamed = _starts_in(rest)
        said = {_squash(q) for q in _QUOTED.findall(reason)}
        if any(_start_named(x, reason) if x.endswith(UNNAMED) else x in said for x in self.split):
            return [_SPLIT_DAYS]
        if names:
            return [_UNREAD_NAME]
        if not unnamed:
            return []
        if self.unread:
            return [_UNREAD_NOTE]
        return [] if self.as_main or self.targets or any(d for _, d in self.named) else [_NO_DAYS]

    def check(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        """면책일수, 보장개시일, 기준가입금액만원의 근거와, 두 판독이 함께 빠뜨리기 쉬운 값."""
        self._check_wait(cover, v, unknown, problems, marks)
        self._check_missed(cover, v, unknown, marks)
        if v.get("꼴") == "금액" and _num(v.get("기준가입금액만원")) and "기준가입금액만원" not in unknown and self.base is not None:
            if not _BASE_MONEY.search(self.base):
                marks.append("기준 줄에 기준 가입금액의 금액이 없음")
            elif not _money_in(float(v["기준가입금액만원"]), [self.base]):
                problems.append(f"숫자없음: 기준가입금액만원 {v['기준가입금액만원']:g} (기준 줄의 금액과 다름)")

    def _check_missed(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        """그 회사 표기에서 기본 검사(reader_rows.missed_marks 따위)가 잡지 못하는 빠진 값."""
        limits = v.get("한도") or []
        if "한도" not in unknown:
            if not limits and (_UP_TO.search(cover.reason) or _ONLY_ONCE.search(cover.reason)):
                marks.append("빠진 값: 한도를 가리키는 말(최대 N회 지급, 지급사유에 대하여 N회만 지급)이 있는데 한도가 비어 있음")
            if self.stay and v.get("지급단위") == "1일당" and not any(x["앞말"] == "1회입원당" and x["수"] == self.stay for x in limits):
                marks.append(f"빠진 값: 풀이 문단에 1회 입원당 {self.stay}일 한도가 있는데 한도에 없음")
        if v.get("감액") and not {"감액", "감액예외"} & unknown and self.renewed_whole \
                and not any("갱신" in (e.get("대상") or "") for e in v.get("감액예외") or []):
            marks.append("빠진 값: 풀이 문단에 갱신계약에는 감액 없이 지급한다는 문장이 있는데 감액예외에 갱신계약이 없음")
        if v.get("감액") and not {"감액", "감액대상"} & unknown and not v.get("감액대상") and _NOT_ACCIDENT.search(_squash(cover.amount)):
            marks.append("빠진 값: 재해 이외의 원인일 때만 감액하는데 감액대상이 비어 있음")
        if v.get("꼴") in ("금액", "가입금액비율") and "지급단위" not in unknown and not v.get("지급단위") and _VISIT.search(_squash(cover.reason)):
            marks.append("빠진 값: 지급사유에 통원 1회당이 있는데 지급단위가 비어 있음")

    def _check_wait(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        if "면책일수" in unknown:
            return
        days, name = v.get("면책일수", 0), _word(v.get("보장개시일", ""))
        found = self.candidates(cover.reason)
        known = {x: next(iter(d)) for x, d in found.items() if len(d) == 1}
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if "보장개시일" in unknown:
            if days and days not in known.values():
                problems.append(f"숫자없음: 면책일수 {days} (그 특약의 풀이 문단이 정한 날수가 아님)")
            return
        if name and not _start_named(name, cover.reason):
            problems.append("낱말없음: 보장개시일")
        elif days and name not in known:
            problems.append(f"숫자없음: 면책일수 {days} (그 특약의 풀이 문단이 그 보장개시일의 날수를 정하지 않음)")
        elif days and known[name] != days:
            problems.append(f"숫자없음: 면책일수 {days} (풀이 문단의 그 보장개시일은 {known[name]}일)")
        if days:
            return
        shown = sorted({d for x in found.values() for d in x if d})
        if shown:
            marks.append(f"지급사유 본문이 보장개시일을 가리키는데 면책일수가 0 ({', '.join(map(str, shown))}일)")
        elif not name and any(x in self.later for x in found):
            marks.append("지급사유가 앞선 진단일부터 세는 보장개시일을 가리키는데 보장개시일 이름이 비어 있음")
        else:
            marks.extend(self._zero_doubts(cover.reason, found))


def rules_of(notes: Sequence[str]) -> HouseRules:
    """풀이 문단과 기준 줄에서 읽은 기준. 한 이름이나 대상에 날수가 둘 이상이면 날수를 받지 않고 split에 적는다."""
    days: dict[tuple[str, str], set[int]] = {}
    later: list[str] = []
    as_main, base, stay, whole, unread = False, None, None, False, False
    for note in notes:
        line = _BASE.match(_squash(note))
        if line and "\n" not in note.strip():
            base = line.group(1)
            continue
        said = _squash(note)
        found = _STAY_DAYS.search(said)
        stay = int(found.group(1)) if found else stay
        whole = whole or _RENEWED_WHOLE.search(said) is not None
        for sentence in _sentences(note):
            same = _SAME_AS_MAIN.search(sentence) is not None
            as_main = as_main or same
            left = sentence                                         # 읽은 부분을 뺀 나머지. 한 문장이 대상마다 날수를 이어 적기도 한다
            for m in _START_WORD.finditer(sentence):
                kind, name = _subject(sentence[:m.start()])
                rest = sentence[m.end():]
                counted = _FROM_CONTRACT.match(rest)
                left = left.replace(m.group() + (counted.group() if counted else ""), "", 1)
                if kind and counted:
                    days.setdefault((kind, name), set()).add(table_rules._days(int(counted.group(1)), counted.group(2)))
                elif kind == "이름" and _FROM_DIAGNOSIS.match(rest):
                    later.append(name)
                elif kind == "이름" and _AT_CONTRACT.match(rest):
                    days.setdefault((kind, name), set()).add(0)
                elif not (same or _AT_CONTRACT.match(rest) or _AFTER_REVIVAL.match(rest)):
                    unread = True
            unread = unread or ("면제" not in left and _MAYBE_START.search(left) is not None)

    def pairs(kind: str) -> tuple[tuple[str, int], ...]:
        return tuple(sorted((name, next(iter(d))) for (k, name), d in days.items() if k == kind and len(d) == 1))
    split = tuple(sorted({name for (_, name), d in days.items() if len(d) > 1}))
    return HouseRules(pairs("이름"), pairs("대상"), tuple(dict.fromkeys(later)), as_main, stay, whole, split, unread, base)


def with_rules(pieces: Sequence[PieceView], layout: Any) -> list[PieceView]:
    """추출 단위마다 그 풀이 문단에서 읽은 기준을 붙인다. 다른 회사 형식은 그대로다."""
    if not getattr(layout, "house_rules", False):
        return list(pieces)
    return [replace(p, house=rules_of(p.notes)) for p in pieces]
