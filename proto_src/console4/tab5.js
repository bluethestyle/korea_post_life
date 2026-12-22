/* 탭 5 영업 인사이트. 왼쪽 열은 분류 목차(유일한 분류별 건수 표시), 가운데 열은 한 줄 요약 막대와 분류별 목록,
   오른쪽 열의 기본 내용은 비교 요약지 미리 보기(위 2.5px 금색 선의 짙은 결과 카드)다.
   항목 근거를 열면 오른쪽 열이 상세 패널로 전환되고, 닫거나 되돌아가기 단추를 누르면 비교 요약지 미리 보기로 돌아온다.
   값과 문장은 sales.json 에서만 읽고, 관계도는 탭 4 가 내보낸 App.cover 를 쓴다(같은 판정, R10). */
App.registerTab((function () {
  const { ui, txt, t } = App;
  const { esc, fmt } = ui;
  const S = App.S;
  const CATS = S['분류'];
  const CARD_ORDER = S['카드분류차례'];
  const PURPOSES = S['목적'];
  const MARK = t('printMark');
  let purpose = null;
  const picks = {};          // 기준 종형 -> 비교 요약지에 추가할 포인트ID 집합
  const openOmit = new Set(); // 펼친 "제외 항목" 묶음
  const openRev = new Set();  // 펼친 "개정 검토 후보" 중분류 묶음(기준종형|묶음번호)

  // ---------- 확정 용어(App.label 우선)와 내부 코드 비노출(6-6) ----------
  const catLabel = k => App.label(k);

  const SUB = {
    '관문 차이': ['G1', 'G2', 'G3'],
    '앞세울 강점': ['A1', 'A2'],
    '관련 담보 안내': ['Q1'],
    '조건 열위 방어': ['Q3'],
    '개정 검토 후보': ['Q2'],
  };
  const RAW_SUB_NAME = {};
  Object.values(S['포인트']).forEach(p => { if (p['세부'] && p['세부이름']) RAW_SUB_NAME[p['세부']] = p['세부이름']; });
  const subLabel = (code, fallback) => {
    const lb = App.label(code);
    return (lb && lb !== code) ? lb : (fallback || RAW_SUB_NAME[code] || '');
  };
  const stateLabel = s => App.label(s || '');

  // ---------- 이름과 글 ----------
  const vinfo = v => S['종형'][v] || {};
  const orgOf = v => vinfo(v)['기관코드'] || String(v).split('_')[0];
  const orgN = v => txt.orgShort(orgOf(v));
  const fullN = v => vinfo(v)['이름'] || v;
  const kindN = v => vinfo(v)['종형명'] || v;
  const stdN = sid => ((S['표준담보'][sid] || {})['이름'] || sid);
  const VID_RE = /\b[A-Z0-9]+_[A-Za-z0-9]+_[A-Za-z0-9]+\b/g;
  const reasonText = x => String(x == null ? '' : x).replace(VID_RE, m => fullN(m));
  const head = p => (p && p['머리말'] != null ? S['글'][p['머리말']] || '' : '');
  const evChip = g => ui.tag(`${orgN(g['종형ID'])} ${txt.pageText(g['문서'], g['쪽'])}`, g['급부명'] ? `${fullN(g['종형ID'])}: ${g['급부명']}` : `${fullN(g['종형ID'])} ${g['문서']}`, 'doc');
  const VK = { A1: 'only', A2: 'better', Q3: 'worse', Q1: 'none', Q2: 'none' };

  /** 포인트의 담보가 기준 종형의 단정 주의에도 들면 그 항목(같은 타사). 본문, 근거 패널, 비교 요약지 모두 "우열을 매기지 않음"으로 보인다(R10) */
  function cautionOf(c, p) {
    if (!c || !c.base || !p || !p['표준담보ID']) return null;
    const peers = p['비교종형ID'] || [];
    return (c.base['단정주의'] || []).find(x => x['표준담보ID'] === p['표준담보ID'] && (x['상대종형ID'] || []).some(v => !peers.length || peers.includes(v))) || null;
  }
  const cautionNote = x => t('insCautionNoteTpl', { kind: x['종류'] });

  function pointChip(p, c) {
    if (cautionOf(c, p)) return ui.verdict('diff');
    const k = VK[p['세부']];
    return k ? ui.verdict(k) : '';
  }

  const titleOf = p => (p['표준담보ID'] ? stdN(p['표준담보ID']) : (subLabel(p['세부'], p['세부이름']) || catLabel(p['분류'])));
  const titleLong = p => (p['표준담보ID']
    ? stdN(p['표준담보ID'])
    : `${subLabel(p['세부'], p['세부이름']) || catLabel(p['분류'])}, ${txt.peerNamesEtc((p['비교종형ID'] || []).map(fullN), 3)}`);

  // ---------- 자료 ----------
  function pts(c) {
    const raw = (c.base['포인트'] || []).map(id => S['포인트'][id]).filter(Boolean);
    if (c.peerScope === 'all') return raw;
    const pSet = new Set(c.activePeerOrgs || []);
    return raw.filter(p => (p['관련기관코드'] || []).some(o => pSet.has(o)));
  }
  function catCounts(c) {
    if (c.peerScope === 'all') return c.base['분류집계'] || {};
    const out = {};
    pts(c).forEach(p => { out[p['분류']] = (out[p['분류']] || 0) + 1; });
    return out;
  }
  function pickSet(c) {
    if (!picks[c.baseId]) picks[c.baseId] = new Set((c.base['먼저'] && c.base['먼저']['카드']) || []);
    return picks[c.baseId];
  }
  function pickedCount(c) {
    const sel = pickSet(c);
    return pts(c).filter(p => sel.has(p['포인트ID'])).length;
  }
  const inPurpose = p => !purpose || !p['표준담보ID'] || (p['목적'] || []).includes(purpose);

  // ---------- 본문: 분류별 목록 ----------
  function itemHTML(p, sel, groupHead, c) {
    const h = head(p);
    const cau = cautionOf(c, p);
    const scBadge = c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
    const pSet = new Set(c.activePeerOrgs || []);
    const peerVids = c.peerScope === 'all' ? (p['비교종형ID'] || []) : (p['비교종형ID'] || []).filter(v => pSet.has(orgOf(v)));
    const peerNames = txt.peerNamesEtc((peerVids.length ? peerVids : (p['비교종형ID'] || [])).map(fullN), 3);
    const cLab = catLabel(p['분류']);
    return `<li class="lrow ins-it" data-pick="p:${esc(p['포인트ID'])}" data-aim="rect">
      <button type="button" class="lrow-hit" aria-pressed="false" aria-label="${esc(`${cLab}, ${titleLong(p)}. 근거 보기`)}"></button>
      <div class="ins-ih selbar">
        <span class="live ins-ckw"><label class="ins-ck"><input type="checkbox" tabindex="-1" data-act="ins-pick" data-id="${esc(p['포인트ID'])}"${sel.has(p['포인트ID']) ? ' checked' : ''} aria-label="${esc(t('insAddTalkAriaTpl', { title: titleLong(p) }))}"><span class="box" aria-hidden="true">${ui.IC.check}</span><span class="lb">${esc(t('insAddTalkLabel'))}</span><span class="lb2" aria-hidden="true">${esc(t('insAddShort'))}</span></label></span>
        <span class="ins-t">${esc(titleOf(p))}</span><span class="ins-tgd">${pointChip(p, c)}${p['구조다름'] ? ui.tag(t('insStructDiff'), t('insStructDiffHint')) : ''}</span>
      </div>
      <div class="ins-tgm">${pointChip(p, c)}${p['구조다름'] ? ui.tag(t('insStructDiff')) : ''}${p['표준담보ID'] ? '' : `<span class="ins-pe">${esc(t('insPeerPrefix'))}${esc(peerNames)}${!peerVids.length && c.peerScope !== 'all' ? scBadge : ''}</span>`}</div>
      <p class="ins-s">${esc(p['문장'])}${scBadge}</p>
      ${cau ? `<p class="ins-w ins-cau">${ui.verdict('diff')} ${esc(cautionNote(cau))}</p>` : ''}
      ${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="ins-w">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}
      <div class="ins-m">${(p['근거'] || []).map(evChip).join('')}</div>
      ${h && h !== groupHead ? `<p class="ins-hd">${esc(h)}${scBadge}</p>` : ''}
      <span class="lrow-chev" aria-hidden="true">${ui.IC.chevR}</span></li>`;
  }

  function revRowOrgs(d, c) {
    if (!c || c.peerScope === 'all') return d['가진상대'] || [];
    const pSet = new Set(c.activePeerOrgs || []);
    const orgs = [];
    const seen = new Set();
    (d['가진종형ID'] || []).forEach(vid => {
      const o = orgOf(vid);
      if (pSet.has(o) && !seen.has(o)) { seen.add(o); orgs.push(txt.orgShort(o)); }
    });
    return orgs;
  }

  function revInScope(d, c, allowedIds) {
    const p = S['포인트'][d['포인트ID']];
    if (c.peerScope !== 'all') {
      if (Array.isArray(d['가진종형ID']) && d['가진종형ID'].length) {
        if (!revRowOrgs(d, c).length) return false;
      } else if (p && !allowedIds.has(d['포인트ID'])) {
        return false;
      }
    }
    return !p || inPurpose(p);
  }

  function revItemHTML(d, c, sel) {
    const p = S['포인트'][d['포인트ID']];
    const scOrgs = revRowOrgs(d, c);
    const holderTxt = c.peerScope === 'all'
      ? `${esc(t('insHoldersAllHead'))}<b class="num">${d['가진상대수']}</b>${esc(t('insOrgUnit'))}(${esc(txt.peerNamesEtc(d['가진상대'], 3))})`
      : `${esc(t('insHoldersScopeHead'))}<b class="num">${scOrgs.length}</b>${esc(t('insOrgUnit'))}(${esc(txt.peerNamesEtc(scOrgs, 3))})${esc(t('insHoldersTotalHead'))}<b class="num">${d['가진상대수']}</b>${esc(t('insOrgUnit'))} ${ui.fullScopeTag()}`;
    return `<li><span class="live ins-ckw"><label class="ins-ck sm"><input type="checkbox" tabindex="-1" data-act="ins-pick" data-id="${esc(d['포인트ID'])}"${sel.has(d['포인트ID']) ? ' checked' : ''} aria-label="${esc(t('insAddTalkAriaTpl', { title: d['담보'] }))}"><span class="box" aria-hidden="true">${ui.IC.check}</span></label></span>
      <span class="rn">${esc(d['담보'])}</span><span class="rt">${esc(d['급부유형'])}</span>
      <span class="rh">${holderTxt}</span>
      <span class="ro">${esc(t('insOurStatusPrefix'))}${esc(d['우리상태'])}</span>
      <span class="rg">${p ? (p['근거'] || []).map(evChip).join('') : ''}</span></li>`;
  }

  function revHTML(c, sel) {
    const allowedIds = new Set(pts(c).map(p => p['포인트ID']));
    const groups = (c.base['개정검토'] || []).map((g, gi) => ({
      g, gi,
      ds: g['담보'].filter(d => revInScope(d, c, allowedIds)),
    })).filter(x => x.ds.length);
    if (!groups.length) return `<p class="ins-empty">${esc(t('insMissEmpty'))}</p>`;
    const curSel = App.state.sel.insight;
    return `<ul class="lrows ins-rev" id="ins-rev">${groups.map(({ g, gi, ds }) => {
      const head5 = ds.slice(0, 5);
      const rest = ds.slice(5);
      const revKey = `${c.baseId}|${gi}`;
      const isOpen = rest.length > 0 && (openRev.has(revKey) || rest.some(d => curSel === 'p:' + d['포인트ID'] || sel.has(d['포인트ID'])));
      const moreLbl = rest.length ? esc(t('insRevMoreTpl', { n: fmt(rest.length) })) : '';
      const moreHTML = rest.length
        ? '<details class="zr-det ins-rev-more" data-rev-key="' + esc(revKey) + '"' + (isOpen ? ' open' : '') + '><summary class="live"><span>' + moreLbl + '</span>' + ui.IC.chevD + '</summary><ul class="ins-rl">' + rest.map(d => revItemHTML(d, c, sel)).join('') + '</ul></details>'
        : '';
      return `<li class="lrow ins-rg" data-pick="r:${gi}" data-aim="rect">
        <button type="button" class="lrow-hit" aria-pressed="false" aria-label="${esc(t('insMissRowAriaTpl', { mid: g['중분류'], n: ds.length }))}"></button>
        <div class="ins-ih selbar"><span class="ins-t">${esc(g['중분류'])}</span><span class="sub">${esc(g['대분류'])}</span>${ui.tag(`담보 ${ds.length}`)}${g['좁은담보만수'] ? ui.tag(`부분 담보만 보유 ${g['좁은담보만수']}`) : ''}${c.peerScope !== 'all' ? ui.fullScopeTag() : ''}</div>
        <ul class="ins-rl">${head5.map(d => revItemHTML(d, c, sel)).join('')}</ul>${moreHTML}
        <span class="lrow-chev" aria-hidden="true">${ui.IC.chevR}</span></li>`;
    }).join('')}</ul>`;
  }

  function omitHTML(c, cat) {
    const pSet = new Set(c.activePeerOrgs || []);
    const list = (c.base['뺀포인트'] || []).filter(o => o['분류'] === cat && (c.peerScope === 'all' || (o['비교종형ID'] || []).some(v => pSet.has(orgOf(v)))));
    if (!list.length) return '';
    const open = openOmit.has(cat);
    const scBadge = c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
    return `<details class="ins-omit"${open ? ' open' : ''} data-cat="${esc(cat)}"><summary><span>${esc(t('insOmitHeadTpl', { n: list.length }))}</span><span class="note">${esc(t('insOmitNote'))}</span>${ui.IC.chevD}</summary>
      <ul>${list.map(o => {
        const sl = subLabel(o['세부']);
        return `<li><b>${esc(stdN(o['표준담보ID']))}</b>${sl ? ` <span class="tag">${esc(sl)}</span>` : ''}${scBadge}<br><span class="note">${esc(t('insPeerPrefix'))}${esc(txt.peerNamesEtc((o['비교종형ID'] || []).map(fullN), 3))}. ${esc(reasonText(o['사유']))}</span></li>`;
      }).join('')}</ul></details>`;
  }

  function catHTML(c, cat, i, sel) {
    const all = pts(c).filter(p => p['분류'] === cat);
    const shown = all.filter(inPurpose);
    // 보종 기준 종형: 인수기준 차이 분류의 설명은 자료의 보종 문구(인수기준차이설명)로 바꾼다
    const subNames = (cat === '관문 차이' && c.lineDisp && c.lineDisp['인수기준차이설명'])
      ? c.lineDisp['인수기준차이설명']
      : (SUB[cat] || []).map(k => subLabel(k)).filter(Boolean).join(', ');
    const heads = [...new Set(shown.map(head))];
    const groupHead = heads.length === 1 ? heads[0] : '';
    const cLab = catLabel(cat);
    let list;
    if (cat === '개정 검토 후보') list = revHTML(c, sel);
    else if (!all.length) list = `<p class="ins-empty">${esc(emptyWhy(c, cat))}</p>`;
    else if (!shown.length) list = `<p class="ins-empty">${esc(t('insEmptyPurpose'))}</p>`;
    else list = `<ul class="lrows">${shown.map(p => itemHTML(p, sel, groupHead, c)).join('')}</ul>`;
    const revActs = cat === '개정 검토 후보'
      ? `<div class="r"><span class="live">${ui.btn(t('insCopyMissBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="ins-copy-rev"' })}${ui.btn('인쇄', { sm: true, ghost: true, icon: 'print', attrs: `data-print="ins-cat-${i}" data-title="${esc(t('insPrintMissTitle'))}"` })}</span></div>`
      : '';
    const purpNote = (purpose && cat !== '개정 검토 후보') ? ` <span class="note">(목적: ${esc(purpose)})</span>` : '';
    return `<section class="panel ins-cat" id="ins-cat-${i}" style="--cd:${i * 55}ms" aria-labelledby="ins-cat-${i}-h">
      <div class="panel-h"><div><span class="k">${ui.scope('base')}${subNames ? ' ' + esc(subNames) : ''}${cat === '개정 검토 후보' && c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}</span>
        <h2 id="ins-cat-${i}-h"><span class="ins-no num">0${i + 1}</span><span>${esc(cLab)}</span>${purpNote}</h2></div>${revActs}</div>
      ${cat === '관문 차이' && shown.length ? `<p class="note" data-src-note="insight" style="margin:0 0 6px">${esc(t('srcNoteInsight'))}</p>` : ''}
      ${groupHead ? `<p class="ins-gh">${esc(groupHead)}${c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}</p>` : ''}
      ${list}
      ${omitHTML(c, cat)}
    </section>`;
  }

  // 기본 조건 글. 보종 기준 종형은 간편심사 이력 조건을 적용하지 않으므로 나이와 성별만 적는다
  function refText(c) {
    return c.line
      ? `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}`
      : `${c.ref['나이']}세 ${txt.sexText(c.ref['성별'])}, ${txt.sinceText(c.ref['이력'])}`;
  }

  function emptyWhy(c, cat) {
    const bi = c.baseInfo || {};
    if (cat === '관문 차이' && bi['심사'] === '일반심사') return t('insEmptyGateGeneral');
    if (cat === '조건 열위 방어') return t('insEmptyWeak');
    if (cat === '앞세울 강점') return t('insEmptyStrong');
    return t('insEmptyDefault');
  }

  // ---------- 비교 요약지 미리 보기(#z-right 기본 내용) ----------
  function sumPeerOrgsOf(c) {
    return c.summaryPeerOrgs || (App.summaryPeerOrgs ? App.summaryPeerOrgs(c.st) : (c.activePeerOrgs || []));
  }
  function sumPeerIdsOf(c) {
    return c.summaryPeerIds || (App.summaryPeerIds ? App.summaryPeerIds(c.st) : (c.peerIds || []));
  }

  function gateLine(c) {
    const g = c.seg;
    const who = App.condSegOnly();
    if (!g.cell) return `${who}: ${g.reason}${g.sexNote ? ` ${g.sexNote}` : ''}`;
    const cell = g.cell;
    const sumOrgs = sumPeerOrgsOf(c);
    const sumSet = new Set(sumOrgs);
    const shownOrgs = ['EPOST'].concat(sumOrgs).filter(o => o in cell['회사']);
    const cntInSum = codes => (Array.isArray(codes) ? codes.filter(cd => sumSet.has(cd)).length : 0);
    let st;
    if (shownOrgs.length <= 4) {
      st = shownOrgs.map(o => `${txt.orgShort(o)} ${stateLabel(cell['회사'][o])}`).join(', ');
    } else {
      const openP = cntInSum(cell['열린상대코드']);
      const closedP = cntInSum(cell['닫힌상대코드']);
      const unkP = cntInSum(cell['모르는상대코드']);
      st = t('insGateSummaryTpl', {
        epost: `${txt.orgShort('EPOST')} ${stateLabel(cell['회사'].EPOST || '')}`,
        open: openP,
        closed: closedP,
        unk: unkP ? t('insGateUnkSuffixTpl', { n: unkP }) : '',
      });
    }
    const why = shownOrgs.slice(0, 4).map(o => txt.stateWhy(o, cell['회사'][o])).filter(Boolean);
    const rep = cell['대표'] && cell['대표'] !== c.baseId ? t('insOurRepNoteTpl', { kind: kindN(cell['대표']) }) : '';
    return `${who}: ${App.label(cell['라벨'])}${cell['보조'] ? `(${cell['보조']})` : ''}. ${st}.${rep}${why.length ? ` ${why.join(' ')}.` : ''}${g.sexNote ? ` ${g.sexNote}.` : ''}`;
  }

  function composeLine(c) {
    try {
      if (App.card && typeof App.card.comboLine === 'function') {
        const line = App.card.comboLine(purpose || null);
        if (line) return { t: String(line), from: 'gate' };
      }
    } catch (e) { console.error(e); }
    const L = c.limit;
    const who = `${c.st.age}세 ${txt.sexText(c.st.sex)}`;
    if (!L) return { t: t('insLimitNoDataTpl', { kind: kindN(c.baseId) }), from: 'limit' };
    if (!L.hit) return { t: t('insLimitOutTpl', { who: txt.josa(who, '는'), kind: kindN(c.baseId), lo: L.lo, hi: L.hi }), from: 'limit' };
    return {
      t: t('insLimitInTpl', {
        kind: kindN(c.baseId),
        max: fmt(L.hit.max),
        who,
        lo: L.hit.lo,
        hi: L.hit.hi,
        pend: L.hit.pend ? t('insLimitPend') : '',
      }),
      from: 'limit',
    };
  }

  function cardItems(c) {
    const sel = pickSet(c);
    const sumSet = new Set(sumPeerOrgsOf(c));
    const list = pts(c).filter(p => {
      if (!sel.has(p['포인트ID'])) return false;
      const pv = p['비교종형ID'];
      if (Array.isArray(pv) && pv.length > 0) {
        return pv.some(vid => sumSet.has(orgOf(vid)));
      }
      return true;
    });
    return CARD_ORDER.map(cat => ({ cat, xs: list.filter(p => p['분류'] === cat) })).filter(g => g.xs.length);
  }

  function peerPickNoteHTML(c) {
    const sumOrgs = sumPeerOrgsOf(c);
    const m = sumOrgs.length;
    if (!m) return '';
    const names = sumOrgs.map(txt.orgShort).join(', ');
    if (c.peerScope === 'custom') {
      return `<p class="icd-sm ins-peer-pick-note">${esc(t('insTalkPeerPickCustomTpl', { names, m: fmt(m) }))}</p>`;
    }
    const n = (c.activePeerOrgs || []).length;
    if (m === n) return '';
    const lineTpl = c.lineDisp && c.lineDisp['요약지타사안내'];
    return `<p class="icd-sm ins-peer-pick-note">${esc(t(lineTpl || 'insTalkPeerPickTpl', { names, n: fmt(n), m: fmt(m) }))}</p>`;
  }

  function cardHTML(c) {
    const groups = cardItems(c);
    const n = groups.reduce((a, g) => a + g.xs.length, 0);
    const sumPeerIds = sumPeerIdsOf(c);
    const peerList = sumPeerIds.map(v => `${fullN(v)}(${vinfo(v)['적용시작일'] || '기준일 자료 없음'})`);
    const peers = peerList.length ? txt.peerNamesEtc(peerList, 3) : App.t('condPeerNone');
    const peerNote = peerPickNoteHTML(c);
    const multiAttr = (c.allPeerIds || []).length > 3 ? ' data-multi-org="1"' : '';
    const comp = composeLine(c);
    const scBadge = c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
    const body = groups.map(g => {
      const heads = [...new Set(g.xs.map(head))];
      let prevHead = '';
      return `<div class="sec" data-cat="${esc(g.cat)}">${esc(catLabel(g.cat))}</div>
        ${heads.length === 1 && heads[0] ? `<p class="icd-hd">${esc(heads[0])}${scBadge}</p>` : ''}
        ${g.xs.map(p => {
          const curH = head(p);
          const showHd = heads.length > 1 && curH && curH !== prevHead;
          prevHead = curH;
          return `<div class="icd-qa" data-pid="${esc(p['포인트ID'])}">
          ${showHd ? `<p class="icd-hd">${esc(curH)}${scBadge}</p>` : ''}
          ${p['카드질문'] ? `<p class="icd-q"><span class="icd-l">예상 질문</span>${esc(p['카드질문'])}${scBadge}</p>` : ''}
          <p class="icd-a"><span class="icd-l">${p['카드질문'] ? '답' : '설명'}</span>${esc(p['카드답'] || p['문장'])}${scBadge}</p>
          ${cautionOf(c, p) ? `<p class="icd-w">주의: ${esc(cautionNote(cautionOf(c, p)))}${scBadge}</p>` : ''}
          ${p['주의'] && !(p['카드답'] || p['문장'] || '').includes(p['주의']) ? `<p class="icd-w">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}</div>`;
        }).join('')}`;
    }).join('');
    return `<div class="rcard ins-card" id="insight-card"${multiAttr} aria-label="${esc(t('insTalkPreviewAria'))}">
      <div class="icd-nt no-print"><span>${esc(S['고지'])}</span><span class="icd-mk">${esc(MARK)}</span></div>
      <span class="k">${esc(t('insTalkKicker'))}</span>
      <h3>우체국 ${esc(kindN(c.baseId))}<br><span class="gold-t">${esc(App.condSegOnly())}</span></h3>
      <div class="sec">${esc(t('insTalkSecCmp'))}</div>
      <p class="icd-sm">${esc(t('insTalkCmpBodyTpl', { base: `${kindN(c.baseId)}(${vinfo(c.baseId)['적용시작일'] || '기준일 자료 없음'})`, peers: txt.josa(peers, '를'), asof: App.asofText() }))}</p>${peerNote ? `\n      ${peerNote}` : ''}
      ${c.line ? '' : `<div class="sec">${esc(t('insTalkSecGate'))}</div>
      <p class="icd-sm">${esc(gateLine(c))}</p>`}
      ${n ? body : `<div class="sec">${esc(t('insTalkSecAdded'))}</div><p class="icd-sm">${esc(t('insTalkAddedEmpty'))}</p>`}
      <div class="sec" data-sec="compose">${esc(t('insTalkSecCompose'))}</div>
      <p class="icd-sm">${esc(comp.t)}</p>
      <div class="sec">${esc(t('insTalkSecNotice'))}</div>
      <ul class="icd-nb">
        <li>${esc(t('insTalkNoticeUnderwrite'))}</li>
        <li>보험료와 질병코드는 반영하지 않았습니다.</li>
        <li>유지 중인 다른 회사 계약의 해지를 권하지 않습니다.</li>
        <li data-src-note="sheet">${esc(t('srcNoteSheet'))}</li>
        <li>${esc(t('insTalkNoticeRefTpl', { ref: refText(c) }))}</li>
      </ul>
    </div>`;
  }

  /** 목록에서 추가한 수(pickedCount)와 비교 요약지에 포함한 수(m)가 다를 때만 이유를 알리는 안내. 요약지 머리(.ins-cn) 바로 아래, #insight-card 밖에 두어 인쇄, 요약지 복사, A4 측정에 들어가지 않는다 */
  function pickGapNoteHTML(c, m) {
    const n = pickedCount(c);
    if (n === m) return '';
    const sel = pickSet(c);
    const inCard = new Set(cardItems(c).flatMap(g => g.xs.map(p => p['포인트ID'])));
    const left = pts(c).filter(p => sel.has(p['포인트ID']) && !inCard.has(p['포인트ID'])).map(titleOf);
    const titles = left.length > 3 ? t('insTalkGapMoreTpl', { names: left.slice(0, 2).join(', '), n: fmt(left.length - 2) }) : left.join(', ');
    const orgs = sumPeerOrgsOf(c);
    let s = t('insTalkGapTpl', { n: fmt(n), k: fmt(n - m), titles });
    if (orgs.length) s += ' ' + t('insTalkGapPeerTpl', { names: orgs.map(txt.orgShort).join(', '), m: fmt(orgs.length) });
    return `<p class="note" data-talk-gap="1" style="margin:0 0 10px;word-break:keep-all">${esc(s)}</p>`;
  }

  function cardPanel(c) {
    const groups = cardItems(c);
    const n = groups.reduce((a, g) => a + g.xs.length, 0);
    return `<div class="ins-cw">
      <div class="ins-ct"><div><span class="k">${ui.scope('base')} 산출물</span><h2>${esc(t('insTalkHeadTitle'))}</h2></div>
        <div class="ins-cb">${ui.btn('인쇄', { main: true, sm: true, icon: 'print', attrs: `data-print="insight-card" data-card="1" data-title="${esc(t('insTalkPrintTitle'))}"` })}${ui.btn(t('insTalkCopyBtn'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="ins-copy-card"' })}<button type="button" class="btn sm ghost ins-mob-top-btn" data-act="ins-go-top">${esc(t('insMobTopBtn'))}</button></div></div>
      <p class="ins-cn"><span>${esc(t('insTalkPickedLabel'))}<b class="num" id="ins-card-picked-n">${fmt(n)}</b>건</span>${ui.btn(t('insResetBtn'), { sm: true, ghost: true, attrs: 'data-act="ins-reset"' })}<span class="ins-over" id="ins-over" role="status"></span></p>
      ${pickGapNoteHTML(c, n)}${cardHTML(c)}
    </div>`;
  }

  /** A4 한 장(인쇄 영역 182x269mm)에 드는지 측정한다 */
  function checkPages(root) {
    const scope = root || document;
    const card = scope.querySelector('#insight-card');
    const out = scope.querySelector('#ins-over');
    if (!card || !out) return;
    const box = document.createElement('div');
    box.className = 'icd-measure';
    box.innerHTML = `<div class="ph">${esc(S['고지'])}<span class="mk">${esc(MARK)}</span><span class="sc">${esc(t('insPrintHeadPrefix'))}${esc(App.scopeLine({ card: true }))}</span></div>`;
    box.appendChild(card.cloneNode(true));
    document.body.appendChild(box);
    const h = box.scrollHeight;
    box.remove();
    const page = 269 / 25.4 * 96;
    const over = h > page;
    out.textContent = over ? t('insPageOverTpl', { pages: (h / page).toFixed(1) }) : t('insPageFitTpl', { pct: Math.round(h / page * 100) });
    out.classList.toggle('over', over);
  }

  function renderDefaultRight(unselEl, c) {
    if (!unselEl) return;
    const curC = c || App.ctx();
    if (!curC.base) {
      unselEl.innerHTML = '<p class="read-concl">이 기준 상품의 영업 인사이트 자료가 없습니다.</p>';
      return;
    }
    unselEl.innerHTML = cardPanel(curC);
    checkPages(unselEl);
  }

  let previewScrollToken = 0;
  function scrollPreviewTo(unselEl, targetEl) {
    if (!unselEl || !targetEl) return;
    const token = ++previewScrollToken;
    const uRect = unselEl.getBoundingClientRect();
    const tRect = targetEl.getBoundingClientRect();
    const curTop = unselEl.scrollTop;
    const relTop = curTop + (tRect.top - uRect.top);
    const maxTop = Math.max(0, unselEl.scrollHeight - unselEl.clientHeight);
    let nextTop = curTop;
    const pad = 18;
    if (tRect.top < uRect.top + pad || tRect.bottom > uRect.bottom - pad) {
      const centered = relTop - Math.max(pad, Math.round((unselEl.clientHeight - tRect.height) * 0.35));
      nextTop = Math.max(0, Math.min(maxTop, centered));
    }
    if (Math.abs(nextTop - curTop) < 1) return;
    if (!App.motionOn()) {
      unselEl.scrollTop = nextTop;
      return;
    }
    const dur = 240;
    const t0 = performance.now();
    function step(now) {
      if (token !== previewScrollToken) return;
      const p = Math.min(1, (now - t0) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      unselEl.scrollTop = curTop + (nextTop - curTop) * eased;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function syncTopCounts(c) {
    const curC = c || App.ctx();
    const cnt = catCounts(curC);
    const total = Object.values(cnt).reduce((a, n) => a + n, 0);
    const pn = pickedCount(curC);
    const totEl = document.getElementById('ins-total-n');
    const pkEl = document.getElementById('ins-picked-n');
    if (totEl) totEl.textContent = fmt(total);
    if (pkEl) pkEl.textContent = fmt(pn);
  }

  function updateRightPreviewWithToggle(id, added) {
    const curC = App.ctx();
    syncTopCounts(curC);
    if (App.state.sel.insight != null) {
      if (added) App.unselect({ restoreFocus: false, animate: false });
      else return;
    }
    const unsel = document.getElementById('ev-unselected');
    if (!unsel || unsel.hidden) return;
    unsel.querySelectorAll('.icd-qa-exit').forEach(el => el.remove());

    let exitInfo = null;
    if (!added && App.motionOn()) {
      const oldQa = unsel.querySelector(`.icd-qa[data-pid="${CSS.escape(id)}"]`);
      if (oldQa) {
        let nextPid = null, prevPid = null;
        let sib = oldQa.nextElementSibling;
        while (sib) {
          if (sib.classList.contains('icd-qa') && sib.dataset.pid) { nextPid = sib.dataset.pid; break; }
          sib = sib.nextElementSibling;
        }
        sib = oldQa.previousElementSibling;
        while (sib) {
          if (sib.classList.contains('icd-qa') && sib.dataset.pid) { prevPid = sib.dataset.pid; break; }
          sib = sib.previousElementSibling;
        }
        exitInfo = { html: oldQa.innerHTML, nextPid, prevPid };
      }
    }

    const prevScroll = unsel.scrollTop;
    renderDefaultRight(unsel, curC);
    unsel.scrollTop = prevScroll;

    if (added) {
      const qa = unsel.querySelector(`.icd-qa[data-pid="${CSS.escape(id)}"]`);
      if (qa) {
        scrollPreviewTo(unsel, qa);
        if (App.motionOn() && typeof qa.animate === 'function') {
          const { dur, easing } = App.panelTiming(true);
          qa.animate([
            { opacity: 0, transform: 'scaleY(0.28)', backgroundColor: 'rgba(205, 192, 129, 0.34)' },
            { opacity: 1, transform: 'scaleY(1)', backgroundColor: 'rgba(205, 192, 129, 0.22)', offset: 0.55 },
            { opacity: 1, transform: 'scaleY(1)', backgroundColor: 'rgba(205, 192, 129, 0)' },
          ], { duration: Math.min(360, dur || 320), easing });
        }
      }
    } else if (exitInfo) {
      const card = unsel.querySelector('#insight-card');
      if (card) {
        const ghost = document.createElement('div');
        ghost.className = 'icd-qa-exit';
        ghost.setAttribute('aria-hidden', 'true');
        ghost.innerHTML = exitInfo.html;
        const beforeEl = (exitInfo.nextPid && card.querySelector(`.icd-qa[data-pid="${CSS.escape(exitInfo.nextPid)}"]`)) || null;
        const afterEl = (!beforeEl && exitInfo.prevPid && card.querySelector(`.icd-qa[data-pid="${CSS.escape(exitInfo.prevPid)}"]`)) || null;
        const composeSec = card.querySelector('.sec[data-sec="compose"]');
        if (beforeEl && beforeEl.parentNode) beforeEl.parentNode.insertBefore(ghost, beforeEl);
        else if (afterEl && afterEl.parentNode) afterEl.insertAdjacentElement('afterend', ghost);
        else if (composeSec && composeSec.parentNode) composeSec.parentNode.insertBefore(ghost, composeSec);
        if (ghost.isConnected && typeof ghost.animate === 'function') {
          const { dur, easing } = App.panelTiming(false);
          const anim = ghost.animate([
            { opacity: 0.88, transform: 'scaleY(1)' },
            { opacity: 0, transform: 'scaleY(0)' },
          ], { duration: Math.min(240, dur || 220), easing });
          anim.onfinish = () => ghost.remove();
        } else {
          ghost.remove();
        }
      }
    }
  }

  // ---------- 왼쪽 목차(#z-left)와 가운데 본문(#z-center) ----------
  function renderLeftTOC(leftEl, c) {
    if (!leftEl) return;
    if (!c.base) {
      leftEl.innerHTML = `<div class="zl-head"><span class="zl-k">${esc(App.TAB_NAME.insight)}</span></div>`;
      return;
    }
    const cnt = catCounts(c);
    const total = Math.max(1, Object.values(cnt).reduce((a, n) => a + n, 0));
    leftEl.innerHTML = `<div class="zl-head"><span class="zl-k">분류 목차</span></div>
      <div class="zl-list" role="listbox" aria-label="영업 인사이트 분류 목차">
        ${CATS.map((k, idx) => {
          const n = cnt[k] || 0;
          const cls = k === '앞세울 강점' ? 'gold' : '';
          return `<button type="button" class="zl-item${idx === 0 ? ' is-on' : ''}" role="option" aria-selected="${idx === 0}" data-jump-sec="ins-cat-${idx}">
            <span class="zl-ring">${ui.miniRingSVG(n, total, cls)}<span class="zl-n num">0${idx + 1}</span></span>
            <span class="zl-t">${esc(catLabel(k))}</span>
            <b class="ins-zl-cnt num">${fmt(n)}</b>
          </button>`;
        }).join('')}
      </div>`;
  }

  function refNote(c) {
    const parts = [];
    if (!c.isRef) parts.push(t('insRefNoteCondTpl', { cond: App.condSegOnly(), ref: refText(c) }));
    if (c.st.renewal && !c.line) parts.push(t('insRefNoteRenewal'));
    return parts.length ? `<p class="ins-ref">${esc(parts.join(' '))}</p>` : '';
  }

  function topBarHTML(c) {
    const cnt = catCounts(c);
    const total = Object.values(cnt).reduce((a, n) => a + n, 0);
    const pn = pickedCount(c);
    return `<div class="ins-top-bar" data-main-axis="1">
      <span class="ins-sum">${esc(t('insTopSumAllPrefix'))}<b class="num" id="ins-total-n">${fmt(total)}</b>${esc(t('insTopSumPickedPrefix'))}<b class="num" id="ins-picked-n">${fmt(pn)}</b>건</span>
      <div class="ins-top-acts">
        <span class="ins-pf"><span class="lb">목적</span><span data-slot="purpose"></span></span>
        <span class="live">${ui.btn('목록 복사', { sm: true, ghost: true, icon: 'copy', cls: 'ins-top-btn', attrs: 'data-act="ins-copy-list"' })}</span>
        <button type="button" class="btn sm ins-mob-card-btn" data-act="ins-go-card">${esc(t('insMobTalkBtn'))}</button>
      </div>
    </div>`;
  }

  function renderZones({ left, center, ctx: c }) {
    if (!c.base) {
      renderLeftTOC(left, c);
      center.innerHTML = '<div class="panel placeholder">자료 없음: 이 기준 상품의 영업 인사이트 자료가 없습니다.</div>';
      return;
    }
    if (c.why === 'change' && c.changed && !c.changed.has('base') && !c.changed.has('peerScope') && !c.changed.has('peerPick') && center.querySelector('.ins-top-bar')) {
      const old = center.querySelector('.ins-ref');
      const html = refNote(c);
      if (old) { if (html) old.outerHTML = html; else old.remove(); }
      else if (html) center.querySelector('.ins-top-bar').insertAdjacentHTML('afterend', html);
      syncTopCounts(c);
      return;
    }
    renderLeftTOC(left, c);
    const sel = pickSet(c);
    center.innerHTML = `${topBarHTML(c)}${refNote(c)}<div class="ins-l">${CATS.map((k, i) => catHTML(c, k, i, sel)).join('')}</div>`;
    const slot = center.querySelector('[data-slot="purpose"]');
    if (slot) {
      slot.replaceWith(ui.chevSel({
        label: '목적',
        options: [{ v: null, t: '전체' }].concat(PURPOSES.map(p => ({ v: p['이름'], t: p['이름'], title: `${p['기준']}: ${p['값'].join(', ')}` }))),
        value: purpose,
        w: '92px',
        onChange: v => {
          purpose = v;
          refreshList(center);
          refreshRightSimple();
        },
      }));
    }
    bindCenter(center);
  }

  function refreshList(body) {
    if (!body) return;
    const c = App.ctx();
    const sel = pickSet(c);
    CATS.forEach((k, i) => {
      const el = body.querySelector('#ins-cat-' + i);
      if (el) el.outerHTML = catHTML(c, k, i, sel);
    });
    syncTopCounts(c);
    remarkSel(body);
  }

  function refreshRightSimple() {
    const c = App.ctx();
    syncTopCounts(c);
    if (App.state.sel.insight != null) return;
    const unsel = document.getElementById('ev-unselected');
    if (unsel && !unsel.hidden) renderDefaultRight(unsel, c);
  }

  function remarkSel(body) {
    if (!body) return;
    const key = App.state.sel.insight;
    const rows = Array.from(body.querySelectorAll('.lrow[data-pick]'));
    let selIdx = rows.findIndex(el => el.dataset.pick === key);
    if (selIdx < 0) selIdx = 0;
    rows.forEach((el, idx) => {
      const on = el.dataset.pick === key;
      el.classList.toggle('is-sel', on);
      const hit = el.querySelector('.lrow-hit');
      if (hit) {
        hit.setAttribute('aria-pressed', String(on));
        hit.tabIndex = idx === selIdx ? 0 : -1;
      }
      el.querySelectorAll('input[data-act="ins-pick"]').forEach(ck => { ck.tabIndex = -1; });
    });
  }

  function bindCenter(body) {
    remarkSel(body);
    if (body._b) return;
    body._b = true;
    body.addEventListener('keydown', e => {
      const inHit = e.target.closest && e.target.closest('.lrow-hit');
      if (inHit) {
        const rowEl = inHit.closest('.lrow[data-pick]');
        if (rowEl && ['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) {
          const rows = Array.from(body.querySelectorAll('.lrow[data-pick]'));
          const i = rows.indexOf(rowEl);
          if (i < 0) return;
          let j = i;
          if (e.key === 'ArrowDown') j = Math.min(rows.length - 1, i + 1);
          if (e.key === 'ArrowUp') j = Math.max(0, i - 1);
          if (e.key === 'Home') j = 0;
          if (e.key === 'End') j = rows.length - 1;
          e.preventDefault();
          rows.forEach((r, k) => {
            const h = r.querySelector('.lrow-hit');
            if (h) h.tabIndex = k === j ? 0 : -1;
          });
          const nextHit = rows[j].querySelector('.lrow-hit');
          if (nextHit) {
            nextHit.focus({ preventScroll: true });
            App.reveal(rows[j]);
          }
          return;
        }
        if (rowEl && e.key === 'ArrowRight') {
          const ck = rowEl.querySelector('input[data-act="ins-pick"]');
          if (ck) { e.preventDefault(); ck.focus({ preventScroll: true }); }
          return;
        }
      }
      const inCk = e.target.closest && e.target.closest('input[data-act="ins-pick"]');
      if (inCk && ['ArrowLeft', 'ArrowDown', 'ArrowUp'].includes(e.key)) {
        const rowEl = inCk.closest('.lrow[data-pick]');
        if (!rowEl) return;
        const cks = Array.from(rowEl.querySelectorAll('input[data-act="ins-pick"]')).filter(x => !x.closest('details:not([open])'));
        const ci = cks.indexOf(inCk);
        if (e.key === 'ArrowLeft') {
          e.preventDefault();
          if (ci > 0) cks[ci - 1].focus({ preventScroll: true });
          else { const h = rowEl.querySelector('.lrow-hit'); if (h) h.focus({ preventScroll: true }); }
          return;
        }
        const nextCi = e.key === 'ArrowDown' ? ci + 1 : ci - 1;
        if (nextCi >= 0 && nextCi < cks.length) {
          e.preventDefault();
          cks[nextCi].focus({ preventScroll: true });
        } else {
          const rows = Array.from(body.querySelectorAll('.lrow[data-pick]'));
          const ri = rows.indexOf(rowEl);
          const nextRi = e.key === 'ArrowDown' ? Math.min(rows.length - 1, ri + 1) : Math.max(0, ri - 1);
          if (nextRi !== ri) {
            e.preventDefault();
            rows.forEach((r, k) => { const h = r.querySelector('.lrow-hit'); if (h) h.tabIndex = k === nextRi ? 0 : -1; });
            const nh = rows[nextRi].querySelector('.lrow-hit');
            if (nh) { nh.focus({ preventScroll: true }); App.reveal(rows[nextRi]); }
          }
        }
      }
    });

    body.addEventListener('change', e => {
      const ck = e.target.closest('input[data-act="ins-pick"]');
      if (!ck) return;
      const c = App.ctx();
      const sel = pickSet(c);
      const id = ck.dataset.id;
      if (ck.checked) sel.add(id); else sel.delete(id);
      body.querySelectorAll(`input[data-act="ins-pick"][data-id="${CSS.escape(id)}"]`).forEach(x => { x.checked = ck.checked; });
      updateRightPreviewWithToggle(id, ck.checked);
      if (App.isSheetMode ? App.isSheetMode() : innerWidth < 1000) {
        App.toast(ck.checked ? t('insToastAddedCntTpl', { n: fmt(pickedCount(c)) }) : t('insToastRemovedCntTpl', { n: fmt(pickedCount(c)) }), {
          actLabel: '보기',
          onAct: () => {
            if (App.state.sel.insight != null) App.unselect({ restoreFocus: false, animate: false });
            const zr = document.getElementById('z-right');
            if (zr) {
              const top = Math.max(0, Math.round(window.scrollY + zr.getBoundingClientRect().top - 36));
              const beh = (App.motionOn() && Math.abs(top - window.scrollY) <= 1400) ? 'smooth' : 'auto';
              window.scrollTo({ top, behavior: beh });
            }
          },
        });
      } else {
        App.toast(ck.checked ? t('insToastAdded') : t('insToastRemoved'));
      }
    });

    body.addEventListener('toggle', e => {
      const dr = e.target.closest && e.target.closest('details.ins-rev-more');
      if (dr && dr.dataset.revKey) {
        if (dr.open) openRev.add(dr.dataset.revKey); else openRev.delete(dr.dataset.revKey);
        return;
      }
      const d = e.target.closest && e.target.closest('details.ins-omit');
      if (!d) return;
      if (d.open) openOmit.add(d.dataset.cat); else openOmit.delete(d.dataset.cat);
    }, true);
  }

  document.addEventListener('click', e => {
    const pBtn = e.target.closest && e.target.closest('[data-print]');
    if (!pBtn) return;
    const target = document.getElementById(pBtn.dataset.print);
    if (!target || !target.closest('#view-insight')) return;
    const closed = Array.from(target.querySelectorAll('details.ins-rev-more:not([open])'));
    if (!closed.length) return;
    closed.forEach(d => { d.open = true; });
    setTimeout(() => closed.forEach(d => { d.open = false; }), 0);
  }, true);

  // 오른쪽 열(#ev-unselected)과 가운데 열의 공통 단추 위임
  document.addEventListener('click', e => {
    if (App.state.tab !== 'insight') return;
    const a = e.target.closest && e.target.closest('[data-act]');
    if (!a) return;
    const act = a.dataset.act;
    const body = document.querySelector('#view-insight .vbody');
    if (act === 'ins-reset') {
      delete picks[App.state.base];
      refreshList(body);
      refreshRightSimple();
      App.toast(t('insToastReset'));
    } else if (act === 'ins-copy-list') {
      copyList();
    } else if (act === 'ins-copy-rev') {
      copyRev();
    } else if (act === 'ins-copy-card') {
      copyCard();
    } else if (act === 'ins-go-card') {
      e.stopPropagation();
      if (App.state.sel.insight != null) App.unselect({ restoreFocus: false, animate: false });
      const zr = document.getElementById('z-right');
      if (zr) {
        const top = Math.max(0, Math.round(window.scrollY + zr.getBoundingClientRect().top - 36));
        const beh = (App.motionOn() && Math.abs(top - window.scrollY) <= 1400) ? 'smooth' : 'auto';
        window.scrollTo({ top, behavior: beh });
      }
    } else if (act === 'ins-go-top') {
      e.stopPropagation();
      const vwEl = document.getElementById('view-insight');
      if (vwEl) {
        const top = Math.max(0, Math.round(window.scrollY + vwEl.getBoundingClientRect().top - 36));
        const beh = (App.motionOn() && Math.abs(top - window.scrollY) <= 1400) ? 'smooth' : 'auto';
        window.scrollTo({ top, behavior: beh });
      }
    }
  });

  // ---------- 복사 ----------
  const evText = p => (p['근거'] || []).map(g => `${orgN(g['종형ID'])} ${txt.pageText(g['문서'], g['쪽'])}`).join('; ');

  function copySummary(c) {
    const curC = c || App.ctx();
    if (!curC.base) return;
    const cnt = catCounts(curC);
    const total = Object.values(cnt).reduce((a, n) => a + n, 0);
    const pn = pickedCount(curC);
    const summaryLine = t('insCopySumTpl', {
      kind: kindN(curC.baseId),
      total,
      cats: CATS.map(k => `${catLabel(k)} ${cnt[k] || 0}건`).join(', '),
      pn,
    });
    App.copyText(`${summaryLine}\r\n${App.scopeLine()}`, t('insCopySumOk'));
  }

  function copyList() {
    const c = App.ctx();
    const sel = pickSet(c);
    const rows = CATS.flatMap(cat => pts(c).filter(p => p['분류'] === cat && inPurpose(p)).map(p => {
      const cau = cautionOf(c, p);
      return [catLabel(p['분류']), subLabel(p['세부'], p['세부이름']), titleLong(p), p['문장'], cau ? t('insCautionCsvTpl', { kind: cau['종류'] }) : '', head(p), evText(p), p['원문대조'] ? (p['원문대조글'] || ui.FLAG_TEXT) : '', p['구조다름'] ? t('insStructDiff') : '', sel.has(p['포인트ID']) ? t('insAddShort') : ''];
    }));
    App.copyRows(t('insCopyListCols').split(','), rows, { title: t('insCopyListTitleTpl', { purp: purpose ? ` (목적 ${purpose})` : '' }) });
  }

  function copyRev() {
    const c = App.ctx();
    const allowedIds = new Set(pts(c).map(p => p['포인트ID']));
    const rows = [];
    (c.base['개정검토'] || []).forEach(g => g['담보'].filter(d => revInScope(d, c, allowedIds)).forEach(d => {
      const p = S['포인트'][d['포인트ID']];
      const scOrgs = revRowOrgs(d, c);
      rows.push([g['대분류'], g['중분류'], d['담보'], d['급부유형'], scOrgs.length, scOrgs.join(', '), d['우리상태'], p ? evText(p) : '']);
    }));
    App.copyRows(t('insCopyRevCols').split(','), rows, { title: t('insCopyRevTitleTpl', { purp: purpose ? ` (목적 ${purpose})` : '' }) });
  }

  function copyCard() {
    const card = document.getElementById('insight-card');
    if (!card) return;
    const lines = [S['고지'], MARK];
    card.querySelectorAll(':scope > .k, :scope > h3, :scope > .sec, :scope > p, .icd-qa > p, .icd-nb li').forEach(el => {
      const text = el.innerText.replace(/\s+/g, ' ').trim();
      if (text) lines.push(el.matches('.sec') ? `[${text}]` : el.matches('li') ? `- ${text}` : text);
    });
    App.copyText(lines.join('\r\n'), t('insCopyCardOk'));
  }

  // ---------- 상세 패널(#zr-in) ----------
  function sec(title, html, lo) { return `<div class="ev-sec${lo ? ' lo' : ''}">${title ? `<h3>${title}</h3>` : ''}${html}</div>`; }

  function pickPoint(c, id) {
    const p = S['포인트'][id];
    if (!p || !(c.base['포인트'] || []).includes(id)) return null;
    const sid = p['표준담보ID'];
    const relOk = sid && App.cover && App.cover.hasRow(c.baseId, sid);
    const pvList = relOk && App.cover.peerVerdicts ? App.cover.peerVerdicts(c.baseId, sid, c) : null;
    const tvItems = pvList ? pvList.map(({ peer, v }) => {
      if (!v) return '';
      const nm = orgN(peer);
      if (v.kind === 'none') return `<span class="cv-bd"><span>${esc(nm)}</span>${ui.verdict('none', t('grEvHeldOurMissTpl', { miss: App.label('우체국에 없음') }), v.why)}</span>`;
      if (v.kind === 'only') return `<span class="cv-bd"><span>${esc(nm)}</span>${ui.verdict('only', t('grEvMissOurOnly'), v.why)}</span>`;
      return `<span class="cv-bd"><span>${esc(txt.josa(nm, '과'))}</span>${App.cover.chip(v)}</span>`;
    }).filter(Boolean) : [];
    const tableV = tvItems.length <= 4
      ? tvItems.join(' ')
      : `${tvItems.slice(0, 3).join(' ')}<details class="zr-det" style="margin-top:6px"><summary><span>${esc(t('insEvRestPeersTpl', { n: fmt(tvItems.length - 3) }))}</span>${ui.IC.chevD}</summary><div class="zr-det-b"><div class="cv-bds">${tvItems.slice(3).join(' ')}</div></div></details>`;
    const omit = sid ? (c.base['뺀포인트'] || []).filter(o => o['표준담보ID'] === sid) : [];
    const cau = cautionOf(c, p);
    const grJump = sid ? `<div style="margin-top:8px">${ui.btn(App.t('mkEvGraphBtn'), { sm: true, ghost: true, chev: true, attrs: `data-go="graph" data-focus="std:${esc(sid)}"` })}</div>` : '';
    const scBadge = c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
    const sLab = subLabel(p['세부'], p['세부이름']);
    let body = sec('', `<p>${esc(p['문장'])}${scBadge}</p>${cau ? `<p>${ui.verdict('diff')}</p><p class="note">${esc(cautionNote(cau))} ${esc(cau['문장'])}${scBadge}</p>` : ''}${p['주의'] && !(p['문장'] || '').includes(p['주의']) ? `<p class="note">주의: ${esc(p['주의'])}${scBadge}</p>` : ''}
      ${tableV ? `<p class="note" style="margin-top:8px">담보 비교표의 비교 결과: </p><div class="cv-bds">${tableV}</div>` : ''}${grJump}`);
    if (relOk) body += sec('담보 연결 관계', `<div class="ins-rel"></div>${App.cover.relLegend()}`);
    body += sec('근거 문서와 쪽', `<ul class="cv-evl">${(p['근거'] || []).map(g => `<li><b>${esc(fullN(g['종형ID']))}</b> ${evChip(g)}${g['급부명'] ? `<br><span class="note">${esc(g['급부명'])}</span>` : ''}</li>`).join('')}</ul>${(p['근거'] || []).some(g => g['쪽'] == null) ? `<p class="note">${esc(txt.PAGE_WHY)}.</p>` : ''}`, true);
    body += sec('비교 대상 안내', `<p class="note">${esc(head(p))}${scBadge}</p><p class="note">${esc(t('insEvScopeNoteTpl', { total: c.base['범위']['회사수'], n: p['회사수'] }))}</p>`, true);
    if (omit.length) {
      body += sec(t('insEvOmitHead'), `<ul class="cv-evl">${omit.map(o => {
        const osl = subLabel(o['세부']);
        return `<li>${esc(catLabel(o['분류']))}${osl ? `(${esc(osl)})` : ''}: ${esc(reasonText(o['사유']))}</li>`;
      }).join('')}</ul>`, true);
    }
    return {
      kicker: `${catLabel(p['분류'])}${sLab ? `, ${sLab}` : ''}`,
      title: titleLong(p),
      backLabel: t('insEvBackTalk'),
      badges: [ui.scope('base'), pointChip(p, c) || ui.tag(catLabel(p['분류'])), p['구조다름'] ? ui.tag(t('insStructDiff')) : '', (p['목적'] || []).length ? ui.tag(`목적 ${p['목적'].join(', ')}`) : ''].filter(Boolean),
      body,
      after(el) { if (relOk) App.cover.rel(el.querySelector('.ins-rel'), c.baseId, sid); },
    };
  }

  function pickRev(c, gi) {
    const g = (c.base['개정검토'] || [])[gi];
    if (!g) return null;
    const allowedIds = new Set(pts(c).map(p => p['포인트ID']));
    const ds = g['담보'].filter(d => revInScope(d, c, allowedIds));
    const list = ds.length ? ds : g['담보'];
    const items = list.map(d => {
      const p = S['포인트'][d['포인트ID']];
      const scOrgs = revRowOrgs(d, c);
      const holderNote = c.peerScope === 'all'
        ? `${esc(t('insHoldersAllHead'))}${d['가진상대수']}${esc(t('insOrgUnit'))}(${esc(txt.peerNamesEtc(d['가진상대'], 3))})`
        : `${esc(t('insHoldersScopeHead'))}${scOrgs.length}${esc(t('insOrgUnit'))}(${esc(txt.peerNamesEtc(scOrgs, 3))})${esc(t('insHoldersTotalHead'))}${d['가진상대수']}${esc(t('insOrgUnit'))}`;
      return `<li><b>${esc(d['담보'])}</b> ${ui.verdict('none')}${c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : ''}<br><span class="note">${holderNote}, ${esc(t('insOurStatusPrefix'))}${esc(d['우리상태'])}</span>${p ? `<p>${esc(p['문장'])}</p><div class="ins-evc">${(p['근거'] || []).map(evChip).join('')}</div>` : ''}</li>`;
    }).join('');
    return {
      kicker: t('insEvMissKicker'),
      title: g['중분류'],
      backLabel: t('insEvBackTalk'),
      badges: [ui.scope('base'), ui.tag(g['대분류']), ui.tag(`담보 ${list.length}`), c.peerScope !== 'all' ? ui.fullScopeTag() : ''].filter(Boolean),
      body: sec('', `<p>${esc(t('insEvMissCountTpl', { mid: txt.josa(g['중분류'], '은'), n: list.length, narrow: g['좁은담보만수'] ? t('insEvMissNarrowTpl', { n: g['좁은담보만수'] }) : '' }))}</p>`)
        + sec('담보', `<ul class="cv-evl">${items}</ul>`)
        + sec('', `<p class="note">${esc(t('insEvMissRuleNote'))}</p>${list.map(d => `<button type="button" class="btn sm" data-act="cv-goto" data-sid="${esc(d['표준담보ID'])}">${esc(d['담보'])} 비교표에서 보기${ui.IC.chevR}</button>`).join(' ')}`, true),
    };
  }

  function pick(key, c) {
    if (key.startsWith('p:')) return pickPoint(c, key.slice(2));
    if (key.startsWith('r:')) return pickRev(c, +key.slice(2));
    return null;
  }

  function evidence(c) {
    if (!c.base) return null;
    const cnt = catCounts(c);
    const total = Object.values(cnt).reduce((a, n) => a + n, 0);
    return {
      kicker: '읽는 법', title: t('insEvGuideTitle'), badges: [ui.scope('base')],
      body: sec('분류별 집계', ui.eq({ total: { t: '인사이트', n: total }, parts: CATS.map(k => ({ t: catLabel(k), n: cnt[k] || 0 })), tail: '건' })
          + `<p class="note">${esc(t('insEvGuideOmitTpl', { n: (c.base['뺀포인트'] || []).length }))}</p>`)
        + sec(t('insEvGuideDefaultTitle'), `<p class="note">${esc(t('insEvGuideDefaultBody'))}</p>`)
        + sec(t('insEvGuideBodyTitle'), `<p class="note">${esc(t('insEvGuideBodyTpl', { mark: MARK }))}</p>`)
        + sec(t('insEvGuideVerdictTitle'), App.ev.legend(), true),
    };
  }

  ui.registerLegend('insight', 'legendVerdictTitle', c => {
    const spec = evidence(c);
    return spec && spec.body ? spec.body : App.ev.legend();
  });

  function focus(key, body) {
    if (key === 'card') {
      if (App.state.sel.insight != null) App.unselect({ restoreFocus: false, animate: false });
      const card = document.getElementById('insight-card');
      if (card) App.scrollInZone(card);
      return;
    }
    const el = key === 'rev' ? (body && body.querySelector('#ins-rev')) : null;
    if (el) App.scrollInZone(el);
  }

  // 인수기준 비교 탭에서 목적을 바꾸면 비교 요약지의 구성 요약을 고친다
  document.addEventListener('c4:card', () => {
    if (App.state.tab !== 'insight') return;
    refreshRightSimple();
  });

  function enter(body) {
    refreshRightSimple();
    if (body && App.motionOn()) {
      body.classList.remove('ins-enter');
      void body.offsetWidth;
      body.classList.add('ins-enter');
      clearTimeout(body._insT);
      body._insT = setTimeout(() => body.classList.remove('ins-enter'), 680);
    }
    const card = document.getElementById('insight-card');
    if (card && App.motionOn()) { card.classList.remove('icd-in'); void card.offsetWidth; card.classList.add('icd-in'); }
  }

  return {
    id: 'insight',
    layout: 'three',
    kicker: '인사이트와 산출물',
    renderZones,
    renderDefaultRight,
    copySummary,
    pick,
    evidence,
    focus,
    enter,
  };
})());
