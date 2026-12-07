"""관계 그래프 탭 3D 뉴럴 텐서 슬래브 및 전 뷰 곡선 번들링 검증 스크립트.

쓰기:
  python proto_src/console4/graph_check.py [--html site/proto/console4.html] [--sizes 1920x1080,1280x800]
                                           [--out shots_console4/graph_check.json] [--cpu4]

하는 일:
  1) 기대값을 화면 코드(tab6.js)가 아니라 원자료(graph-data JSON 및 App.cover.rawB / rawMeta)에서 독립 계산한다.
     기준 종형 다섯 x 비교 범위 셋(전체, 생명보험, 손해보험)의 L1 종형 목록, L2 표준담보 5x5 행열 및 보유 구분(cls),
     그룹 키(group), 표시(mark), 필터 다섯 강조 수, L3 5대 대분류 계보 허브의 특약/급부 집계 수를 검증한다.
  2) 화면 값은 App.graphDebugState() 및 캔버스/SVG 요소로 읽어 대조하고, 투영 좌표 유한성, 화면 내 수용,
     표시 라벨 겹침 0건, 글자 크기 13px 이상, 결정성, 시점 스냅(입체 등각 / 정면 평면 / 측면 계층 / 초기 시점),
     광섬유 번들 토글, 표준담보 선택 시 L3 회사별 특약/급부 계보 펼침, 종형 구성(#gr-vt-svg) 및 시장 동향(#gr-mk-svg)
     전 간선 베지어 곡선(<path>, 직선 <line> 0개) 및 동향 분류(.gr-mk-c) 역방향 강조를 검증한다.
"""
from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[2]
SCOPES = ['all', 'life', 'nonlife']

# 기대값: 원자료에서 독립 계산(tab6.js 내부 함수를 호출하지 않는다)
EXPECT_JS = r"""
(args) => {
  const [base, scope] = args;
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i]));
  const EK = Object.fromEntries(raw.ekinds.map((n, i) => [n, i]));
  const key = k => raw.keys[+k];
  const props = p => { const o = {}; for (const [k, v] of Object.entries(p || {})) o[key(k)] = v; return o; };
  const nodes = raw.nodes;
  const idx = new Map(nodes.map((n, i) => [n[0], i]));
  const sector = {};
  nodes.forEach(n => { if (n[1] === NK['회사']) sector[n[3]] = props(n[4])['업권'] || ''; });
  const inScope = code => scope === 'all' || (scope === 'life' ? sector[code] === '생명보험' : sector[code] === '손해보험');
  const peersRaw = raw.summary['맞붙는종형'][base] || [];
  const types = [base].concat(peersRaw.filter(id => inScope(nodes[idx.get(id)][3])));
  const codes = types.map(id => nodes[idx.get(id)][3]);
  const tIdx = new Map(types.map((id, s) => [idx.get(id), s]));

  const held = new Map();
  (raw.edges2 || []).forEach(e => {
    if (e[2] !== EK['보유'] || !tIdx.has(e[0])) return;
    if (!held.has(e[1])) held.set(e[1], []);
    held.get(e[1]).push({ slot: tIdx.get(e[0]), p: props(e[3]) });
  });

  const E = raw.edges.concat(raw.edges2 || []);
  const inc = new Map(), mappedByStd = new Map();
  E.forEach(e => {
    if (e[2] === EK['포함']) { if (!inc.has(e[0])) inc.set(e[0], []); inc.get(e[0]).push(e[1]); }
    if (e[2] === EK['매핑'] && nodes[e[0]][1] === NK['급부'] && nodes[e[1]][1] === NK['표준담보']) {
      if (!mappedByStd.has(e[1])) mappedByStd.set(e[1], new Set());
      mappedByStd.get(e[1]).add(e[0]);
    }
  });

  const domOrder = nodes.filter(n => n[1] === NK['보장 대분류']).map(n => n[2]);
  const btypeOrder = (window.App && App.D && Array.isArray(App.D.types) && App.D.types.length)
    ? App.D.types.slice()
    : Array.from(new Set(nodes.filter(n => n[1] === NK['표준담보']).map(n => String(props(n[4])['급부유형'] || '').trim()).filter(Boolean)));
  const colOfBtype = bt => {
    const s = String(bt || '').trim();
    const idxBt = btypeOrder.indexOf(s);
    return idxBt >= 0 ? idxBt : Math.max(0, btypeOrder.length - 1);
  };

  const B = App.cover.rawB(base);
  const table = App.cover.rawMeta().table;
  const rows = new Map(((B && B.rows) || []).map(r => [r[0], r]));
  const cols = (B && B.cols) || [];
  const peerKs = [];
  for (let k = 1; k < cols.length; k++) { const ni = idx.get(cols[k]); if (ni != null && inScope(nodes[ni][3])) peerKs.push(k); }

  const out = {
    types,
    codes,
    mDoms: domOrder.length,
    kTypes: btypeOrder.length,
    stds: {},
    groups: {},
    hubs: {},
    filters: { win: 0, lose: 0, diff: 0, wait: 0, rel: 0 },
    marks: { sole: 0, 'peer-rel': 0, 'ours-wide': 0, 'ours-part': 0, wait: 0 },
  };

  const stdIds = Array.from(held.keys()).sort((a, b) => a - b);
  stdIds.forEach(si => {
    const hs = held.get(si).sort((a, b) => a.slot - b.slot);
    const slots = hs.map(h => h.slot);
    const ours = slots[0] === 0;
    const kp = slots.length - (ours ? 1 : 0);
    const cls = ours && kp === 0 ? 'only' : ours ? 'shared' : 'peer';
    const nP = types.length - 1, h = Math.ceil(nP / 2);
    const bin = nP <= 3 ? null : ours ? (kp === 0 ? 'only' : kp === nP ? 'all' : kp >= h ? 'many' : 'few')
      : (kp === nP ? 'p-all' : kp >= h ? 'p-many' : kp >= 2 ? 'p-few' : 'p-one');
    const gkey = bin ? 'bin:' + bin : slots.map(s => codes[s]).join(',');
    out.groups[gkey] = (out.groups[gkey] || 0) + 1;
    const sid = nodes[si][0];
    const row = rows.get(sid);
    const marks = [];
    const hits = [];
    if (row) {
      const causes = peerKs.map(k => { const pv = B['쌍판정'] && B['쌍판정'][sid] ? B['쌍판정'][sid][k - 1] : null; return pv ? pv[0] : null; }).filter(Boolean);
      const oc = row[1][0];
      const oursRel = oc && typeof oc === 'object' && !(oc.i && oc.i.length) && oc.c ? oc.c : null;
      if (cls === 'only') marks.push(causes.includes('관계 담보로 덮음') ? 'peer-rel' : 'sole');
      if (cls === 'peer' && oursRel && oursRel[0] === '넓은 담보') marks.push('ours-wide');
      if (cls === 'peer' && oursRel && oursRel[0] === '부분 담보') marks.push('ours-part');
      const wait = hs.some(h => (+h.p['매핑검수대기급부수'] || 0) > 0 || (+h.p['추출검수대기급부수'] || 0) > 0);
      if (wait) marks.push('wait');
      if (causes.includes('나음')) hits.push('win');
      if (causes.includes('못함')) hits.push('lose');
      if (causes.some(c => c !== '관계 담보로 덮음' && table[c] && table[c]['칩'] === 'diff')) hits.push('diff');
      if (causes.includes('검토 대기') || wait) hits.push('wait');
      if (causes.includes('관계 담보로 덮음') || oursRel) hits.push('rel');
    }
    marks.forEach(m => { out.marks[m] += 1; });
    hits.forEach(h => { out.filters[h] += 1; });
    const p = props(nodes[si][4]);
    const dom = p['보장대분류'] || domOrder[domOrder.length - 1] || '';
    const rIdx = domOrder.indexOf(dom) >= 0 ? domOrder.indexOf(dom) : Math.max(0, domOrder.length - 1);
    const cIdx = colOfBtype(p['급부유형']);
    out.stds[sid] = { cls, group: gkey, mark: marks.join(' '), dom, row: rIdx, col: cIdx, kp, nPeer: nP, order: si };
  });

  // L3 기본 5대 대분류 허브 기대값(원자료 포함/매핑 엣지 및 급부 노드의 추천표준담보ID 속성 기준)
  const recBensByStd = new Map();
  nodes.forEach((n, bi) => {
    if (n[1] !== NK['급부']) return;
    const recSid = props(n[4])['추천표준담보ID'];
    if (!recSid) return;
    const si2 = idx.get(recSid);
    if (si2 == null) return;
    if (!recBensByStd.has(si2)) recBensByStd.set(si2, new Set());
    recBensByStd.get(si2).add(bi);
  });

  domOrder.forEach((d, rIdx) => {
    const domSis = stdIds.filter(si => out.stds[nodes[si][0]].row === rIdx);
    const rSet = new Set(), bSet = new Set();
    domSis.forEach(si => {
      const mSet = mappedByStd.get(si) || new Set();
      const recSet = recBensByStd.get(si) || new Set();
      types.forEach(vid => {
        const vi = idx.get(vid);
        (inc.get(vi) || []).filter(x => nodes[x][1] === NK['특약']).forEach(ri => {
          (inc.get(ri) || []).filter(x => nodes[x][1] === NK['급부']).forEach(bi => {
            if (mSet.has(bi) || recSet.has(bi)) {
              rSet.add(ri);
              bSet.add(bi);
            }
          });
        });
      });
    });
    out.hubs[d] = { stdCount: domSis.length, rCount: rSet.size, bCount: bSet.size };
  });

  return out;
}
"""

SCREEN_JS = r"""
() => {
  const cv = document.getElementById('gr-tensor-canvas');
  const dbg = window.App && App.graphDebugState ? App.graphDebugState() : null;
  if (!cv || !dbg || !dbg.ready) return null;
  const rawEl = document.getElementById('graph-data');
  let mDoms = 5, kTypes = (window.App && App.D && Array.isArray(App.D.types) && App.D.types.length) ? App.D.types.length : 5;
  if (rawEl) {
    const raw = JSON.parse(rawEl.textContent);
    const nkDom = raw.kinds.indexOf('보장 대분류');
    if (nkDom >= 0) mDoms = raw.nodes.filter(n => n[1] === nkDom).length || mDoms;
  }
  cv.scrollIntoView({ block: 'center' });
  const r = cv.getBoundingClientRect();
  let l1LabelCovered = 0;
  const l1LabelCoveredList = [];
  (dbg.labels || []).forEach(l => {
    if (l.type !== 'l1' || !l.box) return;
    const [x0, y0, x1, y1] = l.box;
    let hit = 0;
    for (let i = 0; i < 5; i++) {
      for (let j = 0; j < 3; j++) {
        const x = r.left + x0 + 1 + (x1 - x0 - 2) * i / 4;
        const y = r.top + y0 + 1 + (y1 - y0 - 2) * j / 2;
        if (document.elementFromPoint(x, y) !== cv) hit++;
      }
    }
    if (hit > 0) {
      l1LabelCovered += hit;
      l1LabelCoveredList.push({ org: String(l.text || '').split(' | ')[0], covered: hit });
    }
  });
  return Object.assign({}, dbg, { mDoms, kTypes, rectW: r.width, rectH: r.height, l1LabelCovered, l1LabelCoveredList });
}
"""

ORG_TEXT_JS = r"""
() => {
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i]));
  const orgs = raw.nodes.filter(n => n[1] === NK['회사']).map(n => [n[3], n[2]]);
  const fullNames = orgs.map(o => o[1]).filter(Boolean).sort((a, b) => b.length - a.length);
  const shortNames = orgs
    .map(o => (window.App && App.txt && App.txt.orgShort ? App.txt.orgShort(o[0]) : ''))
    .filter((sn, i) => sn && sn !== orgs[i][0])
    .sort((a, b) => b.length - a.length);
  const roots = ['#z-left', '#z-center', '#z-right'].map(s => document.querySelector(s)).filter(Boolean);
  const texts = [];
  roots.forEach(root => {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      if (n.parentElement && !n.parentElement.closest('.gr-ids') && n.parentElement.getClientRects().length) texts.push(n.textContent);
    }
    root.querySelectorAll('[aria-label],[title]').forEach(el => {
      if (!el.closest('.gr-ids')) {
        texts.push(el.getAttribute('aria-label') || '');
        texts.push(el.getAttribute('title') || '');
      }
    });
  });
  const dbg = window.App && App.graphDebugState ? App.graphDebugState() : null;
  if (dbg && dbg.ready && dbg.labels) {
    dbg.labels.forEach(lb => texts.push(lb.text || ''));
  }
  const strip = tx => {
    const s1 = fullNames.reduce((s, nm) => s.split(nm).join(' '), tx);
    return shortNames.reduce((s, nm) => s.split(nm).join(' '), s1);
  };
  const hits = [];
  orgs.forEach(([code]) => {
    const re = new RegExp('(^|[^A-Za-z0-9_])' + code + '(?![A-Za-z0-9_])');
    texts.forEach(tx => { if (re.test(strip(tx))) hits.push([code, tx.slice(0, 60)]); });
  });
  return hits;
}
"""


def seg_cross(a, b):
    (x1, y1, x2, y2), (x3, y3, x4, y4) = a, b
    def orient(ax, ay, bx, by, cx, cy):
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    d1 = orient(x3, y3, x4, y4, x1, y1)
    d2 = orient(x3, y3, x4, y4, x2, y2)
    d3 = orient(x1, y1, x2, y2, x3, y3)
    d4 = orient(x1, y1, x2, y2, x4, y4)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def rect_overlap(a, b, tol=0.5):
    return a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol


def rect_circle(b, x, y, r, tol=0.5):
    cx = min(max(x, b[0]), b[2])
    cy = min(max(y, b[1]), b[3])
    return (cx - x) ** 2 + (cy - y) ** 2 < max(0.0, r - tol) ** 2


def box_circle_gap(b, x, y, r):
    dx = max(b[0] - x, 0.0, x - b[2])
    dy = max(b[1] - y, 0.0, y - b[3])
    return max(0.0, math.hypot(dx, dy) - r)


def seg_circle_dist(seg, cx, cy):
    x1, y1, x2, y2 = seg
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy or 1.0
    u = max(0.0, min(1.0, ((cx - x1) * dx + (cy - y1) * dy) / l2))
    return math.hypot(x1 + u * dx - cx, y1 + u * dy - cy)


def seg_rect_hit(seg, b, tol=0.5):
    x1, y1, x2, y2 = seg
    bx0, by0, bx1, by1 = b[0] + tol, b[1] + tol, b[2] - tol, b[3] - tol
    if bx1 <= bx0 or by1 <= by0:
        return False
    t0, t1 = 0.0, 1.0
    dx, dy = x2 - x1, y2 - y1
    for p, q in ((-dx, x1 - bx0), (dx, bx1 - x1), (-dy, y1 - by0), (dy, by1 - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return True


def layout_metrics(sc: dict) -> dict:
    W, H = sc['W'], sc['H']
    l1, l2, l3 = sc['l1'], sc['l2'], sc['l3']
    m_doms = int(sc.get('mDoms') or max([n['row'] + 1 for n in l2] + [len(l3) if sc.get('l3Mode') == 'hubs' else 5, 5]))
    k_types = int(sc.get('kTypes') or max([n['col'] + 1 for n in l2] + [5]))
    narrow_ov = bool(sc.get('narrowOverview', False))
    all_nodes = l1 + l2 + l3
    non_finite = sum(
        1 for n in all_nodes
        if not (math.isfinite(n['sx']) and math.isfinite(n['sy']) and math.isfinite(n['sr']) and n['sr'] > 0)
    )
    node_outside = sum(
        1 for n in all_nodes
        if n['sx'] - n['sr'] < 2 - 0.5 or n['sy'] - n['sr'] < 2 - 0.5
        or n['sx'] + n['sr'] > W - 2 + 0.5 or n['sy'] + n['sr'] > H - 2 + 0.5
    )
    # L2 3D 월드 좌표 고유성(같은 행/열 내 서브그리드 무겹침 확인)
    world_overlap = sum(
        1 for a, b in itertools.combinations(l2, 2)
        if math.hypot(a['y3'] - b['y3'], a['z3'] - b['z3']) < 4.0
    )
    l1_overlap = sum(
        1 for a, b in itertools.combinations(l1, 2)
        if math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1.0
    )
    l1_l2_overlap = sum(
        1 for a in l1 for b in l2
        if b.get('keep', True) and math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1.0
    )
    l3_overlap = sum(
        1 for a, b in itertools.combinations(l3, 2)
        if math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy']) < a['sr'] + b['sr'] - 1.0
    )
    prism_bad = sum(1 for n in l2 if not (n['prismH'] >= 8.0 and 0 <= n['row'] < m_doms and 0 <= n['col'] < k_types))

    labels = sc['labels']
    onscreen = lambda n: 0.0 <= n['sx'] <= W and 0.0 <= n['sy'] <= H
    keep_l1 = [n for n in l1 if n.get('keep', True)]
    on_keep_l1 = [n for n in keep_l1 if onscreen(n)]
    off_keep_l1 = [n for n in keep_l1 if not onscreen(n)]
    by_for_l1 = {lb.get('for'): lb for lb in labels if lb.get('type') == 'l1'}

    l1_label_missing = 0 if narrow_ov else sum(1 for n in on_keep_l1 if n['id'] not in by_for_l1)
    l1_label_covered = 0 if narrow_ov else int(sc.get('l1LabelCovered', 0))

    # 라벨이 자기 자신이 아닌 노드 중심원을 덮는지 확인
    circles = (
        [('l1:' + n['id'], n['sx'], n['sy'], n['sr']) for n in l1]
        + [('l2:' + n['id'], n['sx'], n['sy'], n['sr']) for n in l2 if n.get('keep', True)]
        + [('l3:' + n['id'], n['sx'], n['sy'], n['sr']) for n in l3]
    )
    lab_overlap = sum(1 for a, b in itertools.combinations(labels, 2) if rect_overlap(a['box'], b['box']))
    lab_out = sum(
        1 for lb in labels
        if lb['box'][0] < -0.5 or lb['box'][1] < -0.5 or lb['box'][2] > W + 0.5 or lb['box'][3] > H + 0.5
    )
    lab_node = 0
    for lb in labels:
        own_suffix = ':' + str(lb.get('for', ''))
        for key, x, y, r in circles:
            if key.endswith(own_suffix):
                continue
            if rect_circle(lb['box'], x, y, r):
                lab_node += 1

    l1_label_far = 0
    l1_gap_max = 0.0
    l1_leader_count = 0
    l1_leader_overlap = 0
    l1_label_nearest_other = 0
    leader_entries = []
    if not narrow_ov:
        for n in on_keep_l1:
            lb = by_for_l1.get(n['id'])
            if not lb:
                continue
            own_gap = box_circle_gap(lb['box'], n['sx'], n['sy'], n['sr'])
            oth_gaps = [box_circle_gap(lb['box'], o['sx'], o['sy'], o['sr']) for o in keep_l1 if o['id'] != n['id']]
            if oth_gaps and own_gap > min(oth_gaps) - 0.5:
                l1_label_nearest_other += 1
            if lb.get('leader'):
                l1_leader_count += 1
                leader_entries.append((n['id'], tuple(lb['leader']), lb))
            else:
                l1_gap_max = max(l1_gap_max, own_gap)
                if own_gap > 24.0:
                    l1_label_far += 1
        for idx_l, (nid, seg, own_lb) in enumerate(leader_entries):
            own_key = 'l1:' + nid
            for key, cx, cy, cr in circles:
                if key == own_key:
                    continue
                if seg_circle_dist(seg, cx, cy) < max(0.0, cr - 0.5):
                    l1_leader_overlap += 1
            for other_lb in labels:
                if other_lb is own_lb:
                    continue
                if seg_rect_hit(seg, other_lb['box']):
                    l1_leader_overlap += 1
            for _, other_seg, _ in leader_entries[idx_l + 1:]:
                if seg_cross(seg, other_seg):
                    l1_leader_overlap += 1

    layer_ids = {lb.get('for') for lb in labels if lb.get('type') == 'layer'}
    layer_title_missing = 0 if narrow_ov else len({'L1', 'L2', 'L3'} - layer_ids)

    wps = sc.get('waypoints') or []
    wp_fors = {w.get('for') for w in wps if w.get('for')}
    wp_ids = {w.get('id') for w in wps if w.get('id')}
    l1_offscreen_no_waypoint = (
        0 if narrow_ov else sum(
            1 for n in off_keep_l1
            if n['id'] not in wp_fors and ('WP:OURS' if n.get('slot') == 0 else 'WP:L1:' + n['id']) not in wp_ids
        )
    )

    spectrum_head_missing = 0
    spectrum_head_out_x = 0
    spectrum_head_vgap_gt100 = 0
    spectrum_head_vgap_gt50 = 0
    if (not narrow_ov and sc.get('layoutMode') == 'spectrum'
            and sc.get('l3Mode') == 'hubs' and abs((sc.get('cam') or {}).get('yaw', 0.0)) < 1.08):
        keep_l2 = [n for n in l2 if n.get('keep', True)]
        by_dom_head = {
            lb['for'].split(':', 1)[1]: lb
            for lb in labels if lb.get('type') == 'rowHead' and str(lb.get('for', '')).startswith('DOMHEAD:')
        }
        for d in sorted({n['dom'] for n in keep_l2}):
            ns = [n for n in keep_l2 if n['dom'] == d]
            lb = by_dom_head.get(d)
            if not lb:
                spectrum_head_missing += 1
                continue
            b = lb['box']
            cx_b = (b[0] + b[2]) * 0.5
            ox = max(0.0, min(n['sx'] for n in ns) - cx_b, cx_b - max(n['sx'] for n in ns))
            vg = max(0.0, min(n['sy'] - n['sr'] for n in ns) - b[3], b[1] - max(n['sy'] + n['sr'] for n in ns))
            if ox > 0.0:
                spectrum_head_out_x += 1
            if vg > 100.0:
                spectrum_head_vgap_gt100 += 1
            if vg > 50.0:
                spectrum_head_vgap_gt50 += 1

    constellation_head_count = (
        sum(1 for lb in labels if lb.get('type') == 'rowHead')
        if sc.get('layoutMode') == 'constellation' else 0
    )
    hub_fors = {lb.get('for') for lb in labels if lb.get('type') == 'l3Hub'}
    hub_label_missing = (
        0 if narrow_ov or sc.get('l3Mode') != 'hubs' else sum(
            1 for n in l3 if n.get('kind') == 'hub' and onscreen(n) and n['id'] not in hub_fors
        )
    )
    venn_grp_label_count = (
        sum(1 for lb in labels if lb.get('type') == 'grp')
        if sc.get('layoutMode') == 'venn' else 0
    )

    fs_min = min((lb['fs'] for lb in labels), default=13)
    return {
        'W': W, 'H': H, 'dpr': sc['dpr'],
        'narrow_overview': narrow_ov,
        'l1_nodes': len(l1), 'l2_nodes': len(l2), 'l3_nodes': len(l3),
        'fibers_l12': sc['fibers']['l12'], 'fibers_l23': sc['fibers']['l23'],
        'non_finite': non_finite, 'node_outside': node_outside,
        'world_overlap': world_overlap, 'l1_overlap': l1_overlap,
        'l1_l2_overlap': l1_l2_overlap, 'l3_overlap': l3_overlap,
        'prism_bad': prism_bad,
        'label_count': len(labels), 'l1_label_missing': l1_label_missing,
        'l1_label_covered': l1_label_covered,
        'l1_label_far': l1_label_far, 'l1_gap_max': round(l1_gap_max, 1),
        'l1_leader_count': l1_leader_count, 'l1_leader_overlap': l1_leader_overlap,
        'l1_label_nearest_other': l1_label_nearest_other,
        'layer_title_missing': layer_title_missing,
        'l1_offscreen_no_waypoint': l1_offscreen_no_waypoint,
        'spectrum_head_missing': spectrum_head_missing,
        'spectrum_head_out_x': spectrum_head_out_x,
        'spectrum_head_vgap_gt100': spectrum_head_vgap_gt100,
        'spectrum_head_vgap_gt50': spectrum_head_vgap_gt50,
        'constellation_head_count': constellation_head_count,
        'hub_label_missing': hub_label_missing,
        'venn_grp_label_count': venn_grp_label_count,
        'label_overlap': lab_overlap, 'label_node_overlap': lab_node,
        'label_outside': lab_out, 'label_font_min': fs_min,
        'headers_count': len(sc.get('headers', [])),
        'layout_ms': sc['ms'],
    }


def compare(sc: dict, exp: dict) -> dict:
    l1_by_slot = {n['slot']: n for n in sc['l1']}
    l1_expect = [(s, exp['types'][s], exp['codes'][s]) for s in range(len(exp['types']))]
    l1_got = [(s, l1_by_slot[s]['id'], l1_by_slot[s]['code']) for s in sorted(l1_by_slot)]
    l1_ok = (l1_expect == l1_got)

    scr = {n['id']: n for n in sc['l2']}
    mism = []
    for sid, e in exp['stds'].items():
        s = scr.get(sid)
        if not s:
            mism.append([sid, 'missing'])
            continue
        if (s['cls'] != e['cls'] or s['mark'] != e['mark'] or s['group'] != e['group']
                or s['dom'] != e['dom'] or s['row'] != e['row'] or s['col'] != e['col']):
            mism.append([sid, {
                'screen': [s['cls'], s['mark'], s['group'], s['dom'], s['row'], s['col']],
                'expect': [e['cls'], e['mark'], e['group'], e['dom'], e['row'], e['col']],
            }])
    extra = [sid for sid in scr if sid not in exp['stds']]

    ginside = {}
    for n in sc['l2']:
        ginside[n['group']] = ginside.get(n['group'], 0) + 1
    groups_ok = (exp['groups'] == ginside)

    hubs_ok = (sc['l3Mode'] == 'hubs' and len(sc['l3']) == exp['mDoms'])
    hub_mism = []
    if sc['l3Mode'] == 'hubs':
        for hb in sc['l3']:
            eh = exp['hubs'].get(hb['dom'])
            if not eh or hb['rCount'] != eh['rCount'] or hb['bCount'] != eh['bCount']:
                hub_mism.append([hb['dom'], {'screen': [hb['rCount'], hb['bCount']], 'expect': eh}])
        if hub_mism:
            hubs_ok = False

    fscr = {f['id']: f['n'] for f in sc['flt']}
    return {
        'l1_ok': l1_ok,
        'std_mismatch': mism,
        'std_extra': extra,
        'groups_expect': exp['groups'],
        'groups_inside': ginside,
        'groups_ok': groups_ok,
        'hubs_ok': hubs_ok,
        'hub_mismatch': hub_mism,
        'marks_expect': exp['marks'],
        'filters_expect': exp['filters'],
        'filters_button': fscr,
    }


SUM_JS = r"""
(args) => {
  const [base, scope, sid] = args;
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i])), EK = Object.fromEntries(raw.ekinds.map((n, i) => [n, i]));
  const key = k => raw.keys[+k];
  const props = p => { const o = {}; for (const [k, v] of Object.entries(p || {})) o[key(k)] = v; return o; };
  const nodes = raw.nodes, idx = new Map(nodes.map((n, i) => [n[0], i]));
  const sector = {};
  nodes.forEach(n => { if (n[1] === NK['회사']) sector[n[3]] = props(n[4])['업권'] || ''; });
  const inScope = code => scope === 'all' || (scope === 'life' ? sector[code] === '생명보험' : sector[code] === '손해보험');
  const types = [base].concat((raw.summary['맞붙는종형'][base] || []).filter(id => inScope(nodes[idx.get(id)][3])));
  const si = idx.get(sid);
  const E = raw.edges.concat(raw.edges2 || []);
  const inc = new Map(), mapped = new Set();
  E.forEach(e => {
    if (e[2] === EK['포함']) { if (!inc.has(e[0])) inc.set(e[0], []); inc.get(e[0]).push(e[1]); }
    if (e[2] === EK['매핑'] && e[1] === si && nodes[e[0]][1] === NK['급부']) mapped.add(e[0]);
  });
  const held = new Map();
  (raw.edges2 || []).forEach(e => { if (e[2] === EK['보유'] && e[1] === si) held.set(e[0], props(e[3])); });
  const expect = [];
  types.forEach((vid, slot) => {
    const vi = idx.get(vid);
    if (!held.has(vi)) return;
    const rs = new Set(), bs = new Set();
    (inc.get(vi) || []).filter(x => nodes[x][1] === NK['특약']).forEach(ri => (inc.get(ri) || []).forEach(b => { if (mapped.has(b)) { rs.add(ri); bs.add(b); } }));
    const hp = held.get(vi);
    expect.push({ slot, vid, vi, r: rs.size, b: bs.size, wm: +(hp['매핑검수대기급부수'] || 0), we: +(hp['추출검수대기급부수'] || 0) });
  });
  const dbg = App.graphDebugState();
  const l3Slots = Array.from(new Set((dbg.l3 || []).flatMap(n => Array.isArray(n.slots) ? n.slots : (n.slot != null ? [n.slot] : [])))).sort((a, b) => a - b);
  const panel = Array.from(document.querySelectorAll('#z-right .ev-body dl.kv')).slice(0, 1).flatMap(dl =>
    Array.from(dl.querySelectorAll('dt')).map(dt => ({ org: dt.textContent.trim(), dd: (dt.nextElementSibling || {}).textContent || '' }))
  );
  return { expect, l3Mode: dbg.l3Mode, l3Slots, l3Count: (dbg.l3 || []).length, fibersL23: dbg.fibers.l23, panel };
}
"""

SAMPLE_JS = r"""
(args) => new Promise(resolve => {
  const [cond, ms] = args;
  const pos = () => {
    const dbg = window.App && App.graphDebugState ? App.graphDebugState() : null;
    const out = {};
    if (!dbg || !dbg.ready) return out;
    dbg.l2.forEach(n => { out[n.id] = [n.tipX, n.tipY]; });
    return out;
  };
  const frames = [{ t: 0, p: pos() }];
  const t0 = performance.now();
  App.set(cond);
  const tick = () => {
    const t = performance.now() - t0;
    frames.push({ t, p: pos() });
    if (t < ms) requestAnimationFrame(tick); else resolve(frames);
  };
  requestAnimationFrame(tick);
})
"""


def base_ids(bases, names):
    def find(pat):
        return next((b for b in bases if re.search(pat, names.get(b, ''))), None)
    b1, b2, b3, b4 = find('1종'), find('2종'), find('3종'), find('4종')
    bt = find('통합')
    return b1, b2, b3, b4, bt


async def click_l2_by_name(pg, nm: str):
    pt = await pg.evaluate("""(nm) => {
      const cv = document.getElementById('gr-tensor-canvas');
      const dbg = App.graphDebugState();
      if (!cv || !dbg || !dbg.ready) return null;
      const nd = dbg.l2.find(x => x.name === nm);
      if (!nd) return null;
      cv.scrollIntoView({ block: 'center' });
      const r = cv.getBoundingClientRect();
      return { id: nd.id, x: r.left + nd.tipX, y: r.top + nd.tipY };
    }""", nm)
    if not pt:
        return None
    await pg.mouse.click(pt['x'], pt['y'])
    return pt['id']


async def stage4_sel(pg, bases, names):
    b1 = base_ids(bases, names)[0]
    await set_cond(pg, b1, 'all')
    sel = {}
    for nm in ['암 수술비', '일반암 진단비', '종별 수술비(최고 종 기준)']:
        await pg.evaluate("() => App.unselect({ restoreFocus: false })")
        await pg.wait_for_timeout(120)
        before = await pg.evaluate(SCREEN_JS)
        clicked = await click_l2_by_name(pg, nm)
        await pg.wait_for_timeout(240)
        after = await pg.evaluate(SCREEN_JS)
        sd = await pg.evaluate(SUM_JS, [b1, 'all', clicked]) if clicked else None
        bmap = {n['id']: n for n in before['l2']}
        move = max(math.hypot(n['sx'] - bmap[n['id']]['sx'], n['sy'] - bmap[n['id']]['sy']) for n in after['l2'])
        L = layout_metrics(after)
        panel_ok = False
        slots_ok = False
        if sd:
            exp_slots = [e['slot'] for e in sd['expect']]
            min_fibers = min(len(exp_slots), 2) if len(before['l1']) > 4 else len(exp_slots)
            slots_ok = (sd['l3Mode'] == 'chain' and sd['l3Slots'] == exp_slots and sd['fibersL23'] >= min_fibers)
            panel_ok = len(sd['panel']) == len(sd['expect']) and all(
                pn['dd'].startswith(f"특약 {e['r']:,}, 급부 {e['b']:,}")
                for e, pn in zip(sd['expect'], sd['panel'])
            )
        sel[nm] = {
            'clicked': clicked,
            'max_move': round(move, 3),
            'area_change': [after['W'] - before['W'], after['H'] - before['H']],
            'l3_mode': after['l3Mode'],
            'l3_nodes': len(after['l3']),
            'l3_overlap': L['l3_overlap'],
            'label_overlap': L['label_overlap'],
            'label_outside': L['label_outside'],
            'node_outside': L['node_outside'],
            'slots_ok': slots_ok,
            'panel_ok': panel_ok,
            'panel_open': await pg.evaluate("() => document.getElementById('z-right').classList.contains('is-picked')"),
        }
    if await pg.evaluate("() => App.state.sel.graph != null"):
        await pg.keyboard.press('Escape')
    await pg.wait_for_timeout(180)
    return sel


async def stage4_cam_and_bundle(pg):
    await pg.evaluate("() => App.set({ motion: 'off' })")
    out = {}
    for mode in ['front', 'side', 'iso']:
        await pg.locator(f'[data-gr-cam="{mode}"]').first.click()
        await pg.wait_for_timeout(80)
        sc = await pg.evaluate(SCREEN_JS)
        L = layout_metrics(sc)
        extra_ok = True
        if mode == 'front':
            # 정면 평면 모드: yaw=0, pitch=0 및 단독 보유 서측 위상 정렬(3사 이하 교집합 모드에서는 shared < peer 추가 검증)
            by_cls = {c: [n['sx'] for n in sc['l2'] if n['cls'] == c] for c in ('only', 'shared', 'peer')}
            cls_ok = True
            if by_cls['only'] and by_cls['shared']:
                cls_ok = cls_ok and (sum(by_cls['only']) / len(by_cls['only']) < sum(by_cls['shared']) / len(by_cls['shared']))
            if len(sc['l1']) <= 4 and by_cls['shared'] and by_cls['peer']:
                cls_ok = cls_ok and (sum(by_cls['shared']) / len(by_cls['shared']) < sum(by_cls['peer']) / len(by_cls['peer']))
            if by_cls['only'] and by_cls['peer']:
                cls_ok = cls_ok and (sum(by_cls['only']) / len(by_cls['only']) < sum(by_cls['peer']) / len(by_cls['peer']))
            extra_ok = (abs(sc['cam']['yaw']) < 1e-3 and abs(sc['cam']['pitch']) < 1e-3 and cls_ok)
        elif mode == 'side':
            # 측면 계층 모드: L1(좌) < L2(중) < L3(우) 3계층 비평면 곡면 쉘 수평 분리 검증
            max_l1 = max(n['sx'] for n in sc['l1'])
            min_l2 = min(n['sx'] for n in sc['l2'])
            max_l2 = max(n['sx'] for n in sc['l2'])
            min_l3 = min(n['sx'] for n in sc['l3'])
            extra_ok = (max_l1 < min_l2 and max_l2 < min_l3)
        out[mode] = {
            'cam': sc['cam'],
            'label_overlap': L['label_overlap'],
            'label_outside': L['label_outside'],
            'node_outside': L['node_outside'],
            'geometry_ok': extra_ok,
        }
    await pg.locator('[data-gr-bundle-mode="curve"]').first.click()
    await pg.wait_for_timeout(60)
    sc_curve = await pg.evaluate(SCREEN_JS)
    await pg.locator('[data-gr-bundle-mode="bundle"]').first.click()
    await pg.wait_for_timeout(60)
    sc_bundle = await pg.evaluate(SCREEN_JS)
    await pg.locator('[data-gr-cam="reset"]').first.click()
    await pg.wait_for_timeout(60)
    sc_reset = await pg.evaluate(SCREEN_JS)
    out['bundle_toggle_ok'] = (sc_curve['cam']['beta'] == 0.0 and abs(sc_bundle['cam']['beta'] - 0.8) < 0.05)
    out['reset_ok'] = (abs(sc_reset['cam']['yaw'] - (-0.36)) < 0.01 and abs(sc_reset['cam']['pitch'] - 0.24) < 0.01 and sc_reset['cam']['zoom'] == 1.0)
    await pg.evaluate("() => App.set({ motion: 'on' })")
    return out


async def stage4(pg, bases, names):
    out = {}
    b1, b2, b3, b4, bt = base_ids(bases, names)
    out['bases'] = {'1': b1, '2': b2, '3': b3, '4': b4, 'unified': bt}
    out['selection'] = await stage4_sel(pg, bases, names)
    out['cam_bundle'] = await stage4_cam_and_bundle(pg)

    # 5.3 근거 2단계 경로: 관련 담보 표시가 붙은 담보를 호버해 담보 관계 아치 곡선 중 2단계 근거 간선이 함께 뜨는지 검증
    ev = {}
    five = [b for b in [b1, b2, b3, b4, bt] if b]
    for b in five:
        await set_cond(pg, b, 'all')
        ev[names[b]] = await pg.evaluate("""async () => {
          const cv = document.getElementById('gr-tensor-canvas');
          const r = cv.getBoundingClientRect();
          const dbg0 = App.graphDebugState();
          const targets = dbg0.l2.filter(n => /ours-wide|ours-part|peer-rel/.test(n.mark));
          let two = 0; const names = []; let twoPeer = 0; const peerNames = [];
          for (const nd of targets) {
            cv.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: r.left + nd.tipX, clientY: r.top + nd.tipY, pointerType: 'mouse' }));
            await new Promise(res => requestAnimationFrame(res));
            const dbg = App.graphDebugState();
            const pairs = dbg.relArcPairs || [];
            if (pairs.some(p => p[0] !== nd.id && p[1] !== nd.id)) {
              if (/ours-wide|ours-part/.test(nd.mark)) { two++; names.push(nd.name); }
              else { twoPeer++; peerNames.push(nd.name); }
            }
          }
          cv.dispatchEvent(new PointerEvent('pointerleave', { bubbles: true }));
          return { marked: targets.length, two_step: two, names, two_step_peer_rel: twoPeer, peer_rel_names: peerNames };
        }""")
    out['evidence_two_step'] = ev
    return out


# ---------------------------------------------------------------- 종형 구성(#gr-vt-svg) 및 시장 동향(#gr-mk-svg) 곡선 번들 검증
ALT_JS = r"""
() => {
  const svg = document.querySelector('#gr-vt-svg, #gr-mk-svg');
  if (!svg) return null;
  const tr = el => { const m = /translate\(([-\d.]+)[ ,]+([-\d.]+)\)/.exec(el.getAttribute('transform') || ''); return m ? [+m[1], +m[2]] : [0, 0]; };
  const nodes = Array.from(svg.querySelectorAll('.gr-l-nodes > .gr-v')).map(el => {
    const [x, y] = tr(el);
    return { id: el.dataset.grId, kind: el.dataset.grKind, x, y, r: +el.dataset.grR, org: el.dataset.grOrg || '', state: el.dataset.grState || '' };
  });
  const edges = [];
  let lineEdges = 0;
  svg.querySelectorAll('.gr-l-edges .gr-e').forEach(el => {
    const tag = el.tagName.toLowerCase();
    if (tag === 'line') {
      lineEdges += 1;
      pts = [[+el.getAttribute('x1'), +el.getAttribute('y1')], [+el.getAttribute('x2'), +el.getAttribute('y2')]];
      edges.push({ s: el.dataset.grS, t: el.dataset.grT, k: el.dataset.grEkind, pts, tag, d: '' });
      return;
    }
    const d = (el.getAttribute('d') || '').trim();
    const v = (d.match(/-?[\d.]+/g) || []).map(Number);
    const pts = [];
    if (v.length === 8 && /\sC/.test(d)) {
      const [x0, y0, c1x, c1y, c2x, c2y, x1, y1] = v;
      for (let i = 0; i <= 16; i++) {
        const u = i / 16, m = 1 - u;
        pts.push([
          m*m*m*x0 + 3*m*m*u*c1x + 3*m*u*u*c2x + u*u*u*x1,
          m*m*m*y0 + 3*m*m*u*c1y + 3*m*u*u*c2y + u*u*u*y1,
        ]);
      }
    } else if (v.length === 6 && /\sQ/.test(d)) {
      const [x0, y0, cx, cy, x1, y1] = v;
      for (let i = 0; i <= 16; i++) {
        const u = i / 16, m = 1 - u;
        pts.push([m*m*x0 + 2*m*u*cx + u*u*x1, m*m*y0 + 2*m*u*cy + u*u*y1]);
      }
    }
    edges.push({ s: el.dataset.grS, t: el.dataset.grT, k: el.dataset.grEkind, pts, tag, d });
  });
  const labels = Array.from(svg.querySelectorAll('.gr-l-labels [data-gr-lbox]')).map(el => {
    const bb = el.getBBox();
    return {
      type: el.dataset.grLb, for: el.dataset.grFor || '',
      box: el.dataset.grLbox.split(',').map(Number),
      bbox: [bb.x, bb.y, bb.x + bb.width, bb.y + bb.height],
      text: el.textContent,
      body: (el.querySelector('.gr-vlb-b') || {}).textContent || '',
      suffix: ((el.querySelector('.gr-vlb-rn') || {}).textContent || '').trim(),
      font: parseFloat(getComputedStyle(el).fontSize),
      more: el.dataset.grMore != null ? +el.dataset.grMore : null,
    };
  });
  const bx = svg.querySelector('.gr-vbox');
  let box = null, unmapped = null, varId = '';
  if (bx) {
    const [x, y] = tr(bx);
    const r = bx.querySelector('rect');
    box = [x + +r.getAttribute('x'), y + +r.getAttribute('y'), x + +r.getAttribute('x') + +r.getAttribute('width'), y + +r.getAttribute('y') + +r.getAttribute('height')];
    unmapped = bx.dataset.grUnmapped != null ? +bx.dataset.grUnmapped : null;
    varId = bx.dataset.grId;
  }
  const host = svg.parentElement;
  return {
    view: svg.id, W: +svg.getAttribute('width'), H: +svg.getAttribute('height'),
    hostH: host.clientHeight, hscroll: host.scrollWidth - host.clientWidth,
    lineEdges, nodes, edges, labels, box, unmapped, varId,
  };
}
"""

VT_EXPECT_JS = r"""
(vid) => {
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i])), EK = Object.fromEntries(raw.ekinds.map((n, i) => [n, i]));
  const keys = raw.keys;
  const prop = (n, k) => { const p = n[4] || {}; const j = keys.indexOf(k); return p[j]; };
  const E = raw.edges.concat(raw.edges2 || []);
  const vi = raw.nodes.findIndex(n => n[0] === vid);
  const riders = E.filter(e => e[2] === EK['포함'] && e[0] === vi && raw.nodes[e[1]][1] === NK['특약']).map(e => e[1]);
  const rs = new Set(riders);
  const bens = Array.from(new Set(E.filter(e => e[2] === EK['포함'] && rs.has(e[0]) && raw.nodes[e[1]][1] === NK['급부']).map(e => e[1])));
  const mapped = new Set(E.filter(e => e[2] === EK['매핑'] && raw.nodes[e[0]][1] === NK['급부']).map(e => e[0]));
  const renew = {};
  riders.forEach(r => { renew[raw.nodes[r][0]] = prop(raw.nodes[r], '갱신여부') || ''; });
  const vs = raw.summary && raw.summary['종형'] && raw.summary['종형'][vid];
  return {
    riders: riders.map(r => raw.nodes[r][0]), bens: bens.map(b => raw.nodes[b][0]),
    mappedBens: bens.filter(b => mapped.has(b)).map(b => raw.nodes[b][0]),
    unmappedBens: bens.filter(b => !mapped.has(b)).length,
    summaryUnmapped: vs ? vs['미연결급부'] : null, renew,
  };
}
"""

MK_EXPECT_JS = r"""
() => {
  const raw = JSON.parse(document.getElementById('graph-data').textContent);
  const NK = Object.fromEntries(raw.kinds.map((n, i) => [n, i]));
  const keys = raw.keys;
  const prop = (n, k) => { const p = n[4] || {}; return p[keys.indexOf(k)]; };
  const news = raw.nodes.filter(n => n[1] === NK['시장 동향']);
  const EK = Object.fromEntries(raw.ekinds.map((n, i) => [n, i]));
  const cat = {}, pub = {};
  news.forEach(n => { cat[n[0]] = prop(n, '분류유형') || ''; });
  raw.edges.concat(raw.edges2 || []).forEach(e => {
    if (e[2] === EK['발표'] && raw.nodes[e[1]][1] === NK['시장 동향'] && raw.nodes[e[0]][1] === NK['회사']) pub[raw.nodes[e[1]][0]] = raw.nodes[e[0]][0];
  });
  return {
    sales: (App.S['시장소식']['소식'] || []).map(x => x['동향ID']),
    passed: news.filter(n => prop(n, '선별상태') === 'passed').length,
    all: news.length,
    below: news.filter(n => prop(n, '선별상태') === 'below').map(n => [n[0], prop(n, '판정확률')]),
    cat, pub,
  };
}
"""

RENEW_NAME = {'갱신': '(갱신형)', '비갱신': '(비갱신형)'}
CURVE_RE = re.compile(r'^M[-\d.]+,[-\d.]+\s+(?:Q[-\d.]+,[-\d.]+\s+[-\d.]+,[-\d.]+|C[-\d.]+,[-\d.]+\s+[-\d.]+,[-\d.]+\s+[-\d.]+,[-\d.]+)$')


def alt_layout(sc):
    nodes, edges, labels = sc['nodes'], sc['edges'], sc['labels']
    ov = 0
    for a, b in itertools.combinations(nodes, 2):
        if math.hypot(a['x'] - b['x'], a['y'] - b['y']) < a['r'] + b['r'] - 0.01:
            ov += 1
    box_ov = sum(1 for n in nodes if sc['box'] and rect_circle(sc['box'], n['x'], n['y'], n['r']))
    cross = 0
    for a, b in itertools.combinations(edges, 2):
        if {a['s'], a['t']} & {b['s'], b['t']}:
            continue
        for i in range(len(a['pts']) - 1):
            hit = False
            for j in range(len(b['pts']) - 1):
                if seg_cross((*a['pts'][i], *a['pts'][i + 1]), (*b['pts'][j], *b['pts'][j + 1])):
                    cross += 1
                    hit = True
                    break
            if hit:
                break
    lb = list(labels)
    lab_ov = sum(1 for a, b in itertools.combinations(lb, 2) if rect_overlap(a['box'], b['box']))
    lab_node = sum(1 for a in lb for n in nodes if a['for'] != n['id'] and rect_circle(a['box'], n['x'], n['y'], n['r']))
    lab_box = sum(1 for a in lb if sc['box'] and rect_overlap(a['box'], sc['box']))
    lab_out = sum(1 for a in lb if a['box'][0] < 0 or a['box'][1] < 0 or a['box'][2] > sc['W'] or a['box'][3] > sc['H'])
    bbox_out = sum(1 for a in lb if a['bbox'][2] > a['box'][2] + 1.5 or a['bbox'][0] < a['box'][0] - 1.5)
    orth = sc['lineEdges'] + sum(1 for e in edges if e['tag'] != 'path' or not CURVE_RE.fullmatch(e['d']))
    node_out = sum(1 for n in nodes if n['x'] - n['r'] < 0 or n['y'] - n['r'] < 0 or n['x'] + n['r'] > sc['W'] or n['y'] + n['r'] > sc['H'])
    return {
        'nodes': len(nodes), 'edges': len(edges), 'line_edges': sc['lineEdges'],
        'node_overlap': ov, 'node_box_overlap': box_ov, 'crossings': cross,
        'label_overlap': lab_ov, 'label_node_overlap': lab_node, 'label_box_overlap': lab_box,
        'label_outside': lab_out, 'label_text_wider_than_box': bbox_out,
        'label_font_min': min([a['font'] for a in lb] or [13]),
        'orthogonal_edges': orth, 'node_outside': node_out, 'hscroll': sc['hscroll'],
    }


def vt_check(sc, exp):
    ids = {n['id'] for n in sc['nodes']}
    shown_r = [r for r in exp['riders'] if r in ids]
    shown_b = [b for b in exp['bens'] if b in ids]
    badge = sum(l['more'] or 0 for l in sc['labels'] if l['type'] == 'badge')
    hidden_mapped = len([b for b in exp['mappedBens'] if b not in ids])
    rl = [l for l in sc['labels'] if l['type'] == 'rider']
    renew_bad = [l['for'] for l in rl if l['suffix'] != RENEW_NAME.get(exp['renew'].get(l['for'], ''), '') or not l['text'].endswith(l['suffix'])]
    return {
        'riders': f"{len(shown_r)}/{len(exp['riders'])}", 'bens': f"{len(shown_b)}/{len(exp['bens'])}",
        'riders_all_shown': len(shown_r) == len(exp['riders']), 'bens_all_shown': len(shown_b) == len(exp['bens']),
        'badge_sum': badge, 'hidden_mapped_bens': hidden_mapped, 'badge_ok': badge == hidden_mapped,
        'box_unmapped': sc['unmapped'], 'raw_unmapped_bens': exp['unmappedBens'], 'summary_unmapped': exp['summaryUnmapped'],
        'unmapped_ok': sc['unmapped'] == exp['unmappedBens'], 'rider_labels': len(rl), 'rider_label_renew_bad': renew_bad,
        'extra_kinds': sorted({n['kind'] for n in sc['nodes']} - {'특약', '급부', '표준담보'}),
    }


async def wait_tensor(pg):
    await pg.wait_for_function(
        "() => { const bl = document.getElementById('boot-loader'); const blDone = !bl || bl.hidden || getComputedStyle(bl).pointerEvents === 'none' || getComputedStyle(bl).display === 'none'; const cv = document.getElementById('gr-tensor-canvas'); const d = window.App && App.graphDebugState ? App.graphDebugState() : null; return !!(blDone && cv && d && d.ready && !d.morphing && !d.camTweening); }",
        timeout=10000,
    )
    await pg.wait_for_timeout(120)


async def wait_alt(pg, sel):
    if sel == '#gr-tensor-canvas':
        await wait_tensor(pg)
        return
    await pg.wait_for_function(f"() => !!document.querySelector('{sel}')", timeout=8000)
    await pg.wait_for_timeout(180)
    await pg.wait_for_function("() => !document.querySelector('.gr-l-ghost > *')", timeout=8000)
    await pg.wait_for_timeout(120)


async def open_node(pg, node_id):
    await pg.evaluate(
        "(id) => { const raw = JSON.parse(document.getElementById('graph-data').textContent); const i = raw.nodes.findIndex(n => n[0] === id); const b = document.createElement('button'); b.dataset.grSelIdx = String(i); document.getElementById('z-left').appendChild(b); b.click(); b.remove(); }",
        node_id,
    )


def static_check():
    src = (ROOT / 'proto_src/console4/tab6.js').read_text(encoding='utf-8')
    gone = [
        'COL_KINDS', 'COL_OF_KIND', 'drawOrthogonalEdges', 'columnCountText', 'renderVariantRiderColHTML',
        'expandDomainStep', 'expandStdStep', 'neighborGroupsOf', 'expandNeighborGroup', 'syncVariantDownstream',
        'varStdPaths', 'varDomStds', 'matchedVariants', 'stdOwnershipClass', 'buildCoverStdColumns',
        'RIDER_GRP_ORDER', 'riderGroupRank', 'lineStyleLabel', 'state.cols', 'batches', 'varLimits', 'varMores',
    ]
    css = (ROOT / 'proto_src/console4/tab6.css').read_text(encoding='utf-8')
    return {
        'kind_number_compare': re.findall(r'\.k\s*===\s*\d|\bek:\s*\d|\.ek\s*===\s*\d', src),
        'math_random': src.count('Math.random'),
        'removed_names_left': [n for n in gone if re.search(r'\b' + re.escape(n) + r'\b', src)],
        'css_left': [s for s in ['.gr-col-bar', '.gr-cols-grid', '.gr-col{', '.gr-c-', '.gr-node', '.gr-vpath'] if s in css],
    }


async def alt_checks(pg, b1):
    out = {}
    names = await pg.evaluate(
        "() => { const raw = JSON.parse(document.getElementById('graph-data').textContent); return raw.nodes.filter(n => n[2].includes('간편가입형(1년)') && n[3] === 'HANWHALIFE').map(n => n[0]); }"
    )
    await pg.evaluate("() => { if (App.state.tab !== 'graph') App.go('graph'); }")
    await pg.wait_for_timeout(300)
    await set_cond(pg, b1, 'all')
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="cover"]')
    await wait_tensor(pg)
    out['org_code_text_cover'] = await pg.evaluate(ORG_TEXT_JS)

    # 종형 구성(#gr-vt-svg) 곡선 번들 검증
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="variant"]')
    await wait_alt(pg, '#gr-vt-svg')
    for vid in [b1] + names[:1]:
        if vid != b1:
            await open_node(pg, vid)
            await wait_alt(pg, '#gr-vt-svg')
        sc = await pg.evaluate(ALT_JS)
        exp = await pg.evaluate(VT_EXPECT_JS, vid)
        out[f'variant|{vid}'] = {
            'layout': alt_layout(sc),
            'data': vt_check(sc, exp),
            'org_code_text': await pg.evaluate(ORG_TEXT_JS),
        }

    # 시장 동향(#gr-mk-svg) 곡선 번들 + .gr-mk-c 역방향 강조 검증
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="news"]')
    await wait_alt(pg, '#gr-mk-svg')
    mexp = await pg.evaluate(MK_EXPECT_JS)
    mk = {}
    for f in ['week', 'allweek', 'all']:
        await pg.evaluate("(s) => document.querySelector(s).click()", f'[data-gr-nf="{f}"]')
        await wait_alt(pg, '#gr-mk-svg')
        sc = await pg.evaluate(ALT_JS)
        news = [n for n in sc['nodes'] if n['kind'] == '시장 동향']
        orgs = {n['id'] for n in sc['nodes'] if n['kind'] == '회사'}
        nmap = {n['id']: n for n in news}
        pub_e = [e for e in sc['edges'] if e['k'] == '발표']
        cat_e = [e for e in sc['edges'] if e['k'] != '발표']
        cross_group = sum(1 for e in pub_e if not (e['t'] in nmap and nmap[e['t']]['org'] == e['s'] == mexp['pub'].get(e['t'])))
        cross_group += sum(1 for e in cat_e if not (e['s'] in nmap and e['t'] == 'MKC:' + mexp['cat'].get(e['s'], '')))
        cross_group += sum(1 for i in nmap if sum(1 for e in pub_e if e['t'] == i) != 1 or sum(1 for e in cat_e if e['s'] == i) != 1)
        cat_ids = {n['id'] for n in sc['nodes'] if n['kind'] == '동향 분류'}
        cat_ok = cat_ids == {'MKC:' + mexp['cat'][i] for i in nmap}
        raw_prob = [l['text'] for l in sc['labels'] for _, pr in mexp['below'] if pr is not None and str(pr) in l['text']]
        btn = await pg.evaluate(f"() => +document.querySelector('[data-gr-nf=\"{f}\"] .num').textContent.replace(/,/g, '')")
        mk[f] = {
            'layout': alt_layout(sc), 'news': len(news), 'button_count': btn, 'orgs': len(orgs),
            'var_or_std_nodes': sum(1 for n in sc['nodes'] if n['kind'] in ('종형', '표준담보')),
            'edges_between_groups': cross_group,
            'below_shown': [n['id'] for n in news if n['state'] == 'below'],
            'svg_h': sc['H'], 'host_h': sc['hostH'],
            'cat_nodes': len(cat_ids), 'cat_nodes_ok': cat_ok, 'raw_prob_in_labels': raw_prob,
        }
        if f == 'week':
            mk[f]['same_as_sales'] = sorted(n['id'] for n in news) == sorted(mexp['sales'])
            mk[f]['org_code_text'] = await pg.evaluate(ORG_TEXT_JS)

    # .gr-mk-c 동향 분류 다이아몬드 클릭 시 역방향 일제 강조 & 상세 패널 & 재클릭 해제 검증
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-nf="week"]')
    await wait_alt(pg, '#gr-mk-svg')
    cat_res = await pg.evaluate("""async () => {
      const cEl = document.querySelector('#gr-mk-svg .gr-mk-c');
      if (!cEl) return { ok: false, reason: 'no_cat_el' };
      cEl.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await new Promise(r => setTimeout(r, 80));
      const mcOn = document.querySelectorAll('#gr-mk-svg .gr-mc.is-keep.is-esel').length;
      const mnOn = document.querySelectorAll('#gr-mk-svg .gr-mk-n.is-keep').length;
      const meOn = document.querySelectorAll('#gr-mk-svg .gr-me.is-keep').length;
      const moOn = document.querySelectorAll('#gr-mk-svg .gr-mk-o.is-keep').length;
      const panelOpen = document.getElementById('z-right').classList.contains('is-picked');
      cEl.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await new Promise(r => setTimeout(r, 260));
      const cleared = App.state.sel.graph == null
        && !document.querySelector('#gr-mk-svg').classList.contains('is-selm');
      return { ok: mcOn > 0 && mnOn > 0 && meOn > 0 && moOn > 0 && panelOpen && cleared, mcOn, mnOn, meOn, moOn, panelOpen, cleared };
    }""")
    mk['cat_reverse_highlight'] = cat_res
    mk['expect'] = {'sales': len(mexp['sales']), 'passed': mexp['passed'], 'all': mexp['all'], 'below': mexp['below']}
    out['news'] = mk
    await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="cover"]')
    await wait_tensor(pg)
    return out


def alt_fails(a):
    f = []
    for k, v in a.items():
        if not k.startswith('variant|'):
            continue
        L, D = v['layout'], v['data']
        one = k.endswith('_8dba92') or (D['riders_all_shown'] and D['bens_all_shown'])
        lim = 35 if one else 80
        if L['node_overlap'] or L['node_box_overlap']:
            f.append(k + ':overlap')
        if L['crossings'] > lim:
            f.append(k + f":crossings>{lim}")
        if L['label_overlap'] or L['label_node_overlap'] or L['label_box_overlap'] or L['label_outside'] or L['label_font_min'] < 13:
            f.append(k + ':labels')
        if L['line_edges'] or L['orthogonal_edges'] or L['node_outside'] or L['hscroll'] > 0:
            f.append(k + ':layout')
        if not D['badge_ok'] or not D['unmapped_ok'] or D['rider_label_renew_bad'] or D['extra_kinds']:
            f.append(k + ':data')
        if v['org_code_text']:
            f.append(k + ':org_code')
    n = a.get('news', {})
    e = n.get('expect', {})
    for fk, want in (('week', e.get('sales')), ('allweek', e.get('passed')), ('all', e.get('all'))):
        m = n.get(fk)
        if not m:
            f.append('news:' + fk)
            continue
        L = m['layout']
        if (m['news'] != want or m['button_count'] != want or m['var_or_std_nodes']
                or m['edges_between_groups'] or not m.get('cat_nodes_ok') or m.get('raw_prob_in_labels')):
            f.append('news:' + fk + ':data')
        if (L['line_edges'] or L['orthogonal_edges'] or L['node_overlap']
                or L['label_overlap'] or L['label_node_overlap'] or L['label_font_min'] < 13 or L['hscroll'] > 0):
            f.append('news:' + fk + ':layout')
    if n.get('week') and (not n['week'].get('same_as_sales') or n['week'].get('org_code_text')):
        f.append('news:week:sales_or_org_code')
    if n.get('all') and sorted(n['all']['below_shown']) != sorted(x[0] for x in e.get('below', [])):
        f.append('news:all:below')
    if not (n.get('cat_reverse_highlight') or {}).get('ok'):
        f.append('news:cat_reverse_highlight')
    if a.get('org_code_text_cover'):
        f.append('cover:org_code')
    st = a.get('static', {})
    if st.get('kind_number_compare') or st.get('math_random') or st.get('removed_names_left') or st.get('css_left'):
        f.append('static')
    return f


async def set_cond(pg, base, scope):
    await pg.evaluate("(a) => App.set({ base: a[0], peerScope: a[1] })", [base, scope])
    await pg.wait_for_timeout(120)
    await wait_tensor(pg)


async def filter_counts(pg):
    out = {}
    for fid in ['win', 'lose', 'diff', 'wait', 'rel']:
        info = await pg.evaluate("""(fid) => {
          const el = document.querySelector(`[data-gr-filter="f:${fid}"]`);
          if (!el) return null;
          const off = el.getAttribute('aria-disabled') === 'true';
          const numEl = el.querySelector('.num');
          const numTxt = ((numEl ? numEl.textContent : '') || '').replace(/,/g, '').trim();
          const num = numTxt ? parseInt(numTxt, 10) : 0;
          if (!off) el.click();
          return { off, num };
        }""", fid)
        if not info:
            out[fid] = 0
            continue
        await pg.wait_for_timeout(45)
        out[fid] = await pg.evaluate("() => App.graphDebugState().l2.filter(n => n.on).length") if not info['off'] else 0
        pressed = await pg.evaluate("(fid) => { const el = document.querySelector(`[data-gr-filter=\"f:${fid}\"]`); return !!(el && el.getAttribute('aria-pressed') === 'true'); }", fid)
        if info['off'] != (info['num'] == 0) or (info['off'] and pressed):
            out.setdefault('zero_disabled_bad', []).append(fid)
        if not info['off']:
            await pg.evaluate("(fid) => { const el = document.querySelector(`[data-gr-filter=\"f:${fid}\"]`); if (el) el.click(); }", fid)
        await pg.wait_for_timeout(30)
    return out


def coords(sc):
    return sorted(
        [(n['id'], round(n['sx'], 2), round(n['sy'], 2)) for n in sc['l1']]
        + [(n['id'], round(n['sx'], 2), round(n['sy'], 2), round(n['tipX'], 2), round(n['tipY'], 2)) for n in sc['l2']]
        + [(n['id'], round(n['sx'], 2), round(n['sy'], 2)) for n in sc['l3']]
    )


async def callout_checks(pg, bases, names, click):
    """좌측 모든 활성 필터(비교 결과/보유 구분) 및 L3 대분류 허브 클릭 시 라벨 무겹침과 프리즘 클릭 선택을 검증한다."""
    out = {}
    default = await pg.evaluate("() => (App.S['기준종형'][0] || {})['종형ID'] || App.state.base")
    b1 = base_ids(bases, names)[0]
    for b in [x for x in dict.fromkeys([default, b1]) if x]:
        await set_cond(pg, b, 'all')
        await pg.evaluate("() => { const b = document.getElementById('gr-btn-reset'); if (b) b.click(); }")
        await pg.wait_for_timeout(100)
        filters = await pg.evaluate("""() => {
          const flt = [];
          document.querySelectorAll('#z-left [data-gr-filter]').forEach(el => {
            const k = el.dataset.grFilter;
            if (!flt.includes(k) && el.getAttribute('aria-disabled') !== 'true') flt.push(k);
          });
          return flt;
        }""")
        for fk in filters:
            await pg.evaluate("(k) => document.querySelector(`#z-left [data-gr-filter=\"${k}\"]`).click()", fk)
            await pg.wait_for_timeout(80)
            sc = await pg.evaluate(SCREEN_JS)
            L = layout_metrics(sc)
            on_nodes = [n for n in sc['l2'] if n['on']]
            click_bad = []
            if click and on_nodes:
                await pg.evaluate("() => App.set({ motion: 'off' })")
                nd = on_nodes[0]
                rect = await pg.evaluate("() => { const r = document.getElementById('gr-tensor-canvas').getBoundingClientRect(); return [r.left, r.top]; }")
                await pg.mouse.click(rect[0] + nd['tipX'], rect[1] + nd['tipY'])
                await pg.wait_for_timeout(40)
                sel = await pg.evaluate("() => (App.state.sel || {}).graph || ''")
                if sel != 'n:' + nd['id']:
                    click_bad.append([nd['id'], sel])
                await pg.evaluate("() => App.unselect({ restoreFocus: false })")
                await pg.evaluate("() => App.set({ motion: 'on' })")
                await pg.wait_for_timeout(40)
            await pg.evaluate("(k) => { const el = document.querySelector(`#z-left [data-gr-filter=\"${k}\"]`); if (el && el.getAttribute('aria-pressed') === 'true') el.click(); }", fk)
            out[f'{names.get(b, b)}|f:{fk}'] = {
                'on_count': len(on_nodes),
                'label_overlap': L['label_overlap'],
                'label_outside': L['label_outside'],
                'click_bad': click_bad,
            }
        await pg.evaluate("() => { const b = document.getElementById('gr-btn-reset'); if (b) b.click(); }")
    return out


def call_fails(r):
    f = []
    if not r.get('on_count'):
        f.append('empty_filter')
    if r.get('label_overlap'):
        f.append('label_overlap')
    if r.get('label_outside'):
        f.append('label_outside')
    if r.get('click_bad'):
        f.append('click_bad')
    return f


async def call_run(args):
    url = Path(args.html).resolve().as_uri() + '#t=graph'
    sizes = [tuple(int(v) for v in s.split('x')) for s in args.sizes.split(',')]
    click_sizes = set(args.call_click_sizes.split(',')) if args.call_click_sizes else set()
    res, fails = {}, {}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for (vw, vh) in sizes:
            pg = await br.new_page(viewport={'width': vw, 'height': vh})
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(url)
            await wait_tensor(pg)
            bases = await pg.evaluate("() => Object.keys(App.S['기준별'])")
            names = await pg.evaluate("() => Object.fromEntries(Object.entries(App.S['기준별']).map(([k, v]) => [k, (App.txt.vinfo(k) || {})['종형명'] || k]))")
            r = await callout_checks(pg, bases, names, f'{vw}x{vh}' in click_sizes)
            res[f'{vw}x{vh}'] = {'callout': r, 'page_errors': errs}
            for k, v in r.items():
                ff = call_fails(v)
                if ff:
                    fails[f'{vw}x{vh}|{k}'] = ff
            if errs:
                fails[f'{vw}x{vh}|page_errors'] = errs[:3]
            await pg.close()
        await br.close()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({'sizes': res, 'fails': fails}, ensure_ascii=False, indent=1), encoding='utf-8')
    n = sum(len(v['callout']) for v in res.values())
    print(f"필터 상태 {n}개, 실패 {len(fails)}개 -> {args.out}")
    for k, v in fails.items():
        print(' ', k, v)


VIEW_STATES_16 = (
    [('default', None)]
    + [(f'lay_{l}', f'[data-gr-lay="{l}"]') for l in ('venn', 'constellation', 'spectrum')]
    + [(f'zone_{z}', f'[data-gr-focus-zone="{z}"]') for z in ('l1', 'l2', 'l3')]
    + [(f'{l}_{c}', [f'[data-gr-lay="{l}"]', f'[data-gr-cam="{c}"]'])
       for l in ('venn', 'constellation', 'spectrum') for c in ('iso', 'front', 'side')]
)

VIEW_STATES_EXTRA = [
    (f'venn_zone_{z}', ['[data-gr-lay="venn"]', f'[data-gr-focus-zone="{z}"]'])
    for z in ('l1', 'l2', 'l3')
]


def label_fails_of(L: dict) -> list[str]:
    f = []
    if L.get('label_overlap'):
        f.append('label_overlap')
    if L.get('label_node_overlap'):
        f.append('label_node_overlap')
    if L.get('label_outside'):
        f.append('label_outside')
    if L.get('l1_label_missing'):
        f.append('l1_label_missing')
    if L.get('l1_label_covered'):
        f.append('l1_label_covered')
    if L.get('l1_label_far'):
        f.append('l1_label_far')
    if L.get('l1_leader_overlap'):
        f.append('l1_leader_overlap')
    if L.get('l1_label_nearest_other'):
        f.append('l1_label_nearest_other')
    if L.get('layer_title_missing'):
        f.append('layer_title_missing')
    if L.get('l1_offscreen_no_waypoint'):
        f.append('l1_offscreen_no_waypoint')
    if L.get('spectrum_head_missing'):
        f.append('spectrum_head_missing')
    if L.get('spectrum_head_out_x'):
        f.append('spectrum_head_out_x')
    if L.get('spectrum_head_vgap_gt100'):
        f.append('spectrum_head_vgap_gt100')
    if L.get('hub_label_missing'):
        f.append('hub_label_missing')
    if L.get('label_font_min', 13) < 13:
        f.append('label_font')
    return f


async def _apply_view_act(pg, act):
    if act is None:
        return True
    if isinstance(act, list):
        for a in act:
            if not await _apply_view_act(pg, a):
                return False
            await pg.wait_for_timeout(120)
            await wait_tensor(pg)
        return True
    ok = await pg.evaluate("""(sel) => {
      const el = document.querySelector(sel);
      if (!el || el.getAttribute('aria-disabled') === 'true') return false;
      el.click();
      return true;
    }""", act)
    return bool(ok)


async def view_matrix_checks(br, url, vw, vh, is_touch, bases, concurrency=8):
    states = list(VIEW_STATES_16) + list(VIEW_STATES_EXTRA)
    if vw <= 1260:
        states = [(sn, act) for sn, act in states if 'zone_' not in sn]
    sem = asyncio.Semaphore(concurrency)
    ctx = await br.new_context(viewport={'width': vw, 'height': vh}, has_touch=True, is_mobile=True) if is_touch else await br.new_context(viewport={'width': vw, 'height': vh})
    out = {}

    async def run_one(b, sname, act):
        async with sem:
            pg = await ctx.new_page()
            errs = []
            pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: errs.append(str(e)))
            try:
                await pg.goto(url)
                await wait_tensor(pg)
                await pg.evaluate("(b) => App.set({ motion: 'off', base: b })", b)
                await pg.wait_for_timeout(50)
                await wait_tensor(pg)
                applied = await _apply_view_act(pg, act)
                if not applied:
                    return b, sname, {'skipped': True}
                await pg.wait_for_timeout(50)
                await wait_tensor(pg)
                sc = await pg.evaluate(SCREEN_JS)
                L = layout_metrics(sc)
                return b, sname, {'layout': L, 'fails': label_fails_of(L), 'errors': errs[:3]}
            except Exception as ex:
                return b, sname, {'error': str(ex)[:200], 'fails': ['timeout_or_error'], 'errors': errs[:3]}
            finally:
                await pg.close()

    try:
        tasks = [run_one(b, sname, act) for b in bases for sname, act in states]
        for b, sname, rec in await asyncio.gather(*tasks):
            if not rec.get('skipped'):
                out[f'{b}|{sname}'] = rec
    finally:
        await ctx.close()
    return out


def prepare_target_html(args) -> Path:
    out_dir = ROOT / 'out'
    out_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env['PYTHONPATH'] = str(ROOT / 'src')
    if getattr(args, 'synthetic', 0):
        n = int(args.synthetic)
        if n < 9:
            raise SystemExit('--synthetic 은 9 이상 회사 수를 지정한다')
        extra = n - 8
        life = (extra + 1) // 2
        nonlife = extra // 2
        out_html = out_dir / f'gc_syn{n}.html'
        subprocess.run(
            [sys.executable, str(ROOT / 'scripts/dev/build_console4_synthetic.py'),
             '--life', str(life), '--nonlife', str(nonlife), '--out', str(out_html)],
            check=True, cwd=str(ROOT), env=env,
        )
        return out_html
    if getattr(args, 'orgs', '') or getattr(args, 'scope', ''):
        scope = args.scope or 'screen'
        if scope == 'all-mapped':
            scope = 'all'
        tag = []
        if args.orgs:
            tag.append('orgs' + str(len([x for x in args.orgs.split(',') if x.strip()])))
        if scope != 'screen':
            tag.append('scope_' + scope)
        slug = '_'.join(tag) or 'custom'
        work_src = out_dir / f'gc_src_{slug}'
        if work_src.exists():
            shutil.rmtree(work_src)
        shutil.copytree(ROOT / 'proto_src/console4', work_src)
        exp_cmd = [sys.executable, str(ROOT / 'scripts/export_app_data.py'), '--out', str(work_src), '--scope', scope]
        gr_cmd = [sys.executable, str(ROOT / 'proto_src/graph/build_data.py'), '--scope', scope]
        if args.orgs:
            exp_cmd += ['--orgs', args.orgs]
            gr_cmd += ['--orgs', args.orgs]
        gr_cmd.append(str(work_src / 'graph.json'))
        out_html = out_dir / f'gc_{slug}.html'
        subprocess.run(exp_cmd, check=True, cwd=str(ROOT), env=env)
        subprocess.run(gr_cmd, check=True, cwd=str(ROOT), env=env)
        subprocess.run(
            [sys.executable, str(ROOT / 'proto_src/console4/build.py'), str(out_html), '--src', str(work_src)],
            check=True, cwd=str(ROOT), env=env,
        )
        return out_html
    return Path(args.html)


async def run(args):
    html_path = prepare_target_html(args)
    url = html_path.resolve().as_uri() + '#t=graph'
    sizes = [(int(s.split('x')[0]), int(s.split('x')[1]), False) for s in filter(None, args.sizes.split(','))]
    touch_sizes = [(int(s.rstrip('t').split('x')[0]), int(s.rstrip('t').split('x')[1]), True) for s in filter(None, getattr(args, 'touch_sizes', '').split(','))]
    all_specs = sizes + touch_sizes
    result = {'html': str(html_path), 'sizes': {}, 'data': {}, 'checks': {}}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for spec_idx, (vw, vh, is_touch) in enumerate(all_specs):
            sz_key = f'{vw}x{vh}t' if is_touch else f'{vw}x{vh}'
            tctx = await br.new_context(viewport={'width': vw, 'height': vh}, has_touch=True, is_mobile=True) if is_touch else None
            pg = await tctx.new_page() if tctx else await br.new_page(viewport={'width': vw, 'height': vh})
            errs, ext = [], []
            pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('request', lambda r: ext.append(r.url) if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
            await pg.goto(url)
            await wait_tensor(pg)
            await pg.wait_for_timeout(200)
            all_bases = await pg.evaluate("() => Object.keys(App.S['기준별'])")
            bases = all_bases[:args.max_bases] if getattr(args, 'max_bases', 0) > 0 else all_bases
            names = await pg.evaluate("() => Object.fromEntries(Object.entries(App.S['기준별']).map(([k, v]) => [k, (App.txt.vinfo(k) || {})['종형명'] || k]))")
            per = {}
            scopes = SCOPES if spec_idx == 0 else ['all']
            for scope in scopes:
                for b in bases:
                    await set_cond(pg, b, scope)
                    sc = await pg.evaluate(SCREEN_JS)
                    exp = await pg.evaluate(EXPECT_JS, [b, scope])
                    item = {'name': names.get(b, b), 'layout': layout_metrics(sc), 'data': compare(sc, exp)}
                    item['data']['filters_highlight'] = await filter_counts(pg)
                    per[f'{scope}|{b}'] = item

            # 결정성: 같은 조건으로 새로고침 두 번, 조건을 바꿨다 돌아오기
            await set_cond(pg, bases[0], 'all')
            first = coords(await pg.evaluate(SCREEN_JS))
            await set_cond(pg, bases[-1], 'life')
            await set_cond(pg, bases[0], 'all')
            back = coords(await pg.evaluate(SCREEN_JS))
            reloads = []
            for _ in range(2):
                await pg.reload()
                await wait_tensor(pg)
                await pg.wait_for_timeout(150)
                reloads.append(coords(await pg.evaluate(SCREEN_JS)))

            def maxdiff(a, b):
                if len(a) != len(b):
                    return math.inf
                return max((max(abs(x - y) for x, y in zip(p[1:], q[1:])) for p, q in zip(a, b) if p[0] == q[0]), default=0)

            det = {
                'reload_max_diff': maxdiff(first, reloads[0]),
                'reload2_max_diff': maxdiff(reloads[0], reloads[1]),
                'cond_back_max_diff': maxdiff(first, back),
            }

            # 선택 전후: 기존 L2 노드 이동 없음, 캔버스 영역 크기 유지, 상세 패널 열림
            before = await pg.evaluate(SCREEN_JS)
            clicked = await click_l2_by_name(pg, '암 수술비')
            if not clicked and before['l2']:
                nd0 = before['l2'][0]
                clicked = await click_l2_by_name(pg, nd0['name'])
            await pg.wait_for_timeout(220)
            after = await pg.evaluate(SCREEN_JS)
            amap = {n['id']: n for n in after['l2']}
            sel = {
                'target': clicked,
                'max_move': max(math.hypot(n['sx'] - amap[n['id']]['sx'], n['sy'] - amap[n['id']]['sy']) for n in before['l2']),
                'area_change': [after['W'] - before['W'], after['H'] - before['H']],
                'panel_open': await pg.evaluate("() => document.getElementById('z-right').classList.contains('is-picked')"),
                'l3_mode': after['l3Mode'],
            }
            org_hits = await pg.evaluate(ORG_TEXT_JS)
            st4 = None
            if not args.no_stage4:
                if await pg.evaluate("() => App.state.sel.graph != null"):
                    await pg.keyboard.press('Escape')
                    await pg.wait_for_timeout(180)
                st4 = await stage4(pg, bases, names) if spec_idx == 0 else {'selection': await stage4_sel(pg, bases, names)}
            if await pg.evaluate("() => App.state.sel.graph != null"):
                await pg.keyboard.press('Escape')
                await pg.wait_for_timeout(180)
            if spec_idx == 0 and not args.no_alt:
                try:
                    alt = await alt_checks(pg, base_ids(bases, names)[0])
                except Exception as ex:
                    alt = {'error': str(ex)[:300], 'console_errors_so_far': errs[:10]}
                alt['static'] = static_check()
                result['alt'] = alt
            if args.org_views and spec_idx == 0:
                views = {'cover': org_hits}
                await pg.evaluate("() => { if (App.state.tab !== 'graph') App.go('graph'); }")
                await pg.wait_for_timeout(250)
                await set_cond(pg, bases[0], 'all')
                for pre, sel_ in (('variant', '#gr-vt-svg'), ('news', '#gr-mk-svg')):
                    await pg.evaluate("(s) => document.querySelector(s).click()", f'[data-gr-preset="{pre}"]')
                    await wait_alt(pg, sel_)
                    views[pre] = await pg.evaluate(ORG_TEXT_JS)
                    if pre == 'news':
                        await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-nf="all"]')
                        await wait_alt(pg, sel_)
                        views['news_all'] = await pg.evaluate(ORG_TEXT_JS)
                await pg.evaluate("(s) => document.querySelector(s).click()", '[data-gr-preset="cover"]')
                await wait_tensor(pg)
                org_hits = views
            hscroll = await pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            math_random = await pg.evaluate("() => (document.documentElement.outerHTML.match(/Math\\.random/g) || []).length")
            call = None
            if not args.no_call:
                await pg.evaluate("() => { if (App.state.tab !== 'graph') App.go('graph'); }")
                await pg.wait_for_timeout(200)
                call = await callout_checks(pg, bases, names, sz_key in set(filter(None, args.call_click_sizes.split(','))))
            result['sizes'][sz_key] = {
                'states': per, 'determinism': det, 'selection': sel, 'org_code_text': org_hits,
                'console_errors': errs, 'external_requests': ext, 'hscroll': hscroll,
                'math_random_in_html': math_random, 'stage4': st4, 'callout': call,
            }
            await pg.close()
            if tctx:
                await tctx.close()
            if not getattr(args, 'no_matrix', False):
                result['sizes'][sz_key]['view_matrix'] = await view_matrix_checks(br, url, vw, vh, is_touch, bases)

        if args.cpu4:
            pg = await br.new_page(viewport={'width': sizes[0][0], 'height': sizes[0][1]})
            cdp = await pg.context.new_cdp_session(pg)
            await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
            await pg.goto(url)
            await wait_tensor(pg)
            bases = await pg.evaluate("() => Object.keys(App.S['기준별'])")
            ms = {}
            for scope in SCOPES:
                for b in bases:
                    await set_cond(pg, b, scope)
                    ms[f'{scope}|{b}'] = await pg.evaluate("() => App.graphDebugState().ms")
            result['cpu4_layout_ms'] = ms
            await pg.close()
        await br.close()

    # 요약 판정
    summ = {}
    for size, r in result['sizes'].items():
        if r['console_errors']:
            summ[f'{size}|console_errors'] = r['console_errors'][:3]
        if r['external_requests']:
            summ[f'{size}|external_requests'] = r['external_requests'][:3]
        if r['hscroll'] > 0:
            summ[f'{size}|hscroll'] = [r['hscroll']]
        if r['math_random_in_html'] > 0:
            summ[f'{size}|math_random'] = [r['math_random_in_html']]
        det = r['determinism']
        if det['reload_max_diff'] > 0 or det['reload2_max_diff'] > 0 or det['cond_back_max_diff'] > 0:
            summ[f'{size}|determinism'] = [det]
        sel = r['selection']
        if not sel['target'] or sel['max_move'] > 0.5 or sel['area_change'] != [0, 0] or not sel['panel_open'] or sel['l3_mode'] != 'chain':
            summ[f'{size}|selection'] = [sel]
        for key, it in r['states'].items():
            L, D = it['layout'], it['data']
            fails = []
            if L['non_finite']:
                fails.append('non_finite')
            if L['node_outside']:
                fails.append('node_outside')
            if L['world_overlap'] or L['l1_overlap'] or L['l1_l2_overlap'] or L['l3_overlap']:
                fails.append('node_overlap')
            if L['prism_bad']:
                fails.append('prism_bad')
            lf = label_fails_of(L)
            if lf:
                fails.append('labels')
                fails.extend(x for x in lf if x not in ('label_overlap', 'label_node_overlap', 'label_outside', 'label_font'))
            if L['label_font_min'] < 13:
                fails.append('label_font')
            if not D['l1_ok']:
                fails.append('l1_mismatch')
            if D['std_mismatch'] or D['std_extra']:
                fails.append('std_mismatch')
            if not D['groups_ok']:
                fails.append('groups')
            if not D['hubs_ok']:
                fails.append('hubs')
            if D['filters_expect'] != D['filters_button'] or D['filters_expect'] != D['filters_highlight']:
                fails.append('filters')
            summ[f'{size}|{key}'] = fails

    for size, r in result['sizes'].items():
        st4 = r.get('stage4')
        if not st4:
            continue
        f4 = []
        for nm in ('암 수술비', '일반암 진단비', '종별 수술비(최고 종 기준)'):
            sv = st4['selection'].get(nm, {})
            if (not sv.get('clicked') or sv['max_move'] > 0.5 or sv['area_change'] != [0, 0]
                    or sv['l3_mode'] != 'chain' or sv['l3_overlap'] or sv['label_overlap']
                    or sv['label_outside'] or sv['node_outside'] or not sv['slots_ok'] or not sv['panel_ok'] or not sv['panel_open']):
                f4.append('selection_' + nm)
        cb = st4.get('cam_bundle')
        if cb:
            for mode in ('front', 'side', 'iso'):
                cm = cb.get(mode, {})
                if cm.get('label_overlap') or cm.get('label_outside') or cm.get('node_outside') or not cm.get('geometry_ok'):
                    f4.append('cam_' + mode)
            if not cb.get('bundle_toggle_ok') or not cb.get('reset_ok'):
                f4.append('bundle_or_reset')
        is_multi = any(it['layout']['l1_nodes'] > 4 for it in r['states'].values())
        for nm, v in st4.get('evidence_two_step', {}).items():
            exp_two = 2 if re.search('[1-4]종', nm) else 3
            if (v['two_step'] < exp_two) if is_multi else (v['two_step'] != exp_two):
                f4.append('evidence:' + nm)
        summ[f'{size}|stage4'] = f4

    if 'alt' in result:
        summ['alt'] = alt_fails(result['alt']) + (['alt_error'] if 'error' in result['alt'] else [])
    for size, r in result['sizes'].items():
        for key, cr in (r.get('callout') or {}).items():
            summ[f'{size}|call|{key}'] = call_fails(cr)
        for key, mr in (r.get('view_matrix') or {}).items():
            mf = list(mr.get('fails') or []) + (['console_errors'] if mr.get('errors') else [])
            summ[f'{size}|matrix|{key}'] = mf

    result['summary_fails'] = {k: v for k, v in summ.items() if v}
    result['summary_states'] = len(summ)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"상태 {len(summ)}개, 실패 {len(result['summary_fails'])}개 -> {args.out}")
    for k, v in result['summary_fails'].items():
        print(' ', k, v)


async def alt_run(args):
    url = Path(args.html).resolve().as_uri() + '#t=graph'
    vw, vh = [int(v) for v in args.sizes.split(',')[0].split('x')]
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pg = await br.new_page(viewport={'width': vw, 'height': vh})
        errs, ext = [], []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('request', lambda r: ext.append(r.url) if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
        await pg.goto(url)
        await wait_tensor(pg)
        bases = await pg.evaluate("() => Object.keys(App.S['기준별'])")
        names = await pg.evaluate("() => Object.fromEntries(Object.entries(App.S['기준별']).map(([k, v]) => [k, (App.txt.vinfo(k) || {})['종형명'] || k]))")
        alt = await alt_checks(pg, base_ids(bases, names)[0])
        alt['static'] = static_check()
        alt['console_errors'] = errs
        alt['external_requests'] = ext
        await br.close()
    fails = alt_fails(alt) + (['console_errors'] if errs else []) + (['external_requests'] if ext else [])
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({'alt': alt, 'fails': fails}, ensure_ascii=False, indent=1), encoding='utf-8')
    print('실패', fails)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', default=str(ROOT / 'site/proto/console4.html'))
    ap.add_argument('--sizes', nargs='?', const='', default='1920x1080,1600x900,1366x768,1280x800,1280x600,1366x650')
    ap.add_argument('--touch-sizes', nargs='?', const='', default='1280x680,1024x1366,380x800', help='터치 조건(has_touch=True, is_mobile=True)으로 검사할 해상도 목록')
    ap.add_argument('--out', default=str(ROOT / 'shots_console4/graph_check.json'))
    ap.add_argument('--orgs', default='', help='지정한 회사 목록으로 out/ 에 임시 빌드해 검사한다(예: EPOST,HANWHALIFE,SAMSUNGFIRE)')
    ap.add_argument('--scope', default='', help='표준담보 범위(screen 또는 all)로 out/ 에 임시 빌드해 검사한다')
    ap.add_argument('--synthetic', type=int, default=0, help='합성 회사 수(9~12)로 out/ 에 임시 빌드해 검사한다')
    ap.add_argument('--max-bases', type=int, default=0, help='기준 종형 검사 개수 상한(0이면 전체)')
    ap.add_argument('--no-matrix', action='store_true', help='2절의 16+3 상태 매트릭스 검사를 건너뛴다')
    ap.add_argument('--no-stage4', action='store_true', help='4단계 측정(선택 펼침, 시점/번들, 근거 경로)을 건너뛴다')
    ap.add_argument('--no-alt', action='store_true', help='5, 6단계 측정(종형 구성, 시장 동향)을 건너뛴다')
    ap.add_argument('--alt-only', action='store_true', help='5, 6단계 측정만 첫 해상도에서 한다')
    ap.add_argument('--org-views', action='store_true', help='첫 해상도에서 세 보기의 기관코드 글자를 잰다')
    ap.add_argument('--cpu4', action='store_true', help='CPU 4배 느림에서 조건마다 레이아웃 계산 시간을 잰다')
    ap.add_argument('--call-only', action='store_true', help='필터 상태 및 클릭 검사만 한다')
    ap.add_argument('--no-call', action='store_true', help='필터 상태 및 클릭 검사를 건너뛴다')
    ap.add_argument('--call-click-sizes', default='1920x1080,1366x768', help='필터 대상 프리즘을 실제 마우스로 눌러 보는 해상도')
    args = ap.parse_args()
    if args.alt_only and (args.orgs or args.scope or args.synthetic):
        args.html = str(prepare_target_html(args))
    asyncio.run(alt_run(args) if args.alt_only else call_run(args) if args.call_only else run(args))


if __name__ == '__main__':
    main()
