"""표 읽기 보완 셋(2026-12-14, 메리츠화재 상해안심보험과 현대해상 마음플러스상해 요약서).

- 머리행 없이 이어지는 표가 열 셋뿐이고 열 경계가 앞 표에서 조금 어긋난 쪽(tables._three_columns)
- 지급사유 머리 아래가 세부보장 이름 열과 지급사유 열로 나뉘고 지급금액 셀은 병합된 표의 세부보장 행(Layout.cover_rows,
  대상 설정의 표읽기 "세부보장행"으로만 켠다)
- 구분 표시 "[기본 계약]"처럼 빈칸이 든 기본계약 구분

테스트 자료는 손으로 만든 한 쪽짜리 PDF다(선은 가는 채움 사각형, 글자는 지어낸 영문 낱말). 열 위치만 실제 요약서를 본떴다.
"""
import pytest

from postlife.extract import tables
from postlife.extract.tables import HYUNDAI, MERITZ, PageTable, riders_from_tables

W, H = 595, 841


def pdf_bytes(lines, texts):
    """lines: (x0, top, x1, bottom) 선(가로선은 top == bottom, 세로선은 x0 == x1), texts: (x, top, 글자)."""
    ops = []
    for x0, top, x1, bottom in lines:
        if top == bottom:
            ops.append(f"{x0} {H - top - 0.25} {x1 - x0} 0.5 re f")
        else:
            ops.append(f"{x0 - 0.25} {H - bottom} 0.5 {bottom - top} re f")
    for x, top, text in texts:
        ops.append(f"BT /F1 7 Tf 1 0 0 1 {x} {H - top - 7} Tm ({text}) Tj ET")
    stream = "\n".join(ops).encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Resources << /Font << /F1 5 0 R >> >> "
            f"/Contents 4 0 R >>".encode(),
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, start)
    return out


def read_page(data, layout, frame):
    """앞 쪽에서 읽은 급부 표의 열 위치(frame)를 넘겨받은 채로 이 쪽의 표를 읽는다. (표들, 읽지 못한 곳).

    PDF 를 실제로 읽으므로 pdfplumber 가 없는 환경(GitHub Actions 의 테스트 환경)에서는 이 도우미를 쓰는 테스트를 건너뛴다."""
    pytest.importorskip("pdfplumber")
    misses = []
    with tables._open(data) as doc:
        marks = tables._Marks(label="선택계약", frame=frame)
        got = tables._page_tables(doc.pages[0], 11, marks, layout, misses)
    return got, misses


FRAME = (167.0, 461.0, 58.0, 537.0)        # 앞 쪽 표: 지급사유 열 왼쪽, 지급금액 열 왼쪽, 표 왼쪽, 표 오른쪽


def three_columns(reason_x, amount_x, extra=()):
    lines = [(58, 80, 537, 80), (58, 300, 537, 300)]
    lines += [(x, 80, x, 300) for x in (58, reason_x, amount_x, 537, *extra)]
    texts = [(70, 150, "Gana care"), (reason_x + 10, 150, "Paid per item"), (amount_x + 10, 150, "Per table")]
    return pdf_bytes(lines, texts)


def test_continued_three_column_table_with_drifted_columns_is_read():
    # 지급사유 열이 앞 표보다 17pt 왼쪽, 지급금액 열이 3pt 오른쪽(엄격한 비교 2*_SNAP=3pt를 넘음)
    got, misses = read_page(three_columns(150.0, 464.0), MERITZ, FRAME)
    assert misses == []
    [rider] = riders_from_tables(got, MERITZ)
    assert rider.title == "Gana care"
    assert [(c.name, c.reason, c.amount) for c in rider.covers] == [("Gana care", "Paid per item", "Per table")]


@pytest.mark.parametrize("reason_x, amount_x, extra", [
    (140.0, 464.0, ()),          # 지급사유 열이 _DRIFT(20pt)보다 더 어긋남
    (150.0, 464.0, (300.0,)),    # 열이 넷
])
def test_continued_table_too_far_off_or_with_more_columns_is_still_not_read(reason_x, amount_x, extra):
    got, _ = read_page(three_columns(reason_x, amount_x, extra), MERITZ, FRAME)
    assert got == []          # 읽은 쪽(read_tables)은 "급부 표를 찾지 못함"으로 적는다


def test_drift_is_not_allowed_for_layouts_without_headless_tables():
    got, _ = read_page(three_columns(150.0, 464.0), HYUNDAI, FRAME)
    assert got == []


def cover_rows_page():
    """특약 한 행 안에서 지급사유 자리가 세부보장 이름 열(167~218)과 지급사유 열(218~461)로 나뉘고, 세부보장 셋을
    나누는 가로선은 지급사유 열 너비만 차지한다(지급금액 셀은 셋이 함께 쓴다)."""
    frame = (167.0, 461.0, 58.0, 539.0)
    lines = [(58, 100, 539, 100), (58, 220, 539, 220), (167, 140, 461, 140), (167, 180, 461, 180)]
    lines += [(x, 100, x, 220) for x in (58, 167, 461, 539)] + [(218, 100, 218, 220)]
    texts = [(70, 150, "Visit pay")]
    texts += [(172, 112 + 40 * k, f"Grade {k + 1}") for k in range(3)]
    texts += [(225, 112 + 40 * k, f"Visit with grade {k + 1}") for k in range(3)]
    texts += [(470, 150, "Sum insured")]
    return pdf_bytes(lines, texts), frame


def test_cover_rows_are_split_only_when_the_option_is_on():
    data, frame = cover_rows_page()
    # 기본 형식(기존 메리츠화재 요약서): 세부보장 셋이 한 행으로 합쳐진다(이 보완 전과 같다)
    [plain] = riders_from_tables(read_page(data, MERITZ, frame)[0], MERITZ)
    assert len(plain.covers) == 1
    # 표읽기 "세부보장행"을 켠 형식: 세부보장 셋
    layout = tables.with_options(MERITZ, ["세부보장행"])
    [rider] = riders_from_tables(read_page(data, layout, frame)[0], layout)
    assert rider.title == "Visit pay"
    assert [(c.name, c.reason, c.amount) for c in rider.covers] == [
        (f"Grade {k}", f"Visit with grade {k}", "Sum insured") for k in (1, 2, 3)]


def test_read_options():
    assert tables.with_options(MERITZ, None) is MERITZ and tables.with_options(MERITZ, []) is MERITZ
    on = tables.with_options(MERITZ, ["세부보장행"])
    assert on.cover_rows and on.name == "meritz" and not MERITZ.cover_rows
    with pytest.raises(ValueError, match="표읽기"):
        tables.with_options(MERITZ, ["세부보장"])
    # 이미 적재한 회사의 형식에는 켜지 않는다. KB손해보험은 적재 전이라 형식에 켰다
    assert [layout.name for layout in tables.LAYOUTS.values() if layout.cover_rows] == ["kbinsure"]


def test_main_label_with_a_space_still_marks_the_main_contract():
    head = ["구 분", "지 급 사 유", "지 급 금 액"]
    base = PageTable(11, [head, ["기본계약(가나부상(운전자,1-7급))", "가나 사고로 부상한 경우", "가입금액"]], "기본 계약")
    rest = PageTable(11, [head, ["다라 진단", "다라로 진단확정시", "가입금액"]], "의무부가 계약")
    first, second = riders_from_tables([base, rest], HYUNDAI)
    assert first.main is True and second.main is False
