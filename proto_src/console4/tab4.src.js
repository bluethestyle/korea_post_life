/* 탭 4 담보 비교: 안개 위 전폭 가로 기준축(66% 지점, 치료 단계 다섯 구간) + 담보별 판정 적층 기둥 + 아래 읽기 띠.
   치료 여정 격자, 단정 주의, 보류 요약, 담보 비교표와 표 복사는 모두 [표로 보기] 전체 창에 가림 없이 싣는다.
   이 파일은 tab4.src.js 이고, tab4.js 는 gen_cover.py --assemble 이 자료 한 줄(const CV)을 앞에 붙여 만든다. */
const { ui, txt } = App;
const { esc, fmt } = ui;
const t = (k, v) => App.t(k, v);
const S = App.S;
const STEPS = (Object.values(S['기준별'] || {})[0] && Object.values(S['기준별'] || {})[0]['치료여정'] && Object.values(S['기준별'] || {})[0]['치료여정']['열']) || [];
const ROMAN = { 'Ⅰ': 'I', 'Ⅱ': 'II', 'Ⅲ': 'III', 'Ⅳ': 'IV', 'Ⅴ': 'V' };
const fixG = s => String(s == null ? '' : s).replace(/[ⅠⅡⅢⅣⅤ]/g, m => ROMAN[m]);
const nf = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 });
const N = n => nf.format(n);
const nf4 = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 4 });
const N4 = n => nf4.format(n);
const pct4 = r => N4(Math.round(r * 10000) / 100);

ui.registerLegend('cover', 'legendVerdictTitle', () => `<p class="note" style="margin:0 0 8px">${esc(t('cvLgIntro'))}</p><dl class="legend">
    <dt>${ui.verdict('better')}</dt><dd>${esc(t('cvLgBetter'))}</dd>
    <dt>${ui.verdict('only')}</dt><dd>${esc(t('cvLgOnly'))}</dd>
    <dt><i class="cq m-both" aria-hidden="true"></i></dt><dd>${esc(t('cvLgNeutral'))}</dd>
    <dt>${ui.verdict('worse')}</dt><dd>${esc(t('cvLgWorse'))}</dd>
    <dt>${ui.verdict('unknown')}</dt><dd>${esc(t('cvLgUnknown'))}</dd>
    <dt>${ui.verdict('none')}</dt><dd>${esc(t('cvLgNone'))}</dd>
  </dl>`);

// ---------- 이름 ----------
const vinfo = v => S['종형'][v] || {};
const orgOf = v => vinfo(v)['기관코드'] || String(v).split('_')[0];
const orgN = v => txt.orgShort(orgOf(v));
const kindN = v => vinfo(v)['종형명'] || v;
const fullN = v => vinfo(v)['이름'] || v;
const std = sid => S['표준담보'][sid] || { '이름': sid };
const stdN = sid => std(sid)['이름'] || sid;
const VID_RE = /\b[A-Z0-9]+_[A-Za-z0-9]+_[A-Za-z0-9]+\b/g;
const reasonText = list => [...new Set((Array.isArray(list) ? list : [list]).map(x => String(x).replace(VID_RE, m => fullN(m))))].join(', ');

// ---------- 급부와 특약(CV 의 번호) 및 금액 없는 급부 규약 ----------
function ben(i) {
  const b = CV && CV.ben[i];
  return b ? { i, name: fixG(b[0]), rid: b[1], role: b[2], pay: b[3], base: b[4], ratio: !!b[5], wait: b[6] || 0, red: b[7] || [],
    limit: b[8], exc: b[9], doc: b[10], page: b[11], state: b[12], prob: b[13], log: !!b[14], tags: b[15] } : null;
}
function rider(j) { const r = CV && CV.rid[j]; return r ? { name: fixG(r[0]), kind: r[1], max: r[2] } : null; }
function won(m) {
  if (m == null) return null;
  if (m >= 10000) { const e = Math.floor(m / 10000), r = Math.round((m - e * 10000) * 100) / 100; return r ? `${N(e)}억 ${N(r)}만원` : `${N(e)}억원`; }
  return `${N(m)}만원`;
}
const nonMonKind = b => (b && CV && CV['지급기준'] && CV['지급기준'][String(b.i)]) || null;
const nonMonWhy = kind => (kind && CV && CV['지급기준글'] && CV['지급기준글'][kind]) || '';
const nonMonCopy = key => (CV && CV['금액없음글'] && CV['금액없음글'][key]) || '';
const noAmtKindOf = sid => (sid && CV && CV['금액비교제외'] && CV['금액비교제외'][sid]) || null;
const effNonMonKind = (b, sid) => nonMonKind(b) || noAmtKindOf(sid);
const GRADE_MAX = '종별 차등(최고 종 기준)';
const GRADE_UNK = '최고 종 금액을 알 수 없음';
const rateOf = b => (b.base ? b.pay * 100 / b.base : b.pay);
const payText = (b, cell, sid) => {
  if (!b) return '없음';
  const rowNoAmt = noAmtKindOf(sid);
  if (rowNoAmt) return rowNoAmt;
  if (cell && cell.g === GRADE_UNK) return cell.g;
  const nm = nonMonKind(b);
  if (nm) return nm;
  return b.pay == null ? '자료 없음' : b.ratio ? `가입금액의 ${N(rateOf(b))}%` : won(b.pay);
};
const baseText = (b, sid) => {
  if (!b) return '없음';
  if (effNonMonKind(b, sid)) return nonMonCopy('기준') || '금액 하나로 적을 수 없는 급부';
  return b.ratio ? '가입금액 대비 비율로 적힌 급부' : b.base != null ? `기준 가입금액 ${won(b.base)}일 때` : '기준 가입금액 자료 없음';
};
const waitText = w => `${N(w || 0)}일`;
const monthsText = m => (m % 12 === 0 ? `${m / 12}년` : `${m}개월`);
// 감액을 "원문 확인"으로 두는 급부: 금액 비교에서 빼는 담보의 급부, 감액이 빈 금액 없는 급부(빈 값은 "감액 없음"이 아니라 아직 읽지 않은 값일 수 있다).
// 감액 값이 있는 금액 없는 급부는 금액 급부와 같은 글을 쓴다(2026-12-14, 자료의 비교 항목 글과 같은 규칙)
const redUnread = (red, b, sid) => !!(b && (noAmtKindOf(sid) || (nonMonKind(b) && !(red && red.length))));
const redText = (red, b, sid) => {
  if (redUnread(red, b, sid)) return nonMonCopy('감액') || '원문 확인';
  return red && red.length ? red.map(([m, r]) => t('cvRedWithinTpl', { period: monthsText(m), rate: N(Math.round(r * 1000) / 10) })).join(', ') : '감액 없음';
};
const redShort = (red, b, sid) => {
  if (redUnread(red, b, sid)) return nonMonCopy('감액') || '원문 확인';
  return red && red.length ? red.map(([m, r]) => `${monthsText(m)} ${N(Math.round(r * 1000) / 10)}%`).join(', ') : '없음';
};
const tagsStr = b => {
  if (!b || !b.tags) return '';
  return Array.isArray(b.tags) ? b.tags.join(', ') : String(b.tags);
};
const formText = (b, hasAnyNonMon, sid) => {
  if (!b) return null;
  const nm = noAmtKindOf(sid) || nonMonKind(b);
  if (nm) return nm;
  const ts = tagsStr(b);
  if (hasAnyNonMon) return ts ? `정액 지급(${ts})` : '정액 지급';
  return ts || '문구 없음';
};
const formHTML = (b, cell, hasAnyNonMon, sid) => {
  const ft = formText(b, hasAnyNonMon, sid);
  if (ft == null) return '';
  return esc(ft) + (cell && cell.g === GRADE_MAX ? ' ' + ui.tag(cell.g) : '');
};
const has = c => !!(c && c.i && c.i.length);
const repOf = c => (has(c) ? ben(c.r != null ? c.r : c.i[0]) : null);
const pairRec = (row, vid) => (row && row.prs && vid && row.prs[vid]) || null;
const pairRp = q => (q && Array.isArray(q.rp) && q.rp.length === 2 ? q.rp : null);
function pairBen(row, m, k, side) {
  const rp = k ? pairRp(pairRec(row, m && m.cols ? m.cols[k] : null)) : null;
  if (rp) return ben(rp[side ? 1 : 0]) || repOf(row.cells[side ? k : 0]);
  return repOf(row.cells[side ? k : 0]);
}
const effCell = (cell, b) => (cell && b && b.i === (cell.r != null ? cell.r : (cell.i && cell.i[0])) ? cell : null);
function pairNoteText(q, peer) {
  const rp = pairRp(q);
  if (!rp) return '';
  const ob = ben(rp[0]), pb = ben(rp[1]);
  if (!ob || !pb) return '';
  return t('cvPairNoteTpl', {
    ours: ob.name,
    op: txt.pageText(ob.doc, ob.page),
    org: orgN(peer),
    peer: pb.name,
    pp: txt.pageText(pb.doc, pb.page),
  });
}
const itRowOf = (q, item) => (q && Array.isArray(q.it) ? q.it.find(r => r && r[0] === item) : null);
function redParenOf(val) {
  if (!val) return '';
  const s = String(val), idx = s.indexOf('(');
  return idx >= 0 ? s.slice(idx) : '';
}
const peerRedParen = q => { const r = itRowOf(q, '감액'); return r ? redParenOf(r[2]) : ''; };
function oursRedParen(row, m, pIdxs) {
  for (let j = 0; j < pIdxs.length; j++) {
    const r = itRowOf(pairRec(row, m.cols[pIdxs[j] + 1]), '감액');
    const p = r ? redParenOf(r[1]) : '';
    if (p) return p;
  }
  return '';
}
const condRedText = (b, sid, paren) => {
  const base = redText(b.red, b, sid);
  return paren && !redUnread(b.red, b, sid) ? `${base}${paren}` : base;
};
function formItVal(b, val) {
  const nm = nonMonKind(b);
  if (!nm || !val) return '';
  const s = String(val);
  return s.startsWith(nm) && s.length > nm.length ? s : '';
}
const peerFormIt = (b, q) => { const r = itRowOf(q, '지급 형태'); return r ? formItVal(b, r[2]) : ''; };
function oursFormIt(b, row, m, pIdxs) {
  for (let j = 0; j < pIdxs.length; j++) {
    const r = itRowOf(pairRec(row, m.cols[pIdxs[j] + 1]), '지급 형태');
    const v = r ? formItVal(b, r[1]) : '';
    if (v) return v;
  }
  return '';
}
const condFormText = (b, hasAnyNonMon, sid, itVal) => (itVal || formText(b, hasAnyNonMon, sid));
const condFormHTML = (b, cell, hasAnyNonMon, sid, itVal) => {
  const ft = condFormText(b, hasAnyNonMon, sid, itVal);
  if (ft == null) return '';
  return esc(ft) + (cell && cell.g === GRADE_MAX ? ' ' + ui.tag(cell.g) : '');
};
function cellRedParen(row, k, m, pIdxs) {
  const c = row.cells[k], b = repOf(c);
  if (!b || redUnread(b.red, b, row.sid)) return '';
  if (!k) {
    const idxs = pIdxs || [];
    for (let j = 0; j < idxs.length; j++) {
      const q = pairRec(row, m.cols[idxs[j] + 1]);
      const rp = pairRp(q);
      if (rp && rp[0] !== b.i) continue;
      const r = itRowOf(q, '감액');
      const p = r ? redParenOf(r[1]) : '';
      if (p) return p;
    }
    return '';
  }
  const q = pairRec(row, m.cols[k]);
  const rp = pairRp(q);
  if (rp && rp[1] !== b.i) return '';
  return peerRedParen(q);
}

// ---------- 판정 모형(자료의 쌍판정과 판정표, 보류요약.기관별을 그대로 읽는다) ----------
const BOTH_NONE_TEXT = (CV && Array.isArray(CV['판정차례']) && CV['판정차례'][CV['판정차례'].length - 1]) || '둘 다 없음';
const cache = {};
const verdictName = cause => (CV && CV['판정표'] && CV['판정표'][cause] && CV['판정표'][cause]['표시명']) || App.label(cause);
function model(baseId) {
  if (cache[baseId]) return cache[baseId];
  const B = CV && CV.b[baseId];
  const base = S['기준별'][baseId];
  if (!B || !base) return null;
  const by = (list, key) => { const o = {}; (list || []).forEach(x => { const k = x[key]; if (k) (o[k] = o[k] || []).push(x); }); return o; };
  const cau = by(base['단정주의'], '표준담보ID');
  const pts = by((base['포인트'] || []).map(id => S['포인트'][id]).filter(Boolean), '표준담보ID');
  const omit = by(base['뺀포인트'], '표준담보ID');
  const rows = B.rows.map(r => {
    const row = { sid: r[0], cells: r[1], prs: r[2] || {}, major: std(r[0])['대분류'] || '', type: std(r[0])['급부유형'] || '',
      cau: cau[r[0]] || [], pts: pts[r[0]] || [], omit: omit[r[0]] || [] };
    row.verd = B.cols.slice(1).map((_, i) => verdictOf(B, row, B.cols, i + 1));
    if (row.verd.some(v => !v || v.cause !== '상대에 없음')) {
      row.verd.forEach((v, i) => { if (v && v.cause === '상대에 없음') v.text = `${orgN(B.cols[i + 1])}에 없음`; });
    }
    return row;
  });
  return (cache[baseId] = { baseId, cols: B.cols, rows, byId: Object.fromEntries(rows.map(r => [r.sid, r])), pairs: B.pairs, dropped: B.dropped });
}
function scopedPairs(baseId, pickSet) {
  return App.scopedPairs(baseId, pickSet);
}
function peerIdxOf(m, c) {
  if (!m) return [];
  const allIdx = m.cols.slice(1).map((_, i) => i);
  if (!c || c.peerScope === 'all') return allIdx;
  const pSet = new Set(c.activePeerOrgs || []);
  return allIdx.filter(i => pSet.has(orgOf(m.cols[i + 1])));
}
function verdFor(row, m, i, pIdxs) {
  const v = row.verd[i];
  if (!v || v.cause !== '상대에 없음') return v;
  const allOnly = pIdxs.length > 0 && pIdxs.every(idx => row.verd[idx] && row.verd[idx].cause === '상대에 없음');
  return Object.assign({}, v, { text: allOnly ? v.name : `${orgN(m.cols[i + 1])}에 없음` });
}
function verdictOf(B, row, cols, k) {
  const pv = B && B['쌍판정'] && B['쌍판정'][row.sid] ? B['쌍판정'][row.sid][k - 1] : null;
  if (!pv) return null;
  const cause = pv[0];
  const reasons = Array.isArray(pv[1]) ? pv[1] : [];
  const meta = (CV && CV['판정표'] && CV['판정표'][cause]) || { '판정': cause, '칩': 'unknown' };
  const peer = cols[k], po = orgN(peer);
  const q = row.prs[peer] || null;
  let why = '';
  if (cause === '단정 주의') {
    const cau = row.cau.find(x => (x['상대종형ID'] || []).includes(peer));
    const d = q && q.it ? q.it.filter(t => t[3] === '나음' || t[3] === '못함').map(t => `${t[0]} ${t[1]} 대 ${t[2]}`).join(', ') : '';
    const diffTxt = d ? (pairRp(q) ? t('cvPairDiffTpl', { d }) : `대표 급부 간 차이: ${d}`) : '';
    why = cau ? `${cau['문장']}${diffTxt ? ` (${diffTxt})` : ''}` : reasonText(reasons);
  } else if (cause === '검토 대기') {
    why = reasons.length ? t('cvWhyWaitTpl', { reasons: reasonText(reasons) }) : t('cvWhyWait');
  } else if (cause === '판정 보류') {
    why = `비교 결과를 보류했습니다: ${reasons.length ? reasonText(reasons) : '사유 자료 없음'}`;
  } else if (cause === '지급 형태 다름') {
    why = t('cvWhyDiffForm');
  } else if (cause === '엇갈림') {
    why = t('cvWhyMixed');
  } else if (cause === '관계 담보로 덮음') {
    const c = row.cells[k];
    why = c && c.c ? t('cvWhyRelCoverTpl', { org: txt.josa(po, '은'), kind: c.c[0], covs: txt.josa(c.c[1].map(stdN).join(', '), '으로') }) : t('cvWhyRelCoverTplShort', { org: txt.josa(po, '은') });
  } else if (cause === '우체국에 없음') {
    const b = row.cells[0];
    const rel = b && b.c ? `우체국은 ${b.c[0]}인 ${txt.josa(b.c[1].map(stdN).join(', '), '으로')} 관련 보장을 합니다` : '';
    why = rel || `${po}에는 있고 우체국에는 없는 담보입니다`;
  } else if (cause === '상대에 없음') {
    why = `${po}에는 이 담보가 없습니다`;
  }
  const pairNote = pairNoteText(q, peer);
  return { cause, name: meta['판정'], kind: meta['칩'], text: meta['판정'], reasons, why, q, pairNote };
}
const chipWhy = v => (v ? [v.why, v.pairNote].filter(Boolean).join(' / ') : '');
const chip = (v, title) => (v ? ui.verdict(v.kind, v.text || v.name, title || chipWhy(v)) : `<span class="cv-both">${esc(App.label(BOTH_NONE_TEXT))}</span>`);
const chipText = v => (v ? App.label(v.text || v.name) : App.label(BOTH_NONE_TEXT));
/* 보유 여부를 확인하지 못한 타사 셀이면 { m: 적재하지 않은 급부 수(없으면 0), rel: 관련 담보 구분 }, 아니면 null.
   확정 급부가 없는 셀에 자료의 m 이 있거나, 우체국이 가진 담보인데 비교 결과가 검수 대기인 셀이다. 매핑 검수 대기 급부(w)가 있는 셀은 제 문구가 따로 있어 뺀다 */
function unsureOf(row, k) {
  const c = row.cells[k];
  if (!k || has(c) || (c && c.w)) return null;
  const v = row.verd[k - 1], m = (c && c.m) || 0;
  if (!m && !(has(row.cells[0]) && v && v.cause === '검토 대기')) return null;
  return { m, rel: c && c.c ? c.c[0] : '' };
}
const unsureText = (u, noRel) => (u.m ? t('cvUnsureCntTpl', { m: u.m }) : t('cvUnsure')) + (u.rel && !noRel ? t('cvUnsureRelTpl', { kind: txt.josa(u.rel, '으로') }) : '');
// 확정 급부가 없는 셀의 글: 매핑 검수 대기 급부가 있으면 그 건수, 보유 여부를 확인하지 못했으면 그 글, 둘 다 아니면 빈 글(호출한 곳에서 "없음"을 적는다)
function pendText(row, k, noRel) {
  const c = row.cells[k];
  if (has(c)) return '';
  if (c && c.w) return t('cvCellWaitTpl', { w: c.w });
  const u = unsureOf(row, k);
  return u ? unsureText(u, noRel) : '';
}

// ---------- 두 층 담보 비교: 위 전체 띠(79개 눈금 + 거르개 셋) + 아래 고른 단계 확대 구역 ----------
const FILTERS = [
  { k: 'miss', label: t('cvFltMiss') },
  { k: 'split', label: t('cvFltSplit') },
  { k: 'only', label: t('cvFltOnly') },
];
let curStepByBase = {};
let curPageByStep = {};
let lastSyncedSelKey = '';
const activeFilters = new Set();
let stepSwitchToken = 0;
let lastStageHost = null;
let cachedHostW = 0;
let lastHotSid = '';
let userScrolledZc = false;
const SUB_NAME_MAP = {};
Object.values(S['포인트'] || {}).forEach(p => { if (p && p['세부'] && p['세부이름']) SUB_NAME_MAP[p['세부']] = p['세부이름']; });

function truncLabel(str, maxChars) {
  const s = String(str || '').trim();
  const arr = Array.from(s);
  if (arr.length <= maxChars) return s;
  return arr.slice(0, maxChars - 1).join('').trimEnd() + '…';
}

function rowStackMetrics(row, m, B, c, totPeerOrgs) {
  const sid = row.sid;
  const oursHas = has(row.cells[0]);
  const oursWait = !oursHas && !!(row.cells[0] && row.cells[0].w);
  const isAll = c.peerScope === 'all';
  const perCodes = (B['판정기관코드'] && B['판정기관코드'][sid]) || {};
  const perCnts = (B['판정상대수'] && B['판정상대수'][sid]) || {};
  const cntOf = vdKey => (isAll ? (perCnts[vdKey] || 0) : c.inScope(perCodes[vdKey]));
  const better = cntOf('나음');
  const same = cntOf('같음');
  const coverN = cntOf('관계 담보로 덮음');
  const diff = cntOf('엇갈림') + cntOf('단정 주의') + cntOf('지급 형태 다름') + coverN;
  const worse = cntOf('못함');
  const wait = cntOf('검토 대기') + cntOf('판정 보류');
  const miss = cntOf('우체국에 없음');
  const stackN = better + same + diff + worse + wait + miss;
  const pIdxs = peerIdxOf(m, c);
  const hasSplit = pIdxs.some(i => {
    const v = row.verd[i];
    return !!(v && ['better', 'worse', 'diff'].includes(v.kind));
  });
  const isMiss = miss > 0;
  const isOnly = oursHas && stackN === 0;
  // 막대 글에 적는 수: 확정 급부가 있는 타사(보유기관코드)와 보유 여부를 확인하지 못한 타사(매핑 검수 대기 급부만 있는 타사 포함)
  const heldCodes = (B['보유기관코드'] && B['보유기관코드'][sid]) || [];
  const heldN = isAll ? heldCodes.length : c.inScope(heldCodes);
  const unsureN = pIdxs.filter(i => pendText(row, i + 1)).length;
  return {
    oursHas, oursWait, stackN, heldN, unsureN, coverN, totPeerOrgs, better, same, diff, worse, wait, miss,
    isMiss, isOnly, hasSplit,
  };
}

function slotTipChips(row, rm, B, c, rawPeerOrgs) {
  if (rawPeerOrgs <= 0) return [];
  const vtMap = (CV && CV['판정표']) || {};
  if (rm.oursHas && rm.stackN <= 0) {
    const onlyMeta = vtMap['상대에 없음'] || { '칩': 'only', '표시명': '우체국 단독 보유' };
    return [[onlyMeta['칩'] || 'only', onlyMeta['표시명'] || onlyMeta['판정'] || '우체국 단독 보유']];
  }
  const isAll = c.peerScope === 'all';
  const perCnts = (B['판정상대수'] && B['판정상대수'][row.sid]) || {};
  const perCodes = (B['판정기관코드'] && B['판정기관코드'][row.sid]) || {};
  const grouped = new Map();
  Object.keys(vtMap).forEach(cause => {
    if (cause === '상대에 없음') return;
    const n = isAll ? (perCnts[cause] || 0) : c.inScope(perCodes[cause]);
    if (!n) return;
    const meta = vtMap[cause] || {};
    const kind = meta['칩'] || 'unknown';
    const disp = meta['표시명'] || meta['판정'] || cause;
    const key = `${kind}|${disp}`;
    grouped.set(key, { kind, disp, n: (grouped.get(key) ? grouped.get(key).n : 0) + n });
  });
  return Array.from(grouped.values()).map(it => [it.kind, `${it.disp} ${fmt(it.n)}`]);
}

function pillarSubText(rm, rawPeerOrgs) {
  const unsure = rm.unsureN > 0 ? t('cvSubUnsureTpl', { n: fmt(rm.unsureN) }) : '';
  if (rawPeerOrgs <= 0) return rm.oursHas ? t('cvSubOursNoPeer') : t('cvSubNoPeer');
  if (rm.oursHas) {
    if (rm.stackN <= 0) return t('cvSubOnly');
    if (rm.coverN > 0 && !rm.heldN) return t('cvSubRelCoverTpl', { n: fmt(rm.coverN), tot: fmt(rawPeerOrgs) }) + unsure;
    if (rm.coverN > 0) return t('cvSubSameOrRelTpl', { n: fmt(rm.heldN + rm.coverN), tot: fmt(rawPeerOrgs) }) + unsure;
    return t('cvSubSameTpl', { n: fmt(rm.heldN), tot: fmt(rawPeerOrgs) }) + unsure;
  }
  // 확정 급부를 가진 타사가 없어도 보유 여부를 확인하지 못한 타사가 있으면 "우체국 미보유, 타사 0/M개사"와 그 수를 적는다. 우체국 셀이 매핑 검수 대기이면 아래의 검수 대기 글 그대로다
  if (rm.miss > 0 || (rm.unsureN > 0 && !rm.oursWait)) return t('cvSubMissTpl', { n: fmt(rm.heldN), tot: fmt(rawPeerOrgs) }) + unsure;
  if (rm.wait > 0) return t('cvSubWaitTpl', { n: fmt(rm.stackN), tot: fmt(rawPeerOrgs) });
  return App.label(BOTH_NONE_TEXT);
}

function matchesCoverFilter(rm) {
  if (!activeFilters.size) return true;
  if (activeFilters.has('miss') && rm.isMiss) return true;
  if (activeFilters.has('split') && rm.hasSplit) return true;
  if (activeFilters.has('only') && rm.isOnly) return true;
  return false;
}

/** 작은 눈금과 큰 기둥이 함께 쓰는 적층 도형 생성 함수(SVG 패턴 재래스터화 없이 GPU 합성 레이어로 구성) */
function stackedShapeHTML(rm, w, maxH, minH) {
  if (rm.stackN <= 0 && rm.oursHas) {
    const d = Math.max(4, Math.min(12, w - 1));
    return {
      h: d + 4,
      html: `<span class="cvs-dia-w"><i class="cvs-dia" style="width:${d}px;height:${d}px"></i></span>`,
    };
  }
  if (rm.stackN <= 0 && !rm.oursHas) {
    const h = Math.max(5, Math.round(minH * 0.75));
    return {
      h,
      html: `<span class="cvs-box is-empty"></span>`,
    };
  }
  const totH = Math.max(minH, Math.round((rm.stackN / Math.max(1, rm.totPeerOrgs)) * maxH));
  if (rm.miss === rm.stackN) {
    return {
      h: totH,
      html: `<span class="cvs-box is-miss"></span>`,
    };
  }
  const layers = [
    { v: rm.better, cls: 's-gold', goldCap: true },
    { v: rm.same + rm.diff, cls: 's-neutral' },
    { v: rm.worse, cls: 's-worse' },
    { v: rm.wait, cls: 's-hatch' },
    { v: rm.miss, cls: 's-miss' },
  ].filter(l => l.v > 0);
  let remV = layers.reduce((a, l) => a + l.v, 0) || rm.stackN;
  let remH = totH;
  const segsBottomUp = [];
  const minSeg = maxH <= 32 ? 2 : 3;
  layers.forEach((l, li) => {
    const lh = li === layers.length - 1 ? remH : Math.max(minSeg, Math.round((l.v / remV) * remH));
    const capCls = l.goldCap && w >= 10 && lh >= 5 ? ' has-cap' : '';
    segsBottomUp.push(`<i class="cvs-seg ${l.cls}${capCls}" style="height:${Math.max(1, lh)}px"></i>`);
    remV = Math.max(1, remV - l.v);
    remH = Math.max(0, remH - lh);
  });
  segsBottomUp.reverse();
  return {
    h: totH,
    html: `<span class="cvs-box is-stack${rm.oursHas ? '' : ' no-ours'}">${segsBottomUp.join('')}</span>`,
  };
}

function horizShapeHTML(rm) {
  if (rm.stackN <= 0 && rm.oursHas) {
    return `<span class="cvh-track is-only"><span class="cvs-dia-w"><i class="cvs-dia" style="width:10px;height:10px"></i></span></span>`;
  }
  if (rm.stackN <= 0 && !rm.oursHas) {
    return `<span class="cvh-track"><span class="cvs-box is-empty" style="width:18%"></span></span>`;
  }
  const pctTot = Math.max(18, Math.min(100, Math.round((rm.stackN / Math.max(1, rm.totPeerOrgs)) * 100)));
  if (rm.miss === rm.stackN) {
    return `<span class="cvh-track"><span class="cvs-box is-miss" style="width:${pctTot}%"></span></span>`;
  }
  const layers = [
    { v: rm.better, cls: 's-gold' },
    { v: rm.same + rm.diff, cls: 's-neutral' },
    { v: rm.worse, cls: 's-worse' },
    { v: rm.wait, cls: 's-hatch' },
    { v: rm.miss, cls: 's-miss' },
  ].filter(l => l.v > 0);
  const totV = layers.reduce((a, l) => a + l.v, 0) || 1;
  const segs = layers.map(l => `<i class="cvs-seg ${l.cls}" style="width:${Math.max(8, Math.round((l.v / totV) * 100))}%;height:100%"></i>`).join('');
  return `<span class="cvh-track"><span class="cvs-box is-stack is-horiz${rm.oursHas ? '' : ' no-ours'}" style="width:${pctTot}%">${segs}</span></span>`;
}

function defaultStepFor(m, B, c) {
  let bestStep = STEPS[0], bestPairSum = -1, bestCovCnt = -1;
  STEPS.forEach(stNm => {
    const stRows = m.rows.filter(r => r.type === stNm);
    if (!stRows.length) return;
    let pairSum = 0, covCnt = 0;
    const isAll = c.peerScope === 'all';
    stRows.forEach(r => {
      const sid = r.sid;
      const pc = (B['판정기관코드'] && B['판정기관코드'][sid]) || {};
      const ps = (B['판정상대수'] && B['판정상대수'][sid]) || {};
      const w = isAll ? (ps['못함'] || 0) : c.inScope(pc['못함']);
      const miss = isAll ? (ps['우체국에 없음'] || 0) : c.inScope(pc['우체국에 없음']);
      pairSum += w + miss;
      if (w > 0 || miss > 0) covCnt++;
    });
    if (pairSum > bestPairSum || (pairSum === bestPairSum && covCnt > bestCovCnt)) {
      bestPairSum = pairSum;
      bestCovCnt = covCnt;
      bestStep = stNm;
    }
  });
  return bestStep;
}

function domainOrderOf(c) {
  const j = c.base && c.base['치료여정'];
  return (j && Array.isArray(j['행']) && j['행'].length) ? j['행'] : ['암보장', '뇌혈관보장', '심장보장', '뇌심장보장', '공통보장'];
}

function buildDomainGroups(stRows, domOrder) {
  const map = new Map();
  domOrder.forEach(d => map.set(d, []));
  stRows.forEach(r => {
    const d = r.major || '기타';
    if (!map.has(d)) map.set(d, []);
    map.get(d).push(r);
  });
  const out = [];
  for (const [dom, items] of map.entries()) {
    if (items.length) out.push({ dom, items });
  }
  return out;
}

function domMinWidth(domNm, isMobile) {
  const len = Array.from(String(domNm || '')).length;
  return Math.max(isMobile ? 48 : 56, Math.ceil(len * (isMobile ? 11.5 : 12.5) + 12));
}

function measureZoomLayout(hostEl, stRows, domOrder) {
  const vw = innerWidth;
  if (!cachedHostW && hostEl && hostEl.clientWidth > 120) cachedHostW = hostEl.clientWidth;
  const hostW = cachedHostW > 120 ? cachedHostW : Math.max(320, vw - (vw >= 1600 ? 96 : vw >= 1000 ? 64 : 32));
  const isMobile = vw < 700;
  const isSmallMob = vw < 640;
  const rulerW = isMobile ? 22 : 30;
  const rightPad = isSmallMob ? 54 : (isMobile ? 82 : 108);
  const domGap = isSmallMob ? 10 : (isMobile ? 14 : 20);
  const usableW = Math.max(150, hostW - rulerW - rightPad);
  const minPitch = 32;
  const maxPitch = isMobile ? 48 : 64;
  const maxBarH = isMobile ? 96 : (innerHeight < 840 ? 98 : innerHeight < 960 ? 112 : 156);
  const minBarH = isMobile ? 10 : 12;

  const rawGroups = buildDomainGroups(stRows, domOrder);
  const grpMinW = g => Math.max(g.items.length * minPitch, domMinWidth(g.dom, isMobile));
  const totalNeed = rawGroups.reduce((acc, g) => acc + grpMinW(g), 0) + Math.max(0, rawGroups.length - 1) * domGap;
  let pages = [];
  if (totalNeed <= usableW || stRows.length <= 1) {
    pages = [{ groups: rawGroups, count: stRows.length }];
  } else {
    const maxColsPerChunk = Math.max(3, Math.floor(usableW / minPitch));
    const chunks = [];
    rawGroups.forEach(g => {
      if (g.items.length <= maxColsPerChunk && grpMinW(g) <= usableW) {
        chunks.push({ dom: g.dom, items: g.items });
      } else {
        const parts = Math.max(2, Math.ceil(g.items.length / maxColsPerChunk));
        const per = Math.ceil(g.items.length / parts);
        for (let p = 0; p < parts; p++) {
          const sl = g.items.slice(p * per, (p + 1) * per);
          if (sl.length) chunks.push({ dom: `${g.dom} ${p + 1}/${parts}`, items: sl });
        }
      }
    });
    let cur = { groups: [], count: 0, widthUsed: 0 };
    chunks.forEach(ch => {
      const chW = grpMinW(ch);
      const addGap = cur.groups.length ? domGap : 0;
      const addW = addGap + chW;
      if (cur.groups.length && cur.widthUsed + addW > usableW) {
        pages.push(cur);
        cur = { groups: [ch], count: ch.items.length, widthUsed: chW };
      } else {
        cur.groups.push(ch);
        cur.count += ch.items.length;
        cur.widthUsed += addW;
      }
    });
    if (cur.groups.length) pages.push(cur);
  }
  return { hostW, rulerW, rightPad, domGap, usableW, minPitch, maxPitch, maxBarH, minBarH, isMobile, pages };
}

function positionOvBracket(stageEl, animate, preMetric) {
  if (!stageEl) return;
  const strip = stageEl.querySelector('#cv-ov-strip');
  const wrap = stageEl.querySelector('#cv-ov-segs');
  const brk = stageEl.querySelector('#cv-ov-brk');
  const activeSeg = wrap && wrap.querySelector('.cv-ov-seg.is-on');
  if (!wrap || !brk || (!activeSeg && !preMetric)) return;
  const multiRow = !!(strip && (strip.classList.contains('is-two-rows') || strip.classList.contains('is-grid-multi')));
  const yOff = strip && strip.classList.contains('is-grid-multi') ? 5 : 3;
  const x = preMetric ? preMetric.x : activeSeg.offsetLeft;
  const y = multiRow ? (preMetric && preMetric.y != null ? preMetric.y : (activeSeg.offsetTop + activeSeg.offsetHeight - yOff)) : 0;
  const w = preMetric ? preMetric.w : Math.max(16, activeSeg.offsetWidth);
  const bl = brk.querySelector('.b-b');
  const br = brk.querySelector('.b-r');
  const prevX = brk._lastX;
  const prevY = brk._lastY || 0;
  const prevW = brk._lastW;
  brk.hidden = false;
  brk.style.transform = multiRow ? `translate3d(${x}px,${y}px,0)` : `translate3d(${x}px,0,0)`;
  if (bl) bl.style.transform = `scaleX(${(w / 100).toFixed(4)})`;
  if (br) br.style.transform = `translate3d(${Math.max(0, w - 2)}px,0,0)`;
  if (animate && App.motionOn() && prevX != null && prevW != null && (Math.abs(prevX - x) > 1 || Math.abs(prevY - y) > 1 || Math.abs(prevW - w) > 1)) {
    const dur = Math.max(100, Math.round(320 * App.motionScale()));
    const ease = 'cubic-bezier(0.65, 0, 0.35, 1)';
    if (brk._anim) brk._anim.cancel();
    const fromT = multiRow ? `translate3d(${prevX}px,${prevY}px,0)` : `translate3d(${prevX}px,0,0)`;
    const toT = multiRow ? `translate3d(${x}px,${y}px,0)` : `translate3d(${x}px,0,0)`;
    brk._anim = brk.animate([{ transform: fromT }, { transform: toT }], { duration: dur, easing: ease });
    if (bl && bl.animate) bl.animate([{ transform: `scaleX(${(prevW / 100).toFixed(4)})` }, { transform: `scaleX(${(w / 100).toFixed(4)})` }], { duration: dur, easing: ease });
    if (br && br.animate) br.animate([{ transform: `translate3d(${Math.max(0, prevW - 2)}px,0,0)` }, { transform: `translate3d(${Math.max(0, w - 2)}px,0,0)` }], { duration: dur, easing: ease });
  }
  brk._lastX = x;
  brk._lastY = y;
  brk._lastW = w;
}

function syncCoverSelectionAndFilter(stageEl) {
  if (!stageEl) return;
  const sel = App.state.sel.cover || '';
  const selSid = sel.startsWith('s:') ? sel.slice(2) : (sel.startsWith('c:') ? sel.slice(2) : '');
  const prevTk = stageEl.querySelector('.cv-tick.is-sel');
  if (prevTk && prevTk.dataset.cvTick !== selSid) prevTk.classList.remove('is-sel');
  if (selSid) {
    const nextTk = stageEl.querySelector(`.cv-tick[data-cv-tick="${CSS.escape(selSid)}"]`);
    if (nextTk) nextTk.classList.add('is-sel');
  }
  const slots = Array.from(stageEl.querySelectorAll('.cvp-slot[data-sid]'));
  let selSlotIdx = slots.findIndex(s => s.dataset.sid === selSid);
  if (selSlotIdx < 0) selSlotIdx = 0;
  slots.forEach((sl, idx) => {
    const on = sl.dataset.sid === selSid;
    sl.classList.toggle('is-sel', on);
    if (on) sl.setAttribute('data-sel-anchor', '1');
    else sl.removeAttribute('data-sel-anchor');
    sl.setAttribute('aria-pressed', String(on));
    sl.tabIndex = idx === selSlotIdx ? 0 : -1;
  });
}

function syncCoverAimHot(aimEl) {
  const stageEl = document.getElementById('cv-pillar-stage');
  if (!stageEl) return;
  let sid = '';
  let slotEl = null;
  if (aimEl && stageEl.contains(aimEl) && aimEl.dataset.sid) {
    sid = aimEl.dataset.sid;
    slotEl = aimEl;
  }
  if (sid !== lastHotSid) {
    if (lastHotSid) {
      stageEl.querySelectorAll('.is-hot').forEach(el => el.classList.remove('is-hot'));
    }
    lastHotSid = sid;
    if (sid) {
      const tk = stageEl.querySelector(`.cv-tick[data-cv-tick="${CSS.escape(sid)}"]`);
      if (tk) tk.classList.add('is-hot');
      const sl = stageEl.querySelector(`.cvp-slot[data-sid="${CSS.escape(sid)}"]`);
      if (sl) { sl.classList.add('is-hot'); if (!slotEl) slotEl = sl; }
    }
  }
  const hair = stageEl.querySelector('#cv-hairline');
  if (hair) {
    if (slotEl) {
      const ph = parseInt(slotEl.style.getPropertyValue('--ph'), 10) || 14;
      const plotEl = stageEl.querySelector('#cv-plot-area');
      const plotH = plotEl ? (parseInt(plotEl.style.getPropertyValue('--plot-h'), 10) || 196) : 196;
      const hy = Math.max(0, plotH - ph);
      hair.style.setProperty('--hy', hy + 'px');
      hair.hidden = false;
    } else {
      hair.hidden = true;
    }
  }
}

function buildZoomedHTML(c, m, B, curStep, pageIdx, pIdxs, totPeerOrgs, rawPeerOrgs, pSet, hostEl, trimOpts) {
  const stRows = m.rows.filter(r => r.type === curStep);
  const domOrder = domainOrderOf(c);
  const isPortraitPhone = innerWidth < 720 && innerHeight > innerWidth;

  if (isPortraitPhone) {
    const rawGroups = buildDomainGroups(stRows, domOrder);
    let slotSeq = 0;
    const groupsHTML = rawGroups.map(grp => {
      const slotsHTML = grp.items.map(r => {
        const idxInPage = slotSeq++;
        const rm = rowStackMetrics(r, m, B, c, totPeerOrgs);
        const passFilter = matchesCoverFilter(rm);
        const pk = `s:${r.sid}`;
        const fullNm = stdN(r.sid);
        const ownDesc = pillarSubText(rm, rawPeerOrgs);
        const tipChips = slotTipChips(r, rm, B, c, rawPeerOrgs);
        const tipChipsAttr = tipChips.length ? ` data-tip-chips="${esc(JSON.stringify(tipChips))}"` : '';
        const aria = `${fullNm} (${grp.dom}, ${curStep}, ${ownDesc})`;
        const isNoData = !rm.oursHas && rm.stackN <= 0;
        const layerVec = `${rm.better},${rm.same + rm.diff},${rm.worse},${rm.wait},${rm.miss}`;
        return `<button type="button" class="cvp-slot is-mob-row${rm.oursHas ? '' : ' is-miss'}${passFilter ? '' : ' is-filtered-out'}" style="--pd:${Math.min(260, idxInPage * 9)}ms" data-layers="${layerVec}" data-pick="${esc(pk)}" data-sid="${esc(r.sid)}" data-toggle="1" data-aim="rect"${isNoData ? ' data-nodata="1" aria-disabled="true"' : ''} data-tip-title="${esc(fullNm)}" data-tip-sub="${esc(`${grp.dom} / ${ownDesc}`)}"${tipChipsAttr} aria-pressed="false" aria-label="${esc(aria)}">
          <span class="cvh-nm-wrap"><span class="cvp-lbl">${esc(fullNm)}</span></span>
          <span class="cvh-bar-col"><span class="cvp-bar" data-link-pt="1" data-aim-box="1">${horizShapeHTML(rm)}</span><span class="cvh-sub">${esc(ownDesc)}</span></span>
        </button>`;
      }).join('');
      return `<div class="cv-dom-grp is-mob-grp">
        <div class="cv-dom-brk is-mob-hd"><span class="db-nm">${esc(grp.dom)}</span><span class="db-cnt num">${fmt(grp.items.length)}</span></div>
        <div class="cv-dom-slots is-mob-list">${slotsHTML}</div>
      </div>`;
    }).join('');

    const stageOursCnt = stRows.filter(r => has(r.cells[0])).length;
    const stageFilteredCnt = activeFilters.size
      ? stRows.filter(r => matchesCoverFilter(rowStackMetrics(r, m, B, c, totPeerOrgs))).length
      : stRows.length;
    const subInfo = activeFilters.size
      ? t('cvFltPassTpl', { n: fmt(stageFilteredCnt), tot: fmt(stRows.length) })
      : t('cvOursHoldTpl', { n: fmt(stageOursCnt), tot: fmt(stRows.length) });

    return `<div class="cv-zoom-head">
        <div class="cv-zh-l">
          <span class="cv-zh-step">${esc(t('cvStepDetailTpl', { step: curStep }))}</span>
          <span class="cv-zh-sub num">${esc(subInfo)}</span>
        </div>
      </div>
      <div class="cv-plot-wrap is-mob-wrap" id="cv-plot-area">
        <div class="ax-hairline" id="cv-hairline" hidden aria-hidden="true"></div>
        <div class="cv-dom-row is-mob-doms" id="cv-zoom-axis">${groupsHTML}</div>
      </div>`;
  }

  const lay = measureZoomLayout(hostEl, stRows, domOrder);
  const rawLblH = lay.isMobile ? 104 : (innerHeight < 960 ? 106 : 116);
  const barTrim = trimOpts && trimOpts.barTrim > 0 ? trimOpts.barTrim : 0;
  const lblTrim = trimOpts && trimOpts.lblTrim > 0 ? trimOpts.lblTrim : 0;
  const effMaxBarH = barTrim > 0 ? Math.max(24, lay.maxBarH - barTrim) : lay.maxBarH;
  const effLblH = lblTrim > 0 ? Math.max(68, rawLblH - lblTrim) : rawLblH;
  const pCount = lay.pages.length;
  const safePage = Math.max(0, Math.min(pCount - 1, pageIdx || 0));
  curPageByStep[c.baseId + '|' + curStep] = safePage;
  const pageObj = lay.pages[safePage] || { groups: [], count: 0 };
  const gapTotal = Math.max(0, pageObj.groups.length - 1) * lay.domGap;
  // 좁은 보장 분야(1~2개 담보)가 최소 이름 폭을 차지하는 만큼을 빼고 나머지 기둥 간격을 고르게 분배한다.
  let fixedW = 0, flexCount = 0;
  pageObj.groups.forEach(g => {
    const mw = domMinWidth(g.dom, lay.isMobile);
    if (g.items.length * lay.maxPitch <= mw) fixedW += mw;
    else flexCount += g.items.length;
  });
  let rawPitch = flexCount > 0 ? Math.floor((lay.usableW - gapTotal - fixedW) / flexCount) : lay.maxPitch;
  let pitch = Math.max(lay.minPitch, Math.min(lay.maxPitch, rawPitch));
  // 검증: 혹시라도 합계 폭이 usableW 를 넘으면 한 단계 더 줄여 0px 초과도 막는다.
  const sumAtPitch = p => pageObj.groups.reduce((a, g) => a + Math.max(g.items.length * p, domMinWidth(g.dom, lay.isMobile)), 0) + gapTotal;
  while (pitch > lay.minPitch && sumAtPitch(pitch) > lay.usableW) pitch--;
  const barW = Math.max(12, Math.min(28, pitch - 12));
  const maxChars = lay.isMobile ? 10 : 14;

  let slotSeq = 0;
  let curGrpLeft = lay.rulerW;
  const groupsHTML = pageObj.groups.map(grp => {
    const grpW = Math.max(grp.items.length * pitch, domMinWidth(grp.dom, lay.isMobile));
    const slotW = grp.items.length === 1 ? grpW : pitch;
    const slotsTotalW = grp.items.length * slotW;
    const slotsOffset = curGrpLeft + (grpW - slotsTotalW) / 2;
    curGrpLeft += grpW + lay.domGap;
    const slotsHTML = grp.items.map((r, j) => {
      const idxInPage = slotSeq++;
      const bcx = slotsOffset + j * slotW + slotW / 2;
      const rm = rowStackMetrics(r, m, B, c, totPeerOrgs);
      const passFilter = matchesCoverFilter(rm);
      const pil = stackedShapeHTML(rm, barW, effMaxBarH, lay.minBarH);
      const pk = `s:${r.sid}`;
      const fullNm = stdN(r.sid);
      const shortLbl = truncLabel(fullNm, maxChars);
      const ownDesc = pillarSubText(rm, rawPeerOrgs);
      const tipChips = slotTipChips(r, rm, B, c, rawPeerOrgs);
      const tipChipsAttr = tipChips.length ? ` data-tip-chips="${esc(JSON.stringify(tipChips))}"` : '';
      const aria = `${fullNm} (${grp.dom}, ${curStep}, ${ownDesc})`;
      const isNoData = !rm.oursHas && rm.stackN <= 0;
      const layerVec = `${rm.better},${rm.same + rm.diff},${rm.worse},${rm.wait},${rm.miss}`;
      return `<button type="button" class="cvp-slot${rm.oursHas ? '' : ' is-miss'}${passFilter ? '' : ' is-filtered-out'}" style="width:${slotW}px;--bw:${barW}px;--ph:${pil.h}px;--pd:${Math.min(260, idxInPage * 11)}ms" data-bcx="${bcx.toFixed(1)}" data-bw="${barW}" data-ph="${pil.h}" data-stack-n="${rm.stackN}" data-layers="${layerVec}" data-pick="${esc(pk)}" data-sid="${esc(r.sid)}" data-toggle="1" data-aim="rect"${isNoData ? ' data-nodata="1" aria-disabled="true"' : ''} data-tip-title="${esc(fullNm)}" data-tip-sub="${esc(`${grp.dom} / ${ownDesc}`)}"${tipChipsAttr} aria-pressed="false" aria-label="${esc(aria)}">
        <span class="cvp-upper" style="height:${effMaxBarH + 28}px">
          <span class="cvp-stem" aria-hidden="true"><i class="cvp-dia"></i></span>
          <span class="cvp-bar" data-link-pt="1" data-aim-box="1">${pil.html}</span>
        </span>
        <i class="cvp-foot-tk" aria-hidden="true"></i>
        <span class="cvp-lbl-box" aria-hidden="true"><span class="cvp-lbl">${esc(shortLbl)}</span></span>
      </button>`;
    }).join('');

    return `<div class="cv-dom-grp" style="width:${grpW}px">
      <div class="cv-dom-slots">${slotsHTML}</div>
      <div class="cv-dom-brk" aria-hidden="true"><i class="db-l"></i><span class="db-nm">${esc(grp.dom)}</span><i class="db-r"></i></div>
    </div>`;
  }).join('');

  const pagerHTML = pCount > 1
    ? `<div class="cv-pager" role="navigation" aria-label="${esc(t('cvPagerAria'))}">
        <button type="button" class="btn sm ghost" data-cv-page="${safePage - 1}"${safePage <= 0 ? ' disabled' : ''}>${ui.IC.chevL}<span>${esc(t('cvPagerPrev'))}</span></button>
        <span class="cv-page-ind num">${safePage + 1}/${pCount}</span>
        <button type="button" class="btn sm ghost" data-cv-page="${safePage + 1}"${safePage >= pCount - 1 ? ' disabled' : ''}><span>${esc(t('cvPagerNext'))}</span>${ui.IC.chevR}</button>
      </div>`
    : '';

  const stageOursCnt = stRows.filter(r => has(r.cells[0])).length;
  const stageFilteredCnt = activeFilters.size
    ? stRows.filter(r => matchesCoverFilter(rowStackMetrics(r, m, B, c, totPeerOrgs))).length
    : stRows.length;
  const subInfo = activeFilters.size
    ? t('cvFltPassTpl', { n: fmt(stageFilteredCnt), tot: fmt(stRows.length) })
    : t('cvOursHoldTpl', { n: fmt(stageOursCnt), tot: fmt(stRows.length) });

  return `<div class="cv-zoom-head">
      <div class="cv-zh-l">
        <span class="cv-zh-step">${esc(t('cvStepDetailTpl', { step: curStep }))}</span>
        <span class="cv-zh-sub num">${esc(subInfo)}</span>
      </div>
      ${pagerHTML}
    </div>
    <div class="cv-plot-wrap" id="cv-plot-area" style="--plot-h:${effMaxBarH + 26}px;--lbl-h:${effLblH}px;--ruler-w:${lay.rulerW}px;--rpad:${lay.rightPad}px">
      <div class="ax-ruler cv-ruler" style="height:${effMaxBarH}px;top:26px" aria-hidden="true"><span>100</span><span>50</span><span>0</span></div>
      <div class="ax-hairline" id="cv-hairline" hidden aria-hidden="true"></div>
      <div class="cv-stage-axis" data-main-axis="1" style="top:${effMaxBarH + 26}px" aria-hidden="true"></div>
      <div class="cv-dom-row" id="cv-zoom-axis" data-scrub-row="1" style="gap:${lay.domGap}px">${groupsHTML}</div>
    </div>`;
}

function measureTwoRowOverflow(stageEl, zc) {
  const clip = zc.getBoundingClientRect();
  let elemOver = 0;
  stageEl.querySelectorAll('.cv-dom-brk *, .cvp-slot, .cvp-lbl').forEach(e => {
    if (e.offsetWidth > 0 && e.offsetHeight > 0) {
      const over = e.getBoundingClientRect().bottom - clip.bottom;
      if (over > elemOver) elemOver = over;
    }
  });
  return Math.max(0, zc.scrollHeight - zc.clientHeight, elemOver);
}

function fitTwoRowStageHeight(stageEl, renderZoom) {
  if (!stageEl || !stageEl.isConnected) return false;
  const stripEl = stageEl.querySelector('.cv-ov-strip');
  const zoomBox = stageEl.querySelector('.cv-zoom-box');
  if (!stripEl || !stripEl.classList.contains('is-two-rows') || !zoomBox) return false;
  stageEl._renderTwoRowZoom = renderZoom;
  const zc = document.getElementById('z-center');
  if (!zc || getComputedStyle(zc).overflowY === 'visible') return false;
  const act = document.activeElement;
  let focusSel = '';
  if (act && zoomBox.contains(act)) {
    const slot = act.closest('.cvp-slot[data-sid]');
    const pgBtn = !slot && act.closest('.cv-pager button[data-cv-page]');
    if (slot) focusSel = `.cvp-slot[data-sid="${CSS.escape(slot.dataset.sid)}"]`;
    else if (pgBtn) focusSel = `.cv-pager button[data-cv-page="${CSS.escape(pgBtn.dataset.cvPage)}"]`;
  }
  const restoreFocus = () => {
    if (!focusSel) return;
    const hit = zoomBox.querySelector(focusSel);
    if (hit && typeof hit.focus === 'function') {
      try { hit.focus({ preventScroll: true }); } catch (e) { /* */ }
    }
  };
  const zr = document.getElementById('z-right');
  const isPicked = !!(zr && zr.classList.contains('is-picked'));
  const isUnselectedClosing = !App.state.sel.cover && !!(zr && zr._closingEv && zr.style.position === 'absolute');
  if (isPicked && !isUnselectedClosing) {
    if (stageEl._twoRowTrim) {
      zoomBox.innerHTML = renderZoom(stageEl._twoRowTrim);
      restoreFocus();
      return true;
    }
    return false;
  }
  const prev = stageEl._twoRowTrim || { barTrim: 0, lblTrim: 0 };
  const rawMaxBarH = innerWidth < 700 ? 96 : (innerHeight < 840 ? 98 : innerHeight < 960 ? 112 : 156);
  const over0 = measureTwoRowOverflow(stageEl, zc);
  if (over0 <= 0) return false;
  const need = prev.barTrim + prev.lblTrim + Math.ceil(over0) + 1;
  const maxSafeBarTrim = Math.max(0, rawMaxBarH - 38);
  let barTrim = Math.min(need, maxSafeBarTrim);
  let lblTrim = Math.max(0, need - barTrim);
  zoomBox.innerHTML = renderZoom({ barTrim, lblTrim });
  const over1 = measureTwoRowOverflow(stageEl, zc);
  if (over1 > 0) {
    const extra = Math.ceil(over1) + 1;
    const reclaim = Math.min(lblTrim, extra);
    lblTrim -= reclaim;
    barTrim = Math.min(Math.max(0, rawMaxBarH - 24), barTrim + extra);
    zoomBox.innerHTML = renderZoom({ barTrim, lblTrim });
  }
  stageEl._twoRowTrim = { barTrim, lblTrim };
  restoreFocus();
  return true;
}

function disconnectUnpickTwoRowObs() {
  const zr = document.getElementById('z-right');
  if (zr && zr._cvUnpickObs) {
    zr._cvUnpickObs.disconnect();
    zr._cvUnpickObs = null;
  }
}

function runTwoRowRefitIfUnselected(stageEl) {
  if (App.state.tab !== 'cover' || App.state.sel.cover) return false;
  const st = stageEl && stageEl.isConnected ? stageEl : document.getElementById('cv-pillar-stage');
  if (!st || typeof st._renderTwoRowZoom !== 'function') return false;
  if (fitTwoRowStageHeight(st, st._renderTwoRowZoom)) {
    syncCoverSelectionAndFilter(st);
    positionOvBracket(st, false);
    scrollSelectedBarIntoCenter();
    return true;
  }
  return false;
}

function scheduleTwoRowRefitOnUnselect(stageEl) {
  disconnectUnpickTwoRowObs();
  if (App.state.tab !== 'cover' || App.state.sel.cover) return;
  runTwoRowRefitIfUnselected(stageEl);
  const zr = document.getElementById('z-right');
  if (zr && zr.classList.contains('is-picked') && typeof MutationObserver === 'function') {
    const obs = new MutationObserver(() => {
      if (!zr.classList.contains('is-picked')) {
        disconnectUnpickTwoRowObs();
        if (App.state.tab === 'cover' && !App.state.sel.cover) {
          runTwoRowRefitIfUnselected(document.getElementById('cv-pillar-stage'));
        }
      }
    });
    zr._cvUnpickObs = obs;
    obs.observe(zr, { attributes: true, attributeFilter: ['class'] });
  }
}

function captureSinkGhostHTML(zoomBox) {
  const plot = zoomBox && zoomBox.querySelector('#cv-plot-area');
  if (!plot) return '';
  const slots = plot.querySelectorAll('.cvp-slot[data-bcx]');
  const parts = [];
  slots.forEach(sl => {
    const bar = sl.querySelector('.cvp-bar');
    if (!bar) return;
    const bcx = parseFloat(sl.dataset.bcx) || 0;
    const bw = parseFloat(sl.dataset.bw) || 18;
    const ph = parseFloat(sl.dataset.ph) || 14;
    if (bw < 2 || ph < 2) return;
    const x = (bcx - bw / 2).toFixed(1);
    parts.push(`<span class="cv-ghost-bar" style="left:${x}px;width:${bw.toFixed(1)}px;height:${ph.toFixed(1)}px">${bar.innerHTML}</span>`);
  });
  return parts.join('');
}

function animateZoomBarsFromTicks(stageEl, baseDelayMs = 0, prePlotRect = null, preTickMap = null) {
  if (!stageEl || !App.motionOn()) return;
  const plot = stageEl.querySelector('#cv-plot-area');
  const slots = Array.from(stageEl.querySelectorAll('.cvp-slot[data-sid]'));
  if (!plot || !slots.length) return;
  const mScale = App.motionScale();
  const pRect = prePlotRect || plot.getBoundingClientRect();
  const axisY = pRect.top + (parseFloat(plot.style.getPropertyValue('--plot-h')) || 196);

  slots.forEach((sl, idx) => {
    const sid = sl.dataset.sid;
    const bar = sl.querySelector('.cvp-bar');
    if (!bar || typeof bar.animate !== 'function') return;
    const bcx = parseFloat(sl.dataset.bcx) || 32;
    const bw = parseFloat(sl.dataset.bw) || 18;
    const ph = parseFloat(sl.dataset.ph) || 14;
    const bCx = pRect.left + bcx;
    const bCy = axisY - ph / 2;
    const tRect = preTickMap ? preTickMap.get(sid) : null;
    const dly = Math.round((baseDelayMs + Math.min(100, idx * 5)) * mScale);
    if (tRect && tRect.width >= 1 && tRect.height >= 1) {
      const dx = (tRect.left + tRect.width / 2) - bCx;
      const dy = (tRect.top + tRect.height / 2) - bCy;
      const sx = Math.max(0.15, Math.min(1, tRect.width / bw));
      const sy = Math.max(0.12, Math.min(1, tRect.height / ph));
      bar.animate([
        { transform: `translate3d(${dx.toFixed(1)}px,${dy.toFixed(1)}px,0) scale(${sx.toFixed(3)},${sy.toFixed(3)})`, opacity: baseDelayMs ? 0 : 0.55 },
        { transform: 'translate3d(0,0,0) scale(1,1)', opacity: 1 },
      ], {
        duration: Math.max(100, Math.round(290 * mScale)),
        delay: dly,
        easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
        fill: 'backwards',
      });
    } else {
      bar.animate([
        { transform: 'scaleY(0.08)', opacity: baseDelayMs ? 0 : 0.25 },
        { transform: 'scaleY(1)', opacity: 1 },
      ], {
        duration: Math.max(90, Math.round(270 * mScale)),
        delay: dly,
        easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
        fill: 'backwards',
      });
    }
  });
}

function scrollSelectedBarIntoCenter() {
  if (App.state.tab !== 'cover' || (App.isSheetMode ? App.isSheetMode() : innerWidth < 1000)) return;
  const zc = document.getElementById('z-center');
  if (!zc) return;
  if (!zc._cvUserScrollBound) {
    zc._cvUserScrollBound = true;
    const mark = () => { if (App.state.tab === 'cover') userScrolledZc = true; };
    zc.addEventListener('wheel', mark, { passive: true });
    zc.addEventListener('touchmove', mark, { passive: true });
  }
  if (!App.state.sel.cover) {
    if (!userScrolledZc && zc.scrollTop > 0) zc.scrollTop = 0;
    if (App.syncZcScrollCue) App.syncZcScrollCue();
    return;
  }
  if (userScrolledZc) {
    if (App.syncZcScrollCue) App.syncZcScrollCue();
    App.updateSelLink(false);
    return;
  }
  const selSlot = zc.querySelector('.cvp-slot.is-sel');
  if (selSlot && zc.scrollHeight > zc.clientHeight + 1) {
    const zcRect = zc.getBoundingClientRect();
    const barEl = selSlot.querySelector('.cvp-bar') || selSlot;
    const bRect = barEl.getBoundingClientRect();
    if (bRect.bottom > zcRect.bottom - 10) {
      const need = bRect.bottom - (zcRect.bottom - 10);
      const maxUp = Math.max(0, bRect.top - (zcRect.top + 6));
      const delta = maxUp > 0 ? Math.min(need, maxUp) : need;
      zc.scrollTop = Math.min(zc.scrollHeight - zc.clientHeight, Math.round(zc.scrollTop + delta));
    } else if (bRect.top < zcRect.top + 6) {
      zc.scrollTop = Math.max(0, Math.round(zc.scrollTop - ((zcRect.top + 6) - bRect.top)));
    }
  }
  if (App.syncZcScrollCue) App.syncZcScrollCue();
  App.updateSelLink(false);
}

function switchCoverStep(nextStep, opts = {}) {
  const c = App.ctx();
  const m = model(c.baseId);
  const B = CV && CV.b[c.baseId];
  const stageEl = document.getElementById('cv-pillar-stage');
  if (!m || !B || !stageEl || !STEPS.includes(nextStep)) return;
  const prevStep = curStepByBase[c.baseId];
  curStepByBase[c.baseId] = nextStep;
  if (opts.page != null) curPageByStep[c.baseId + '|' + nextStep] = opts.page;

  const zoomBox = stageEl.querySelector('#cv-zoom-box');
  if (!zoomBox) return;

  const stripEl = stageEl.querySelector('#cv-ov-strip');
  const nextSegEl = stageEl.querySelector(`.cv-ov-seg[data-cv-step="${CSS.escape(nextStep)}"]`);
  const yOff = stripEl && stripEl.classList.contains('is-grid-multi') ? 5 : 3;
  const preSegMetric = nextSegEl ? {
    x: nextSegEl.offsetLeft,
    y: nextSegEl.offsetTop + nextSegEl.offsetHeight - yOff,
    w: Math.max(16, nextSegEl.offsetWidth),
  } : null;
  const oldPlot = zoomBox.querySelector('#cv-plot-area');
  const prePlotRect = oldPlot ? oldPlot.getBoundingClientRect() : null;
  const canSink = opts.animate !== false && App.motionOn() && prevStep && prevStep !== nextStep;
  const ghostBarsHTML = canSink ? captureSinkGhostHTML(zoomBox) : '';
  const preTickMap = new Map();
  if (opts.animate !== false && App.motionOn() && nextSegEl) {
    nextSegEl.querySelectorAll('.cv-tick[data-cv-tick]').forEach(tk => {
      preTickMap.set(tk.dataset.cvTick, tk.getBoundingClientRect());
    });
  }

  stageEl.querySelectorAll('.cv-ov-seg[data-cv-step]').forEach(seg => {
    const on = seg === nextSegEl;
    seg.classList.toggle('is-on', on);
    seg.setAttribute('aria-pressed', String(on));
  });
  positionOvBracket(stageEl, opts.animate !== false, preSegMetric);

  const pIdxs = peerIdxOf(m, c);
  const rawPeerOrgs = new Set(pIdxs.map(i => orgOf(m.cols[i + 1]))).size;
  const totPeerOrgs = Math.max(1, rawPeerOrgs);
  const pSet = new Set(c.activePeerOrgs || []);

  stepSwitchToken++;
  const pg = curPageByStep[c.baseId + '|' + nextStep] || 0;
  const renderStepZoom = trimOpts => buildZoomedHTML(c, m, B, nextStep, pg, pIdxs, totPeerOrgs, rawPeerOrgs, pSet, stageEl, trimOpts);
  stageEl._twoRowTrim = null;
  zoomBox.innerHTML = renderStepZoom(null);
  fitTwoRowStageHeight(stageEl, renderStepZoom);
  syncCoverSelectionAndFilter(stageEl);

  if (opts.animate !== false && App.motionOn()) {
    let ghostEl = null;
    if (ghostBarsHTML) {
      const plot = zoomBox.querySelector('#cv-plot-area');
      if (plot) {
        ghostEl = document.createElement('div');
        ghostEl.className = 'cv-sink-ghost';
        ghostEl.setAttribute('aria-hidden', 'true');
        ghostEl.innerHTML = ghostBarsHTML;
        plot.appendChild(ghostEl);
      }
    }
    animateZoomBarsFromTicks(stageEl, ghostEl ? 105 : 0, prePlotRect, preTickMap);
    if (ghostEl && typeof ghostEl.animate === 'function') {
      const sinkDur = Math.max(70, Math.round(160 * App.motionScale()));
      const gAnim = ghostEl.animate([
        { transform: 'scaleY(1)', opacity: 0.92 },
        { transform: 'scaleY(0.03)', opacity: 0 },
      ], {
        duration: sinkDur,
        easing: 'cubic-bezier(0.7, 0, 0.84, 0)',
        fill: 'forwards',
      });
      gAnim.onfinish = () => { if (ghostEl.isConnected) ghostEl.remove(); };
    }
  }
  if (opts.focusEdge) {
    const slots = Array.from(zoomBox.querySelectorAll('.cvp-slot[data-sid]'));
    const target = opts.focusEdge === 'last' ? slots[slots.length - 1] : slots[0];
    if (target) {
      slots.forEach(s => { s.tabIndex = s === target ? 0 : -1; });
      try { target.focus({ preventScroll: true }); } catch (ex) { /* */ }
    }
  }
  requestAnimationFrame(() => { scrollSelectedBarIntoCenter(); App.updateSelLink(false); });
}

function ensureSidInView(sid, c) {
  const m = model(c.baseId);
  if (!m || !m.byId[sid]) return false;
  const row = m.byId[sid];
  const stNm = row.type;
  if (!STEPS.includes(stNm)) return false;
  const curStep = curStepByBase[c.baseId];
  if (curStep === stNm && document.querySelector(`#cv-zoom-box .cvp-slot[data-sid="${CSS.escape(sid)}"]`)) {
    return false;
  }
  const stageEl = document.getElementById('cv-pillar-stage');
  const stRows = m.rows.filter(r => r.type === stNm);
  const lay = measureZoomLayout(stageEl, stRows, domainOrderOf(c));
  let hitPage = 0;
  lay.pages.forEach((p, pi) => {
    if (p.groups.some(g => g.items.some(it => it.sid === sid))) hitPage = pi;
  });
  const curPage = curPageByStep[c.baseId + '|' + stNm] || 0;
  if (curStep !== stNm || curPage !== hitPage) {
    curPageByStep[c.baseId + '|' + stNm] = hitPage;
    switchCoverStep(stNm, { page: hitPage, animate: true });
    return true;
  }
  return false;
}

function renderStage(center, c) {
  lastStageHost = center;
  lastHotSid = '';
  cachedHostW = center && center.clientWidth > 120 ? center.clientWidth : 0;
  const m = model(c.baseId);
  const B = CV && CV.b[c.baseId];
  if (!m || !B) {
    center.innerHTML = `<div class="placeholder">${esc(t('cvNoDataStage'))}</div>`;
    return;
  }
  const pIdxs = peerIdxOf(m, c);
  const rawPeerOrgs = new Set(pIdxs.map(i => orgOf(m.cols[i + 1]))).size;
  const totPeerOrgs = Math.max(1, rawPeerOrgs);
  const pSet = new Set(c.activePeerOrgs || []);

  // 담보를 새로 고른 순간에만 해당 단계로 옮기고, 거르개 토글이나 창 크기 변경 때는 사람이 펼친 단계를 유지한다(2-3)
  const selRaw = c.st.sel.cover || '';
  const selSid = selRaw.startsWith('s:') ? selRaw.slice(2) : (selRaw.startsWith('c:') ? selRaw.slice(2) : '');
  const selSig = `${c.baseId}|${selRaw}`;
  if (selSig !== lastSyncedSelKey) {
    lastSyncedSelKey = selSig;
    if (selSid && m.byId[selSid] && STEPS.includes(m.byId[selSid].type)) {
      curStepByBase[c.baseId] = m.byId[selSid].type;
    }
  }
  if (!curStepByBase[c.baseId] || !STEPS.includes(curStepByBase[c.baseId])) {
    curStepByBase[c.baseId] = defaultStepFor(m, B, c);
  }
  const curStep = curStepByBase[c.baseId];

  const tickW = innerWidth >= 1600 ? 6 : innerWidth >= 1000 ? 4 : innerWidth < 480 ? 2 : 3;
  let totalPassCnt = 0;
  m.rows.forEach(r => {
    if (matchesCoverFilter(rowStackMetrics(r, m, B, c, totPeerOrgs))) totalPassCnt++;
  });

  const ovSegsHTML = STEPS.map(stNm => {
    const stRows = m.rows.filter(r => r.type === stNm);
    const oursCnt = stRows.filter(r => has(r.cells[0])).length;
    const totCnt = stRows.length;
    const on = stNm === curStep;
    const ticksHTML = stRows.map(r => {
      const rm = rowStackMetrics(r, m, B, c, totPeerOrgs);
      const pass = matchesCoverFilter(rm);
      const tk = stackedShapeHTML(rm, tickW, innerWidth < 700 ? 22 : 28, 4);
      const layerVec = `${rm.better},${rm.same + rm.diff},${rm.worse},${rm.wait},${rm.miss}`;
      return `<span class="cv-tick${pass ? '' : ' is-filtered-out'}" data-cv-tick="${esc(r.sid)}" data-cv-step-of="${esc(stNm)}" data-stack-n="${rm.stackN}" data-layers="${layerVec}" style="width:${tickW}px;--th:${tk.h}px">${tk.html}<i class="cv-tk-sel"></i></span>`;
    }).join('');

    return `<button type="button" class="cv-ov-seg${on ? ' is-on' : ''}" style="--seg-n:${Math.max(4, totCnt)}" data-cv-step="${esc(stNm)}" aria-pressed="${on}" aria-label="${esc(t('cvOvSegAriaTpl', { type: stNm, ours: oursCnt, total: totCnt }))}">
      <span class="cv-ov-sh">
        <span class="cv-ov-ring">${ui.miniRingSVG(oursCnt, Math.max(1, totCnt), '')}</span>
        <span class="cv-ov-nm">${esc(stNm)}</span>
        <span class="cv-ov-cnt num">${esc(`${fmt(oursCnt)}/${fmt(totCnt)}`)}</span>
      </span>
      <span class="cv-ov-ticks" aria-hidden="true">${ticksHTML}</span>
    </button>`;
  }).join('');

  const filterBtnsHTML = FILTERS.map(f => {
    const on = activeFilters.has(f.k);
    return `<button type="button" class="cv-flt-btn${on ? ' is-on' : ''}" data-cv-flt="${f.k}" aria-pressed="${on}">${esc(f.label)}</button>`;
  }).join('');
  const activeFilterNames = FILTERS.filter(f => activeFilters.has(f.k)).map(f => f.label).join(', ');
  const filterCountHTML = activeFilters.size
    ? `<span class="cv-flt-stat num" aria-live="polite">${esc(activeFilterNames)}: <b>${fmt(totalPassCnt)}</b>/${fmt(m.rows.length)}개</span>`
    : `<span class="cv-flt-stat num" aria-live="polite">전체 <b>${fmt(m.rows.length)}</b>개</span>`;

  // 만약 선택된 담보가 현재 단계의 다른 쪽에 있으면 그 쪽으로 맞춤
  let initPage = curPageByStep[c.baseId + '|' + curStep] || 0;
  if (selSid && m.byId[selSid] && m.byId[selSid].type === curStep) {
    const stRows = m.rows.filter(r => r.type === curStep);
    const lay = measureZoomLayout(center, stRows, domainOrderOf(c));
    lay.pages.forEach((p, pi) => {
      if (p.groups.some(g => g.items.some(it => it.sid === selSid))) initPage = pi;
    });
  }

  const zoomHTML = buildZoomedHTML(c, m, B, curStep, initPage, pIdxs, totPeerOrgs, rawPeerOrgs, pSet, center);

  // 비교 범위 안내(sales.json 기준종형[].범위안내. 보장 범위가 한정된 상품이나 같은 유형의 타사 종형이 인수기준만 수집된 기준 종형).
  // 문장에 전용표시("암, 2대질병 전용 상품")가 들어 있어 따로 태그를 붙이지 않는다
  const bRow = (S['기준종형'] || []).find(b => b['종형ID'] === c.baseId) || {};
  const scopeNoteHTML = bRow['범위안내'] ? `<p class="note cv-scope-note">${esc(bRow['범위안내'])}</p>` : '';
  center.innerHTML = `<div class="cvp-stage" id="cv-pillar-stage">
    ${scopeNoteHTML}
    <div class="cv-ov-top">
      <div class="cv-ov-strip" id="cv-ov-strip">
        <div class="cv-ov-segs" id="cv-ov-segs">${ovSegsHTML}</div>
        <div class="cv-ov-brk" id="cv-ov-brk" hidden aria-hidden="true"><i class="b-l"></i><i class="b-b"></i><i class="b-r"></i></div>
      </div>
      <div class="cv-flt-bar" role="group" aria-label="${esc(t('cvFltBarAria'))}">
        ${filterBtnsHTML}
        ${filterCountHTML}
      </div>
    </div>
    <div class="cv-zoom-box" id="cv-zoom-box">${zoomHTML}</div>
  </div>`;

  const stageEl = center.querySelector('[id="cv-pillar-stage"]');
  fitOvStripLayout(stageEl, STEPS, m, B, c, totPeerOrgs, tickW);
  const renderInitZoom = trimOpts => buildZoomedHTML(c, m, B, curStep, initPage, pIdxs, totPeerOrgs, rawPeerOrgs, pSet, center, trimOpts);
  fitTwoRowStageHeight(stageEl, renderInitZoom);
  if (!c.st.sel.cover) scheduleTwoRowRefitOnUnselect(stageEl);
  syncCoverSelectionAndFilter(stageEl);
  requestAnimationFrame(() => {
    if (fitTwoRowStageHeight(stageEl, renderInitZoom)) syncCoverSelectionAndFilter(stageEl);
    positionOvBracket(stageEl, false);
    scrollSelectedBarIntoCenter();
  });
}

function measureOvStripDefects(wrap, strip, topEl) {
  const segs = Array.from(wrap.querySelectorAll('.cv-ov-seg'));
  const box = e => e.getBoundingClientRect();
  const ov = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5;
  let spill = 0, cut = 0, tickOut = 0, textOv = 0;
  segs.forEach((g, i) => {
    const gb = box(g);
    g.querySelectorAll('.cv-ov-nm,.cv-ov-cnt').forEach(e => {
      const r = box(e);
      if (r.right > gb.right + 0.5 || r.left < gb.left - 0.5) spill++;
      let vis = [r.left, r.right];
      for (let p = e.parentElement; p; p = p.parentElement) {
        if (getComputedStyle(p).overflowX !== 'visible') {
          const q = box(p);
          vis = [Math.max(vis[0], q.left), Math.min(vis[1], q.right)];
        }
      }
      cut += Math.max(0, Math.round(r.right - vis[1])) + Math.max(0, Math.round(vis[0] - r.left));
    });
    g.querySelectorAll('.cv-tick').forEach(tk => {
      const r = box(tk);
      if (r.width > 0 && (r.right > gb.right + 0.5 || r.left < gb.left - 0.5)) tickOut++;
    });
    segs.slice(i + 1).forEach(h => g.querySelectorAll('.cv-ov-nm,.cv-ov-cnt,.cv-ov-ring').forEach(a => h.querySelectorAll('.cv-ov-nm,.cv-ov-cnt,.cv-ov-ring').forEach(b => {
      if (ov(box(a), box(b))) textOv++;
    })));
  });
  const outTop = (strip && topEl && box(strip).right > box(topEl).right + 0.5) ? 1 : 0;
  return spill + cut + tickOut + textOv + outTop;
}

function fitOvStripLayout(stageEl, steps, m, B, c, totPeerOrgs, initTickW) {
  if (!stageEl) return;
  const topEl = stageEl.querySelector('.cv-ov-top');
  const strip = stageEl.querySelector('#cv-ov-strip');
  const wrap = stageEl.querySelector('#cv-ov-segs');
  if (!topEl || !strip || !wrap) return;
  const segs = Array.from(wrap.querySelectorAll('.cv-ov-seg'));
  if (!segs.length) return;
  const isPortraitGrid = typeof matchMedia === 'function' && matchMedia('(max-width:719px) and (max-aspect-ratio:9999/10000)').matches;
  if (isPortraitGrid) {
    if (segs.length > 5) strip.classList.add('is-grid-multi');
    return;
  }
  if (measureOvStripDefects(wrap, strip, topEl) === 0) return;

  const availW = Math.floor(topEl.clientWidth);
  if (availW <= 0) return;
  const defGap = innerWidth >= 1600 ? 3 : innerWidth >= 1000 ? 2 : 1;
  const baseSegGap = innerWidth >= 1000 ? 14 : 5;
  const tickMaxH = innerWidth < 700 ? 22 : 28;

  const prevWrapMaxW = wrap.style.maxWidth;
  wrap.style.maxWidth = 'none';
  const padX = [];
  const headW = [];
  const stRowsByIdx = steps.map(stNm => m.rows.filter(r => r.type === stNm));
  segs.forEach((seg, idx) => {
    seg.style.flex = '0 0 auto';
    seg.style.width = 'auto';
    seg.style.minWidth = '0';
    const cs = getComputedStyle(seg);
    const px = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0);
    padX[idx] = px;
    const sh = seg.querySelector('.cv-ov-sh');
    headW[idx] = Math.ceil((sh ? Math.max(sh.scrollWidth, sh.getBoundingClientRect().width) : 28) + px + 1);
  });
  wrap.style.maxWidth = prevWrapMaxW;

  const cands = [[initTickW, defGap]];
  if (initTickW > 3) cands.push([3, 1]);
  if (initTickW > 2) cands.push([2, 1]);

  const calcRow = (idxs, tw, tg, padOverride) => idxs.map(idx => {
    const px = padOverride != null ? padOverride * 2 : padX[idx];
    const hw = headW[idx] - padX[idx] + px;
    const cnt = stRowsByIdx[idx].length;
    const twSum = cnt > 0 ? (cnt * tw + Math.max(0, cnt - 1) * tg + px + 1) : 0;
    return Math.ceil(Math.max(hw, twSum));
  });

  const pickPlan = (idxs, allowTightGap) => {
    for (let ci = 0; ci < cands.length; ci++) {
      const [tw, tg] = cands[ci];
      const reqW = calcRow(idxs, tw, tg, null);
      const sumW = reqW.reduce((a, b) => a + b, 0);
      if (sumW + baseSegGap * Math.max(0, idxs.length - 1) <= availW) {
        return { tw, tg, segGap: baseSegGap, padEach: null, reqW, fits: true };
      }
      if (allowTightGap && ci === cands.length - 1) {
        if (sumW + 6 * Math.max(0, idxs.length - 1) <= availW) {
          const g = Math.min(baseSegGap, Math.max(6, Math.floor((availW - sumW) / Math.max(1, idxs.length - 1))));
          return { tw, tg, segGap: g, padEach: null, reqW, fits: true };
        }
        const reqTight = calcRow(idxs, tw, tg, 2);
        const sumTight = reqTight.reduce((a, b) => a + b, 0);
        if (sumTight + 4 * Math.max(0, idxs.length - 1) <= availW) {
          const g = Math.min(baseSegGap, Math.max(4, Math.floor((availW - sumTight) / Math.max(1, idxs.length - 1))));
          return { tw, tg, segGap: g, padEach: 2, reqW: reqTight, fits: true };
        }
      }
    }
    const [tw, tg] = cands[cands.length - 1];
    const padEach = allowTightGap ? 2 : null;
    const reqW = calcRow(idxs, tw, tg, padEach);
    const sumW = reqW.reduce((a, b) => a + b, 0);
    const g = allowTightGap ? Math.max(4, Math.min(baseSegGap, Math.floor((availW - sumW) / Math.max(1, idxs.length - 1)))) : baseSegGap;
    return { tw, tg, segGap: g, padEach, reqW, fits: false };
  };

  const applyRow = (idxs, plan) => {
    idxs.forEach((segIdx, pos) => {
      const seg = segs[segIdx];
      const w = plan.reqW[pos];
      if (plan.padEach != null) {
        seg.style.paddingLeft = `${plan.padEach}px`;
        seg.style.paddingRight = `${plan.padEach}px`;
      }
      seg.style.flex = `0 0 ${w}px`;
      seg.style.width = `${w}px`;
      seg.style.minWidth = `${w}px`;
      const ticksBox = seg.querySelector('.cv-ov-ticks');
      if (ticksBox) {
        ticksBox.style.gap = `${plan.tg}px`;
        if (plan.tw !== initTickW) {
          const stRows = stRowsByIdx[segIdx];
          const tickEls = ticksBox.querySelectorAll('.cv-tick');
          stRows.forEach((r, ti) => {
            const tkEl = tickEls[ti];
            if (!tkEl) return;
            const rm = rowStackMetrics(r, m, B, c, totPeerOrgs);
            const tk = stackedShapeHTML(rm, plan.tw, tickMaxH, 4);
            tkEl.style.width = `${plan.tw}px`;
            tkEl.style.setProperty('--th', `${tk.h}px`);
            tkEl.innerHTML = `${tk.html}<i class="cv-tk-sel"></i>`;
          });
        }
      }
    });
  };

  const allIdxs = segs.map((_, i) => i);
  const oneRow = pickPlan(allIdxs, false);
  if (oneRow.fits || segs.length <= 2) {
    wrap.style.gap = `${oneRow.segGap}px`;
    applyRow(allIdxs, oneRow);
    return;
  }

  const splitAt = Math.ceil(segs.length / 2);
  const row1Idxs = allIdxs.slice(0, splitAt);
  const row2Idxs = allIdxs.slice(splitAt);
  const plan1 = pickPlan(row1Idxs, true);
  const plan2 = pickPlan(row2Idxs, true);
  applyRow(row1Idxs, plan1);
  applyRow(row2Idxs, plan2);
  strip.classList.add('is-two-rows');
  const r1 = document.createElement('div');
  r1.className = 'cv-ov-row';
  r1.style.gap = `${plan1.segGap}px`;
  row1Idxs.forEach(i => r1.appendChild(segs[i]));
  const r2 = document.createElement('div');
  r2.className = 'cv-ov-row';
  r2.style.gap = `${plan2.segGap}px`;
  row2Idxs.forEach(i => r2.appendChild(segs[i]));
  wrap.innerHTML = '';
  wrap.appendChild(r1);
  wrap.appendChild(r2);
}

function applyCoverFiltersInPlace(stageEl) {
  if (!stageEl) return;
  const c = App.ctx();
  const m = model(c.baseId);
  const B = CV && CV.b[c.baseId];
  if (!m || !B) return;
  const pIdxs = peerIdxOf(m, c);
  const rawPeerOrgs = new Set(pIdxs.map(i => orgOf(m.cols[i + 1]))).size;
  const totPeerOrgs = Math.max(1, rawPeerOrgs);
  const passMap = new Map();
  let totalPassCnt = 0;
  m.rows.forEach(r => {
    const pass = matchesCoverFilter(rowStackMetrics(r, m, B, c, totPeerOrgs));
    passMap.set(r.sid, pass);
    if (pass) totalPassCnt++;
  });
  stageEl.querySelectorAll('.cv-flt-btn[data-cv-flt]').forEach(btn => {
    const on = activeFilters.has(btn.dataset.cvFlt);
    btn.classList.toggle('is-on', on);
    btn.setAttribute('aria-pressed', String(on));
  });
  const statEl = stageEl.querySelector('.cv-flt-stat');
  if (statEl) {
    const activeFilterNames = FILTERS.filter(f => activeFilters.has(f.k)).map(f => f.label).join(', ');
    statEl.innerHTML = activeFilters.size
      ? `${esc(activeFilterNames)}: <b>${fmt(totalPassCnt)}</b>/${fmt(m.rows.length)}개`
      : `전체 <b>${fmt(m.rows.length)}</b>개`;
  }
  const curStep = curStepByBase[c.baseId] || STEPS[0];
  const stRows = m.rows.filter(r => r.type === curStep);
  const stageOursCnt = stRows.filter(r => has(r.cells[0])).length;
  const stageFilteredCnt = activeFilters.size ? stRows.filter(r => passMap.get(r.sid)).length : stRows.length;
  const zhSub = stageEl.querySelector('.cv-zh-sub');
  if (zhSub) {
    zhSub.textContent = activeFilters.size
      ? t('cvFltPassTpl', { n: fmt(stageFilteredCnt), tot: fmt(stRows.length) })
      : t('cvOursHoldTpl', { n: fmt(stageOursCnt), tot: fmt(stRows.length) });
  }
  stageEl.querySelectorAll('.cv-tick[data-cv-tick]').forEach(tk => {
    tk.classList.toggle('is-filtered-out', !passMap.get(tk.dataset.cvTick));
  });
  stageEl.querySelectorAll('.cvp-slot[data-sid]').forEach(sl => {
    sl.classList.toggle('is-filtered-out', !passMap.get(sl.dataset.sid));
  });
}

// ---------- 관계도(직각 꺾은선, 갈림 자리 9px 마름모). 탭 5 도 쓴다 ----------
const GF = w => `${w} 13px PLNum, PLKo, "Malgun Gothic", sans-serif`;
let mctx = null;
function tw(s, font) { if (!mctx) mctx = document.createElement('canvas').getContext('2d'); mctx.font = font; return mctx.measureText(s).width; }
function wrapT(s, font, max, n) {
  const out = []; let line = '';
  for (const ch of String(s)) {
    if (!line || tw(line + ch, font) <= max) { line += ch; continue; }
    const sp = line.lastIndexOf(' ');
    if (ch !== ' ' && sp > 0 && line.length - sp <= 6) { out.push(line.slice(0, sp)); line = line.slice(sp + 1) + ch; }
    else { out.push(line.trimEnd()); line = ch === ' ' ? '' : ch; }
  }
  if (line.trim()) out.push(line.trim());
  if (out.length <= n) return { lines: out, cut: false };
  const keep = out.slice(0, n); let last = keep[n - 1];
  while (last.length > 1 && tw(last + '…', font) > max) last = last.slice(0, -1);
  keep[n - 1] = last.trimEnd() + '…';
  return { lines: keep, cut: true };
}
const f1 = v => (+v).toFixed(1);
const dia = (x, y) => `<path class="rl-dia" d="M${f1(x)} ${f1(y - 4.5)}L${f1(x + 4.5)} ${f1(y)} ${f1(x)} ${f1(y + 4.5)} ${f1(x - 4.5)} ${f1(y)}Z"/>`;
function relSVG(baseId, sid, W) {
  const m = model(baseId); const row = m && m.byId[sid];
  if (!row) return '';
  W = Math.max(280, Math.floor(W));
  const LH = 17, PY = 7, PX = 8, BG = 20, TX = PX + BG + 7, TRX = 11;
  const busX = W - 6, benR = busX - 12;
  const rX = 26, rW = Math.round(Math.max(96, Math.min(150, W * .33))), bX = rX + rW + 22, bW = benR - bX;
  let s = '', y = 0;
  const box = (x, yy, w, h, cls = '') => `<rect class="rl-b ${cls}" x="${f1(x)}" y="${f1(yy)}" width="${f1(w)}" height="${f1(h)}"/>`;
  const glyph = (kind, x, yy) => {
    const cx = x + PX + BG / 2, cy = yy + PY + 6;
    const R = BG / 2 + 1;
    const shape = kind === '종' ? `<path class="rl-g" d="M${f1(cx)} ${f1(cy - R - 1)}L${f1(cx + R + 1)} ${f1(cy)} ${f1(cx)} ${f1(cy + R + 1)} ${f1(cx - R - 1)} ${f1(cy)}Z"/>`
      : kind === '급' ? `<circle class="rl-g" cx="${f1(cx)}" cy="${f1(cy)}" r="${R}"/>`
        : kind === '표' ? `<path class="rl-g" d="${Array.from({ length: 6 }, (_, i) => { const a = Math.PI / 3 * i + Math.PI / 6; return `${i ? 'L' : 'M'}${f1(cx + (R + 1) * Math.cos(a))} ${f1(cy + (R + 1) * Math.sin(a))}`; }).join('')}Z"/>`
          : `<rect class="rl-g" x="${f1(cx - R)}" y="${f1(cy - R)}" width="${2 * R}" height="${2 * R}"/>`;
    return shape + `<text class="rl-gt" x="${f1(cx)}" y="${f1(cy + 4.6)}" text-anchor="middle">${kind}</text>`;
  };
  const lines = (arr, x, y0, cls = 'rl-t') => `<text class="${cls}">${arr.map((t, i) => `<tspan x="${f1(x)}" y="${f1(y0 + i * LH)}">${esc(t)}</tspan>`).join('')}</text>`;
  const sl = wrapT(stdN(sid), GF(600), W - 2 - TX - PX, 2);
  const stdH = PY * 2 + LH * sl.lines.length + 2;
  s += box(0, 0, W - 2, stdH, 'std') + glyph('표', 0, (stdH - 26) / 2 + 2) + lines(sl.lines, TX, PY + 13 + 1);
  y = stdH + 16;
  const busTop = stdH;
  const curC = App.ctx();
  const pIdxsAll = peerIdxOf(m, curC);
  const pIdxs = pIdxsAll.slice(0, 6);
  const colIdxs = [0].concat(pIdxs.map(i => i + 1));
  const edges = [], dias = [];
  colIdxs.forEach(k => {
    const vid = m.cols[k];
    const c = row.cells[k];
    const head = `${orgN(vid)} ${txt.shortName(kindN(vid)).short}`;
    const hl = wrapT(head, GF(600), benR - TX - (k ? 0 : 44), 1).lines[0] || head;
    s += glyph('종', TRX - PX - BG / 2, y - 2) + `<text class="rl-t rl-h" x="${f1(TX - 2)}" y="${f1(y + 13)}">${esc(hl)}</text>`;
    if (!k) s += `<rect class="rl-base" x="${f1(TX - 2 + tw(hl, GF(600)) + 8)}" y="${f1(y - 1)}" width="38" height="20"/><text class="rl-s" x="${f1(TX - 2 + tw(hl, GF(600)) + 27)}" y="${f1(y + 13)}" text-anchor="middle">기준</text>`;
    const trunkTop = y + 20;
    y += 26;
    if (k) {
      const v = verdFor(row, m, k - 1, pIdxsAll);
      const t = `${chipText(v)}${v && v.why ? `: ${v.why}` : ''}`;
      const tl = wrapT(t, GF(400), benR - rX - 16, 3);
      const h = PY * 2 + LH * tl.lines.length - 2;
      s += `<rect class="rl-tag ${v ? 'k-' + v.kind : ''}" x="${f1(rX)}" y="${f1(y)}" width="${f1(benR - rX)}" height="${f1(h)}"/><rect class="rl-tagl ${v ? 'k-' + v.kind : ''}" x="${f1(rX)}" y="${f1(y)}" width="3" height="${f1(h)}"/>` + lines(tl.lines, rX + 12, y + PY + 12, 'rl-t rl-s');
      y += h + 8;
    }
    if (!has(c)) {
      const u = unsureOf(row, k);
      const relWhy = c && c.c ? t('cvRelCoverTpl', { kind: c.c[0], covs: txt.josa(c.c[1].map(stdN).join(', '), '으로') }) : '';
      const why = c && c.w ? t('cvRelWaitTpl', { w: c.w }) : u ? [unsureText(u, true), relWhy].filter(Boolean).join(', ') : relWhy || '이 종형에는 이 담보가 없습니다';
      const al = wrapT(why, GF(400), benR - rX - 20, u ? 3 : 2);
      const h = PY * 2 + LH * al.lines.length - 2;
      s += box(rX, y, benR - rX, h, 'absent') + lines(al.lines, rX + 12, y + PY + 12, 'rl-t rl-s');
      edges.push({ d: `M${TRX} ${f1(trunkTop)}V${f1(y + h / 2)}H${f1(rX - 2)}`, dash: true });
      y += h + 18;
      return;
    }
    const repId = c.r != null ? c.r : c.i[0];
    const pairIds = new Set();
    if (!k) {
      pIdxs.forEach(i => { const rp = pairRp(pairRec(row, m.cols[i + 1])); if (rp) pairIds.add(rp[0]); });
    } else {
      const rp = pairRp(pairRec(row, vid));
      if (rp) pairIds.add(rp[1]);
    }
    const ids = [repId, ...c.i.filter(i => i !== repId)];
    pairIds.forEach(id => { if (!ids.includes(id)) ids.push(id); });
    const groups = [];
    ids.forEach(i => { const b = ben(i); if (!b) return; let g = groups.find(x => x.rid === b.rid); if (!g) groups.push(g = { rid: b.rid, bs: [] }); g.bs.push(b); });
    const mids = [];
    groups.forEach(g => {
      const rd = rider(g.rid);
      const rl = wrapT(txt.shortName(rd ? rd.name : '', { brackets: true }).short, GF(600), rW - TX - PX, 2);
      const rh = PY * 2 + LH * rl.lines.length;
      const bl = g.bs.map(b => {
        const nl = wrapT(txt.shortName(b.name, { brackets: true }).short, GF(600), bW - TX - PX, 2);
        const tags = [];
        if (b.i === repId) tags.push('대표');
        if (pairIds.has(b.i)) tags.push(t('cvPairTag'));
        tags.push(txt.pageText(b.doc, b.page));
        const ml = wrapT(tags.join(', '), GF(400), bW - TX - PX, 2);
        return { b, nl, ml, h: PY * 2 + LH * nl.lines.length + 16 + (ml.lines.length - 1) * LH };
      });
      const bh = bl.reduce((a, x) => a + x.h, 0) + (bl.length - 1) * 6;
      const rowH = Math.max(rh, bh);
      const ry = y + (rowH - rh) / 2;
      s += box(rX, ry, rW, rh, 'rider') + glyph('특', rX, ry) + lines(rl.lines, rX + TX, ry + PY + 13);
      const rmid = ry + rh / 2;
      mids.push(rmid);
      let by = y + (rowH - bh) / 2;
      const bmids = [];
      bl.forEach(x => {
        const rep = x.b.i === repId;
        s += box(bX, by, bW, x.h, rep ? 'ben rep' : 'ben') + glyph('급', bX, by) + lines(x.nl.lines, bX + TX, by + PY + 13)
          + lines(x.ml.lines, bX + TX, by + PY + 13 + LH * x.nl.lines.length, 'rl-s');
        const mid = by + x.h / 2;
        bmids.push(mid);
        edges.push({ d: `M${f1(bX + bW)} ${f1(mid)}H${f1(busX)}V${f1(busTop + 2)}`, dash: x.b.log, arrow: true });
        by += x.h + 6;
      });
      const xm = rX + rW + 11;
      bmids.forEach(mid => edges.push({ d: `M${f1(rX + rW)} ${f1(rmid)}H${f1(xm)}V${f1(mid)}H${f1(bX - 1)}` }));
      if (bmids.length > 1) dias.push([xm, rmid]);
      y += rowH + 10;
    });
    mids.forEach(mid => edges.push({ d: `M${TRX} ${f1(trunkTop)}V${f1(mid)}H${f1(rX - 1)}` }));
    if (mids.length > 1) mids.slice(0, -1).forEach(mid => dias.push([TRX, mid]));
    const more = Math.max(0, (c.n || 0) - ids.length);
    if (more > 0) {
      const ml = wrapT(t('cvRelMoreTpl', { n: c.n, shown: ids.length }), GF(400), benR - rX, 2);
      s += lines(ml.lines, rX, y + 10, 'rl-s');
      y += 2 + LH * ml.lines.length;
    }
    y += 12;
  });
  if (pIdxsAll.length > pIdxs.length) {
    const restMsg = t('cvRelRestPeersTpl', { n: pIdxsAll.length - pIdxs.length });
    s += `<text class="rl-s" x="${f1(rX)}" y="${f1(y + 10)}">${esc(restMsg)}</text>`;
    y += 22;
  }
  const H = Math.round(y);
  const es = edges.map(e => `<path class="rl-e${e.dash ? ' dash' : ''}" d="${e.d}"${e.dash ? '' : ' pathLength="1"'}${e.arrow ? ' marker-end="url(#rl-ar)"' : ''}/>`).join('');
  return `<svg class="rl-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(stdN(sid))} 관계도: 회사마다 종형, 특약, 급부, 표준담보">
    <defs><marker id="rl-ar" viewBox="0 0 10 10" refX="5" refY="8" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 9L5 1 9 9" class="rl-arh"/></marker></defs>
    <g class="rl-es">${es}</g>${dias.map(d => dia(d[0], d[1])).join('')}${s}</svg>`;
}
function relLegend() {
  const ln = (dash, t) => `<span><svg width="20" height="6" aria-hidden="true"><line x1="0" y1="3" x2="20" y2="3" class="rl-e${dash ? ' dash' : ''}"/></svg>${t}</span>`;
  const bx = (ch, t) => `<span><b class="rl-lb" aria-hidden="true">${ch}</b>${t}</span>`;
  return `<div class="rl-lg"><div>${ln(false, '확정')}${ln(true, esc(t('cvRelLgWait')))}<span><svg width="10" height="10" viewBox="-5 -5 10 10" aria-hidden="true"><path class="rl-dia" d="M0-4.5L4.5 0 0 4.5-4.5 0Z"/></svg>${esc(t('cvRelLgBranch'))}</span><span><b class="rl-lb rep" aria-hidden="true">급</b>굵은 테두리는 대표 급부</span></div>
    <div>${bx('종', '종형')}${bx('특', '특약')}${bx('급', '급부')}${bx('표', '표준담보')}</div></div>`;
}
function drawRel(el, baseId, sid) {
  if (!el) return;
  const w = el.clientWidth || (el.parentElement && el.parentElement.clientWidth) || 360;
  el.innerHTML = relSVG(baseId, sid, w);
  if (App.motionOn()) { el.classList.remove('rl-in'); void el.offsetWidth; el.classList.add('rl-in'); }
}

// ---------- 조건 비교와 근거(상대 셋 이하는 나란히, 넷 이상이면 우체국 + 판정별 묶음 접기) ----------
function condTable(m, row, c) {
  const allPIdxs = peerIdxOf(m, c);
  const B = CV && CV.b[c.baseId];
  const sid = row.sid;
  const allColIdxs = [0].concat(allPIdxs.map(i => i + 1));
  const hasAnyNonMon = !!noAmtKindOf(sid) || !!(repOf(row.cells[0]) && nonMonKind(repOf(row.cells[0]))) || allColIdxs.some(k => {
    const b1 = pairBen(row, m, k, 1);
    if (b1 && nonMonKind(b1)) return true;
    if (k) {
      const b0 = pairBen(row, m, k, 0);
      if (b0 && nonMonKind(b0)) return true;
    }
    return false;
  });
  const items = [
    ['지급', (b, cell) => payText(b, cell, sid)],
    ['기준 가입금액', b => baseText(b, sid)],
    ['면책', b => waitText(b.wait)],
    ['감액', (b, _cell, opt) => condRedText(b, sid, opt && opt.redP)],
    ['지급 형태', (b, _cell, opt) => condFormText(b, hasAnyNonMon, sid, opt && opt.formV)],
  ];
  const repPIdxs = [];
  const rpGroups = new Map();
  allPIdxs.forEach(i => {
    const rp = pairRp(pairRec(row, m.cols[i + 1]));
    if (rp) {
      if (!rpGroups.has(rp[0])) rpGroups.set(rp[0], []);
      rpGroups.get(rp[0]).push(i);
    } else {
      repPIdxs.push(i);
    }
  });

  // 상대가 넷 이상이면 우체국 + 판정기관코드 기준 판정 묶음으로 접고 누르면 회사별 줄을 펼친다
  if (allPIdxs.length >= 4) {
    const oursCell = row.cells[0];
    const oursHas = has(oursCell);
    const oursRep = repOf(oursCell);
    const perCodes = (B && B['판정기관코드'] && B['판정기관코드'][row.sid]) || {};
    const pSet = new Set(c.activePeerOrgs || []);
    const scopedCodes = list => {
      if (!Array.isArray(list)) return [];
      return c.peerScope === 'all' ? list.slice() : list.filter(code => pSet.has(code));
    };
    const peerIdxsByOrg = {};
    allPIdxs.forEach(i => {
      const code = orgOf(m.cols[i + 1]);
      (peerIdxsByOrg[code] = peerIdxsByOrg[code] || []).push(i);
    });
    const buckets = [
      { key: 'better', label: verdictName('나음'), vd: 'better', codes: scopedCodes(perCodes['나음']) },
      { key: 'same', label: verdictName('같음'), vd: 'same', codes: scopedCodes(perCodes['같음']) },
      { key: 'worse', label: verdictName('못함'), vd: 'worse', codes: scopedCodes(perCodes['못함']) },
      { key: 'diff', label: verdictName('엇갈림'), vd: 'diff', codes: [...new Set([].concat(scopedCodes(perCodes['엇갈림']), scopedCodes(perCodes['단정 주의']), scopedCodes(perCodes['지급 형태 다름']), scopedCodes(perCodes['관계 담보로 덮음'])))] },
      { key: 'wait', label: verdictName('검토 대기'), vd: 'unknown', codes: scopedCodes(perCodes['검토 대기']) },
      { key: 'hold', label: verdictName('판정 보류'), vd: 'unknown', codes: scopedCodes(perCodes['판정 보류']) },
      { key: 'miss', label: verdictName('우체국에 없음'), vd: 'none', codes: scopedCodes(perCodes['우체국에 없음']) },
    ].filter(bk => bk.codes.length > 0);

    const inStackCodes = new Set(Object.keys(perCodes).flatMap(k => scopedCodes(perCodes[k])));
    const absentPeerOrgs = [...new Set(allPIdxs.map(i => orgOf(m.cols[i + 1])))].filter(code => !inStackCodes.has(code));

    const onlyChip = (oursHas && inStackCodes.size === 0 && allPIdxs.length > 0) ? `${ui.verdict('only', verdictName('상대에 없음'))} ` : '';
    const absentLabel = oursHas ? App.label('상대에 없음') : App.label(BOTH_NONE_TEXT);
    const summaryChips = onlyChip + buckets.map(bk => `<span class="cv-vg-chip">${ui.verdict(bk.vd, t('cvVerdictCntTpl', { nm: bk.label, n: fmt(bk.codes.length) }))}</span>`).join(' ')
      + (absentPeerOrgs.length ? ` <span class="tag">${esc(t('cvVerdictCntTpl', { nm: absentLabel, n: fmt(absentPeerOrgs.length) }))}</span>` : '');

    const renderOursGrid = (ob, subPIdxs) => {
      const oc = effCell(oursCell, ob);
      const opt = ob ? { redP: oursRedParen(row, m, subPIdxs), formV: oursFormIt(ob, row, m, subPIdxs) } : null;
      return items.map(([lab, f]) => {
        const vHTML = ob ? (lab === '지급 형태' ? condFormHTML(ob, oc, hasAnyNonMon, sid, opt.formV) : esc(f(ob, oc, opt))) : '없음';
        return `<div class="cv-ours-kv"><span>${esc(lab)}</span><b>${vHTML}</b></div>`;
      }).join('');
    };
    const oursCells = renderOursGrid(oursRep, repPIdxs);
    const oursPairBlocks = [...rpGroups.entries()].map(([obIdx, grpPIdxs]) => {
      const ob = ben(obIdx);
      if (!ob) return '';
      return `<div class="cv-ours-pair"><p class="note" style="margin:0 0 4px"><b>${esc(t('cvPairHeadTpl', { n: fmt(grpPIdxs.length) }))}</b></p><div class="cv-ours-grid">${renderOursGrid(ob, grpPIdxs)}</div></div>`;
    }).join('');

    const mobDet = innerWidth <= 640;
    const groupsAccordion = buckets.map((bk, bIdx) => {
      const pRows = [];
      bk.codes.forEach(code => {
        const matchIdxs = peerIdxsByOrg[code] || [];
        if (matchIdxs.length) {
          matchIdxs.forEach(i => {
            const k = i + 1;
            const vid = m.cols[k];
            const c2 = row.cells[k];
            const q = pairRec(row, vid);
            const isRp = !!pairRp(q);
            const pb = pairBen(row, m, k, 1);
            const pc = effCell(c2, pb);
            const pRedP = pb ? peerRedParen(q) : '';
            const pFormV = pb ? peerFormIt(pb, q) : '';
            const v = verdFor(row, m, i, allPIdxs);
            const pTag = isRp ? ` ${ui.tag(t('cvPairTag'))}` : '';
            const emptyPay = `<span class="cv-na">${esc(pendText(row, k) || (c2 && c2.c ? t('cvCellCoverTpl', { kind: txt.josa(c2.c[0], '으로') }) : '없음'))}</span>`;
            if (mobDet) {
              const kvHTML = pb
                ? [['지급', esc(payText(pb, pc, sid))], ['면책', esc(waitText(pb.wait))], ['감액', esc(condRedText(pb, sid, pRedP))], ['지급 형태', condFormHTML(pb, pc, hasAnyNonMon, sid, pFormV)]]
                  .map(([lb, valH]) => `<span class="cv-ours-kv"><span>${esc(lb)}</span><b>${valH}</b></span>`).join('')
                : emptyPay;
              pRows.push(`<tr>
                <th scope="row" title="${esc(fullN(vid))}">${esc(orgN(vid))} <span class="note">${esc(txt.shortName(kindN(vid)).short)}</span>${pTag}</th>
                <td><div class="cv-ours-grid">${kvHTML}</div><div class="cv-mob-vd">${chip(v)}</div></td>
              </tr>`);
            } else {
              pRows.push(`<tr>
                <th scope="row" title="${esc(fullN(vid))}">${esc(orgN(vid))} <span class="note">${esc(txt.shortName(kindN(vid)).short)}</span>${pTag}</th>
                <td>${pb ? esc(payText(pb, pc, sid)) : emptyPay}</td>
                <td>${pb ? esc(waitText(pb.wait)) : '-'}</td>
                <td>${pb ? esc(condRedText(pb, sid, pRedP)) : '-'}</td>
                <td>${pb ? condFormHTML(pb, pc, hasAnyNonMon, sid, pFormV) : '-'}</td>
                <td>${chip(v)}</td>
              </tr>`);
            }
          });
        } else if (mobDet) {
          pRows.push(`<tr><th scope="row">${esc(txt.orgShort(code))}</th><td class="note">해당 회사 보유</td></tr>`);
        } else {
          pRows.push(`<tr><th scope="row">${esc(txt.orgShort(code))}</th><td colspan="5" class="note">해당 회사 보유</td></tr>`);
        }
      });
      const detTblHTML = mobDet
        ? `<table class="cv-ct cv-ct-mob">
          <tr><th scope="col">${esc(t('cvColPeer'))}</th><th scope="col">조건과 비교 결과</th></tr>
          ${pRows.join('')}
        </table>`
        : `<table class="cv-ct">
          <tr><th scope="col">${esc(t('cvColPeer'))}</th><th scope="col">지급</th><th scope="col">면책</th><th scope="col">감액</th><th scope="col">지급 형태</th><th scope="col">비교 결과</th></tr>
          ${pRows.join('')}
        </table>`;
      return `<details class="zr-det cv-vg-det"${bIdx === 0 ? ' open' : ''}>
        <summary><span>${ui.verdict(bk.vd, t('cvVerdictCntTpl', { nm: bk.label, n: fmt(bk.codes.length) }))} <span class="note">${esc(txt.peerNamesEtc(bk.codes.map(txt.orgShort), 4))}</span></span>${ui.IC.chevD}</summary>
        <div class="zr-det-b"><div class="cv-ct-w">${detTblHTML}</div></div>
      </details>`;
    }).join('');

    return `<div class="cv-ct-w"><table class="cv-ct cv-ct-fold">
        <tr><th scope="col">${esc(orgN(m.cols[0]))} (기준)</th><th scope="col">${esc(t('cvFoldPeerHeadTpl', { n: fmt(allPIdxs.length) }))}</th></tr>
        <tr><td><div class="cv-ours-grid">${oursCells}</div>${oursPairBlocks}</td><td><div class="cv-vg-sum">${summaryChips || `<span class="note">${esc(t('cvFoldNoPeer'))}</span>`}</div></td></tr>
      </table></div>
      <div class="cv-vg-list">${groupsAccordion}</div>
      <p class="note">${esc(t('cvFoldNote'))}</p>`;
  }

  const nonMonRedLbl = nonMonCopy('감액') || '원문 확인';
  const nonMonBaseLbl = nonMonCopy('기준') || '금액 하나로 적을 수 없는 급부';
  const payRuleTxt = hasAnyNonMon && nonMonCopy('지급액판정')
    ? `${nonMonCopy('지급액판정')} 및 기준 가입금액이 회사마다 달라 지급액은 비교 결과에 반영하지 않았습니다.`
    : '지급액은 기준 가입금액이 회사마다 달라 비교 결과에 반영하지 않았습니다.';

  const renderSubTable = (subPIdxs, oursBen, headText, isRpTable) => {
    const subColIdxs = [0].concat(subPIdxs.map(i => i + 1));
    const cols = subColIdxs.map(k => m.cols[k]);
    const bens = [oursBen].concat(subPIdxs.map(i => pairBen(row, m, i + 1, 1)));
    const cells = subColIdxs.map((k, idx) => effCell(row.cells[k], bens[idx]));
    const opts = subColIdxs.map((k, idx) => {
      const b = bens[idx];
      if (!b) return { redP: '', formV: '' };
      if (!idx) {
        const rp0 = oursRedParen(row, m, subPIdxs);
        return { redP: redUnread(b.red, b, sid) ? '' : rp0, formV: oursFormIt(b, row, m, subPIdxs) };
      }
      const q = pairRec(row, m.cols[k]);
      const rpk = peerRedParen(q);
      return { redP: redUnread(b.red, b, sid) ? '' : rpk, formV: peerFormIt(b, q) };
    });
    // 확정 급부를 가진 타사가 없고 보유 여부를 확인하지 못한 타사가 있으면 요약 열을 "우체국만 자료 보유"로 적지 않는다
    const peerUnsure = !subPIdxs.some(i => has(row.cells[i + 1])) && subPIdxs.some(i => pendText(row, i + 1));
    const haveCount = bens.filter(Boolean).length;
    const summaries = items.map(([lab, f]) => {
      if (peerUnsure) return [lab, t('cvUnsurePeer')];
      const changed = (lab === '감액' && opts.some(o => !!o.redP)) || (lab === '지급 형태' && opts.some(o => !!o.formV));
      if (changed && haveCount >= 2 && bens[0]) {
        const vds = subPIdxs.map((pi, j) => (bens[j + 1] ? itRowOf(pairRec(row, m.cols[pi + 1]), lab) : null)).filter(Boolean).map(r => r[3]);
        if (vds.length && vds.length === haveCount - 1) {
          if (vds.some(w => w === '나음' || w === '못함' || w === '다름' || w === '엇갈림')) return [lab, t('sameDiff')];
          if (vds.every(w => w === '같음')) {
            return [lab, haveCount === bens.length ? t('sameAllTpl', { n: fmt(bens.length) }) : t('sameHaveTpl', { n: fmt(haveCount) })];
          }
        }
      }
      const vals = {};
      subColIdxs.forEach((k, idx) => {
        const b = bens[idx];
        vals[orgOf(m.cols[k])] = b ? f(b, cells[idx], opts[idx]) : null;
      });
      const eqFn = hasAnyNonMon && (lab === '감액' || lab === '기준 가입금액')
        ? (a, b) => a === b && a !== nonMonRedLbl && a !== nonMonBaseLbl
        : undefined;
      return [lab, txt.sameSummary(vals, eqFn)];
    });
    const emptyCell = idx => `<span class="cv-na">${esc((idx && pendText(row, subColIdxs[idx])) || '없음')}</span>`;
    const titleHTML = headText ? `<p class="note cv-pair-h"><b>${esc(headText)}</b></p>` : '';

    // 좁은 창(640px 이하)에서는 열이 눌리거나 안쪽 가로 스크롤이 생기지 않게 회사를 줄로 세워 보여 준다(요청 30의 7-2)
    if (innerWidth <= 640) {
      const mobRows = cols.map((v, idx) => {
        const b = bens[idx];
        const detail = b
          ? items.map(([lab, f]) => `<span class="cv-ours-kv"><span>${esc(lab)}</span><b>${lab === '지급 형태' ? condFormHTML(b, cells[idx], hasAnyNonMon, sid, opts[idx].formV) : esc(f(b, cells[idx], opts[idx]))}</b></span>`).join('')
          : emptyCell(idx);
        return `<tr><th scope="row" title="${esc(fullN(v))}">${esc(orgN(v))}</th><td><div class="cv-ours-grid">${detail}</div></td></tr>`;
      }).join('');
      const sumDetail = summaries.map(([lab, sm]) => `<span class="cv-ours-kv"><span>${esc(lab)}</span><b>${esc(sm)}</b></span>`).join('');
      return `${titleHTML}<div class="cv-ct-w"><table class="cv-ct cv-ct-mob">
        <tr><th scope="col">회사</th><th scope="col">${esc(isRpTable ? t('cvPairTag') : '대표 급부 조건')}</th></tr>
        ${mobRows}
        <tr><th scope="row">요약</th><td class="sm"><div class="cv-ours-grid">${sumDetail}</div></td></tr>
      </table></div>`;
    }

    const head = `<tr><th scope="col">항목</th>${cols.map(v => `<th scope="col" title="${esc(fullN(v))}">${esc(orgN(v))}</th>`).join('')}<th scope="col">요약</th></tr>`;
    const body = items.map(([lab, f], rIdx) => `<tr><th scope="row">${esc(lab)}</th>${cols.map((v, idx) => `<td>${bens[idx] ? (lab === '지급 형태' ? condFormHTML(bens[idx], cells[idx], hasAnyNonMon, sid, opts[idx].formV) : esc(f(bens[idx], cells[idx], opts[idx]))) : emptyCell(idx)}</td>`).join('')}<td class="sm">${esc(summaries[rIdx][1])}</td></tr>`).join('');
    return `${titleHTML}<div class="cv-ct-w"><table class="cv-ct">${head}${body}</table></div>`;
  };

  const parts = [];
  if (repPIdxs.length || !rpGroups.size) parts.push(renderSubTable(repPIdxs, repOf(row.cells[0]), '', false));
  rpGroups.forEach((grpPIdxs, obIdx) => {
    parts.push(renderSubTable(grpPIdxs, ben(obIdx) || repOf(row.cells[0]), t('cvPairHeadTpl', { n: fmt(grpPIdxs.length) }), true));
  });
  const noteKey = !rpGroups.size ? 'cvCondNoteTpl' : repPIdxs.length ? 'cvCondNoteMixTpl' : 'cvCondNotePairTpl';
  return `${parts.join('')}<p class="note">${esc(t(noteKey, { rule: payRuleTxt }))}</p>`;
}

function amtDailyCellHTML(cell, fmtDesc) {
  const f = cell['형식'];
  if (f === '일당비례') {
    return `<div><b class="num">${esc(t('cvAmtDailyScaledTpl', { pay: won(cell['지급액']) }))}</b></div><div class="note">${esc(t('cvAmtDailyBaseTpl', { base: won(cell['기준가입']), day: won(cell['1일당']) }))}</div>`;
  }
  if (cell['비율']) {
    return `<div><span class="num">${esc(t('cvAmtDailyRateTpl', { rate: pct4(cell['지급률']) }))}</span> ${ui.tag(t('cvAmtUnitTag'), fmtDesc, 'cv-amt-nt')}</div>`;
  }
  return `<div><span class="num">${esc(t('cvAmtDailyBaseTpl', { base: won(cell['기준가입']), day: won(cell['1일당']) }))}</span> ${ui.tag(t('cvAmtUnitTag'), fmtDesc, 'cv-amt-nt')}</div>`;
}

function sameBenefitSubHTML(m, sid, c) {
  const B = CV && CV.b[c.baseId];
  const sameMap = B && B['같은보장금액'];
  const sameRec = sameMap && sameMap[sid];
  if (!sameRec) return '';
  const sameMeta = (CV && CV['같은보장금액글']) || {};
  const sameCells = (CV && CV['같은보장금액칸']) || [];
  const pIdxs = peerIdxOf(m, c);
  const validPeers = pIdxs.filter(i => sameRec['칸'][i + 1] != null);
  const cols = [{ k: 0, pIdx: -1 }].concat(validPeers.map(i => ({ k: i + 1, pIdx: i })));
  const cells = cols.map(col => sameCells[sameRec['칸'][col.k]] || null);
  const limMap = sameMeta['한도판정'] || {};
  const cond = sameMeta['기준조건'];
  const condHTML = cond
    ? `<p class="note cv-same-cond">${esc(t('cvSameCondTpl', { age: fmt(cond['나이']), sex: txt.sexText(cond['성별']) }))}</p>`
    : '';
  const descHTML = sameMeta['설명'] ? `<p class="note cv-amt-desc">${esc(sameMeta['설명'])}</p>` : '';

  const thead = `<tr><th scope="col" class="cv-amt-rh">항목</th>${cols.map(col => {
    const v = m.cols[col.k];
    return `<th scope="col" title="${esc(fullN(v))}">${esc(orgN(v))}</th>`;
  }).join('')}</tr>`;

  const rRider = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColRider'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) {
      return `<td rowspan="7" class="cv-amt-skip"><span class="note">${esc(t('cvSameSkipTpl', { why: ((sc && sc['사유']) || []).join(', ') }))}</span></td>`;
    }
    const rNm = fixG(sc['특약명'] || '');
    const bNm = fixG(sc['급부명'] || '');
    const ttl = bNm ? `${rNm} / ${bNm}` : rNm;
    return `<td><span class="cv-amt-rn" title="${esc(ttl)}">${esc(rNm || '-')}</span></td>`;
  }).join('')}</tr>`;

  const rAmt = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColAmount'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) return '';
    const ups = sc['올림'] || [];
    const upNote = ups.length ? `<div class="note">${esc(t('cvSameUpTpl', { need: won(sc['필요']), ups: ups.join(', ') }))}</div>` : '';
    return `<td><b class="num">${esc(won(sc['가입']) || '-')}</b>${upNote}</td>`;
  }).join('')}</tr>`;

  const rPay = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColPay'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) return '';
    const timesNote = (sc['배수'] != null && sc['배수'] !== 1)
      ? `<div class="note">${esc(t('cvSameTimesTpl', { x: N4(sc['배수']) }))}</div>`
      : '';
    return `<td><b class="num">${esc(won(sc['지급액']) || '-')}</b>${timesNote}</td>`;
  }).join('')}</tr>`;

  const rLim = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColLimit'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) return '';
    const lim = sc['한도'];
    if (!lim) return '<td class="cv-na">-</td>';
    const lDesc = limMap[lim['판정']] || '';
    const cap = lim['상한'] != null ? ` <span class="num">${esc(won(lim['상한']))}</span>` : '';
    const wait = lim['검수대기'] ? ' ' + ui.tag(t('gtLimWaitTag'), '', 'cv-amt-nt') : '';
    return `<td><div class="cv-amt-tags">${ui.tag(lim['판정'], lDesc, 'cv-amt-nt')}${cap}${wait}</div></td>`;
  }).join('')}</tr>`;

  const rWith = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColWith'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) return '';
    const list = sc['함께'] || [];
    if (!list.length) return '<td class="cv-na">-</td>';
    const itemsHTML = list.map(w => {
      const wNm = fixG(w['특약명'] || '');
      const wAmt = w['가입'] != null ? won(w['가입']) : t('cvSameAmountUnknown');
      const whys = (w['까닭'] || []).map(why => (why === '주계약' ? t('gtCbMinAmtDt') : why)).join(', ');
      const basis = (w['근거'] || []).join('; ');
      const wLim = w['한도'];
      const wLimHTML = wLim
        ? ` ${ui.tag(wLim['판정'], limMap[wLim['판정']] || '', 'cv-amt-nt')}${wLim['검수대기'] ? ' ' + ui.tag(t('gtLimWaitTag'), '', 'cv-amt-nt') : ''}`
        : '';
      return `<li${basis ? ` title="${esc(basis)}"` : ''}><span class="cv-amt-rn" title="${esc(wNm)}">${esc(wNm)}</span> <span class="num">${esc(wAmt)}</span>${whys ? `<span class="note">(${esc(whys)})</span>` : ''}${wLimHTML}</li>`;
    }).join('');
    return `<td><ul class="cv-amt-ul">${itemsHTML}</ul></td>`;
  }).join('')}</tr>`;

  const fmtFollowItem = f => {
    const bNm = fixG(f[0] || '');
    const fSid = f[1];
    const fPay = f[2];
    const fType = f[3];
    const dispNm = (fSid && S['표준담보'] && S['표준담보'][fSid] && S['표준담보'][fSid]['이름']) ? S['표준담보'][fSid]['이름'] : bNm;
    const valTxt = fPay != null ? won(fPay) : (fType || '');
    return `<li title="${esc(bNm)}">${esc(dispNm)}${valTxt ? ` <span class="note num">${esc(valTxt)}</span>` : ''}</li>`;
  };

  const rFollow = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColFollow'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) return '';
    const fol = sc['따라옴'] || [];
    if (!fol.length) return '<td class="cv-na">-</td>';
    const head5 = fol.slice(0, 5).map(fmtFollowItem).join('');
    const rest = fol.slice(5);
    const moreHTML = rest.length
      ? `<details class="cv-fol-more"><summary>${esc(t('cvSameFollowMoreTpl', { n: fmt(rest.length) }))}</summary><ul class="cv-amt-ul">${rest.map(fmtFollowItem).join('')}</ul></details>`
      : '';
    return `<td><ul class="cv-amt-ul">${head5}</ul>${moreHTML}</td>`;
  }).join('')}</tr>`;

  const rNote = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvSameColNote'))}</th>${cells.map(sc => {
    if (!sc || !sc['계산']) return '';
    const notes = sc['알림'] || [];
    return `<td>${notes.length ? `<div class="cv-amt-tags">${notes.map(nx => ui.tag(nx, '', 'cv-amt-nt')).join(' ')}</div>` : '<span class="cv-na">-</span>'}</td>`;
  }).join('')}</tr>`;

  const sameSent = (c.peerScope === 'all' && sameRec['문장']) ? `<p class="cv-amt-sent">${esc(sameRec['문장'])}</p>` : '';

  return `<div class="cv-same-box">
    <h4 class="cv-same-h">${esc(t('cvSameHead'))}</h4>
    <details class="zr-det cv-vg-det cv-same-det">
      <summary><span>${esc(t('cvSameToggle'))}</span>${ui.IC.chevD}</summary>
      <div class="zr-det-b">
        ${descHTML}${condHTML}
        <div class="cv-ct-w"><table class="cv-ct cv-amt-t cv-same-t">${thead}${rRider}${rAmt}${rPay}${rLim}${rWith}${rFollow}${rNote}</table></div>
        ${sameSent}
      </div>
    </details>
  </div>`;
}

function benefitAmountSecHTML(m, sid, c) {
  const B = CV && CV.b[c.baseId];
  const amtMap = B && B['가입금액기준보장'];
  const amtRec = amtMap && amtMap[sid];
  if (!amtRec) return '';
  const amtMeta = (CV && CV['가입금액기준보장글']) || {};
  const amtCells = (CV && CV['가입금액기준보장칸']) || [];
  const fmtMap = amtMeta['형식'] || {};
  const spanMap = amtMeta['범위'] || {};
  const isDaily = !!amtRec['일당'];
  const pIdxs = peerIdxOf(m, c);
  const validPeers = pIdxs.filter(i => amtRec['칸'][i + 1] != null);
  const cols = [{ k: 0, pIdx: -1 }].concat(validPeers.map(i => ({ k: i + 1, pIdx: i })));
  const cells = cols.map(col => amtCells[amtRec['칸'][col.k]] || null);

  const thead = `<tr><th scope="col" class="cv-amt-rh">항목</th>${cols.map(col => {
    const v = m.cols[col.k];
    return `<th scope="col" title="${esc(fullN(v))}">${esc(orgN(v))}</th>`;
  }).join('')}</tr>`;

  const rRider = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvAmtColRider'))}</th>${cells.map(cell => {
    if (!cell || !cell['계산']) {
      return `<td rowspan="5" class="cv-amt-skip"><span class="note">${esc(t('cvAmtSkipTpl', { why: ((cell && cell['사유']) || []).join(', ') }))}</span></td>`;
    }
    const rNm = fixG(cell['특약명'] || '');
    const bNm = fixG(cell['급부명'] || '');
    const ttl = bNm ? `${rNm} / ${bNm}` : rNm;
    return `<td><span class="cv-amt-rn" title="${esc(ttl)}">${esc(rNm || '-')}</span></td>`;
  }).join('')}</tr>`;

  const rPay = `<tr><th scope="row" class="cv-amt-rh">${esc(t(isDaily ? 'cvAmtColDaily' : 'cvAmtColPay'))}</th>${cells.map(cell => {
    if (!cell || !cell['계산']) return '';
    const fmtDesc = (cell['형식'] && fmtMap[cell['형식']]) || '';
    const ttlAttr = fmtDesc ? ` title="${esc(fmtDesc)}"` : '';
    if (isDaily) {
      return `<td${ttlAttr}>${amtDailyCellHTML(cell, fmtDesc)}</td>`;
    }
    const fullTag = cell['곧지급액'] ? ' ' + ui.tag(t('cvAmtFullTag'), fmtDesc, 'cv-amt-nt') : '';
    const rateLine = cell['지급률'] != null ? `<div class="note">${esc(t('cvAmtRateTpl', { rate: pct4(cell['지급률']) }))}</div>` : '';
    return `<td${ttlAttr}><div><b class="num">${esc(won(cell['지급액']) || '-')}</b>${fullTag}</div>${rateLine}</td>`;
  }).join('')}</tr>`;

  const rCmp = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvAmtColCompare'))}</th>${cols.map((col, idx) => {
    const cell = cells[idx];
    if (!cell || !cell['계산']) return '';
    if (col.k === 0) return '<td class="cv-na">-</td>';
    const cmp = amtRec['비교'] && amtRec['비교'][col.pIdx];
    if (!cmp) return '<td class="cv-na">-</td>';
    const dirHTML = cmp['방향'] != null
      ? ui.tag(t('cvAmtDirTpl', { x: N4(cmp['배수']), dir: cmp['방향'] }), '', 'cv-amt-nt')
      : `<span class="note">${esc(t('cvAmtNoDirTpl', { why: cmp['사유'] || '' }))}</span>`;
    const cmpNotes = (cmp['구조다름'] || (cmp['알림'] && cmp['알림'].length))
      ? (cmp['알림'] || []).map(tx => `<div class="note cv-amt-cn">${esc(tx)}</div>`).join('')
      : '';
    return `<td><div class="cv-amt-tags">${dirHTML}</div>${cmpNotes}</td>`;
  }).join('')}</tr>`;

  const rSpan = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvAmtColSpan'))}</th>${cells.map(cell => {
    if (!cell || !cell['계산']) return '';
    if (!cell['범위']) return '<td class="cv-na">-</td>';
    const lo = cell['최저'] != null ? won(cell['최저']) : t('cvAmtNoData');
    const hi = cell['최고'] != null ? won(cell['최고']) : t('cvAmtNoData');
    const spanDesc = spanMap[cell['범위']] || '';
    const canLine = cell['가능가입'] != null
      ? `<div class="note">${esc(t('cvAmtCanTpl', { amt: won(cell['가능가입']), pay: cell['가능지급액'] != null ? won(cell['가능지급액']) : '-' }))}</div>`
      : '';
    return `<td><div class="cv-amt-tags"><span class="num">${esc(t('cvAmtSpanTpl', { lo, hi }))}</span> ${ui.tag(cell['범위'], spanDesc, 'cv-amt-nt')}</div>${canLine}</td>`;
  }).join('')}</tr>`;

  const rNote = `<tr><th scope="row" class="cv-amt-rh">${esc(t('cvAmtColNote'))}</th>${cells.map(cell => {
    if (!cell || !cell['계산']) return '';
    const notes = cell['알림'] || [];
    return `<td>${notes.length ? `<div class="cv-amt-tags">${notes.map(nx => ui.tag(nx, '', 'cv-amt-nt')).join(' ')}</div>` : '<span class="cv-na">-</span>'}</td>`;
  }).join('')}</tr>`;

  const descHTML = amtMeta['설명'] ? `<p class="note cv-amt-desc">${esc(amtMeta['설명'])}</p>` : '';
  const amtSent = (c.peerScope === 'all' && amtRec['문장']) ? `<p class="cv-amt-sent">${esc(amtRec['문장'])}</p>` : '';

  return `<div class="ev-sec cv-amt-sec">
    <h3>${esc(t('cvAmtHead'))}</h3>
    ${descHTML}
    <div class="cv-ct-w"><table class="cv-ct cv-amt-t">${thead}${rRider}${rPay}${rCmp}${rSpan}${rNote}</table></div>
    ${amtSent}
    ${sameBenefitSubHTML(m, sid, c)}
  </div>`;
}

function evidenceList(m, row, extra, c) {
  const pIdxs = peerIdxOf(m, c);
  const evLi = (v, b, isPair) => {
    if (!b) return '';
    const rd = rider(b.rid);
    const nm = nonMonKind(b);
    const nmDesc = nonMonWhy(nm);
    const nmHTML = nmDesc ? `<br><span class="note"><b>${esc(nm)}:</b> ${esc(nmDesc)}</span>` : '';
    const pairTag = isPair ? ` ${ui.tag(t('cvPairTag'))}` : '';
    return `<li><b>${esc(orgN(v))}</b> ${ui.tag(txt.pageText(b.doc, b.page))}${pairTag} <span title="${esc(b.name)}">${esc(b.name)}</span>${rd ? `<br><span class="note">특약: ${esc(rd.name)}</span>` : ''}${nmHTML}</li>`;
  };
  const rpPeers = pIdxs.filter(i => !!pairRp(pairRec(row, m.cols[i + 1])));
  const hasRepPeer = pIdxs.some(i => has(row.cells[i + 1]) && !pairRp(pairRec(row, m.cols[i + 1])));
  const out = [];
  const seenOurs = new Set();
  const oursVid = m.cols[0], oursRep = repOf(row.cells[0]);
  if (oursRep && (rpPeers.length === 0 || hasRepPeer)) {
    seenOurs.add(oursRep.i);
    out.push(evLi(oursVid, oursRep, false));
  }
  rpPeers.forEach(i => {
    const ob = pairBen(row, m, i + 1, 0);
    if (ob && !seenOurs.has(ob.i)) {
      seenOurs.add(ob.i);
      out.push(evLi(oursVid, ob, true));
    }
  });
  pIdxs.forEach(i => {
    const k = i + 1, v = m.cols[k];
    const isPair = !!pairRp(pairRec(row, v));
    const b = pairBen(row, m, k, 1);
    if (b) out.push(evLi(v, b, isPair));
  });
  return `<ul class="cv-evl">${out.join('')}${extra || ''}</ul>`;
}

function rowEvidence(c, sid, mode) {
  const m = model(c.baseId); const row = m && m.byId[sid];
  if (!row) return null;
  const B = CV && CV.b[c.baseId];
  const pIdxs = peerIdxOf(m, c);
  const pSet = new Set(c.activePeerOrgs || []);
  const scopedCau = c.peerScope === 'all' ? row.cau : row.cau.filter(x => (x['상대종형ID'] || []).some(v => pSet.has(orgOf(v))));
  const st = std(sid);
  const scBadge = c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
  let judge = '';
  if (mode === 'caution' && scopedCau.length) {
    judge += scopedCau.map(x => `<p>${ui.verdict('diff')} <span class="note">${esc(x['종류'])}</span></p><p>${esc(x['문장'])}${scBadge}</p>`).join('');
  }
  const renderPeerJudge = i => {
    const peer = m.cols[i + 1];
    const v = verdFor(row, m, i, pIdxs);
    const q = v && v.q;
    const hasRp = !!pairRp(q);
    const pNote = pairNoteText(q, peer);
    const noRank = !v || (v.kind !== 'better' && v.kind !== 'worse');
    const allHoldCau = !!(v && v.cause === '단정 주의' && q && Array.isArray(q.it) && q.it.length && q.it.every(r => r[3] === '판정 보류'));
    const sameNote = allHoldCau && q.it[0][4] && q.it.every(r => r[4] === q.it[0][4]);
    const word = w => (w === '나음' || w === '못함') ? (noRank ? App.label('다름') : w === '나음' ? App.label('우체국 나음') : App.label('우체국 못함')) : App.label(w);
    const its = q && q.it ? `<div class="cv-ct-w"><table class="cv-it"><tr><th scope="col">항목</th><th scope="col">우체국</th><th scope="col">${esc(orgN(peer))}</th><th scope="col">비교</th></tr>${q.it.map((r, rIdx) => {
      const rNote = sameNote ? (rIdx === 0 ? r[4] : '') : r[4];
      return `<tr><th scope="row">${esc(r[0])}</th><td>${esc(r[1])}</td><td>${esc(r[2])}</td><td>${esc(allHoldCau ? App.label('단정 주의') : word(r[3]))}${rNote ? `<br><span class="note">${esc(rNote)}</span>` : ''}</td></tr>`;
    }).join('')}</table></div>` : '';
    return `<div class="cv-jd"><p><b>${esc(t('cvPeerCmpTpl', { peer: txt.josa(fullN(peer), '과') }))}</b> ${chip(v)}</p>${v && v.why ? `<p class="note">${esc(v.why)}</p>` : ''}${noRank && q && q.it && q.it.some(r => r[3] === '나음' || r[3] === '못함') ? `<p class="note">${esc(t(hasRp ? 'cvPairNoRankNote' : 'cvNoRankNote'))}</p>` : ''}${pNote ? `<p class="note">${esc(pNote)}</p>` : ''}${its}</div>`;
  };
  judge += pIdxs.slice(0, 3).map(renderPeerJudge).join('');
  if (pIdxs.length > 3) {
    const restIdxs = pIdxs.slice(3);
    const restNames = txt.peerNamesEtc(restIdxs.map(i => orgN(m.cols[i + 1])), 4);
    judge += `<details class="zr-det cv-vg-det" style="margin-top:8px"><summary><span>${esc(t('cvRestPeersJudgeTpl', { n: fmt(restIdxs.length), names: restNames }))}</span>${ui.IC.chevD}</summary><div class="zr-det-b">${restIdxs.map(renderPeerJudge).join('')}</div></details>`;
  }
  const scopedPts = c.peerScope === 'all' ? row.pts : row.pts.filter(p => (p['관련기관코드'] || []).some(o => pSet.has(o)));
  const pts = scopedPts.map(p => `<li>${ui.tag(App.label(p['분류']))}<p>${esc(p['문장'])}${scBadge}</p>${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="note">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}</li>`).join('');
  const cauEv = mode === 'caution' ? scopedCau.flatMap(x => (x['근거'] || []).filter(g => g['종형ID'] === c.baseId || c.peerScope === 'all' || pSet.has(orgOf(g['종형ID']))).map(g => `<li><b>${esc(orgN(g['종형ID']))}</b> ${ui.tag(txt.pageText(g['문서'], g['쪽']))} ${g['구분'] ? ui.tag(g['구분']) : ''} <span>${esc(fixG(g['급부명'] || ''))}</span></li>`)).join('') : '';
  const out = [];
  pIdxs.forEach(i => { const v = row.verd[i]; if (v && v.kind === 'unknown') out.push(`${orgN(m.cols[i + 1])}: ${v.why || App.label(v.text)}`); });
  row.omit.filter(o => c.peerScope === 'all' || (o['비교종형ID'] || []).some(v => pSet.has(orgOf(v)))).forEach(o => {
    const subNm = SUB_NAME_MAP[o['세부']] || App.label(o['세부']);
    out.push(`${App.label(o['분류'])}${subNm ? `(${subNm})` : ''}: ${reasonText(o['사유'])}`);
  });
  const stRowsForNav = STEPS.includes(row.type)
    ? buildDomainGroups(m.rows.filter(r => r.type === row.type), domainOrderOf(c)).flatMap(g => g.items)
    : [];
  const navList = stRowsForNav.length > 1 ? stRowsForNav : m.rows;
  const navIdx = navList.findIndex(r => r.sid === sid);
  const prevRow = navIdx > 0 ? navList[navIdx - 1] : null;
  const nextRow = navIdx >= 0 && navIdx < navList.length - 1 ? navList[navIdx + 1] : null;
  const navStepLbl = stRowsForNav.length > 1 ? `${row.type} ` : '';
  const mobNavHTML = navIdx >= 0 && navList.length > 1
    ? `<div class="cv-mob-nav" role="navigation" aria-label="담보 이동">
        <button type="button" class="btn sm ghost cv-mob-nav-btn" data-act="cv-mob-nav" data-sid="${prevRow ? esc(prevRow.sid) : ''}"${prevRow ? '' : ' disabled'}>${ui.IC.chevL}<span>이전 담보</span></button>
        <span class="cv-mob-nav-pos num">${esc(navStepLbl)}${fmt(navIdx + 1)} / ${fmt(navList.length)}</span>
        <button type="button" class="btn sm ghost cv-mob-nav-btn" data-act="cv-mob-nav" data-sid="${nextRow ? esc(nextRow.sid) : ''}"${nextRow ? '' : ' disabled'}><span>다음 담보</span>${ui.IC.chevR}</button>
      </div>`
    : '';
  const graphJump = `<div style="margin-top:8px">${ui.btn(App.t('mkEvGraphBtn'), { sm: true, ghost: true, chev: true, attrs: `data-go="graph" data-focus="std:${esc(sid)}"` })}</div>`;
  const amtSecHTML = benefitAmountSecHTML(m, sid, c);
  const noAmtNote = noAmtKindOf(sid) && CV && CV['금액비교제외글']
    ? `<p class="note cv-noamt-note">${esc(CV['금액비교제외글'])}</p>`
    : '';
  const body = `${mobNavHTML}<div class="ev-sec"><h3>회사별 조건(면책, 감액, 지급)</h3>${noAmtNote}${condTable(m, row, c)}${graphJump}</div>
    ${amtSecHTML}
    <div class="ev-sec"><h3>비교 결과와 인사이트</h3>${judge || `<p class="note">${esc(App.t('peerEmptyHint'))}</p>`}${pts ? `<ul class="cv-pts" style="margin-top:8px">${pts}</ul>` : ''}</div>
    <details class="zr-det"><summary><span>관계도와 근거 문서 쪽 번호 보기</span>${ui.IC.chevD}</summary><div class="zr-det-b">
      <div class="cv-rel" data-sid="${esc(sid)}"></div>${relLegend()}
      <h3 style="margin:12px 0 6px;font:600 13.5px/1.3 var(--f-ko)">근거 문서와 쪽</h3>
      ${mode === 'caution' && cauEv ? `<ul class="cv-evl">${cauEv}</ul><p class="note">"대표 밖"은 대표 급부 외에 조건이 다른 급부입니다.</p>` : evidenceList(m, row, '', c)}
      ${out.length ? `<h3 style="margin:12px 0 6px;font:600 13.5px/1.3 var(--f-ko)">${esc(t('cvOmitHead'))}</h3><ul class="cv-evl">${out.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
    </div></details>`;

  let verdBadges = '';
  if (pIdxs.length >= 4 && B) {
    // 쌍판정(row.verd)과 판정차례로 모든 판정 이름을 빠짐없이 모아 표지의 곳 수 합이 상대 수(및 판정상대수 합)와 정확히 같게 한다(2-1)
    const countsByName = new Map();
    const chipByName = new Map();
    pIdxs.forEach(i => {
      const v = row.verd[i];
      const nm = v ? v.name : BOTH_NONE_TEXT;
      countsByName.set(nm, (countsByName.get(nm) || 0) + 1);
      if (v && !chipByName.has(nm)) chipByName.set(nm, v.kind);
    });
    const orderList = (CV && Array.isArray(CV['판정차례']) && CV['판정차례'].length)
      ? CV['판정차례']
      : ['우체국 나음', '우체국 못함', '같음', '우열을 매기지 않음', '우체국에만 있음', '우체국에 없음', '검토 대기', '판정 보류', BOTH_NONE_TEXT];
    const onlyNm = [...chipByName].find(([, k]) => k === 'only');
    const allOnly = ((onlyNm && countsByName.get(onlyNm[0])) || 0) === pIdxs.length && pIdxs.length > 0;
    const badgeParts = [];
    orderList.forEach(nm => {
      const cnt = countsByName.get(nm) || 0;
      if (!cnt) return;
      if (chipByName.get(nm) === 'only') {
        if (allOnly) badgeParts.push(ui.verdict('only', t('cvVerdictCntTpl', { nm: App.label('우체국에만 있음'), n: fmt(cnt) })));
        else badgeParts.push(`<span class="tag">${esc(t('cvVerdictCntTpl', { nm: App.label('상대에 없음'), n: fmt(cnt) }))}</span>`);
      } else if (nm === BOTH_NONE_TEXT) {
        badgeParts.push(`<span class="tag">${esc(t('cvVerdictCntTpl', { nm: App.label(BOTH_NONE_TEXT), n: fmt(cnt) }))}</span>`);
      } else {
        badgeParts.push(ui.verdict(chipByName.get(nm) || 'unknown', t('cvVerdictCntTpl', { nm: App.label(nm), n: fmt(cnt) })));
      }
    });
    verdBadges = badgeParts.join(' ');
  } else {
    verdBadges = pIdxs.slice(0, 3).map(i => { const v = verdFor(row, m, i, pIdxs); return v ? `<span class="cv-bd"><span>${esc(txt.josa(orgN(m.cols[i + 1]), '과'))}</span>${chip(v)}</span>` : ''; }).join('');
  }
  return {
    kicker: mode === 'caution' ? t('cvEvKickerCaution') : t('cvEvKickerCover'), title: stdN(sid),
    badges: [ui.scope('base'), ui.tag(`${st['대분류'] || ''} ${st['급부유형'] || ''}`.trim()), verdBadges].filter(Boolean),
    body,
    after(el) {
      const detEl = el.querySelector('.zr-det:not(.cv-vg-det)');
      const relEl = el.querySelector('.cv-rel');
      if (detEl && relEl) {
        detEl.addEventListener('toggle', () => { if (detEl.open && !relEl.innerHTML) drawRel(relEl, c.baseId, sid); });
      }
    },
  };
}

// ---------- [표로 보기] 전체 창: 치료 여정 격자, 단정 주의, 보류 요약, 담보 비교표 ----------
let fGroup = null, diffOnly = false;
function journeyData(c) {
  const j = c.base['치료여정'];
  const cols = j['종형'];
  const byVid = Object.fromEntries(cols.map(x => [x['종형ID'], x]));
  const peerCols = c.peerScope === 'all' ? cols.slice(1) : c.peerIds.map(v => byVid[v]).filter(Boolean);
  return { j, cols: [byVid[c.baseId] || cols[0], ...peerCols].filter(Boolean) };
}
function journeyTone(idx) {
  if (idx === 0) return { bar: 'ours', lg: 'lg0' };
  if (idx === 1) return { bar: 'other', lg: 'lg1' };
  if (idx === 2) return { bar: 'other hollow', lg: 'lg2' };
  return { bar: 'other dashed', lg: 'lg3' };
}
function journeyHTML(c) {
  const { j, cols } = journeyData(c);
  const stepsJ = j['열'] || STEPS;
  const nSteps = stepsJ.length;
  const minW = nSteps <= 5 ? 860 : (156 + 108 * nSteps + 112 + 4 * (nSteps + 1));
  const rowsG = j['행'];
  const compactPeers = cols.length > 4;
  const dispVals = rawVals => compactPeers ? [rawVals[0], Math.max(0, ...rawVals.slice(1))] : rawVals;
  const dispLabels = compactPeers
    ? [{ nm: orgN(cols[0]['종형ID']), title: cols[0]['이름'] }, { nm: t('cvPeerMaxTpl', { n: cols.length - 1 }), title: cols.slice(1).map(x => orgN(x['종형ID'])).join(', ') }]
    : cols.map(x => ({ nm: orgN(x['종형ID']), title: x['이름'] }));
  const max = Math.max(1, ...cols.flatMap(x => rowsG.flatMap(g => stepsJ.map(s => (x['칸'][g] || {})[s] || 0))));
  const maxT = Math.max(1, ...cols.flatMap(x => stepsJ.map(s => x['합계'][s] || 0)));
  const rowSum = (x, g) => stepsJ.reduce((a, s) => a + ((x['칸'][g] || {})[s] || 0), 0);
  const maxR = Math.max(1, ...cols.flatMap(x => rowsG.map(g => rowSum(x, g))));
  const bars = (vals, mx) => dispVals(vals).map((n, i) => `<span class="cvj-b"><span class="hbar"><i class="${journeyTone(i).bar}" style="width:100%;transform:scaleX(${(n / mx).toFixed(4)})"></i></span><b class="num">${n}</b></span>`).join('');
  const lab = dispLabels.map(d => `<span class="cvj-l" title="${esc(d.title)}">${esc(d.nm)}</span>`).join('');
  const renderDomainRow = g => {
    let r = `<div class="cvj-g"><span class="cvj-n">${esc(g)}</span><span class="cvj-ls">${lab}</span></div>`;
    stepsJ.forEach(s => {
      const vals = cols.map(x => (x['칸'][g] || {})[s] || 0);
      const z0 = vals[0] === 0 && vals.slice(1).some(v => v > 0);
      const all0 = vals.every(v => v === 0);
      r += `<button type="button" class="sq cvj-c${z0 ? ' z0' : ''}${all0 ? ' a0' : ''}" data-pick="j:${esc(g)}:${esc(s)}" aria-label="${esc(`${g} ${s}: ${dispLabels.map((d, i) => `${d.nm} ${dispVals(vals)[i]}`).join(', ')}. 담보 목록 보기`)}">
        ${bars(vals, max)}<span class="cvj-ch" aria-hidden="true">${ui.IC.chevR}</span></button>`;
    });
    r += `<div class="cvj-c cvj-t">${bars(cols.map(x => rowSum(x, g)), maxR)}</div>`;
    return r;
  };
  const isZeroDomain = g => cols.every(x => stepsJ.every(s => ((x['칸'][g] || {})[s] || 0) === 0));
  const activeRows = rowsG.filter(g => !isZeroDomain(g));
  const zeroRows = rowsG.filter(g => isZeroDomain(g));
  const selCover = App.state.sel.cover || '';
  const zeroOpen = zeroRows.some(g => selCover.startsWith(`j:${g}:`));
  let h = `<div class="cvj-h cvj-c0"></div>${stepsJ.map(s => `<div class="cvj-h">${esc(s)}</div>`).join('')}<div class="cvj-h cvj-t">대분류 합계</div>`;
  activeRows.forEach(g => { h += renderDomainRow(g); });
  if (zeroRows.length) {
    h += `<details class="zr-det cvj-zero-det"${zeroOpen ? ' open' : ''}>
      <summary><span class="cvj-zero-sum"><span>${esc(t('cvJourneyZeroRowsTpl', { n: fmt(zeroRows.length) }))}</span>${ui.IC.chevD}</span></summary>
      <div class="cvj-zero-grid">${zeroRows.map(renderDomainRow).join('')}</div>
    </details>`;
  }
  h += `<div class="cvj-g cvj-tt"><span class="cvj-n">${esc(t('cvJourneyTypeSum'))}</span><span class="cvj-ls">${lab}</span></div>`;
  stepsJ.forEach(s => { h += `<div class="cvj-c cvj-t">${bars(cols.map(x => x['합계'][s] || 0), maxT)}</div>`; });
  h += `<div class="cvj-c cvj-t cvj-all">${dispLabels.map((d, i) => `<span class="cvj-b"><span class="cvj-l2">${esc(d.nm)}</span><b class="num">${dispVals(cols.map(x => x['전체']))[i]}</b></span>`).join('')}</div>`;
  const ours = cols[0];
  const parts = stepsJ.map(s => ({ t: s, n: ours['합계'][s] || 0 })).concat(ours['기타'] ? [{ t: '기타', n: ours['기타'] }] : []);
  let etc;
  if (cols.length <= 4) {
    etc = cols.map(x => `${orgN(x['종형ID'])} ${x['기타'] || 0}개`).join(', ');
  } else {
    const nonZero = cols.filter(x => (x['기타'] || 0) >= 1);
    if (!nonZero.length) {
      etc = t('cvJourneyEtcAllZero');
    } else {
      const restCnt = cols.length - nonZero.length;
      const nzTxt = nonZero.map(x => `${orgN(x['종형ID'])} ${x['기타']}개`).join(', ');
      etc = restCnt > 0 ? `${nzTxt}, ${t('cvJourneyEtcRestTpl', { k: fmt(restCnt) })}` : nzTxt;
    }
  }
  const jrStyle = nSteps > 5 ? ` style="--cvj-n:${nSteps};--cvj-minw:${minW}px"` : '';
  return `<section class="panel cv-jr" id="cover-journey" aria-labelledby="cover-journey-h">
    <div class="panel-h"><div><span class="k">${ui.scope('base')} ${esc(t('cvJourneyScopeNote'))}</span><h2 id="cover-journey-h"><span>${esc(t('cvJourneyTitle'))}</span>${ui.help('journey-grid', t('cvJourneyTitle'))}</h2></div>
      <div class="r"><span class="cvj-lg">${dispLabels.map((d, i) => `<span><i class="${journeyTone(i).lg}"></i>${esc(d.nm)}</span>`).join('')}<span><i class="lgz"></i>${esc(t('cvJourneyZero'))}</span></span>
      <span class="live">${ui.btn(t('cvCopyTableBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="cv-copy-journey"' })}${ui.btn('인쇄', { sm: true, ghost: true, icon: 'print', attrs: `data-print="cover-journey" data-title="${esc(t('cvJourneyTitle'))}"` })}</span></div></div>
    <div class="cvj-w${nSteps > 5 ? ' is-wide-jr' : ''}"><div class="cvj${nSteps > 5 ? ' is-wide-jr' : ''}"${jrStyle} role="group" aria-label="${esc(t('cvJourneyTitle'))}">${h}</div></div>
    <div class="panel-f">${ui.eq({ total: { t: `${orgN(ours['종형ID'])} 담보`, n: ours['전체'] }, parts, tail: '개' })}
      <div class="nadd">${esc(t('cvJourneyEtcTpl', { etc }))}</div>
      <p class="note" style="margin:6px 0 0">${esc(t('cvJourneyNote'))}</p></div>
  </section>`;
}
function journeyPick(c, key) {
  const [, g, s] = key.split(':');
  const { cols } = journeyData(c);
  const lists = cols.map(x => ((x['담보'][g] || {})[s] || []));
  const all = [...new Set(lists.flat())];
  const m = model(c.baseId);
  const B = CV && CV.b[c.baseId];
  const pIdxs = peerIdxOf(m, c);
  const order = m ? Object.fromEntries(m.rows.map((r, i) => [r.sid, i])) : {};
  all.sort((a, b) => (order[a] ?? 999) - (order[b] ?? 999));
  const peerCols = cols.slice(1);
  const foldPeers = peerCols.length >= 4;
  const colOf = vid => (m ? m.cols.indexOf(vid) : -1);
  let tblHTML = `<p>${esc(t('cvJourneyEmptyCell'))}</p>`;
  if (all.length) {
    if (foldPeers) {
      const rows = all.map(sid => {
        const row = m && m.byId[sid];
        const oursHas = lists[0].includes(sid);
        const heldNames = [], absentNames = [], waitNames = [], unsureNames = [];
        peerCols.forEach((x, idx) => {
          const nm = orgN(x['종형ID']);
          const k = colOf(x['종형ID']);
          if (lists[idx + 1].includes(sid)) heldNames.push(nm);
          else (!row || k < 1 || !pendText(row, k) ? absentNames : unsureOf(row, k) ? unsureNames : waitNames).push(nm);
        });
        let vHTML = '';
        if (B) {
          const pc = (B['판정기관코드'] && B['판정기관코드'][sid]) || {};
          const cntCode = k => (c.peerScope === 'all' ? ((pc[k] || []).length) : c.inScope(pc[k]));
          const bks = [
            ['better', verdictName('나음'), cntCode('나음')],
            ['same', verdictName('같음'), cntCode('같음')],
            ['worse', verdictName('못함'), cntCode('못함')],
            ['diff', verdictName('엇갈림'), cntCode('엇갈림') + cntCode('단정 주의') + cntCode('지급 형태 다름') + cntCode('관계 담보로 덮음')],
            ['unknown', verdictName('검토 대기'), cntCode('검토 대기')],
            ['unknown', verdictName('판정 보류'), cntCode('판정 보류')],
            ['none', verdictName('우체국에 없음'), cntCode('우체국에 없음')],
          ].filter(x => x[2] > 0);
          if (!bks.length && oursHas && pIdxs.length > 0) {
            vHTML = ui.verdict('only', verdictName('상대에 없음'));
          } else {
            vHTML = bks.map(([vd, lb, n]) => ui.verdict(vd, t('cvVerdictCntTpl', { nm: lb, n: fmt(n) }))).join(' ');
          }
        }
        const peerDetail = `<details class="zr-det cv-vg-det" style="border-top:0"><summary style="padding:2px 0"><span>보유 <b class="num">${fmt(heldNames.length)}</b>/${fmt(peerCols.length)}개 종형</span>${ui.IC.chevD}</summary><div class="zr-det-b" style="padding:4px 0 2px"><div class="note"><b>있음(${fmt(heldNames.length)}):</b> ${heldNames.length ? esc(heldNames.join(', ')) : '없음'}</div>${[['cvJourneyMapWaitTpl', waitNames], ['cvJourneyUnsureTpl', unsureNames]].map(([key, ns]) => (ns.length ? `<div class="note"><b>${esc(t(key, { n: fmt(ns.length) }))}:</b> ${esc(ns.join(', '))}</div>` : '')).join('')}<div class="note"><b>없음(${fmt(absentNames.length)}):</b> ${absentNames.length ? esc(absentNames.join(', ')) : '없음'}</div></div></details>`;
        return `<tr>
          <th scope="row">${row ? `<button type="button" class="cv-lk" data-act="cv-goto" data-sid="${esc(sid)}">${esc(stdN(sid))}${ui.IC.chevR}</button>` : esc(stdN(sid))}${vHTML ? `<div class="cv-bds">${vHTML}</div>` : ''}</th>
          <td class="${oursHas ? 'ok' : 'no'}">${oursHas ? '있음' : '없음'}</td>
          <td>${peerDetail}</td>
        </tr>`;
      }).join('');
      tblHTML = `<div class="cv-ct-w"><table class="cv-jt"><tr><th scope="col">${esc(t('cvJourneyColGrp'))}</th><th scope="col">${esc(orgN(cols[0]['종형ID']))}</th><th scope="col">${esc(t('cvJourneyColPeersTpl', { n: fmt(peerCols.length) }))}</th></tr>${rows}</table></div><p class="note">${esc(t('cvJourneyFoldNote'))}</p>`;
    } else {
      const rows = all.map(sid => {
        const row = m && m.byId[sid];
        const marks = cols.map((x, i) => {
          if (lists[i].includes(sid)) return '<td class="ok">있음</td>';
          const k = colOf(x['종형ID']);
          return `<td class="no">${esc((row && k > 0 && pendText(row, k, true)) || '없음')}</td>`;
        }).join('');
        const v = row ? pIdxs.map(i => { const vv = verdFor(row, m, i, pIdxs); return vv ? `<span class="cv-bd"><span>${esc(txt.josa(orgN(m.cols[i + 1]), '과'))}</span>${chip(vv)}</span>` : ''; }).join('') : '';
        return `<tr><th scope="row">${row ? `<button type="button" class="cv-lk" data-act="cv-goto" data-sid="${esc(sid)}">${esc(stdN(sid))}${ui.IC.chevR}</button>` : esc(stdN(sid))}<div class="cv-bds">${v}</div></th>${marks}</tr>`;
      }).join('');
      tblHTML = `<div class="cv-ct-w"><table class="cv-jt"><tr><th scope="col">담보와 비교 결과(우체국 기준)</th>${cols.map(x => `<th scope="col" title="${esc(x['이름'])}">${esc(orgN(x['종형ID']))}</th>`).join('')}</tr>${rows}</table></div><p class="note">${esc(t('cvJourneyGotoNote'))}</p>`;
    }
  }
  const cntItems = cols.map((x, i) => `${orgN(x['종형ID'])} ${lists[i].length}개`);
  const cntLine = cntItems.length <= 5
    ? `<p>${esc(cntItems.join(', '))}</p>`
    : `<p>${esc(txt.peerNamesEtc(cntItems, 5))}</p><details class="zr-det cv-vg-det"><summary><span>전체 ${fmt(cntItems.length)}개 종형 담보 수 보기</span>${ui.IC.chevD}</summary><div class="zr-det-b"><p class="note">${esc(cntItems.join(', '))}</p></div></details>`;
  return {
    kicker: t('cvJourneyKicker'), title: `${g} ${s}`, badges: [ui.scope('base')],
    body: `<div class="ev-sec"><h3>${esc(t('cvJourneyCellCntHead'))}</h3>${cntLine}
        <div class="nadd">${esc(t('cvJourneyCellCntNoteTpl', { n: all.length }))}</div></div>
      <div class="ev-sec"><h3>담보 목록</h3>${tblHTML}</div>`,
  };
}

function scopedCaution(c) {
  const raw = (c.base && c.base['단정주의']) || [];
  if (c.peerScope === 'all') return raw;
  const pSet = new Set(c.activePeerOrgs || []);
  return raw.filter(x => (x['상대종형ID'] || []).some(v => pSet.has(orgOf(v))));
}
function cautionHTML(c) {
  const cau = scopedCaution(c);
  const kinds = [];
  cau.forEach(x => { let k = kinds.find(y => y.k === x['종류']); if (!k) kinds.push(k = { k: x['종류'], xs: [] }); k.xs.push(x); });
  const pSet = new Set(c.activePeerOrgs || []);
  const peerName = x => {
    const vids = c.peerScope === 'all' ? (x['상대종형ID'] || []) : (x['상대종형ID'] || []).filter(v => pSet.has(orgOf(v)));
    return txt.peerNamesEtc(vids.map(fullN), 3);
  };
  return `<section class="panel cv-cau" id="cover-caution" aria-labelledby="cover-caution-h">
    <div class="panel-h"><div><span class="k">${ui.scope('base')} ${esc(t('cvCautionKicker'))}</span><h2 id="cover-caution-h">${esc(t('cvCautionTitleTpl', { n: cau.length }))}</h2></div>
      <div class="r"><span class="live">${ui.btn('목록 복사', { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="cv-copy-caution"' })}${ui.btn('인쇄', { sm: true, ghost: true, icon: 'print', attrs: `data-print="cover-caution" data-title="${esc(t('cvCautionListTitle'))}"` })}</span></div></div>
    ${kinds.map(k => `<div class="cv-kh"><span>${esc(k.k)}</span><b class="num">${k.xs.length}</b></div>
      <ul class="lrows">${k.xs.map(x => `<li class="lrow cv-cr" data-pick="c:${esc(x['표준담보ID'])}">
        <button type="button" class="lrow-hit" aria-pressed="false" aria-label="${esc(`${x['담보']}, ${k.k}. 근거 보기`)}"></button>
        <div class="cv-crh selbar">${ui.verdict('diff')}<span class="cv-cn">${esc(x['담보'])}</span></div>
        <p class="cv-cpe">${esc(t('cvCautionPeerTpl', { peer: peerName(x) }))}</p>
        <p class="cv-ctx">${esc(x['문장'])}${c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}</p>
        <span class="lrow-chev" aria-hidden="true">${ui.IC.chevR}</span></li>`).join('')}</ul>`).join('') || `<p class="placeholder">${esc(t('cvCautionEmpty'))}</p>`}
  </section>`;
}
function pendingHTML(c) {
  const p = c.base['보류요약'];
  const pSet = new Set(c.activePeerOrgs || []);
  const peers = c.peerScope === 'all' ? (p['맞붙는종형'] || c.peerIds) : c.peerIds;
  const sp = (c.peerScope === 'all' ? scopedPairs(c.baseId, null) : scopedPairs(c.baseId, pSet)) || { total: 0, wait: 0, cmp: 0, why: {} };
  const why = sp.why || {};
  const whySum = Object.values(why).reduce((a, b) => a + b, 0);
  const shownPeers = peers.slice(0, 6);
  const restPeers = peers.slice(6);
  const rows = (p['대분류'] || []).map(x => {
    let rowTot = x['공통담보쌍'] || 0, rowWait = x['뺀쌍'] || 0, rowCmp = x['견준쌍'] || 0;
    const waitByPeer = Object.assign({}, x['상대별'] || {});
    if (c.peerScope !== 'all') {
      rowTot = 0; rowWait = 0; rowCmp = 0;
      const byOrg = x['기관별'] || {};
      for (const [org, per] of Object.entries(byOrg)) {
        if (!pSet.has(org) || !per) continue;
        rowTot += per['공통담보쌍'] || 0;
        rowWait += per['뺀쌍'] || 0;
        rowCmp += per['견준쌍'] || 0;
      }
    }
    const restWait = restPeers.reduce((acc, v) => acc + (waitByPeer[v] || 0), 0);
    const peerCells = shownPeers.map(v => `<span class="num">${waitByPeer[v] || 0}</span>`);
    if (restPeers.length) peerCells.push(`<span class="num" title="${esc(restPeers.map(orgN).join(', '))}">${restWait}</span>`);
    return [`<span class="nw">${esc(x['대분류'])}</span>`, `<span class="num">${rowTot}</span>`, `<span class="num">${rowCmp}</span>`, `<span class="num">${rowWait}</span>`, ...peerCells];
  });
  const headCols = ['보장 대분류', t('cvPdColCommon'), t('cvPdColCmp'), t('cvPdColWait'), ...shownPeers.map(v => `${esc(orgN(v))} 대기`)];
  const numCols = [1, 2, 3, ...shownPeers.map((_, i) => i + 4)];
  if (restPeers.length) {
    headCols.push(t('cvPdColRestWaitTpl', { n: fmt(restPeers.length) }));
    numCols.push(headCols.length - 1);
  }
  const sumNote = restPeers.length
    ? t('cvPdSumNoteRestTpl', { shown: fmt(shownPeers.length), rest: fmt(restPeers.length) })
    : t('cvPdSumNoteAll');
  const cellsBar = sp.total <= 80 ? ui.cells(Array(sp.cmp).fill('cmp').concat(Array(sp.wait).fill('wait'))) : '';
  return `<section class="panel tbl-wrap cv-pd" id="cover-pending" aria-labelledby="cover-pending-h">
    <div class="panel-h"><div><span class="k">${ui.scope('base')} ${esc(t('cvPdKicker'))}</span><h2 id="cover-pending-h">${esc(t('cvPdTitle'))}</h2></div>
      <div class="r"><span class="live">${ui.btn(t('cvCopyTableBtn'), { sm: true, ghost: true, icon: 'copy', attrs: `data-copy="cover-pd-tbl" data-title="${esc(t('cvPdTitle'))}"` })}${ui.btn('인쇄', { sm: true, ghost: true, icon: 'print', attrs: `data-print="cover-pending" data-title="${esc(t('cvPdTitle'))}"` })}</span></div></div>
    <div class="cv-pd-eq">${ui.eq({ total: { t: t('cvPdColCommon'), n: sp.total }, parts: [{ t: t('cvPdColCmp'), n: sp.cmp }, { t: t('cvPdWaitExcl'), n: sp.wait }], tail: t('cvPdTailUnit') })}
      ${cellsBar}
      ${sp.wait > 0 && Object.keys(why).length ? `<div class="nadd">${esc(t('cvPdWhyHeadTpl', { list: Object.entries(why).map(([a, b]) => `${a} ${b}`).join(', '), tail: whySum > sp.wait ? t('cvPdWhyOverlapTpl', { sum: fmt(whySum), wait: fmt(sp.wait) }) : t('cvPdWhySumTpl', { sum: fmt(whySum) }) }))}</div>` : ''}</div>
    <div class="cv-pd-t">${ui.table({ id: 'cover-pd-tbl', head: headCols, rows, num: numCols })}</div>
    <div class="panel-f">${cellsBar ? `${esc(t('cvPdCellsLegendPrefix'))}<span class="kd-l"><i class="cq cmp"></i>${esc(t('cvPdCellsCmp'))}</span> <span class="kd-l"><i class="cq wait"></i>${esc(t('cvPdCellsWait'))}</span>. ` : ''}${esc(sumNote)}</div>
  </section>`;
}

function midBand(c) {
  const pSet = new Set(c.activePeerOrgs || []);
  const sp = (c.peerScope === 'all' ? scopedPairs(c.baseId, null) : scopedPairs(c.baseId, pSet)) || { total: 0, wait: 0, cmp: 0 };
  const cau = scopedCaution(c);
  const kinds = {};
  cau.forEach(x => { kinds[x['종류']] = (kinds[x['종류']] || 0) + 1; });
  const stats = [{ n: sp.cmp, d: sp.total, l: t('cvMidStatCmp'), bar: [sp.cmp, Math.max(1, sp.total)] },
    { n: sp.wait, d: sp.total, l: t('cvMidStatWait'), bar: [sp.wait, Math.max(1, sp.total), 'other'] }]
    .concat(Object.entries(kinds).map(([k, n]) => ({ n, u: '건', l: t('cvMidStatCauTpl', { kind: k }) })));
  return ui.band({ kicker: t('cvMidKicker'), title: t('cvMidTitle'), help: 'caution-pending', sc: 'base', stats,
    note: t('cvMidNoteTpl', { n: cau.length }) });
}

function chipKindByName(nm) {
  const tbl = (CV && CV['판정표']) || {};
  for (const v of Object.values(tbl)) {
    if (v && v['판정'] === nm) return v['칩'];
  }
  return 'unknown';
}

function sumVerdictSummary(B, c) {
  const order = (CV && Array.isArray(CV['판정차례'])) ? CV['판정차례'] : ['우체국 나음', '우체국 못함', '같음', '우열을 매기지 않음', '우체국에만 있음', '우체국에 없음', '검토 대기', '판정 보류', BOTH_NONE_TEXT];
  const byName = Object.fromEntries(order.map(nm => [nm, 0]));
  const vs = (B && B['판정요약']) || {};
  const pSet = new Set(c.activePeerOrgs || []);
  for (const [org, per] of Object.entries(vs)) {
    if (c.peerScope !== 'all' && !pSet.has(org)) continue;
    for (const [nm, n] of Object.entries(per || {})) {
      byName[nm] = (byName[nm] || 0) + (n || 0);
    }
  }
  return { order, byName };
}

function tableBand(c, m, byName, peerN) {
  const total = m.rows.length * peerN;
  const denom = Math.max(1, total);
  const st = (nm, cls) => ({ n: byName[nm] || 0, d: total, l: App.label(nm), bar: [byName[nm] || 0, denom, cls] });
  return ui.band({ kicker: t('cvTblBandKickerTpl', { kind: kindN(c.baseId), rows: m.rows.length, peers: peerN }), title: '담보 비교표의 비교 결과', sc: 'base',
    stats: [st('우체국 나음', 'gold'), st('우체국에만 있음', 'gold'), st('우체국 못함', ''), st('우체국에 없음', 'other')],
    note: t('cvTblBandNoteTpl', { total, bothNone: App.label(BOTH_NONE_TEXT) }) });
}

function payHTML(text, hasExtra) {
  if (!hasExtra) return esc(text);
  const s = String(text);
  const m = s.match(/^(.*\s)(\S+)$/);
  return m
    ? `${esc(m[1])}<span class="pv-nw">${esc(m[2])}<i class="pv-x" aria-hidden="true"></i></span>`
    : `<span class="pv-nw">${esc(s)}<i class="pv-x" aria-hidden="true"></i></span>`;
}

function compCell(row, k, vid, m, pIdxs) {
  const c = row.cells[k];
  if (has(c)) {
    const b = repOf(c);
    const extra = [c.n > 1 ? `같은 담보 급부 ${c.n}개 가운데 대표 급부` : '', c.o ? t('cvCellRepOtherTpl', { n: c.o }) : '', c.w ? t('cvCellMapWaitTpl', { w: c.w }) : ''].filter(Boolean).join(', ');
    const gMax = c.g === GRADE_MAX ? c.g : '';
    const redP = m ? cellRedParen(row, k, m, pIdxs) : '';
    const redNote = redP ? `감액 ${redShort(b.red, b, row.sid)}${redP}` : '';
    const titleTxt = [extra, gMax, redNote].filter(Boolean).join(', ');
    return `<td class="cv-c k${k}" data-l="${esc(orgN(vid))}"${gMax ? ` title="${esc(titleTxt)}"` : ''}><span class="cv-v${extra ? ' has-x' : ''}"${titleTxt ? ` title="${esc(titleTxt)}"` : ''}><span class="pv num">${payHTML(payText(b, c, row.sid), !!extra)}</span><span class="wv num">${esc(waitText(b.wait))}</span><span class="rv num">${esc(redShort(b.red, b, row.sid))}</span></span></td>`;
  }
  const u = unsureOf(row, k), v = u && row.verd[k - 1];
  const emptyTxt = pendText(row, k) || (c && c.c ? t('cvCellNoneCoverTpl', { kind: txt.josa(c.c[0], '으로') }) : '없음');
  return `<td class="cv-c k${k}" data-l="${esc(orgN(vid))}"><span class="cv-x${u || (c && c.w) ? ' wait' : ''}"${v && v.why ? ` title="${esc(v.why)}"` : ''}>${esc(emptyTxt)}</span></td>`;
}
function stickyVerdictCellHTML(r, m, pIdxs) {
  if (!pIdxs.length) return `<span class="cv-both">${esc(App.t('condPeerNone'))}</span>`;
  if (pIdxs.length <= 3) {
    return `<span class="cv-vds-list">${pIdxs.map(i => {
      const v = verdFor(r, m, i, pIdxs);
      return `<span class="cv-vds-it"><span class="cv-vds-o">${esc(orgN(m.cols[i + 1]))}</span>${chip(v)}</span>`;
    }).join('')}</span>`;
  }
  const countsByName = new Map();
  const chipByName = new Map();
  pIdxs.forEach(i => {
    const v = r.verd[i];
    const nm = v ? v.name : BOTH_NONE_TEXT;
    countsByName.set(nm, (countsByName.get(nm) || 0) + 1);
    if (v && !chipByName.has(nm)) chipByName.set(nm, v.kind);
  });
  const orderList = (CV && Array.isArray(CV['판정차례']) && CV['판정차례'].length)
    ? CV['판정차례']
    : ['우체국 나음', '우체국 못함', '같음', '우열을 매기지 않음', '우체국에만 있음', '우체국에 없음', '검토 대기', '판정 보류', BOTH_NONE_TEXT];
  const onlyNm = [...chipByName].find(([, k]) => k === 'only');
  const allOnly = ((onlyNm && countsByName.get(onlyNm[0])) || 0) === pIdxs.length && pIdxs.length > 0;
  const parts = [];
  orderList.forEach(nm => {
    const cnt = countsByName.get(nm) || 0;
    if (!cnt) return;
    if (chipByName.get(nm) === 'only') {
      if (allOnly) parts.push(ui.verdict('only', t('cvVerdictCntTpl', { nm: App.label('우체국에만 있음'), n: fmt(cnt) })));
      else parts.push(`<span class="tag">${esc(t('cvVerdictCntTpl', { nm: App.label('상대에 없음'), n: fmt(cnt) }))}</span>`);
    } else if (nm === BOTH_NONE_TEXT) {
      parts.push(`<span class="tag">${esc(t('cvVerdictCntTpl', { nm: App.label(BOTH_NONE_TEXT), n: fmt(cnt) }))}</span>`);
    } else {
      parts.push(ui.verdict(chipByName.get(nm) || 'unknown', t('cvVerdictCntTpl', { nm: App.label(nm), n: fmt(cnt) })));
    }
  });
  return `<span class="cv-vds-list is-wrap">${parts.join(' ')}</span>`;
}

/* 담보 비교표의 회사 열. 열 선택은 표시하는 열만 바꾼다. 비교 결과 열, 집계, 차이 항목만 보기 필터, 표 복사, 표 구조(many)는
   상단에서 선택한 비교 타사 전체(peerIdxOf)를 그대로 쓴다. */
let colMode = 'sum';      // sum(비교 요약지 타사), all, life, nonlife, pick(회사별 선택)
let colPick = [];         // colMode 가 pick 일 때 표시할 기관코드
let colOpen = false;      // 회사별 선택 목록을 펼쳤는지
const PRINT_ORGS = 4;     // 인쇄할 때 표 하나에 넣는 타사 열 수의 상한(A4 가로)
function colState(m, c) {
  const pIdxs = peerIdxOf(m, c);
  const by = fn => pIdxs.filter(i => fn(orgOf(m.cols[i + 1])));
  const sum = new Set(c.summaryPeerOrgs || []), pick = new Set(colPick);
  const sets = { sum: by(o => sum.has(o)), all: pIdxs, life: by(o => txt.orgSector(o) === 'life'), nonlife: by(o => txt.orgSector(o) === 'nonlife'), pick: by(o => pick.has(o)) };
  const many = pIdxs.length >= 3;
  let mode = many ? [colMode, 'sum', 'all'].find(k => sets[k].length) || 'all' : 'all';
  if (sets[mode].length === pIdxs.length) mode = 'all';
  const modes = ['sum', 'all', 'life', 'nonlife'].filter(k => k === 'all' || (sets[k].length && sets[k].length < pIdxs.length));
  return { pIdxs, many, mode, modes, idxs: sets[mode] };
}
function colsNote(cs) {
  return cs.idxs.length < cs.pIdxs.length ? t('cvColsNoteTpl', { n: cs.pIdxs.length, m: cs.idxs.length }) : '';
}
function colsHTML(m, cs) {
  if (!cs.many) return '<div class="cv-cols" id="cv-cols" hidden></div>';
  const names = { sum: t('cvColsSum'), all: t('peerAll'), life: t('peerLife'), nonlife: t('peerNonLife') };
  const on = new Set(cs.idxs);
  const chipBtn = i => {
    const o = orgOf(m.cols[i + 1]), isOn = on.has(i);
    return `<button type="button" class="cv-sb" data-act="cv-col-org" data-v="${esc(o)}" aria-pressed="${isOn}"${isOn && on.size === 1 ? ' disabled' : ''}>${esc(orgN(m.cols[i + 1]))}</button>`;
  };
  const grps = [['life', t('peerLifeGroup')], ['nonlife', t('peerNonLifeGroup')]]
    .map(([k, nm]) => [nm, cs.pIdxs.filter(i => txt.orgSector(orgOf(m.cols[i + 1])) === k)]).filter(x => x[1].length);
  const note = colsNote(cs);
  return `<div class="cv-cols" id="cv-cols">
    <div class="cv-seg no-print" role="group" aria-label="${esc(t('cvColsLabel'))}"><span class="cv-cols-l">${esc(t('cvColsLabel'))}</span>
      ${cs.modes.map(k => `<button type="button" class="cv-sb" data-act="cv-col-mode" data-v="${k}" aria-pressed="${cs.mode === k}">${esc(names[k])}</button>`).join('')}
      <button type="button" class="cv-sb" data-act="cv-col-open" aria-expanded="${colOpen}" aria-controls="cv-cols-list">${esc(t('cvColsPick'))}</button></div>
    <div class="cv-cols-list no-print" id="cv-cols-list"${colOpen ? '' : ' hidden'}>${grps.map(([nm, xs]) => `<div class="cv-seg" role="group" aria-label="${esc(nm)}"><span class="cv-cols-l">${esc(nm)}</span>${xs.map(chipBtn).join('')}</div>`).join('')}</div>
    <p class="cv-cols-note" aria-live="polite"${note ? '' : ' hidden'}>${esc(note)}</p>
  </div>`;
}
/* idxs: 표시할 타사 열, withVd: 비교 결과 열을 넣는지(인쇄에서 나눈 표는 마지막 표에만 넣는다) */
function tableHead(m, cs, idxs, withVd) {
  const colIdxs = [0].concat(idxs.map(i => i + 1));
  const head2 = '<span class="cv-v hd"><span class="pv">지급</span><span class="wv">면책</span><span class="rv">감액</span></span>';
  const orgThs = colIdxs.map(k => { const v = m.cols[k]; return `<th scope="col" class="cv-c k${k}" title="${esc(fullN(v))}">${esc(orgN(v))} <span class="sub">${esc(txt.shortName(kindN(v)).short)}</span>${k ? '' : ' ' + ui.tag('기준')}</th>`; }).join('');
  let vdThs = '';
  if (withVd && cs.many) vdThs = '<th scope="col" class="cv-vd cv-vd-sticky" rowspan="2">비교 결과<br><span class="sub">우체국 기준</span></th>';
  else if (withVd) vdThs = `${cs.pIdxs.map(i => { const v = m.cols[i + 1]; return `<th scope="col" class="cv-vd" rowspan="2">${esc(t('cvPeerCmpTpl', { peer: txt.josa(orgN(v), '과') }))}<br><span class="sub">우체국 기준</span></th>`; }).join('')}<th rowspan="2" class="cv-ch"><span class="sr">${esc(t('cvColSelectSr'))}</span></th>`;
  return `<thead><tr><th scope="col" rowspan="2" class="cv-n">담보</th>${orgThs}
        ${vdThs}</tr>
        <tr class="cv-h2">${colIdxs.map(k => `<th scope="col" class="cv-c k${k}">${head2}</th>`).join('')}</tr></thead>`;
}
function tableRows(c, m, cs, idxs = cs.idxs, withVd = true) {
  const pIdxs = cs.pIdxs;
  const colIdxs = [0].concat(idxs.map(i => i + 1));
  const colSpan = 1 + colIdxs.length + (!withVd ? 0 : cs.many ? 1 : pIdxs.length + 1);
  let rows = m.rows;
  if (fGroup) rows = rows.filter(r => r.major === fGroup);
  if (diffOnly) rows = rows.filter(r => pIdxs.some(i => { const v = verdFor(r, m, i, pIdxs); return v && v.kind !== 'same'; }));
  let html = '', last = '';
  const cnt = {};
  rows.forEach(r => { cnt[r.major] = (cnt[r.major] || 0) + 1; });
  const vdTds = r => {
    if (!withVd) return '';
    if (cs.many) return `<td class="cv-vd cv-vd-sticky">${stickyVerdictCellHTML(r, m, pIdxs)}${ui.RCHEV}</td>`;
    return `${pIdxs.map(i => { const v = verdFor(r, m, i, pIdxs); return `<td data-l="${esc(t('cvPeerCmpTpl', { peer: txt.josa(orgN(m.cols[i + 1]), '과') }))}" class="cv-vd${v && v.kind === 'better' ? ' vl-better' : v && v.kind === 'worse' ? ' vl-worse' : ''}">${chip(v)}</td>`; }).join('')}
        <td class="cv-ch" aria-hidden="true">${ui.IC.chevR}</td>`;
  };
  rows.forEach(r => {
    if (r.major !== last) {
      last = r.major;
      html += `<tr class="cv-gh no-copy"><th colspan="${colSpan}" scope="colgroup"><span class="cv-gh-pin"><span class="cv-ghn">${esc(r.major)}</span> <span class="num">${cnt[r.major]}</span>${esc(t('cvRowUnit'))}</span></th></tr>`;
    }
    html += `<tr class="pick" data-pick="s:${esc(r.sid)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
        <td class="cv-n"><span class="nm">${esc(stdN(r.sid))}</span><span class="sub">${esc(r.type)}</span></td>
        ${colIdxs.map(k => compCell(r, k, m.cols[k], m, pIdxs)).join('')}
        ${vdTds(r)}</tr>`;
  });
  return { html, n: rows.length, total: m.rows.length };
}
function twHint(tw) {
  const tbl = tw && tw.querySelector('#cover-tbl');
  const many = !!(tbl && tbl.classList.contains('is-many-orgs'));
  const k0 = tbl && tbl.querySelector('thead th.k0');
  if (many && k0 && getComputedStyle(k0).position === 'sticky') return t('cvTwHintPin');
  return innerWidth <= 640 || !many
    ? '담보 열은 고정되고, 회사 및 비교 결과 열을 좌우로 스크롤해 확인합니다.'
    : '담보와 비교 결과 열은 고정되고, 가운데 회사 열을 좌우로 스크롤해 확인합니다.';
}
function tableHTML(c) {
  const m = model(c.baseId);
  const B = CV && CV.b[c.baseId];
  if (!m || !B) return `<section class="panel"><p class="placeholder">${esc(t('cvNoDataTable'))}</p></section>`;
  const cs = colState(m, c);
  const peerN = cs.pIdxs.length;
  const totCells = m.rows.length * peerN;
  const groups = [...new Set(m.rows.map(r => r.major))];
  const tr = tableRows(c, m, cs);
  const { order, byName } = sumVerdictSummary(B, c);
  const chipNames = order.filter(nm => nm !== BOTH_NONE_TEXT);
  const sumChipsHTML = chipNames.map(nm => `${ui.verdict(chipKindByName(nm), nm)} <b class="num" data-sum-name="${esc(nm)}">${byName[nm] || 0}</b>`).join(' ');
  const scrollBarHTML = `<div class="cv-tw-bar no-print" id="cv-tw-bar" hidden>
    <span class="cv-tw-hint" id="cv-tw-hint"></span>
    <span class="cv-tw-btns">
      <button type="button" class="btn sm ghost" id="cv-scroll-l" data-act="cv-scroll-l" disabled>${ui.IC.chevL}<span>이전 회사 열</span></button>
      <button type="button" class="btn sm ghost" id="cv-scroll-r" data-act="cv-scroll-r"><span>다음 회사 열</span>${ui.IC.chevR}</button>
    </span>
  </div>`;
  return `${tableBand(c, m, byName, peerN)}<section class="panel tbl-wrap cv-tb" id="cover-table" aria-labelledby="cover-table-h">
    <div class="panel-h"><div><span class="k">${ui.scope('base')} 표준담보마다 대표 급부끼리, 우체국 기준</span><h2 id="cover-table-h">담보 비교표</h2></div>
      <div class="r"><span class="live">${ui.btn(t('cvCopyTableBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="cv-copy-table"' })}${ui.btn('인쇄', { sm: true, ghost: true, icon: 'print', attrs: 'data-print="cover-table" data-title="담보 비교표"' })}</span></div></div>
    <div class="cv-tools">
      <div class="cv-seg" role="group" aria-label="${esc(t('cvMajorFltAria'))}">
        <button type="button" class="cv-sb" data-act="cv-group" data-v="" aria-pressed="${!fGroup}">전체</button>
        ${groups.map(g => `<button type="button" class="cv-sb" data-act="cv-group" data-v="${esc(g)}" aria-pressed="${fGroup === g}">${esc(g)}</button>`).join('')}
      </div>
      <button type="button" class="sw" role="switch" aria-checked="${diffOnly}" data-act="cv-diff"><i></i>${esc(t('cvDiffOnlyBtn'))}</button>
      <span class="cv-cnt" aria-live="polite">${esc(tr.n === tr.total ? t('cvRowCntAllTpl', { total: tr.total }) : t('cvRowCntPartTpl', { total: tr.total, n: tr.n }))}</span>
    </div>
    <div class="cv-sum">${esc(t('cvSumCellsTpl', { tot: totCells, rows: m.rows.length, peers: peerN }))}: ${sumChipsHTML} <span class="note">나머지 <b class="num" data-sum-name="${esc(BOTH_NONE_TEXT)}">${byName[BOTH_NONE_TEXT] || 0}</b>${esc(t('cvSumRestSuffixTpl', { bothNone: App.label(BOTH_NONE_TEXT) }))}</span></div>
    ${colsHTML(m, cs)}
    ${scrollBarHTML}
    <div class="cv-tbox" id="cover-tbox"><div class="cv-tw" id="cover-tw"><table class="tbl cv-t ${cs.many ? 'is-many-orgs' : 'is-compact-orgs'}" id="cover-tbl">
      ${tableHead(m, cs, cs.idxs, true)}
      <tbody>${tr.html}</tbody></table></div></div>
    <div class="panel-f">${esc(t('cvTblFoot'))}</div>
  </section>`;
}
/* 회사 열 선택을 바꿨을 때: 표와 선택 버튼만 다시 그린다(창의 세로 스크롤 위치는 그대로) */
function refreshCols(body, c, focusSel) {
  const m = model(c.baseId), tbl = body.querySelector('#cover-tbl'), box = body.querySelector('#cv-cols');
  if (!m || !tbl || !box) return;
  const cs = colState(m, c);
  const top = body.scrollTop;
  box.outerHTML = colsHTML(m, cs);
  tbl.innerHTML = `${tableHead(m, cs, cs.idxs, true)}<tbody>${tableRows(c, m, cs).html}</tbody>`;
  const key = App.state.sel.cover;
  tbl.querySelectorAll('[data-pick]').forEach(el => el.classList.toggle('is-sel', el.dataset.pick === key));
  const tw = body.querySelector('#cover-tw');
  if (tw) { tw._go = null; tw.scrollLeft = 0; }
  syncCoverTwScroll(body);
  buildCoverHead(body);
  body.scrollTop = top;
  const f = focusSel && body.querySelector(focusSel);
  if (f) f.focus({ preventScroll: true });
}
/* 표 수는 xs.length / max 를 올림한 수로 두고, 표마다 열 수의 차이가 1 이하가 되게 앞에서부터 나눈다(9개는 3, 3, 3. 10개는 4, 3, 3) */
function splitEven(xs, max) {
  const k = Math.max(1, Math.ceil(xs.length / max)), q = Math.floor(xs.length / k), r = xs.length % k;
  return Array.from({ length: k }, (_, i) => xs.slice(i * q + Math.min(i, r), (i + 1) * q + Math.min(i + 1, r)));
}
/* 담보 비교표 인쇄: 표시한 회사 열을 PRINT_ORGS 개 이하로 고르게 나눠 표를 반복한다. 담보 열과 우체국 열은 표마다, 비교 결과 열은 마지막 표에 넣는다 */
function printClone(node, el) {
  if (!el || el.id !== 'cover-table') return node;
  const c = App.ctx(), m = model(c.baseId), box = node.querySelector('.cv-tbox');
  if (!m || !box) return node;
  const cs = colState(m, c);
  const parts = splitEven(cs.idxs, PRINT_ORGS);
  box.innerHTML = parts.map((p, i) => {
    const isLast = i === parts.length - 1;
    const h = parts.length > 1 ? `<p class="cv-pt-h">${esc(t('cvColsPrintTpl', { i: i + 1, k: parts.length, names: p.map(x => orgN(m.cols[x + 1])).join(', ') }))}</p>` : '';
    return `<div class="cv-pt">${h}<table class="tbl cv-t ${cs.many ? 'is-many-orgs' : 'is-compact-orgs'}">${tableHead(m, cs, p, isLast)}<tbody>${tableRows(c, m, cs, p, isLast).html}</tbody></table></div>`;
  }).join('');
  return node;
}
/* "이전 회사 열", "다음 회사 열" 버튼: 고정 열의 오른쪽 끝에 열 경계를 맞춰, 지금 잘림 없이 보이는 열 수만큼(1열 이상) 넘긴다.
   고정하지 않는 화면에서는 우체국 열도 넘기는 열에 들어간다. dir: 1 은 다음, -1 은 이전 */
function scrollCoverCols(tw, dir) {
  const tbl = tw.querySelector('#cover-tbl');
  if (!tbl || !tbl.tHead) return;
  const smooth = App.motionOn(), now = performance.now();
  // 부드러운 이동이 끝나기 전에 다시 클릭하면 이동 중인 위치가 아니라 앞서 정한 위치에서 이어 계산한다
  const cur = tw._go && now - tw._go.at < 600 ? tw._go.x : tw.scrollLeft;
  const maxL = Math.max(0, tw.scrollWidth - tw.clientWidth);
  const x0 = tw.getBoundingClientRect().left - tw.scrollLeft;
  let lo = 0, hi = tw.clientWidth;
  const cols = [];
  [...tbl.tHead.rows[0].cells].forEach(th => {
    const r = th.getBoundingClientRect(), st = getComputedStyle(th);
    if (st.position !== 'sticky') cols.push({ l: r.left - x0, r: r.right - x0 });
    else if (th.classList.contains('cv-vd')) hi -= r.width;
    else lo = Math.max(lo, (parseFloat(st.left) || 0) + r.width);
  });
  if (!cols.length) return;
  const at = i => (i <= 0 ? 0 : i >= cols.length ? maxL : Math.min(maxL, cols[i].l - lo));   // i 번째 열을 고정 열 바로 오른쪽에 두는 위치
  let first = cols.findIndex(c => c.l - cur >= lo - 2);
  if (first < 0) first = cols.length;
  let n = 0;
  while (first + n < cols.length && cols[first + n].r - cur <= hi + 2) n++;
  n = Math.max(1, n);
  let to = first + n;
  if (dir < 0) {                                  // 바로 앞의 열까지 빠짐없이 보이는 만큼만 되돌린다
    to = first - 1;
    while (to > 0 && first - to < n && cols[first - 1].r - cols[to - 1].l <= hi - lo + 2) to--;
  }
  const x = dir > 0 && maxL - at(to) < 8 ? maxL : at(to);   // 다음으로 넘겨 끝까지 몇 px 만 남으면 끝으로 맞춘다
  tw._go = smooth ? { x, at: now } : null;
  tw.scrollTo({ left: x, behavior: smooth ? 'smooth' : 'auto' });
}
function syncCoverTwScroll(root) {
  const scope = root || document;
  const jw = scope.querySelector('.cvj-w');
  if (jw) {
    const jOver = jw.scrollWidth - jw.clientWidth > 1;
    jw.classList.toggle('is-scroll-x', jOver);
    jw.classList.toggle('has-more-l', jOver && jw.scrollLeft > 2);
    if (!jw._bound) {
      jw._bound = true;
      jw.addEventListener('scroll', () => jw.classList.toggle('has-more-l', jw.scrollLeft > 2), { passive: true });
    }
  }
  const tw = scope.querySelector('#cover-tw');
  const bar = scope.querySelector('#cv-tw-bar');
  if (!tw) return;
  const maxL = Math.max(0, tw.scrollWidth - tw.clientWidth);
  const hasOver = maxL > 2;
  const moreL = hasOver && tw.scrollLeft > 2;
  const moreR = hasOver && tw.scrollLeft < maxL - 2;
  tw.classList.toggle('has-more-l', moreL);
  tw.classList.toggle('has-more-r', moreR);
  if (bar) {
    bar.hidden = !hasOver;
    const hint = bar.querySelector('#cv-tw-hint');
    if (hint) hint.textContent = twHint(tw);
    const btnL = bar.querySelector('#cv-scroll-l');
    const btnR = bar.querySelector('#cv-scroll-r');
    if (btnL) btnL.disabled = !moreL;
    if (btnR) btnR.disabled = !moreR;
  }
  syncCoverHeadScroll(root || document);
}
/* 머리 행 고정. .cv-tw 는 가로 스크롤 영역이라 thead 에 sticky 를 걸어도 상세 창(.dm-body) 스크롤에 붙지 않는다.
   그래서 머리 행을 복제한 .cv-hd 를 .cv-tbox 안에서 sticky 로 붙이고, 열 너비와 가로 스크롤 위치를 본 표에 맞춘다.
   복제본은 aria-hidden, no-print 이며 본 표(읽기 순서, 인쇄, 복사)는 그대로다. */
function buildCoverHead(root) {
  const scope = root || document;
  const tw = scope.querySelector('#cover-tw');
  const tbl = tw && tw.querySelector('#cover-tbl');
  const box = tw && tw.parentElement;
  const thead = tbl && tbl.tHead;
  if (!thead || !box || !thead.rows.length) return;
  let hd = box.querySelector('#cover-hd');
  if (!hd) {
    hd = document.createElement('div');
    hd.id = 'cover-hd';
    hd.className = 'cv-hd no-print';
    hd.setAttribute('aria-hidden', 'true');
    box.insertBefore(hd, tw);
  }
  const tblW = tbl.offsetWidth;
  const h = thead.offsetHeight;
  if (!tblW || !h || !tw.clientWidth) {
    const tries = (tw._hdTries || 0) + 1;
    if (tries <= 12) {
      tw._hdTries = tries;
      cancelAnimationFrame(tw._hdRaf || 0);
      tw._hdRaf = requestAnimationFrame(() => {
        if (!tw.isConnected) return;
        syncCoverTwScroll(scope);
        buildCoverHead(scope);
      });
    }
    return;
  }
  tw._hdTries = 0;
  const rect = tbl.getBoundingClientRect();
  const k = tblW && rect.width ? rect.width / tblW : 1;
  // 우체국 열을 담보 열 바로 오른쪽에 고정하기 위한 담보 열의 실제 폭(tab4.css 의 .cv-c.k0)
  box.style.setProperty('--cv-n-w', Math.floor(thead.rows[0].cells[0].getBoundingClientRect().width / k) + 'px');
  const widths = [...thead.rows[0].cells].map(c => (c.getBoundingClientRect().width / k).toFixed(2));
  const ct = tbl.cloneNode(false);
  ct.removeAttribute('id');
  ct.classList.add('no-copy');
  ct.style.width = tblW + 'px';
  ct.innerHTML = '<colgroup>' + widths.map(w => `<col style="width:${w}px">`).join('') + '</colgroup>';
  ct.appendChild(thead.cloneNode(true));
  hd.replaceChildren(ct);
  hd.style.height = h + 'px';
  hd.style.marginBottom = -h + 'px';
  hd.style.marginLeft = tw.offsetLeft + 'px';
  hd.style.width = tw.clientWidth + 'px';
  syncCoverHeadScroll(scope);
}
function syncCoverHeadScroll(scope) {
  const tw = scope.querySelector('#cover-tw');
  const hd = scope.querySelector('#cover-hd');
  const bar = scope.querySelector('#cv-tw-bar');
  if (!tw || !hd) return;
  hd.scrollLeft = tw.scrollLeft;
  hd.classList.toggle('has-more-l', tw.classList.contains('has-more-l'));
  hd.classList.toggle('has-more-r', tw.classList.contains('has-more-r'));
  const box = hd.parentElement;
  if (box) box.style.setProperty('--cv-bar-h', (bar && !bar.hidden ? bar.offsetHeight : 0) + 'px');
}
function bindCoverTw(root) {
  const tw = root && root.querySelector('#cover-tw');
  if (!tw) return;
  if (!tw._bound) {
    tw._bound = true;
    tw.addEventListener('scroll', () => syncCoverTwScroll(root), { passive: true });
    if (typeof ResizeObserver === 'function') {
      let raf = 0;
      const ro = new ResizeObserver(() => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => { buildCoverHead(root); syncCoverTwScroll(root); }); });
      ro.observe(tw);
      const tbl = tw.querySelector('#cover-tbl');
      if (tbl) ro.observe(tbl);
    }
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => {
        if (!tw.isConnected) return;
        buildCoverHead(root);
        syncCoverTwScroll(root);
      });
    }
  }
  syncCoverTwScroll(root);
  buildCoverHead(root);
  requestAnimationFrame(() => {
    if (!tw.isConnected) return;
    syncCoverTwScroll(root);
    buildCoverHead(root);
  });
}
function refreshTable(body, c) {
  const tb = body.querySelector('#cover-tbl tbody');
  if (!tb) return;
  const m = model(c.baseId);
  const tr = tableRows(c, m, colState(m, c));
  tb.innerHTML = tr.html;
  body.querySelectorAll('[data-act="cv-group"]').forEach(b => b.setAttribute('aria-pressed', String((b.dataset.v || null) === fGroup)));
  const sw = body.querySelector('[data-act="cv-diff"]'); if (sw) sw.setAttribute('aria-checked', String(diffOnly));
  const cn = body.querySelector('.cv-cnt'); if (cn) cn.textContent = tr.n === tr.total ? t('cvRowCntAllTpl', { total: tr.total }) : t('cvRowCntPartTpl', { total: tr.total, n: tr.n });
  const key = App.state.sel.cover;
  tb.querySelectorAll('[data-pick]').forEach(el => el.classList.toggle('is-sel', el.dataset.pick === key));
  body.querySelectorAll('.dm-tbl-x, .gt-scroll, .cv-tw, .cv-pd-t').forEach(el => {
    el.scrollLeft = 0;
    el.scrollTop = 0;
  });
  body.scrollLeft = 0;
  const secEl = body.querySelector('#cover-table');
  if (secEl) {
    const bRect = body.getBoundingClientRect();
    const sRect = secEl.getBoundingClientRect();
    body.scrollTop = Math.max(0, body.scrollTop + (sRect.top - bRect.top) - 6);
  } else {
    body.scrollTop = 0;
  }
  buildCoverHead(body);
  syncCoverTwScroll(body);
  if (typeof window.__syncModalTables === 'function') window.__syncModalTables(body);
}

function copyJourney() {
  const c = App.ctx();
  const { j, cols } = journeyData(c);
  const stepsJ = j['열'] || STEPS;
  const blankSteps = stepsJ.map(() => '');
  const rows = [];
  j['행'].forEach(g => cols.forEach(x => rows.push([g, x['이름'], ...stepsJ.map(s => (x['칸'][g] || {})[s] || 0), stepsJ.reduce((a, s) => a + ((x['칸'][g] || {})[s] || 0), 0)])));
  cols.forEach(x => rows.push([t('cvJourneyTypeSum'), x['이름'], ...stepsJ.map(s => x['합계'][s] || 0), x['전체'] - (x['기타'] || 0)]));
  cols.forEach(x => rows.push([t('cvJourneyEtcRow'), x['이름'], ...blankSteps, x['기타'] || 0]));
  App.copyRows(['보장 대분류', '종형', ...stepsJ, '합계'], rows, { title: t('cvCopyJourneyTitle') });
}
function copyCaution() {
  const c = App.ctx();
  const rows = scopedCaution(c).map(x => [x['종류'], x['담보'], (x['상대종형ID'] || []).map(fullN).join(', '), App.label('우열을 매기지 않음'), x['문장'],
    (x['근거'] || []).map(g => `${orgN(g['종형ID'])} ${txt.pageText(g['문서'], g['쪽'])}${g['구분'] ? `(${g['구분']})` : ''}`).join('; ')]);
  App.copyRows(['종류', '담보', t('cvCopyCauColPeer'), '비교 결과', '문장', '근거'], rows, { title: t('cvCautionListTitle') });
}
function copyTable() {
  const c = App.ctx();
  const m = model(c.baseId);
  const pIdxs = peerIdxOf(m, c);
  const colIdxs = [0].concat(pIdxs.map(i => i + 1));
  let rows = m.rows;
  if (fGroup) rows = rows.filter(r => r.major === fGroup);
  if (diffOnly) rows = rows.filter(r => pIdxs.some(i => { const v = verdFor(r, m, i, pIdxs); return v && v.kind !== 'same'; }));
  const head = ['보장 대분류', '담보', '급부유형'];
  colIdxs.forEach(k => { const v = m.cols[k]; head.push(`${orgN(v)} 지급`, `${orgN(v)} 면책`, `${orgN(v)} 감액`); });
  pIdxs.forEach(i => { const v = m.cols[i + 1]; head.push(t('cvCopyCmpColTpl', { peer: txt.josa(orgN(v), '과') })); });
  head.push(t('cvCopyWhyCol'));
  App.copyRows(head, rows.map(r => {
    const out = [r.major, stdN(r.sid), r.type];
    colIdxs.forEach(k => {
      const c2 = r.cells[k], b = repOf(c2);
      if (b) out.push(payText(b, c2, r.sid), waitText(b.wait), `${redShort(b.red, b, r.sid)}${cellRedParen(r, k, m, pIdxs)}`);
      else out.push(pendText(r, k) || (c2 && c2.c ? `없음(${c2.c[0]})` : '없음'), '', '');
    });
    pIdxs.forEach(i => out.push(chipText(verdFor(r, m, i, pIdxs))));
    out.push(pIdxs.map(i => { const v = verdFor(r, m, i, pIdxs), w = chipWhy(v); return w ? `${orgN(m.cols[i + 1])}: ${w}` : ''; }).filter(Boolean).join(' / '));
    return out;
  }), { title: `담보 비교표${fGroup ? ` (${fGroup})` : ''}${diffOnly ? t('cvCopyDiffSuffix') : ''}` });
}

document.addEventListener('click', e => {
  const pBtn = e.target.closest && e.target.closest('[data-print="cover-journey"]');
  if (!pBtn) return;
  const target = document.getElementById('cover-journey');
  if (!target) return;
  const closed = Array.from(target.querySelectorAll('details.cvj-zero-det:not([open])'));
  if (!closed.length) return;
  closed.forEach(d => { d.open = true; });
  setTimeout(() => closed.forEach(d => { d.open = false; }), 0);
}, true);

function concl(c) {
  const bRa = ((c.base && c.base['브리핑']) || []).find(x => x['줄'] === '라');
  if (c.peerScope === 'all' && bRa) return `<p class="concl">${esc(bRa['문장'])}</p>`;
  const pSet = new Set(c.activePeerOrgs || []);
  const sp = (c.peerScope === 'all' ? scopedPairs(c.baseId, null) : scopedPairs(c.baseId, pSet)) || { total: 0, wait: 0, cmp: 0 };
  const j = journeyData(c).cols[0];
  const cau = scopedCaution(c);
  return `<p class="concl">${esc(t('cvConclTpl', { total: sp.total, cmp: sp.cmp, wait: sp.wait, kind: kindN(c.baseId), all: j['전체'], steps: STEPS.map(s => `${s} ${j['합계'][s] || 0}`).join(', '), cau: cau.length }))}</p>`;
}
function refNote(c) {
  const parts = [];
  if (!c.isRef) parts.push(t('cvRefCondTpl', { cond: App.condSegOnly() }));
  if (c.st.renewal && !c.line) parts.push(t('cvRefRenewal'));
  return parts.length ? `<p class="cv-ref">${esc(parts.join(' '))}</p>` : '';
}

function amtTableModalHTML(c) {
  const m = model(c.baseId);
  const B = CV && CV.b[c.baseId];
  const amtMap = B && B['가입금액기준보장'];
  if (!m || !amtMap) return '';
  const rows = m.rows.filter(r => !!amtMap[r.sid]);
  if (!rows.length) return '';
  const amtMeta = (CV && CV['가입금액기준보장글']) || {};
  const amtCells = (CV && CV['가입금액기준보장칸']) || [];
  const fmtMap = amtMeta['형식'] || {};
  const pIdxs = peerIdxOf(m, c);
  const colIdxs = [{ k: 0, pIdx: -1 }].concat(pIdxs.map(i => ({ k: i + 1, pIdx: i })));
  const selKey = App.state.sel.cover;

  const theadHTML = `<thead><tr>
    <th scope="col" class="cv-n">${esc(t('cvAmtColStd'))}</th>
    ${colIdxs.map(col => {
      const v = m.cols[col.k];
      return `<th scope="col" class="cv-c k${col.k}" title="${esc(fullN(v))}">${esc(orgN(v))} <span class="sub">${esc(txt.shortName(kindN(v)).short)}</span>${col.k ? '' : ' ' + ui.tag('기준')}</th>`;
    }).join('')}
  </tr></thead>`;

  const tbodyHTML = rows.map(r => {
    const amtRec = amtMap[r.sid];
    const isDaily = !!amtRec['일당'];
    const pickVal = `s:${r.sid}`;
    const isSel = selKey === pickVal;
    const cellsHTML = colIdxs.map(col => {
      const cIdx = amtRec['칸'][col.k];
      if (cIdx == null) return '<td class="cv-c cv-na">-</td>';
      const cell = amtCells[cIdx];
      if (!cell || !cell['계산']) {
        return `<td class="cv-c"><span class="note">${esc(t('cvAmtSkipTpl', { why: ((cell && cell['사유']) || []).join(', ') }))}</span></td>`;
      }
      const fmtDesc = (cell['형식'] && fmtMap[cell['형식']]) || '';
      const ttlAttr = fmtDesc ? ` title="${esc(fmtDesc)}"` : '';
      let mainPart = '';
      if (isDaily) {
        mainPart = amtDailyCellHTML(cell, fmtDesc);
      } else {
        const fullTag = cell['곧지급액'] ? ' ' + ui.tag(t('cvAmtFullTag'), fmtDesc, 'cv-amt-nt') : '';
        mainPart = `<div><b class="num">${esc(won(cell['지급액']) || '-')}</b>${fullTag}</div>`;
      }
      let cmpPart = '';
      if (col.k > 0) {
        const cmp = amtRec['비교'] && amtRec['비교'][col.pIdx];
        if (cmp) {
          cmpPart = cmp['방향'] != null
            ? `<div class="cv-amt-mcmp">${ui.tag(t('cvAmtDirTpl', { x: N4(cmp['배수']), dir: cmp['방향'] }), '', 'cv-amt-nt')}</div>`
            : `<div class="note cv-amt-mcmp">${esc(t('cvAmtNoDirTpl', { why: cmp['사유'] || '' }))}</div>`;
        }
      }
      return `<td class="cv-c"${ttlAttr}>${mainPart}${cmpPart}</td>`;
    }).join('');
    return `<tr class="pick${isSel ? ' is-sel' : ''}" data-pick="${esc(pickVal)}" tabindex="0" aria-label="${esc(`${stdN(r.sid)}. 근거 보기`)}">
      <td class="cv-n"><span class="nm">${esc(stdN(r.sid))}${isDaily ? ' ' + ui.tag(t('cvAmtDailyMark'), '', 'cv-amt-nt') : ''}</span><span class="sub">${esc(r.type)}</span></td>
      ${cellsHTML}
    </tr>`;
  }).join('');

  const eqLine = amtMeta['식'] ? `<div class="cv-sum cv-amt-eq">${esc(amtMeta['식'])}</div>` : '';
  const descFoot = amtMeta['설명'] ? `<div class="panel-f">${esc(amtMeta['설명'])}</div>` : '';

  return `<div class="dm-sec"><section class="panel tbl-wrap cv-tb cv-amt-tb" id="cover-amt-table" aria-labelledby="cover-amt-table-h">
    <div class="panel-h">
      <div><span class="k">${ui.scope('base')}</span><h2 id="cover-amt-table-h">${esc(t('cvAmtTableHead'))}</h2></div>
      <div class="r"><span class="cv-cnt">${esc(t('cvRowCntAllTpl', { total: rows.length }))}</span></div>
    </div>
    ${eqLine}
    <div class="dm-tbl-x"><table class="tbl cv-amt-mtbl" id="cover-amt-tbl">${theadHTML}<tbody>${tbodyHTML}</tbody></table></div>
    ${descFoot}
  </section></div>`;
}

function renderFullTablesModal(c) {
  const html = `<div id="view-cover-modal" class="cv-modal-root">
    ${concl(c)}${refNote(c)}
    <div class="dm-sec">${journeyHTML(c)}</div>
    <div class="dm-sec">${midBand(c)}<div class="cv-mid">${cautionHTML(c)}${pendingHTML(c)}</div></div>
    <div class="dm-sec">${tableHTML(c)}</div>
    ${amtTableModalHTML(c)}
  </div>`;
  return {
    kicker: App.TAB_NAME.cover,
    title: t('cvModalTitle'),
    badges: [ui.scope('base'), ui.fullScopeTag()].filter(Boolean),
    actions: ui.btn('비교표 복사', { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="cv-copy-table"' }),
    html,
    after(body) {
      bindCoverTw(body);
      if (typeof window.__syncModalTables === 'function') window.__syncModalTables(body);
    },
  };
}

function conclusion(c) {
  if (c.peerScope !== 'all') {
    const pSet = new Set(c.activePeerOrgs || []);
    const sp = scopedPairs(c.baseId, pSet) || { total: 0, wait: 0, cmp: 0 };
    const j = journeyData(c).cols[0];
    const cau = scopedCaution(c);
    return {
      text: t('cvConclScopedTpl', { total: sp.total, cmp: sp.cmp, wait: sp.wait, kind: kindN(c.baseId), all: j['전체'], cau: cau.length }),
      flag: '',
      scoped: true,
    };
  }
  const bRa = ((c.base && c.base['브리핑']) || []).find(x => x['줄'] === '라');
  if (bRa) {
    let raw = String(bRa['문장'] || '');
    const bRow = (S['기준종형'] || []).find(b => b['종형ID'] === c.baseId);
    const note = bRow && bRow['범위안내'];
    if (note && raw.startsWith(note + ' ')) raw = raw.slice(note.length + 1);
    else if (note && raw === note) raw = '';
    return { text: App.firstSentence(raw), flag: '' };
  }
  return { text: '', flag: '' };
}

function actions() {
  return [
    ui.btn(App.t('actModeTable'), { sm: true, ghost: true, icon: 'table', attrs: 'id="cv-btn-tbl" data-cv-modal="1"' }),
    ui.btn('비교표 복사', { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="cv-copy-table"' }),
  ].join('');
}

document.addEventListener('click', e => {
  const mb = e.target.closest && e.target.closest('[data-cv-modal]');
  if (mb) {
    e.stopPropagation();
    App.openModal({ trigger: mb, render: renderFullTablesModal });
    return;
  }
  const flt = e.target.closest && e.target.closest('[data-cv-flt]');
  if (flt) {
    e.stopPropagation();
    const k = flt.dataset.cvFlt;
    if (activeFilters.has(k)) activeFilters.delete(k);
    else activeFilters.add(k);
    if (App.state.tab === 'cover') {
      const stageEl = document.getElementById('cv-pillar-stage');
      if (stageEl) applyCoverFiltersInPlace(stageEl);
      else if (lastStageHost) renderStage(lastStageHost, App.ctx());
    }
    return;
  }
  const pgBtn = e.target.closest && e.target.closest('[data-cv-page]');
  if (pgBtn) {
    e.stopPropagation();
    if (pgBtn.disabled) return;
    const c = App.ctx();
    const curStep = curStepByBase[c.baseId] || STEPS[0];
    switchCoverStep(curStep, { page: +pgBtn.dataset.cvPage, animate: true });
    return;
  }
  const stBtn = e.target.closest && e.target.closest('[data-cv-step]');
  if (stBtn) {
    e.stopPropagation();
    const nextStep = stBtn.dataset.cvStep;
    const c = App.ctx();
    if (curStepByBase[c.baseId] !== nextStep) {
      switchCoverStep(nextStep, { page: 0, animate: true });
    }
    return;
  }
  const a = e.target.closest && e.target.closest('[data-act]');
  if (a) {
    const act = a.dataset.act;
    const dmBody = document.getElementById('dm-body');
    if ((act === 'cv-scroll-l' || act === 'cv-scroll-r') && dmBody) {
      e.stopPropagation();
      const tw = dmBody.querySelector('#cover-tw');
      if (tw) scrollCoverCols(tw, act === 'cv-scroll-l' ? -1 : 1);
      return;
    }
    if (act === 'cv-mob-nav') {
      e.stopPropagation();
      if (a.disabled || !a.dataset.sid) return;
      const targetSid = a.dataset.sid;
      ensureSidInView(targetSid, App.ctx());
      App.select('s:' + targetSid, { reveal: false });
      const evBody = document.getElementById('ev-body');
      if (evBody) evBody.scrollTop = 0;
      return;
    }
    if (act === 'cv-group' && dmBody) { e.stopPropagation(); fGroup = a.dataset.v || null; refreshTable(dmBody, App.ctx()); return; }
    if (act === 'cv-diff' && dmBody) { e.stopPropagation(); diffOnly = !diffOnly; refreshTable(dmBody, App.ctx()); return; }
    if (act === 'cv-col-mode' && dmBody) { e.stopPropagation(); colMode = a.dataset.v; refreshCols(dmBody, App.ctx(), `[data-act="cv-col-mode"][data-v="${colMode}"]`); return; }
    if (act === 'cv-col-open' && dmBody) {
      e.stopPropagation();
      colOpen = !colOpen;
      a.setAttribute('aria-expanded', String(colOpen));
      const list = dmBody.querySelector('#cv-cols-list');
      if (list) list.hidden = !colOpen;
      return;
    }
    if (act === 'cv-col-org' && dmBody) {
      e.stopPropagation();
      const c = App.ctx(), m = model(c.baseId), code = a.dataset.v;
      if (!m) return;
      const cs = colState(m, c), cur = cs.idxs.map(i => orgOf(m.cols[i + 1]));
      const next = cur.includes(code) ? cur.filter(o => o !== code) : cur.concat([code]);
      // 선택할 수 있는 회사를 모두 켜면 "전체"와 같은 상태로 둔다(비교 타사 범위를 넓혀도 전체 열을 표시)
      if (next.length) { colMode = next.length === cs.pIdxs.length ? 'all' : 'pick'; colPick = next; }
      refreshCols(dmBody, c, `[data-act="cv-col-org"][data-v="${code}"]`);
      return;
    }
    if (act === 'cv-copy-journey') { e.stopPropagation(); copyJourney(); return; }
    if (act === 'cv-copy-caution') { e.stopPropagation(); copyCaution(); return; }
    if (act === 'cv-copy-table') { e.stopPropagation(); copyTable(); return; }
    if (act === 'cv-goto') {
      e.stopPropagation();
      const sid = a.dataset.sid;
      App.closeModal(false, true);
      if (App.state.tab !== 'cover') App.go('cover');
      setTimeout(() => {
        ensureSidInView(sid, App.ctx());
        App.select('s:' + sid, { focus: true });
      }, 30);
    }
  }
});

document.addEventListener('keydown', e => {
  if (App.state.tab !== 'cover') return;
  const slot = e.target.closest && e.target.closest('#cv-zoom-box .cvp-slot[data-sid]');
  if (!slot || !['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(e.key)) return;
  const zoomBox = document.getElementById('cv-zoom-box');
  if (!zoomBox) return;
  const slots = Array.from(zoomBox.querySelectorAll('.cvp-slot[data-sid]'));
  const idx = slots.indexOf(slot);
  if (idx < 0) return;
  e.preventDefault();
  if (e.key === 'Home') {
    slots.forEach((s, k) => { s.tabIndex = k === 0 ? 0 : -1; });
    slots[0].focus();
    return;
  }
  if (e.key === 'End') {
    const last = slots.length - 1;
    slots.forEach((s, k) => { s.tabIndex = k === last ? 0 : -1; });
    slots[last].focus();
    return;
  }
  const dir = e.key === 'ArrowRight' ? 1 : -1;
  const nextIdx = idx + dir;
  if (nextIdx >= 0 && nextIdx < slots.length) {
    slots.forEach((s, k) => { s.tabIndex = k === nextIdx ? 0 : -1; });
    slots[nextIdx].focus();
    return;
  }
  // 단계 안의 쪽 끝이나 단계 끝에 닿으면 다음/앞 쪽 또는 옆 단계로 이동
  const c = App.ctx();
  const m = model(c.baseId);
  if (!m) return;
  const curStep = curStepByBase[c.baseId] || STEPS[0];
  const stageEl = document.getElementById('cv-pillar-stage');
  const stRows = m.rows.filter(r => r.type === curStep);
  const lay = measureZoomLayout(stageEl, stRows, domainOrderOf(c));
  const curPage = curPageByStep[c.baseId + '|' + curStep] || 0;
  if (dir > 0 && curPage < lay.pages.length - 1) {
    switchCoverStep(curStep, { page: curPage + 1, animate: true, focusEdge: 'first' });
    return;
  }
  if (dir < 0 && curPage > 0) {
    switchCoverStep(curStep, { page: curPage - 1, animate: true, focusEdge: 'last' });
    return;
  }
  const nonEmptySteps = STEPS.filter(stNm => m.rows.some(r => r.type === stNm));
  const sPos = nonEmptySteps.indexOf(curStep);
  if (sPos < 0 || nonEmptySteps.length < 2) return;
  const nextStep = nonEmptySteps[(sPos + dir + nonEmptySteps.length) % nonEmptySteps.length];
  let targetPage = 0;
  if (dir < 0) {
    const prevRows = m.rows.filter(r => r.type === nextStep);
    const prevLay = measureZoomLayout(stageEl, prevRows, domainOrderOf(c));
    targetPage = Math.max(0, prevLay.pages.length - 1);
  }
  switchCoverStep(nextStep, { page: targetPage, animate: true, focusEdge: dir > 0 ? 'first' : 'last' });
});

function pick(key, c) {
  if (key.startsWith('s:')) {
    const sid = key.slice(2);
    const sig = `${c.baseId}|${key}`;
    if (sig !== lastSyncedSelKey) {
      lastSyncedSelKey = sig;
      ensureSidInView(sid, c);
    }
    return rowEvidence(c, sid, 'row');
  }
  if (key.startsWith('c:')) {
    const sid = key.slice(2);
    const sig = `${c.baseId}|${key}`;
    if (sig !== lastSyncedSelKey) {
      lastSyncedSelKey = sig;
      ensureSidInView(sid, c);
    }
    return rowEvidence(c, sid, 'caution');
  }
  if (key.startsWith('j:')) return journeyPick(c, key);
  return null;
}

function focus(key) {
  if (key === 'journey' || key === 'caution' || key === 'table') {
    App.openModal({
      trigger: document.getElementById('cv-btn-tbl'),
      render: c => {
        const spec = renderFullTablesModal(c);
        const origAfter = spec.after;
        spec.after = body => {
          if (origAfter) origAfter(body);
          const id = key === 'journey' ? 'cover-journey' : key === 'caution' ? 'cover-caution' : 'cover-table';
          const el = body.querySelector('#' + id);
          if (el) App.scrollInZone(el, 'auto');
        };
        return spec;
      },
    });
    return;
  }
  if (key && key.startsWith('s:')) {
    ensureSidInView(key.slice(2), App.ctx());
    App.select(key, { focus: true });
  } else if (key && model(App.state.base) && model(App.state.base).byId[key]) {
    ensureSidInView(key, App.ctx());
    App.select('s:' + key, { focus: true });
  }
}

function enter(body) {
  const stageEl = body && body.querySelector('#cv-pillar-stage');
  if (!stageEl) return;
  positionOvBracket(stageEl, false);
  if (!App.motionOn()) return;
  stageEl.classList.remove('cvp-anim');
  void stageEl.offsetWidth;
  stageEl.classList.add('cvp-anim');
  clearTimeout(stageEl._t);
  stageEl._t = setTimeout(() => stageEl.classList.remove('cvp-anim'), 700);
}

App.on('aim', aimEl => { if (App.state.tab === 'cover') syncCoverAimHot(aimEl); });
App.on('select', tab => {
  if (tab !== 'cover') return;
  userScrolledZc = false;
  const curSel = App.state.sel.cover || '';
  if (!curSel) lastSyncedSelKey = `${App.state.base}|`;
  const stageEl = document.getElementById('cv-pillar-stage');
  syncCoverSelectionAndFilter(stageEl);
  if (!curSel) scheduleTwoRowRefitOnUnselect(stageEl);
  else disconnectUnpickTwoRowObs();
  scrollSelectedBarIntoCenter();
  requestAnimationFrame(() => scrollSelectedBarIntoCenter());
});
App.on('ev-settled', tab => {
  if (tab !== 'cover') return;
  scrollSelectedBarIntoCenter();
  requestAnimationFrame(scrollSelectedBarIntoCenter);
});
App.on('resize', () => {
  cachedHostW = 0;
  const dm = document.getElementById('dm-body');
  if (dm) syncCoverTwScroll(dm);
  if (App.state.tab !== 'cover' || !lastStageHost) return;
  renderStage(lastStageHost, App.ctx());
});

// 탭 5 와 core.js, tab1.js 가 쓰는 것
App.cover = {
  rawB: baseId => (CV && CV.b ? CV.b[baseId] || null : null),
  rawMeta: () => ({ table: (CV && CV['판정표']) || {}, order: (CV && CV['판정차례']) || [] }),
  model, scopedPairs, chip, chipText, verdFor,
  verdictOf: (baseId, sid) => { const m = model(baseId); const r = m && m.byId[sid]; return r ? r.verd : null; },
  peerVerdicts: (baseId, sid, c) => {
    const m = model(baseId); const r = m && m.byId[sid];
    if (!m || !r) return null;
    const pIdxs = peerIdxOf(m, c || App.ctx());
    return pIdxs.map(i => ({ peer: m.cols[i + 1], v: verdFor(r, m, i, pIdxs) }));
  },
  rel: drawRel, relLegend, hasRow: (baseId, sid) => { const m = model(baseId); return !!(m && m.byId[sid]); },
  peerCols: baseId => { const m = model(baseId); return m ? m.cols : []; },
  switchStep: switchCoverStep,
};

App.registerTab({ id: 'cover', layout: 'band', kicker: '상세 비교, 담보', renderStage, conclusion, pick, actions, copySummary: copyTable, focus, enter, printClone });
