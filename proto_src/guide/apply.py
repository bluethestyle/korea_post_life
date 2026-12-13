"""캡처 스크립트(proto_src/guide/shoot.py)의 산출물을 실무 활용 가이드에 넣는다(요청 61).

저장소 루트에서 실행한다. 바꾸는 것은 셋뿐이다.
  1. docs/guide_assets/<그림 이름>.webp 13장(새 그림으로 덮어쓴다)
  2. site/guide/index.html 의 guide-json 안 images(그림 13장의 base64 webp)
  3. 같은 guide-json 안 coords(그림 크기, webp_bytes, png_bytes, 핀 상자). 핀 문구는 기존 문구를 그대로 두고, 아래 LABELS 표에
     있는 핀(화면 수치가 든 문구와 요청 61에서 고친 문구)만 values.json(화면에서 읽은 값)으로 채운 문구로 바꾼다.
guide-json 의 data 와 그 밖의 HTML 은 바이트까지 그대로 둔다(guide-json 은 json.dumps(ensure_ascii=False)로 다시 쓰며,
지금 파일이 이 형식 그대로라 data 부분의 글자는 바뀌지 않는다. 쓰기 전에 확인한다).

쓰기:
  python proto_src/guide/apply.py [--shots out/guide_shots] [--guide site/guide/index.html] [--assets docs/guide_assets] [--check]
  --check 는 쓰지 않고 바뀔 내용만 출력한다.
마지막 행: "그림 N장, 핀 N개, 바꾼 핀 문구 N개"
"""
import argparse
import base64
import json
import sys
from pathlib import Path

OPEN = '<script id="guide-json" type="application/json">'
CLOSE = '</script>'
ZONES = 'guide_06_zones'

# 화면 수치가 든 핀 문구와 요청 61에서 고친 핀 문구. (그림 이름, 핀 번호): 문구 템플릿. {이름} 은 values.json 의 값이다.
# 수치가 아닌 부분은 기존 문구와 같게 두었다. 기존 문구와 다르게 쓴 것은 셋이다.
#   guide_05_cover_detail 1번: 급부유형 목록을 화면의 급부유형 필터 칩(10개)에서 읽는다(기존 문구는 5개만 적었다).
#   guide_06b_insight_missing 1번: 기존 문구의 엠대시를 쉼표로 바꿨다.
#   guide_08b_graph_news 2번: 필터에 따라 보이는 동향 분류 수가 달라 수를 뺐다(기존 문구 "보험사 × 7개 동향 분류 ...").
LABELS = {
    ('guide_02_cond_outpatient', 3): '우체국 기준 종형 선택 ({epost_bases}개 종형 전환)',
    ('guide_03_gate_breakthrough', 1): "당사 간편 {gate_epost_ok[0]}종 '우체국 가입 가능' 통과 배지 열",
    ('guide_03_gate_breakthrough', 2): "4단계 '수술 포함 여부' 관문 (타사 {gate_surg_base} 제한 지점)",
    ('guide_03b_gate_table', 2): '스크롤 시에도 열 머리글이 상단에 고정되는 {gate_compared}개 종형 고지항목 대조표',
    ('guide_04_market_matrix', 4): "'개정과 시장' 버튼 (고정 머리글 표로 직전 대비 개정 {market_rev}건 확인)",
    ('guide_05_cover_detail', 1): '급부유형 {cover_types_n}개({cover_types}) 및 핵심 필터 칩',
    ('guide_06b_insight_missing', 1): "'05 미보유 담보 ({insight_missing}건)' 선택, 타사 2곳 이상 보유, 당사 미보유 개정 후보군",
    ('guide_08b_graph_news', 2): '보험사 × 동향 분류 곡선 네트워크 (분류 클릭 시 소식·발표 보험사 연결선 동시 강조)',
}


def split_guide(html: str):
    a = html.index(OPEN) + len(OPEN)
    b = html.index(CLOSE, a)
    return html[:a], html[a:b], html[b:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--shots', default='out/guide_shots', help='캡처 스크립트의 산출 폴더')
    ap.add_argument('--guide', default='site/guide/index.html')
    ap.add_argument('--assets', default='docs/guide_assets')
    ap.add_argument('--check', action='store_true', help='쓰지 않고 바뀔 내용만 출력')
    args = ap.parse_args()
    shots, guide, assets = Path(args.shots), Path(args.guide), Path(args.assets)

    html = guide.read_bytes().decode('utf-8')   # 줄바꿈을 바꾸지 않게 바이트로 읽고 쓴다
    head, body, tail = split_guide(html)
    db = json.loads(body)
    if json.dumps(db, ensure_ascii=False) != body:
        sys.exit('guide-json 이 json.dumps(ensure_ascii=False) 형식이 아니라 data 를 바이트까지 지킬 수 없습니다. 멈춥니다')
    new_coords = json.loads((shots / 'coords.json').read_text(encoding='utf-8'))
    values = json.loads((shots / 'values.json').read_text(encoding='utf-8'))
    unread = sorted(k for k, v in values.items() if v in (None, '', []))
    if unread:
        sys.exit(f'화면에서 읽지 못한 값이 있습니다: {unread}. 캡처를 다시 실행합니다')

    keys = list(db['images'])
    if set(new_coords) != set(db['coords']):
        sys.exit(f'그림 목록이 다릅니다: 가이드 {sorted(db["coords"])}, 캡처 {sorted(new_coords)}')
    changed_labels = n_pins = 0
    coords = {}
    for key, old in db['coords'].items():
        new = new_coords[key]
        olds, news = old['pins'], {p['num']: p for p in new['pins']}
        if [p['num'] for p in olds] != sorted(news) or len(olds) != len(news):
            sys.exit(f'{key}: 핀 번호가 다릅니다(가이드 {[p["num"] for p in olds]}, 캡처 {sorted(news)}). '
                     '본문 자료(data)가 핀 순서(pinIdx)로 핀을 가리키므로 핀 수와 순서를 바꾸지 않습니다')
        pins = []
        for p in olds:
            nb = news[p['num']]['box']
            label = p['label']
            if (key, p['num']) in LABELS:
                label = LABELS[(key, p['num'])].format(**values)
                if label != p['label']:
                    changed_labels += 1
                    print(f'  핀 문구 {key} {p["num"]}: {p["label"]} -> {label}')
            pins.append({'num': p['num'], 'label': label, 'box': {k: nb[k] for k in p['box']}})
            n_pins += 1
        ent = dict(old)
        ent['width'], ent['height'] = new['width'], new['height']
        if 'webp_bytes' in old:
            ent['webp_bytes'], ent['png_bytes'] = new['webp_bytes'], new['png_bytes']
        ent['pins'] = pins
        coords[key] = ent

    images = {}
    for key in keys:
        raw = (shots / f'{key}.webp').read_bytes()
        if len(raw) != new_coords[key]['webp_bytes']:
            sys.exit(f'{key}: webp 크기가 coords.json 과 다릅니다')
        images[key] = 'data:image/webp;base64,' + base64.b64encode(raw).decode('ascii')
    out_db = {'images': images, 'coords': coords, 'data': db['data']}
    out_db = {k: out_db[k] for k in db}   # 키 순서를 지금 파일과 같게
    new_body = json.dumps(out_db, ensure_ascii=False)
    if json.dumps(db['data'], ensure_ascii=False) not in new_body:
        sys.exit('data 부분이 바뀌었습니다. 멈춥니다')

    if not args.check:
        for key in keys:
            (assets / f'{key}.webp').write_bytes((shots / f'{key}.webp').read_bytes())
        guide.write_bytes((head + new_body + tail).encode('utf-8'))
    print(f'그림 {len(keys)}장, 핀 {n_pins}개, 바꾼 핀 문구 {changed_labels}개' + (' (--check: 쓰지 않음)' if args.check else ''))


if __name__ == '__main__':
    main()
