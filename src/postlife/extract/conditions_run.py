"""가입조건·결합 제약 추출의 전체 흐름: 절 찾기 → 추출 → 코드 대조 → 판정 → 재추출 → 행 만들기."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Callable

from .. import config, ids
from ..gemini import GeminiError, GeminiTruncated, truncation_retry_limit
from ..worklog import WorkLog
from . import conditions as C
from . import verify as V

TAB_OF = {"가입나이": "sys_가입조건", "가입한도": "sys_가입조건", "결합제약": "sys_결합제약"}


def _about(problem: str, key: str) -> bool:
    """문제 문장이 그 항목의 것인가. conditions.parse가 적는 문제는 "…: 항목 키"로 끝난다.

    키가 문장 어딘가에 들어 있는지만 보면, 이름이 더 긴 다른 항목의 문제("…: 가특약(1종)")가 "가특약" 항목의 것으로 잡힌다.
    """
    return problem.endswith(f": {key}")


# 빠진 것을 다음 추출에 알리는 문장. 지시문에는 앞의 여덟 문장만 들어가므로 한 문장으로 묶어 맨 앞에 둔다
GAP_TEXT = {"가입나이": "원문에 가입나이 표가 있는데 항목이 없는 대상이 있음. 주계약뿐 아니라 이 특약들의 줄도 빠짐없이 옮김: {names}",
            "가입한도": "가입할 수 있는 나이인데 한도 항목이 없는 구간이 있음. 나이 구간 줄이 어느 종의 것인지 다시 확인함: {names}"}


@dataclass
class _Shot:
    ex: C.Extracted
    probs: dict[str, dict[str, float]]
    literal: dict[str, list[str]]
    gaps: list[str] = field(default_factory=list)    # 원문에는 있는데 항목이 없는 대상(C.age_gaps)이나 나이 구간(C.limit_gaps)

    def flawed(self, key: str) -> bool:
        return bool(self.literal.get(key)) or any(_about(p, key) for p in self.ex.problems)

    def band(self, key: str, thresholds: dict[str, float]) -> tuple[str, str, float]:
        return V.classify(self.probs.get(key, {}), thresholds)

    def score(self, thresholds: dict[str, float]) -> tuple[int, int, float]:
        """작을수록 낫다. 급부 추출과 같은 기준: (틀렸다고 볼 항목 수, 사람이 볼 항목 수, -가장 낮은 확률)."""
        keys = [i.key for i in self.ex.items]
        bands = {k: self.band(k, thresholds)[0] for k in keys}
        hard = sum(1 for k in keys if self.flawed(k) or bands[k] == "재추출")
        hard += sum(1 for p in self.ex.problems if not any(_about(p, k) for k in keys))
        hard += len(self.gaps)      # 빠뜨린 대상도 틀린 항목으로 센다. 세지 않으면 표를 통째로 빠뜨린 답이 항목이 적어 더 나은 답이 된다
        soft = sum(1 for k in keys if bands[k] == "검토" and not self.flawed(k))
        return (hard, soft, -V.worst(self.probs))

    @property
    def empty(self) -> bool:
        """가입나이·가입한도 절에서 항목이 하나도 없는가. 이 절들에는 줄이 적어도 하나 있으므로 0건은 잘못 뽑은 것이다.

        결합제약은 옮길 제약이 없는 절도 있어 0건이 맞는 답일 수 있다.
        """
        return not self.ex.items and self.ex.kind != "결합제약"

    def needs_retry(self, thresholds: dict[str, float]) -> bool:
        return self.empty or self.score(thresholds)[0] > 0

    def feedback(self, thresholds: dict[str, float]) -> list[str]:
        out = [GAP_TEXT[self.ex.kind].format(names=", ".join(self.gaps[:40]))] if self.gaps else []
        out += self.ex.problems
        for item in self.ex.items:
            if self.literal.get(item.key):
                out.append(f"'{item.key}' 항목의 {', '.join(self.literal[item.key])}이(가) 원문에 그 글자로 없음. 원문 글자 그대로만 옮김")
            band, name, _ = self.band(item.key, thresholds)
            if band == "재추출":
                out.append(f"'{item.key}' 항목의 {name}이(가) 원문과 맞지 않아 보임")
        return out


def run_section(gemini: Any, kind: str, section: C.Section, thresholds: dict[str, float], log: WorkLog,
                target: str, budget: dict[str, int], near_names: frozenset[str] = frozenset(),
                fill: Callable[[C.Extracted], None] | None = None,
                gaps: Callable[[C.Extracted], list[str]] | None = None) -> _Shot | None:
    """한 절을 뽑는다. 값이 의심스러우면 다른 모델로, 그래도 안 되면 상위 모델로 다시 뽑아 더 나은 쪽을 쓴다.

    near_names: 기본계약 표 하나만 넣은 절의 주계약 이름(C.literal_problems). 이 이름과 겹치는 이름은 원문 대조에서 이름 칸을 보지 않는다.
    fill: 판정 앞에 항목의 빈칸을 원문에서 채우는 함수(C.fill_scopes). gaps: 빠진 대상이나 나이 구간을 찾는 함수(C.age_gaps, C.limit_gaps).
    """
    best: _Shot | None = None
    for model in (config.MODEL_EXTRACT, config.MODEL_EXTRACT_ALT, config.MODEL_SUMMARY):
        if best is not None and not best.needs_retry(thresholds):
            break
        if model == config.MODEL_SUMMARY:
            if budget.get("상위모델", 0) <= 0:
                break
            budget["상위모델"] -= 1
        stage = "추출" if best is None else "재추출"
        raised: int | None = None      # 응답이 잘려 같은 모델로 다시 요청했으면 그때 쓴 출력 상한
        try:
            feedback = best.feedback(thresholds) if best else None
            try:
                ex = C.extract(gemini, kind, section, model, feedback)
            except GeminiTruncated as e:
                # 출력 상한에서 잘렸으면 다음 모델로 넘기기 전에 같은 모델로 상한만 올려 한 번 더 요청한다(모델마다 한 번).
                # 다시 요청해도 실패하면 아래 except에서 지금처럼 다음 모델로 넘어간다
                raised = truncation_retry_limit(e)
                if raised is None:
                    raise
                log.add(stage, target, "보류", f"{kind} 절 응답이 출력 상한에서 잘림. 출력 상한 {raised:,}로 올려 같은 모델로 "
                        f"다시 요청: {str(e)[:200]}", model=model)
                ex = C.extract(gemini, kind, section, model, feedback, max_output_tokens=raised)
            if fill:
                fill(ex)
            got = _Shot(ex, C.judge(gemini, ex, config.MODEL_DECIDE) if ex.items else {}, C.literal_problems(ex, near_names),
                        gaps(ex) if gaps and ex.items else [])
        except (GeminiError, ValueError, KeyError) as e:
            again = f"(출력 상한 {raised:,}로 올려 다시 요청한 뒤)" if raised else ""
            log.add(stage, target, "보류", f"{kind} 절 호출 실패{again}: {str(e)[:200]}", model=model)
            continue
        if best is None:
            best = got
            log.add("추출", target, "통과", f"{kind} 절({section.first_page}~{section.last_page}쪽): 항목 {len(ex.items)}건" +
                    (f", 형식 문제 {len(ex.problems)}건" if ex.problems else "") +
                    (f", 빠진 대상이나 구간 {len(got.gaps)}건" if got.gaps else "") +
                    (f", 출력 상한 {raised:,}로 다시 요청한 답" if raised else ""), model=model)
            continue
        was, now = best.score(thresholds), got.score(thresholds)
        better = bool(got.ex.items) and (best.empty or now < was)
        log.add("재추출", target, "통과" if better else "반려",
                f"{kind} 절: 틀렸다고 볼 항목 {was[0]}건 → {now[0]}건, 사람이 볼 항목 {was[1]}건 → {now[1]}건. " +
                ("다시 뽑은 값으로 바꿈" if better else "앞선 값을 유지") +
                (f" (출력 상한 {raised:,}로 다시 요청한 답)" if raised else ""), model=model, prob=V.worst(got.probs),
                before=f"항목 {len(best.ex.items)}건", after=f"항목 {len(got.ex.items)}건")
        if better:
            best = got
    return best


@dataclass
class Result:
    conditions: list[dict[str, Any]] = field(default_factory=list)
    constraints: list[dict[str, Any]] = field(default_factory=list)
    amounts: dict[str, tuple[float, float]] = field(default_factory=dict)
    logs: list[dict[str, Any]] = field(default_factory=list)
    review: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    shots: dict[str, _Shot] = field(default_factory=dict)


KINDS = ("가입나이", "가입한도", "결합제약")


def _gap_finder(kind: str, targets: list[C.Target], ages: list[C.AgeItem]) -> Callable[[C.Extracted], list[str]] | None:
    """절에서 빠진 것을 찾는 함수. 가입한도는 앞서 뽑은 가입나이(ages)의 구간마다 한도가 있는지 본다."""
    if kind == "가입나이":
        return lambda ex: C.age_gaps(targets, ex.items, ex.section.text)
    if kind == "가입한도" and ages:
        return lambda ex: C.limit_gaps(targets, ages, ex.items)
    return None


def run(gemini: Any, method_pages: dict[int, str], summary_pages: dict[int, str] | None, targets: list[C.Target],
        now: datetime, thresholds: dict[str, float], budget: dict[str, int] | None = None,
        kinds: tuple[str, ...] = KINDS, scope: str | None = None, main_only: bool = False,
        prior: dict[str, _Shot] | None = None) -> Result:
    """사업방법서 한 건(과 그 요약서의 자격요건 절)을 처리한다. targets는 이 문서를 함께 쓰는 종형들.

    kinds: 뽑을 절의 종류. 관문전용 종형은 주계약만 두므로 가입나이와 가입한도만 뽑는다(결합제약 절은 모델을 부르지 않는다).
    scope: 절이 종별 항목("가. 간편고지", "라. 8종")으로 나뉜 문서에서 볼 항목의 이름(conditions.method_sections).
    main_only: 가입나이 절에서 기본계약 줄만 남긴다(conditions.main_section). 특약 줄이 수백 개인 표(삼성화재)에서 주계약 가입조건만
    뽑을 때 쓴다. 기본계약 표를 찾지 못하면 가입나이 절을 뽑지 않는다(특약 줄까지 든 큰 절을 모델에 넣지 않는다).
    모델에 넣는 글이 기본계약 표 하나뿐이므로, 그 표에서 뽑은 가입나이 항목은 이름이 조금 달라도 주계약 이름(시트의 주계약 행 이름과
    기본계약 표의 계약 이름)과 conditions.near_main으로 겹치면 주계약으로 본다. 겹치지 않는 이름은 지금처럼 행으로 만들지 않는다.
    prior: 같은 사업방법서를 앞서 처리한 결과의 shots. 절의 글자가 같고 이 종형들에 빠진 것이 없으면 모델을 다시 부르지 않고 그 결과를 쓴다.
    """
    budget = budget if budget is not None else {"상위모델": 0}
    result = Result()
    # 여러 가입유형을 한 표에 담은 문서(가입최고나이 표)는 대상 종형의 줄 묶음만 남긴다. 그런 표가 없는 문서는 절이 그대로다
    sections = C.method_sections(method_pages, scope=scope, types=[t.variant_name for t in targets])
    found = set(sections)
    near: frozenset[str] = frozenset()      # 기본계약 표 하나만 넣은 가입나이 절에서 이름을 느슨하게 견줄 주계약 이름
    if main_only and "가입나이" in sections and "가입나이" in kinds:
        main = C.main_section(method_pages, scope)
        if main:
            sections["가입나이"] = main
            # 기본계약 표의 계약 이름도 주계약으로 찾는다. 급부 표에서 읽은 주계약 이름과 글자가 다를 수 있다
            alias = C.main_name(main)
            key = {ids.rider_lineage_key(alias)} if alias else set()
            # 모델이 대괄호 표시를 빼고 옮긴 이름("[건강]상해 사망" → "건강상해 사망")도 주계약으로 찾는다
            targets = [replace(t, aliases=t.aliases | key,
                               near_names=frozenset(n for n in (t.main_name, alias) if n)) for t in targets]
            near = frozenset().union(*(t.near_names for t in targets))
        else:
            del sections["가입나이"]
            result.notes.append("가입나이 절에서 기본계약 표를 찾지 못해 가입나이를 뽑지 않음")
    anchor = targets[0].variant_id
    logs = {tab: WorkLog(now, tab) for tab in ("sys_가입조건", "sys_결합제약")}

    jobs: list[tuple[str, str, C.Section]] = []
    # 사업방법서에 가입한도 절이 없으면 요약서 자격요건 절의 "가입한도" 항목에서 읽는다
    summary_limits = C.eligibility_limits(summary_pages) if summary_pages and "가입한도" not in sections else None
    for kind in ("가입나이", "가입한도"):
        if kind not in kinds:
            continue
        if kind in sections:
            jobs.append((kind, kind, sections[kind]))
        elif kind == "가입한도" and summary_limits:
            jobs.append((kind, "가입한도(요약서)", summary_limits))
        elif not (kind == "가입나이" and main_only and "가입나이" in found):
            result.notes.append(f"사업방법서에서 {kind} 절을 찾지 못함")
    # 제약은 사업방법서의 가입한도·특약부가 절과 요약서의 자격요건 절에 흩어져 있다
    rule_parts = [sections[k] for k in ("가입한도", "특약부가") if k in sections] if "결합제약" in kinds else []
    if rule_parts and all(C.says_none(s) for s in rule_parts):
        # "해당 없음"만 적힌 절은 옮길 것이 없다. 모델을 부르지 않고, 절을 확인했다는 기록만 남긴다
        pages = f"{rule_parts[0].first_page}~{rule_parts[-1].last_page}쪽"
        logs["sys_결합제약"].add("코드대조", f"{anchor}:결합제약(사업방법서)", "통과",
                              f"사업방법서의 의무가입 절({pages})에 '해당 없음'이라고만 적혀 있어 옮길 제약이 없음")
        rule_parts = []
    if rule_parts:
        jobs.append(("결합제약", "결합제약(사업방법서)", C.Section(
            "결합제약", "\n".join(s.text for s in rule_parts), rule_parts[0].first_page, rule_parts[-1].last_page)))
    eligible = C.eligibility_section(summary_pages) if summary_pages and "결합제약" in kinds else None
    if eligible:
        jobs.append(("결합제약", "결합제약(요약서)", C.Section("결합제약", eligible.text, eligible.first_page, eligible.last_page)))

    items: dict[str, list[Any]] = {"가입나이": [], "가입한도": [], "결합제약": []}
    dropped: list[tuple[str, Any, str, str, float]] = []      # (종류, 항목, 절 이름, 칸, 확률)
    status: dict[str, tuple[str, str, float, int]] = {}           # 항목 키 → (구간, 칸, 확률, 쪽)
    for kind, label, section in jobs:
        log = logs[TAB_OF[kind]]
        gaps = _gap_finder(kind, targets, items["가입나이"])
        old_shot = (prior or {}).get(label)
        if old_shot and not old_shot.empty and old_shot.ex.section.text == section.text and not (gaps and gaps(old_shot.ex)):
            shot: _Shot | None = replace(old_shot, gaps=[])
            log.add("추출", f"{anchor}:{label}", "통과", f"{kind} 절({section.first_page}~{section.last_page}쪽): 같은 사업방법서의 같은 절을 앞서 "
                    f"뽑은 결과(항목 {len(old_shot.ex.items)}건)를 다시 씀. 모델을 부르지 않음", model=old_shot.ex.model)
        else:
            shot = run_section(gemini, kind, section, thresholds, log, f"{anchor}:{label}", budget,
                               near if kind == "가입나이" else frozenset(), lambda ex: C.fill_scopes(ex, targets), gaps)
        if shot is None:
            result.notes.append(f"{label} 절을 뽑지 못함")
            continue
        result.shots[label] = shot
        if shot.empty:
            result.notes.append(f"{label} 절에서 항목을 하나도 뽑지 못함")
        if shot.gaps:           # 다시 뽑아도 남은 것. 행이 없거나 구간 한도가 빈 채로 시트에 가므로 조용히 넘기지 않는다
            text = f"{label} 절에서 뽑지 못한 {'대상' if kind == '가입나이' else '나이 구간'} {len(shot.gaps)}건: {', '.join(shot.gaps)}"
            result.notes.append(text)
            log.add("코드대조", f"{anchor}:{label}", "보류", text[:400])
        for item in shot.ex.items:
            band, name, low = shot.band(item.key, thresholds)
            if band == "확정" and shot.flawed(item.key):
                band, name = "검토", ", ".join(shot.literal.get(item.key, [])) or name
            # 같은 항목이 두 절(사업방법서와 요약서)에서 나오기도 한다. 한쪽이라도 행으로 만들면 그쪽 판정을 남긴다:
            # 행으로 만든 것들 가운데서는 검토가 확정을 덮고, 재추출은 행으로 만든 쪽의 판정을 덮지 않는다
            old = status.get(item.key)
            if old is None or old[0] == "재추출" or band == "검토":
                status[item.key] = (band, name, low, section.first_page)
            if band != "재추출":          # 다시 뽑아도 재추출 구간인 항목은 행으로 만들지 않는다
                items[kind].append(item)
            else:
                dropped.append((kind, item, label, name, low))
    # 한 절에서는 재추출 구간이었지만 다른 절에서 뽑은 같은 항목으로 행을 만든 것은 "시트에 쓰지 않음"이 아니다
    shadowed = [d for d in dropped if status[d[1].key][0] != "재추출"]
    dropped = [d for d in dropped if status[d[1].key][0] == "재추출"]

    built = C.build_rows(targets, items["가입나이"], items["가입한도"], items["결합제약"])
    result.conditions, result.constraints, result.amounts = built.conditions, built.constraints, built.amounts
    result.notes += built.notes

    # 항목마다 판정 결과를 남긴다. 대상행ID는 그 항목이 만든 첫 행.
    first_row: dict[str, str] = {}
    for row_id, keys in built.origin.items():
        for key in keys:
            first_row.setdefault(key, row_id)
    for kind in items:
        log = logs[TAB_OF[kind]]
        for item in items[kind]:
            band, name, low, page = status[item.key]
            target = first_row.get(item.key, f"{anchor}:{item.key}"[:120])
            if band == "확정":
                log.add("판정", target, "통과", f"{kind}: {item.key}"[:200], model=config.MODEL_DECIDE, prob=low, column=name)
            else:
                log.add("판정", target, "반려" if band == "재추출" else "보류", f"{kind}: {item.key} — {name} 확인 필요"[:300],
                        model=config.MODEL_DECIDE, prob=low, column=name)
                log.add("사람검토이관", target, "보류", f"{kind} {item.key}: {name} 확인 필요 (근거 {page}쪽)"[:300],
                        model=config.MODEL_DECIDE, prob=low, column=name)
                result.review.append(f"- {kind} · {item.key}: {name} {low:.2f} ({page}쪽)")
    for kind, item, label, name, low in shadowed:
        logs[TAB_OF[kind]].add("판정", first_row.get(item.key, f"{anchor}:{item.key}"[:120]), "반려",
                               f"{kind}: {item.key} — {label} 절에서는 원문과 맞지 않아 보임. 다른 절에서 뽑은 같은 항목으로 시트에 씀"[:300],
                               model=config.MODEL_DECIDE, prob=low, column=name)
    for kind, item, _, _, _ in dropped:
        band, name, low, page = status[item.key]
        target = f"{anchor}:{item.key}"[:120]
        logs[TAB_OF[kind]].add("판정", target, "반려", f"{kind}: {item.key} — 다시 뽑아도 원문과 맞지 않아 보여 시트에 쓰지 않음"[:300],
                               model=config.MODEL_DECIDE, prob=low, column=name)
        logs[TAB_OF[kind]].add("사람검토이관", target, "보류", f"{kind} {item.key}: 시트에 쓰지 않음. {name} 확인 필요 (근거 {page}쪽)"[:300],
                               model=config.MODEL_DECIDE, prob=low, column=name)
        result.review.append(f"- {kind} · {item.key}: 시트에 쓰지 않음, {name} {low:.2f} ({page}쪽)")
    result.logs = logs["sys_가입조건"].rows + logs["sys_결합제약"].rows
    bands = [s[0] for s in status.values()]
    result.stats = {"항목": len(bands), "확정": bands.count("확정"), "검토": bands.count("검토"), "제외": bands.count("재추출"),
                    "가입조건 행": len(result.conditions), "결합제약 행": len(result.constraints)}
    return result
