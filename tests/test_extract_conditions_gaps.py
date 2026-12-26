"""가입조건 추출에서 빠진 대상과 잘못 옮긴 종 구분을 찾는 규칙.

우체국하나로OK보험 2609의 2026-11-26 실행에서 드러난 것들이다: 다시 뽑은 답이 특약 표를 통째로 빠뜨렸는데 항목이 적어 더 나은 답으로
뽑혔고, 인수기준비교 종형은 같은 절을 따로 물어 종 구분이 다른 답을 받았으며, 종신 종형에 다른 만기의 행이 들어갔다.
시험 글은 표가 글자로 풀린 모양만 본떠 직접 만든 것이다. 상품 이름과 숫자는 지어낸 것이다. 모델은 부르지 않는다.
"""
import json
from datetime import datetime

from postlife import config, ids
from postlife.extract import conditions as C
from postlife.extract import conditions_run as R
from postlife.extract import job
from postlife.extract import pipeline as P
from postlife.extract.segment import pages_from_text
from postlife.gemini import Answer
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore
from postlife.snapshot import KST

NOW = datetime(2026, 12, 26, 9, 0, tzinfo=KST)
METHOD = """
===== 3쪽 =====
2. 보험기간, 가입나이, 보험료 납입기간 및 보험료 납입주기 등
가. 주계약 1종(가형)
보험기간 가입나이 보험료 납입기간
만16~71세 10년납
종신,
만16~61세 20년납
80세,95세만기
나. 주계약 2종(나형)
가입나이
남자 여자
21~67세 21~71세 10년납
종신,
21~57세 21~61세 20년납
80세,95세만기
다. 무배당 모래특약N(비갱신형) 2609
1종(가형) 80,95세만기 만16~61세 20년납
2종(나형) 80,95세만기 21~57세 20년납
라. 무배당 자갈특약(20년갱신형) 2609
주계약 최초계약 20년 만16~71세 전기납 월 납
80세만기 갱신계약 1~20년 36~79세
주계약 최초계약 20년 만16~71세 전기납 월 납
95세만기 갱신계약 1~20년 36~94세
3. 보험가입금액의 한도
가. 주계약
상품유형 가입나이 보험가입금액의 한도 가입단위
1종(가형) - 100만원~300만원
66세 이하 100만원~300만원 50만원 단위
2종(나형)
67세 이상 100만원~200만원
4. 특약부가에 관한 사항
- 해당 없음
"""
WHOLE, WHOLE2, TERM = "1종(가형)[표준형, 종신]", "2종(나형)[표준형, 종신]", "1종(가형)[표준형, 80,95세]"
SAND, GRAVEL = "무배당 모래특약N(비갱신형) 2609", "무배당 자갈특약(20년갱신형) 2609"
CELL = "종신,\n80세,95세만기"


def age(subject, scope, text, term, payment, sex="구분없음", contract="구분없음"):
    return {"subjects": [subject], "variant_scope": scope, "contract": contract, "sex": sex, "age": text, "term": term, "payment": payment}


def mains(one="1종(가형)", two="2종(나형)", term=CELL):
    return [age("주계약", one, "만16~71세", term, "10년납"), age("주계약", one, "만16~61세", term, "20년납"),
            age("주계약", two, "21~67세", term, "10년납", "남자"), age("주계약", two, "21~71세", term, "10년납", "여자"),
            age("주계약", two, "21~57세", term, "20년납", "남자"), age("주계약", two, "21~61세", term, "20년납", "여자")]


RIDERS = [age(SAND, "1종(가형)", "만16~61세", "80,95세만기", "20년납"), age(SAND, "2종(나형)", "21~57세", "80,95세만기", "20년납"),
          age(GRAVEL, "", "만16~71세", "20년", "전기납", contract="최초계약"), age(GRAVEL, "", "36~79세", "1~20년", "전기납", contract="갱신계약"),
          age(GRAVEL, "", "만16~71세", "20년", "전기납", contract="최초계약")]


def limit(scope, band, top):
    return {"subjects": ["주계약"], "variant_scope": scope, "age": band, "min": "100만원", "max": top, "unit": ""}


GOOD_LIMITS = [limit("1종(가형)", "", "300만원"), limit("2종(나형)", "66세 이하", "300만원"), limit("2종(나형)", "67세 이상", "200만원")]
BAD_LIMITS = [limit("1종(가형)", "", "300만원"), limit("1종(가형)", "66세 이하", "300만원"), limit("2종(나형)", "67세 이상", "200만원")]


class Fake:
    """절마다 정해 둔 답을 차례로 돌려준다. 답이 떨어지면 마지막 답을 되풀이한다."""

    def __init__(self, ages, limits):
        self.answers = {"가입나이": list(ages), "가입한도": list(limits)}
        self.prompts = {"가입나이": [], "가입한도": []}
        self.calls = {}

    def generate(self, model, prompt, schema=None, max_output_tokens=None):
        if "특약을 부가하는 조건" in prompt:
            return {"items": []}
        kind = "가입나이" if '"가입나이, 보험기간' in prompt else "가입한도"
        self.prompts[kind].append(prompt)
        left = self.answers[kind]
        return {"items": json.loads(json.dumps(left.pop(0) if len(left) > 1 else left[0]))}

    def decide(self, model, text, questions):
        return {k: Answer(True, None, {"true": 0.97, "false": 0.03}) for k in questions}


def rows_of(variant, names=("주계약", SAND, GRAVEL)):
    return [{"특약ID": ids.rider_id(variant, n), "종형ID": variant, "특약계보키": ids.rider_lineage_key(n),
             "담보구분": "주계약" if n == "주계약" else "선택특약", "원시특약명": n} for n in names]


def targets(*named, riders=("주계약", SAND, GRAVEL)):
    return [C.target_of(v, name, rows_of(v, riders)) for v, name in named]


BOTH = (("V1", WHOLE), ("V2", WHOLE2))


def run(fake, goals, **kwargs):
    kwargs.setdefault("budget", {"상위모델": 0})
    return R.run(fake, pages_from_text(METHOD), None, goals, NOW, dict(P.DEFAULT_THRESHOLDS), kinds=("가입나이", "가입한도"), **kwargs)


def spans(rows, variant, rider=None):
    return sorted((r["보험기간구분"], r["납입기간구분"], r["성별"] or "", r["최저가입나이"], r["최고가입나이"], r["구간최대가입금액만원"])
                  for r in rows if r["종형ID"] == variant and r["특약ID"] == rider)


def ages_section():
    return C.method_sections(pages_from_text(METHOD))["가입나이"]


# ---------- 특약 표를 빠뜨린 답 ----------
def test_an_answer_that_drops_the_rider_tables_does_not_replace_a_fuller_one():
    """두 번째 답은 주계약 줄만 있어 형식 문제와 대조 문제가 더 적다. 그래도 특약을 빠뜨렸으므로 앞선 답을 지킨다."""
    broken = mains() + RIDERS + [age(SAND, "1종(가형)", "만16세 이상", "80,95세만기", "20년납")]      # 읽을 수 없는 나이: 다시 뽑게 만든다
    fake = Fake([broken, mains()], [GOOD_LIMITS])
    r = run(fake, targets(*BOTH))
    assert len(fake.prompts["가입나이"]) == 2
    assert spans(r.conditions, "V1", ids.rider_id("V1", SAND)) == [("80세만기", "20년납", "", 16, 61, None), ("95세만기", "20년납", "", 16, 61, None)]
    assert spans(r.conditions, "V2", ids.rider_id("V2", GRAVEL)) == [("20년", "전기납", "", 16, 71, None)]
    retry = next(x for x in r.logs if x["작업단계"] == "재추출")
    assert retry["결과"] == "반려" and "앞선 값을 유지" in retry["사유"]
    assert not any("뽑지 못한 대상" in n for n in r.notes)


def test_a_first_answer_without_the_riders_is_asked_again_and_named_when_it_stays_missing():
    fake = Fake([mains(), mains() + RIDERS], [GOOD_LIMITS])
    r = run(fake, targets(*BOTH))
    asked = fake.prompts["가입나이"][1]
    assert "항목이 없는 대상이 있음" in asked and SAND in asked.split("앞선 추출에서 드러난 문제")[1]
    assert {x["특약ID"] for x in r.conditions if x["종형ID"] == "V1"} == {None, ids.rider_id("V1", SAND), ids.rider_id("V1", GRAVEL)}
    # 끝까지 빠지면 행은 없지만 주의와 작업 기록에 이름이 남는다
    r = run(Fake([mains()], [GOOD_LIMITS]), targets(*BOTH))
    note = next(n for n in r.notes if "뽑지 못한 대상" in n)
    assert note.startswith("가입나이 절에서 뽑지 못한 대상 4건") and f"{SAND} ({WHOLE})" in note and f"{GRAVEL} ({WHOLE2})" in note
    assert [x["결과"] for x in r.logs if x["작업단계"] == "코드대조" and "뽑지 못한 대상" in x["사유"]] == ["보류"]


def test_riders_that_the_section_does_not_name_are_not_reported_missing():
    goals = targets(*BOTH, riders=("주계약", "무배당 바위특약 2609"))
    assert C.age_gaps(goals, C.parse("가입나이", ages_section(), {"items": mains()}, "m").items, ages_section().text) == []


def test_a_line_written_twice_is_still_a_problem():
    """바뀌면 안 되는 동작이다(고치기 전 코드에서도 통과한다). 같은 줄이 두 번 나오면 원문에 두 번 적힌 줄이어도 하나만 쓰고 문제로 남긴다.

    갱신형 특약의 표는 주계약 만기마다 같은 최초계약 줄을 적는다. 이 문제를 세지 않으면 검수 대기인 항목이 자동 확정으로 바뀐다.
    """
    ex = C.parse("가입나이", ages_section(), {"items": RIDERS}, "m")
    assert [i.subjects[0] for i in ex.items] == [SAND, SAND, GRAVEL]
    assert ex.problems == [f"같은 항목이 두 번 나옴: {GRAVEL}||최초계약||만16~71세"]


# ---------- 종 구분 ----------
def test_blank_scope_of_a_main_line_is_filled_from_the_heading_of_its_table():
    goals = targets(*BOTH)
    ex = C.parse("가입나이", ages_section(), {"items": mains(one="", two="")}, "m")
    C.fill_scopes(ex, goals)
    assert [i.scope for i in ex.items] == ["1종(가형)"] * 2 + ["2종(나형)"] * 4
    built = C.build_rows(goals, ex.items, [], [])
    assert {r["최저가입나이"] for r in built.conditions if r["종형ID"] == "V2"} == {21}      # 1종의 만16세 줄이 2종에 들어가지 않는다


def test_scope_is_left_blank_when_the_heading_cannot_decide_it():
    text = "2. 가입나이\n가. 주계약 1종(가형)\n20~60세 10년납\n나. 주계약 2종(나형)\n20~60세 10년납\n다. 주계약, 무배당 모래특약 1종(가형)\n30~50세 10년납"
    section = C.Section("가입나이", text, 1, 1)
    ex = C.parse("가입나이", section, {"items": [age("주계약", "", "20~60세", "10년", "10년납"), age("주계약", "", "30~50세", "10년", "10년납")]}, "m")
    C.fill_scopes(ex, targets(*BOTH))
    assert [i.scope for i in ex.items] == ["", ""]          # 두 표에 다 있는 줄, 특약 이름이 함께 적힌 제목
    only = C.parse("가입나이", ages_section(), {"items": mains(one="")[:1]}, "m")
    C.fill_scopes(only, targets(("V1", "간편가입형")))       # 제목의 종 이름이 어느 종형과도 맞지 않으면 채우지 않는다
    assert [i.scope for i in only.items] == [""]


def test_limit_band_moved_to_another_kind_is_asked_again():
    fake = Fake([mains() + RIDERS], [BAD_LIMITS, GOOD_LIMITS])
    r = run(fake, targets(*BOTH))
    assert f"주계약 ({WHOLE2}) 21~66세" in fake.prompts["가입한도"][1].split("앞선 추출에서 드러난 문제")[1]
    assert spans(r.conditions, "V2") == [("종신", "10년납", "F", 21, 66, 300), ("종신", "10년납", "F", 67, 71, 200),
                                         ("종신", "10년납", "M", 21, 66, 300), ("종신", "10년납", "M", 67, 67, 200),
                                         ("종신", "20년납", "F", 21, 61, 300), ("종신", "20년납", "M", 21, 57, 300)]
    assert r.amounts[ids.rider_id("V2", "주계약")] == (100, 300)
    stuck = run(Fake([mains() + RIDERS], [BAD_LIMITS]), targets(*BOTH))
    assert any(n.startswith("가입한도 절에서 뽑지 못한 나이 구간 1건") and WHOLE2 in n for n in stuck.notes)


def test_a_rider_without_any_limit_line_is_not_a_gap():
    goals = targets(*BOTH)
    ages = C.parse("가입나이", ages_section(), {"items": mains() + RIDERS}, "m").items
    limits = C.parse("가입한도", C.Section("가입한도", METHOD, 3, 3), {"items": GOOD_LIMITS}, "m").items
    assert C.limit_gaps(goals, ages, limits) == []
    # 한 종의 한도 줄이 통째로 빠지면 그 종의 나이 전체가 빈 구간이다
    assert C.limit_gaps(goals, ages, limits[:1]) == [f"주계약 ({WHOLE2}) 21~71세"]


def test_limit_prompt_explains_the_merged_kind_cell_only_when_the_table_has_one():
    merged = C.method_sections(pages_from_text(METHOD))["가입한도"].text
    assert C.LIMIT_SCOPE_NOTE in C.prompt_for("가입한도", merged)
    assert C.prompt_for("가입한도", "3. 보험가입금액의 한도\n가. 주계약\n- 1종(가형)\n66세 이하 100만원~300만원") == C.LIMIT_PROMPT.replace(
        "{text}", "3. 보험가입금액의 한도\n가. 주계약\n- 1종(가형)\n66세 이하 100만원~300만원")


# ---------- 보험기간 ----------
def test_main_rows_keep_only_the_period_named_in_the_variant():
    assert C.main_terms(WHOLE) == ("종신",) and C.main_terms(TERM) == ("80세", "95세")
    assert C.main_terms("1종(가형)") == C.main_terms("기본형 1종(가형)[20년갱신형]") == C.main_terms("1종(가형)[암보장형]") == ()
    goals = targets(("V1", WHOLE), ("V3", TERM))
    ages = C.parse("가입나이", ages_section(), {"items": mains() + RIDERS}, "m").items
    built = C.build_rows(goals, ages, [], [])
    terms = {v: {r["보험기간구분"] for r in built.conditions if r["종형ID"] == v and r["특약ID"] is None} for v in ("V1", "V3")}
    assert terms == {"V1": {"종신"}, "V3": {"80세만기", "95세만기"}}
    # 특약의 보험기간은 주계약과 따로 고르므로 거르지 않는다
    assert {r["보험기간구분"] for r in built.conditions if r["특약ID"] == ids.rider_id("V1", SAND)} == {"80세만기", "95세만기"}


def test_main_rows_are_not_dropped_when_no_line_has_the_named_period():
    ages = C.parse("가입나이", ages_section(), {"items": mains(term="70세만기")}, "m").items
    built = C.build_rows(targets(("V1", WHOLE)), ages, [], [])
    assert {r["보험기간구분"] for r in built.conditions} == {"70세만기"} and any("거르지 않음" in n for n in built.notes)


def test_periods_split_even_when_the_cell_breaks_across_lines():
    assert C.expand("종신,\n80세,95세만기") == ["종신", "80세만기", "95세만기"]


# ---------- 같은 사업방법서를 쓰는 인수기준비교 종형 ----------
def test_gate_variants_reuse_the_answer_for_the_same_section(monkeypatch):
    def product(name, role, *variants):
        return {"모상품ID": name, "개정연월": "2609", "비교역할구분": role, "갱신유형": "비갱신", "갱신주기년": None, "환급유형": name,
                "납입면제적용": True, "종형": [{"공시상품코드": c, "종형명": n, "심사유형": "일반심사", "간편고지약칭": "해당없음"} for c, n in variants]}
    config_targets = {"기관코드": "EPOST", "공시목록URL": "https://example.invalid", "상품": [
        product("GANA", "정밀비교", ("P1", WHOLE), ("P2", WHOLE2)), product("DARA", "관문전용", ("P3", TERM), ("P4", "2종(나형)[표준형, 80,95세]"))]}
    index = [{"기관": "EPOST", "상품코드": c, "문서": kind, "상품명": "가나보험", "해시": h, "저장이름": h, "쪽수": 3,
              "판매시작일": "2026-09-01", "판매종료일": None}
             for c in ("P1", "P2", "P3", "P4") for kind, h in (("상품요약서", "hy"), ("사업방법서", "hm"))]
    vid = {c: ids.variant_id("EPOST", c, n) for c, n in (("P1", WHOLE), ("P2", WHOLE2), ("P3", TERM), ("P4", "2종(나형)[표준형, 80,95세]"))}
    store = SheetStore(MemoryBackend())
    for tab in TABS:
        store.write_tab(tab, [])
    blank = {"갱신여부": False, "갱신주기년": None, "최소가입금액만원": None, "최대가입금액만원": None, "합산한도기준키": None, "가입단위만원": None}
    store.write_tab("sys_특약", [{**r, **blank} for c in ("P1", "P2") for r in rows_of(vid[c])])
    # 두 번째로 물으면 종 구분이 틀린 답이 온다. 같은 절이므로 두 번째는 묻지 않아야 한다. 첫 답은 다시 뽑을 문제가 없게 되풀이된 줄을 뺀다
    monkeypatch.setattr(config, "EXTRACT_ESCALATIONS_PER_RUN", 0)
    fake = Fake([mains(term="80세,95세만기") + RIDERS[:-1], mains(one="", term="80세,95세만기")], [GOOD_LIMITS, BAD_LIMITS])
    report = job.run(fake, store, config_targets, index, {"hm": METHOD, "hy": "===== 1쪽 =====\n요약"}.get, NOW, dry_run=True,
                     read_thresholds=False, parts=("가입조건", "관문"))
    assert (len(fake.prompts["가입나이"]), len(fake.prompts["가입한도"])) == (1, 1)
    gate = report.rows["sys_가입조건"]
    assert {r["최저가입나이"] for r in gate if r["종형ID"] == vid["P4"]} >= {21, 67} and not any(
        r["최저가입나이"] == 16 for r in gate if r["종형ID"] == vid["P4"])
    assert all(r["구간최대가입금액만원"] for r in gate if r["종형ID"] in (vid["P3"], vid["P4"]))
    top = {r["종형ID"]: r["최대가입금액만원"] for r in report.rows["sys_특약"] if r["담보구분"] == "주계약"}
    assert top[vid["P4"]] == 300
    assert sum("모델을 부르지 않음" in x["사유"] for x in report.logs) == 2
    # 관문 부분만 돌리면 이어 쓸 결과가 없어 지금처럼 모델에 묻는다
    alone = Fake([mains(term="80세,95세만기")], [GOOD_LIMITS])
    job.run(alone, store, config_targets, index, {"hm": METHOD}.get, NOW, dry_run=True, read_thresholds=False, parts=("관문",))
    assert (len(alone.prompts["가입나이"]), len(alone.prompts["가입한도"])) == (1, 1)
