"""흥국생명 요약서의 추출 단위에 붙이는 회사 기준: 면책 날수의 근거, 표마다의 기준 가입금액, 갱신 여부, 기계 검사가 볼 글자.

회사 형식(blocks.LifeLayout)의 counted_starts가 켜진 회사에서만 붙이고(with_rules), 다른 회사의 추출 단위는 받은 그대로 돌려준다.
붙인 값(PieceView.house)은 추출 단위의 지문에 들어가지 않는다. 교차 검증(scripts/compare_readers.py)과 적재(scripts/load_reader_product.py)가
함께 쓰고, 기계 검사(reader_rows.machine_checks)는 이 값이 있으면 면책 검사를 HeungkukRules.check로 바꾼다(메트라이프생명과 같은 자리).

이 회사 문서에서 다른 것
- 면책 날수를 표 안에 적지 않고 특약의 풀이 문단에서 이름("가나보장개시일")과 함께 정한다. 날수를 "N일이 되는 날의 다음날"로 적고(다른 회사는 "지난
  날의 다음날"), "계약일부터 계약일을 포함하여", "만 1년"으로 적은 특약도 있다. 모두 N일로 읽는다.
- 판독 값의 이름이 지급사유에 있고 날수가 그 이름의 날수일 때만 받는다. 지급금액 칸의 "1년 미만"(감액)과 다른 특약의 날수는 근거가 아니다.
- 재진단암과 두 번째, 세 번째 암의 보장개시일은 앞선 진단확정일부터 센다. 계약일부터 세는 면책이 아니므로, 그 특약의 풀이 문단이 계약일부터의
  날수를 따로 정했으면 그 날수, 정하지 않았으면 0만 받는다(현대해상, 메트라이프생명과 같은 기준).
- 당뇨병진단 특약의 지급사유와 풀이 문단은 같은 보장개시일을 다른 이름으로 적는다(_ALIASES). 지급사유의 이름으로 받는다.
- 기준 가입금액이 유형과 종마다 다르다. 다른 유형의 기준 줄도 같은 특약의 주석에 있으므로 그 세부보장의 적용범위에 걸린 기준 줄과만 대조한다.
  천 단위 구분을 쉼표 대신 마침표로 적은 기준 줄이 있다("1.000만원").
- 다사랑통합보험 요약서는 급부 절이 갱신형 구간과 비갱신형 구간으로 나뉜다. 갱신형 구간에는 이름에 갱신형 표시가 없는 특약이 있어 구간으로 정한다.
- 지급금액 칸의 기간 머리가 빠진 표가 하나 있다(_UNLABELED). 감액 기간은 급부 절 뒤의 특약별 안내에만 있다.
- "10년 미만"과 "10년 이후"로 금액이 갈리는 표(체증형, 체감형)의 기간은 감액이 아니고, "최초 N회 보증지급"과 골절의 "동일재해에 의한 경우 1회"는 지급 한도가 아니다.
  기계 검사가 볼 글에서 바꾸거나 뗀다(view). 금액 하나로 적은 값은 따로 표시한다.
- 지급단위는 모두 지급사유 끝의 괄호에 있고, 보험금 지급기간 동안 이어지는 감액과 누적 지급일수의 상한은 풀이 문단에만 있다. 두 판독이 함께
  빠뜨리면 비교로는 드러나지 않으므로 표시한다(_check_missed).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any, Mapping, Sequence

from . import blocks, table_rules
from .reader_rows import AMOUNT, MISSED, NO_ROW, RATIO, CoverView, PieceView, _squash, _start_named, _word

UNNAMED = "보장개시일"            # 이름 없이 적힌 보장개시일. 계약일부터 보장하는 것으로 본다(면책 0)

_COUNTED = re.compile(r"(?<![가-힣])(?P<name>[가-힣]+(?:\([가-힣]+\))?보장개시일)[”\"]?은\s*(?:보험)?계약일\s*(?:\(부활\(효력회복\)일\))?\s*(?:로)?부터\s*"
                      r"(?:그\s*날|계약일)을\s*포함하여\s*(?:만\s*)?(?P<n>\d+)\s*(?P<unit>일|개월|년)이\s*되는\s*날의\s*다음\s*날")
# 보장개시일의 이름(하나이거나 "및"으로 이은 둘) 뒤에 아래와 같다는 말만 있는 줄. 그 아래에 앞선 진단확정일부터 세는 기간이 이어진다
_LATER = re.compile(r"(?:^|\s)(?P<names>[가-힣]+(?: [가-힣]+)*) 보장개시일은 다음과 같습니다")
_SENTENCE = re.compile(r"(?<=다)\.\s*|\n")
# 보장개시일의 날수를 정하는 것으로 보이는데 _COUNTED가 읽지 못한 문장. 부활한 계약의 날수("부활…일부터"만 있는 문장)는 뺀다
_MAYBE = re.compile(r"보장개시일.*\d+(?:일|개월|년)이(?:되는|지난)날")
_REVIVED = re.compile(r"^(?:다만,)?(?:계약을)?부활")
# 재해가 원인이면 이름 붙은 보장개시일을 계약일로 한다는 문장(치매 특약)
_ACCIDENT = re.compile(r"재해.*(?:보험)?계약일(?:\(부활\(효력회복\)일\))?을“?[가-힣]*보장개시일”?로합니다")
_ALIASES = {"당뇨병보장개시일": "당뇨보장개시일"}
# 지급사유가 가리키는 보장개시일의 이름: 붙여 쓴 이름과, 질병 이름 뒤에 띄어 쓴 이름("재진단암 보장개시일")
_NAMED = re.compile(r"(?<![가-힣)])([가-힣]+(?:\([가-힣]+\))?보장개시일)|((?:[가-힣]+ )*?[가-힣]*(?:암|병|증|치매|질환|포진|결석|고혈압|당뇨) 보장개시일)")
_PLAIN = re.compile(r"(?:^|중|가|의\s*경우|이나|거나|및|또는)\s*보장개시일")          # 이름 없는 보장개시일

_BASE = re.compile(r"^\[\s*기준\s*[:：](.*)\]$")
_BASE_KIND = re.compile(r"^\s*(\d+)종")
_BASE_MONEY = re.compile(r"(\d[\d,.]*)\s*만\s*원")
_NAME_KIND = re.compile(r"(\d+)종")

# 지급금액 칸이 둘로 갈렸는데 기간 머리가 없는 표: 특약 이름(빈칸을 뗀 글) → 두 칸의 기간. 3N5간편 요약서 PDF 10쪽의 표이고, 40쪽 안내가 이 특약의
# 1종, 2종, 3종은 계약일부터 1년이 되기 전에 가입금액의 절반만 준다고 적는다. 통합보험 요약서의 같은 표(78쪽)에는 같은 기간 머리가 있다
_UNLABELED = {"(무)간편한통합항암약물방사선치료(전이암포함)특약S": ("1년 미만", "1년 이후")}

# 아래는 빈칸을 뗀 지급금액 칸에서 찾는다
_CUT_TAIL = re.compile(r"다만,(?:보험)?계약일(?:로)?부터\d+년(?:미만|이지난|이되는).*?\d+(?:%|만원)")
_NOT_ACCIDENT = re.compile(r"재해이외의")
_CUT_LINE = re.compile(r"^(\d+)(년|개월|일)(?:미만|이내)[^:]*:([\d,.]+)만원$")
_PAID_LINE = re.compile(r"^[^:]*:([\d,.]+)만원$")
_ASIDE = re.compile(r"※다만[^\n]*?(\d+(?:\.\d+)?)%지급$")           # 금액 뒤에 붙은, 일부 대상의 비율("※ 다만 가나이면 가입금액의 6% 지급")
_TEN_YEARS = re.compile(r"(?m)^10년 미만(?=:)(?=[^\n]*\n10년 이후:)")
_FIRST_TEN = "앞 10년"             # view가 위 머리를 바꿔 적는 말. "N년 미만"이 아니라 감액을 가리키는 말로 걸리지 않는다
# 지급 한도가 아닌 횟수: 종신까지 주는 생활자금의 보증 횟수와, 한 재해의 여러 골절을 한 번으로 세는 단서(NH농협생명, 메트라이프생명과 같은 기준)
_NOT_LIMIT = re.compile(r"최초\s*\d+회\s*보증\s*지급|동일\s*재해에\s*의한\s*경우\s*1회에\s*한함")
_WITHIN = re.compile(r"진단확정일을포함하여\d+년이내")           # 연간 한도에 붙은 지급기간의 상한(빈칸을 뗀 지급사유에서)
_UNIT_SAID = re.compile(r"(?:수술|통원|입원|발생|치료|내원|사용)1(?:회|일)당|\(1일당")        # 지급사유 끝의 지급단위(빈칸을 뗀 글)
_REFUND = re.compile(r"\d+년미만[^\n]*이미납입한보험료지급")                               # 감액 기간에 이미 납입한 보험료만 주는 단서
_CUT_FOR_TERM = re.compile(r"보험금지급기간동안적용")                                      # 풀이 문단(빈칸을 뗀 글)
_TOTAL_DAYS = re.compile(r"누적지급일수가\d+일을초과")
_KIND_MONEY = re.compile(r"(\d+)천만원(?:한도)?형")                                        # 금액이 이름인 가입 유형


def _money(text: str) -> float:
    """만원 금액의 숫자. 뒤에 숫자 셋이 붙은 마침표는 천 단위 구분으로 읽는다("1.000" → 1000, "62.5" → 62.5)."""
    return float(re.sub(r"\.(?=\d{3}(?!\d))", "", text.replace(",", "")))


def _without(names: Sequence[str], text: str) -> str:
    for name in names:
        text = re.sub(r"[\s“”\"]*".join(map(re.escape, name)), " ", text)
    return text


@dataclass(frozen=True)
class HeungkukRules:
    """추출 단위 하나의 기준. 날수는 모두 계약일부터 센다. 이름은 빈칸을 뗀 글이다."""
    named: tuple[tuple[str, int], ...] = ()                    # 이름 붙은 보장개시일과 날수
    later: tuple[str, ...] = ()                                # 앞선 진단확정일부터 세는 보장개시일의 이름
    unread: bool = False                                       # 날수를 정하는 것으로 보이는데 읽지 못한 문장이나, 날수가 둘 이상인 이름이 있음
    accident: bool = False                                     # 재해가 원인이면 계약일부터 보장한다는 문장이 있음
    bases: tuple[tuple[str, tuple[str, ...]], ...] = ()        # 적용범위마다 걸린 기준 줄의 글
    labels: tuple[str, ...] = ()                               # 기간 머리가 없는 지급금액 칸들의 기간
    term_cut: bool = False                                     # 감액한 금액을 보험금 지급기간 동안 적용한다는 문장이 있음
    total_days: bool = False                                   # 같은 질병의 누적 지급일수 상한이 있음

    # -- 기계 검사가 부르는 것(reader_rows) ----------------------------------
    def view(self, cover: CoverView) -> CoverView:
        """기계 검사가 볼 세부보장. 기간 머리가 없는 지급금액 칸에 안내의 기간을 적고, 10년 전후로 갈린 금액의 머리를 감액과 구별되게 바꾸고, 지급 한도가
        아닌 횟수를 뗀다. 이름, 행에 적는 구절, 추출 단위의 지문은 원래 글을 쓴다."""
        amount = _TEN_YEARS.sub(_FIRST_TEN, cover.amount)
        for n, label in enumerate(self.labels, 1):
            amount = re.sub(rf"(?m)^하위 칸 {n}(?=:)", label, amount)
        reason = _NOT_LIMIT.sub("", cover.reason)
        return cover if (amount, reason) == (cover.amount, cover.reason) else replace(cover, amount=amount, reason=reason)

    def limit_patterns(self, x: Mapping[str, Any]) -> list[re.Pattern[str]]:
        return []

    def base_ok(self, cover: CoverView, value: float) -> bool:
        """기준 가입금액이 그 세부보장의 표에 걸린 기준 줄의 금액인가. 종마다 기준 줄이 따로인 표(분리형)는 세부보장 이름의 종과 맞춘다."""
        lines = dict(self.bases).get(_squash(cover.only), ())
        kind = _NAME_KIND.search(_squash(cover.name))
        own = [x for x in lines if kind and (m := _BASE_KIND.match(x)) and m.group(1) == kind.group(1)]
        return any(_money(m.group(1)) == value for x in own or lines for m in _BASE_MONEY.finditer(x))

    def cut_ratio(self, c: Mapping[str, Any], cover: CoverView) -> bool:
        """금액 없는 급부(체증형, 대상마다 비율이 다른 급부)의 감액 항목(보험금에 대한 비율)을 기간마다 적힌 금액으로 확인한다. "N년 미만: A만원" 줄과
        바로 다음 줄의 금액 B에서 기간이 같고 A÷B가 그 비율일 때만 참이다. 두 줄에 일부 대상의 비율이 덧붙어 있으면 그 비율끼리도 같아야 한다."""
        lines = [_squash(x) for x in (cover.amount or "").split("\n")]
        for line, after in zip(lines, lines[1:]):
            asides = [_ASIDE.search(x) for x in (line, after)]
            if any(asides):
                if not all(asides) or abs(float(asides[0].group(1)) / float(asides[1].group(1)) * 100 - float(c["값"])) >= 0.01:
                    continue
                line, after = (_ASIDE.sub("", x) for x in (line, after))
            cut, paid = _CUT_LINE.match(line), _PAID_LINE.match(after)
            if cut and paid and (int(cut.group(1)), cut.group(2)) == (c.get("기간"), c.get("단위")):
                return abs(_money(cut.group(3)) / _money(paid.group(1)) * 100 - float(c["값"])) < 0.01
        return False

    def candidates(self, reason: str) -> dict[str, int]:
        """지급사유가 가리키는 이름 붙은 보장개시일마다 계약일부터의 날수."""
        later = [x for x in self.later if _start_named(x, reason)]
        rest = _without(later, reason)
        known = dict(self.named)
        found = {name: days for name, days in known.items() if _start_named(name, rest)}
        found.update({name: known[other] for name, other in _ALIASES.items()
                      if name not in known and other in known and _start_named(name, rest)})
        return {**found, **{name: next((d for _, d in self.named if d), 0) for name in later}}

    def _unknown_names(self, reason: str, found: Mapping[str, int]) -> list[str]:
        """지급사유가 가리키는데 날수를 정한 문장을 읽지 못한 이름."""
        rest = _without(list(found), reason.replace("“", "").replace("”", ""))
        return [_squash(m.group(0)) for m in _NAMED.finditer(rest)]

    def check(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        self._check_wait(cover, v, unknown, problems, marks)
        self._check_missed(cover, v, unknown, marks)

    def _check_wait(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], problems: list[str], marks: list[str]) -> None:
        if "면책일수" in unknown:
            return
        days, name = v.get("면책일수", 0), _word(v.get("보장개시일", ""))
        found = self.candidates(cover.reason)
        if days > 1095:
            problems.append(f"범위: 면책일수 {days}")
        if "보장개시일" in unknown:
            if days and days not in found.values():
                problems.append(f"숫자없음: 면책일수 {days} (그 특약의 풀이 문단이 정한 날수가 아님)")
            return
        if name and not _start_named(name, cover.reason):
            problems.append("낱말없음: 보장개시일")
        elif days and name not in found:
            problems.append(f"숫자없음: 면책일수 {days} (그 특약의 풀이 문단이 그 보장개시일의 날수를 정하지 않음)")
        elif days and found[name] != days:
            problems.append(f"숫자없음: 면책일수 {days} (풀이 문단의 그 보장개시일은 {found[name]}일)")
        if days:
            plain = _PLAIN.search(_without([*found, *self.later], cover.reason))
            if (plain or self.accident) and "주의" not in unknown and "면책예외" not in (v.get("주의") or []):
                marks.append(f"{MISSED}: 계약일부터 보장하는 대상이나 원인이 함께 있는데 주의에 면책예외가 없음")
            return
        shown = sorted({d for d in found.values() if d})
        if shown:
            marks.append(f"지급사유 본문이 보장개시일을 가리키는데 면책일수가 0 ({', '.join(map(str, shown))}일)")
        elif found and not name:
            marks.append("지급사유가 앞선 진단일부터 세는 보장개시일을 가리키는데 보장개시일 이름이 비어 있음")
        elif self._unknown_names(cover.reason, found):
            marks.append("지급사유가 가리키는 이름의 보장개시일을 정한 문장을 풀이 문단에서 읽지 못했는데 면책일수가 0")
        elif self.unread and UNNAMED in _squash(cover.reason):
            marks.append("지급사유가 보장개시일을 가리키고 풀이 문단에 읽지 못한 보장개시일 문장이 있는데 면책일수가 0")

    def _check_missed(self, cover: CoverView, v: Mapping[str, Any], unknown: set[str], marks: list[str]) -> None:
        """두 판독이 함께 빠뜨리기 쉬운 값: 표 마지막 행의 감액 단서, 감액이 재해 이외의 원인에만 걸린다는 말, 연간 한도에 붙은 지급기간의 상한,
        지급사유 끝의 지급단위, 앞선 진단일부터 세는 보장개시일, 지급기간 동안 이어지는 감액, 누적 지급일수의 상한, 가입 유형의 이름과 금액이 다른 기준 가입금액."""
        amount, reason = _squash(cover.amount), _squash(cover.reason)
        paid, noted = v.get("꼴") in (RATIO, AMOUNT), v.get("주의") or []
        if paid and not v.get("지급단위") and "지급단위" not in unknown and _UNIT_SAID.search(reason):
            marks.append(f"{MISSED}: 지급사유에 지급단위가 있는데 지급단위가 비어 있음")
        if paid and _squash(_FIRST_TEN) + ":" in amount:
            marks.append("10년 전후로 금액이 다른데 금액 하나로 적음")
        if not v.get("감액") and "감액" not in unknown and _REFUND.search(amount):
            marks.append(f"{MISSED}: 일정 기간에는 이미 납입한 보험료만 준다는 단서가 있는데 감액이 모름이 아님")
        if "주의" not in unknown:
            if self.term_cut and v.get("감액") and _WITHIN.search(reason) and "지급기간중감액" not in noted:
                marks.append(f"{MISSED}: 감액이 보험금 지급기간 동안 이어지는데 주의에 지급기간중감액이 없음")
            if "그밖" not in noted and any(_start_named(x, cover.reason) for x in self.later):
                marks.append(f"{MISSED}: 앞선 진단일부터 세는 보장개시일인데 주의에 그밖이 없음")
            if self.total_days and "그밖" not in noted:
                marks.append(f"{MISSED}: 누적 지급일수의 상한이 풀이 문단에 있는데 주의에 그밖이 없음")
            kind = _KIND_MONEY.search(_squash(cover.only))
            base = v.get("기준가입금액만원")
            if paid and kind and base is not None and float(base) != int(kind.group(1)) * 1000 and "그밖" not in noted:
                marks.append(f"{MISSED}: 기준 가입금액이 가입 유형의 이름과 다른데 주의에 그밖이 없음")
        if v.get("꼴") in (RATIO, AMOUNT, NO_ROW) and not v.get("감액") and "감액" not in unknown and _CUT_TAIL.search(amount):
            marks.append(f"{MISSED}: 지급금액 끝에 감액 단서가 있는데 감액이 비어 있음")
        if v.get("감액") and not v.get("감액대상") and not {"감액", "감액대상"} & unknown and _NOT_ACCIDENT.search(amount):
            marks.append(f"{MISSED}: 재해 이외의 원인일 때만 감액하는데 감액대상이 비어 있음")
        if "주의" not in unknown and _WITHIN.search(reason) and "그밖" not in noted:
            marks.append(f"{MISSED}: 연간 한도에 지급기간의 상한이 있는데 주의에 그밖이 없음")


def rules_of(piece: PieceView, layout: Any) -> HeungkukRules:
    """주석(구분 줄, 기준 줄, 풀이 문단)에서 읽은 기준. 한 이름에 날수가 둘 이상이면 넣지 않고 unread를 켠다."""
    days: dict[str, set[int]] = {}
    later: list[str] = []
    bases: dict[str, list[str]] = {}
    unread = accident = term_cut = total_days = False
    scopes = blocks._Builder(layout)            # 추출 단위를 만들 때와 같은 방법으로 구분 줄을 쌓아 기준 줄의 적용범위를 정한다
    scope = ""
    for note in piece.notes:
        line = note.strip()
        if (got := scopes._scope_line(line)) is not None:
            scope = _squash(got)
            continue
        if base := _BASE.match(line):
            bases.setdefault(scope, []).append(base.group(1))
            continue
        for sentence in _SENTENCE.split(note):
            counted = list(_COUNTED.finditer(sentence))
            for m in counted:
                days.setdefault(m["name"], set()).add(table_rules._days(int(m["n"]), m["unit"]))
            if m := _LATER.search(sentence):
                later += [_squash(x) + UNNAMED for x in m["names"].split(" 및 ")]
            flat = _squash(sentence)
            unread = unread or (not counted and _MAYBE.search(flat) is not None and not _REVIVED.search(flat))
            accident = accident or _ACCIDENT.search(flat) is not None
            term_cut = term_cut or _CUT_FOR_TERM.search(flat) is not None
            total_days = total_days or _TOTAL_DAYS.search(flat) is not None
    named = tuple(sorted((name, next(iter(d))) for name, d in days.items() if len(d) == 1))
    return HeungkukRules(named, tuple(dict.fromkeys(later)), unread or len(named) < len(days), accident,
                         tuple((k, tuple(x)) for k, x in bases.items()), _UNLABELED.get(_squash(piece.title), ()), term_cut, total_days)


def with_rules(pieces: Sequence[PieceView], layout: Any) -> list[PieceView]:
    """추출 단위마다 그 주석에서 읽은 기준을 붙이고, 갱신형 구간의 특약에 갱신 여부를 붙인다. 다른 회사 형식은 그대로다.

    비갱신형 구간의 특약은 이름으로 정한다(구간 안에도 "(갱신형)" 특약이 있다)."""
    if not getattr(layout, "counted_starts", False):
        return list(pieces)
    return [replace(p, house=rules_of(p, layout), renewal=True if p.segment == "갱신형" else p.renewal) for p in pieces]
