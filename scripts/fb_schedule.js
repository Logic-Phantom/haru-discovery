// 하루발견 프로필 예약 도우미. 크롬 확장(javascript_tool)으로 facebook.com/me 에 넣어 쓴다. 절차: CLAUDE.md
// 날짜·07:00·전체 공개·제목·카드 수·본문 1번이 모두 맞을 때만 "예약"을 누른다. 하나라도 다르면 STOP 을 돌려주고 멈춘다.
window.H = {
  w: ms => new Promise(r => setTimeout(r, ms)),
  vis: e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !e.closest('[aria-hidden=true]') },
  all: s => [...document.querySelectorAll(s)].filter(H.vis),
  btn: re => H.all('[role=button]').find(e => re.test((e.innerText || '').trim()) || re.test(e.getAttribute('aria-label') || '')),
  dlg: () => H.all('[role=dialog]').map(d => d.innerText).join('\n---\n'),
  // 버튼이 나타날 때까지 최대 15초 기다린다. 화면 전환이 느린 날 고정 대기로는 놓친다
  wait: async re => { for (let i = 0; i < 30; i++) { const b = H.btn(re); if (b) return b; await H.w(500) } throw new Error('STOP 버튼 없음 ' + re) },
  focus: async () => {
    for (let i = 0; i < 20; i++) {
      const t = H.all('[role=dialog] [role=textbox]')[0], n = H.btn(/^다음$/);
      if (t && n && n.getAttribute('aria-disabled') !== 'true') { t.focus(); return 'ready ' + t.innerText.trim().length }
      await H.w(500);
    }
    return 'NOT READY';
  },
  prep: async (y, m, d) => {
    (await H.wait(/^다음$/)).click(); await H.w(2500);
    (await H.wait(/예약 옵션/)).click(); await H.w(2500);
    (await H.wait(/^날짜 선택 도구 열기/)).click(); await H.w(1500);
    const find = () => H.all('[role=gridcell]').find(e => e.textContent.includes(`${y}년 ${m}월 ${d}일`) && e.getAttribute('aria-disabled') !== 'true');
    let c = find();
    for (let i = 0; i < 2 && !c; i++) { const n = H.btn(/^다음 달$/); if (n) n.click(); await H.w(1000); c = find() }
    if (!c) return 'NO DATE (예약할 수 없는 날)';
    c.click(); await H.w(1000);
    const b = H.all('[role=dialog] input[role=combobox]'), x = b[b.length - 1];
    x.focus(); x.click(); await H.w(500); x.select();
    return 'date ' + b.map(e => e.value).join(' / ');
  },
  fin: async (m, d, title, n) => {
    const o = H.all('[role=option]').find(e => e.textContent.trim() === '07 00');
    if (!o) return 'STOP 07 00 항목 없음';
    o.click(); await H.w(800);
    H.btn(/^완료$/).click(); await H.w(2000);
    const tomorrow = new Date(Date.now() + 864e5);
    const isTomorrow = tomorrow.getMonth() + 1 === m && tomorrow.getDate() === d;
    const check = s => ({
      date: s.includes(`${m}월 ${d}일 오전 7:00`) || (isTomorrow && /내일[^\n]*오전 7:00/.test(s)),
      public: /게시물 공개 대상\s+전체 공개/.test(s), title: s.includes(title), cards: s.includes(`+${n}장`),
      once: s.split('#하루발견').length === 2, button: !!H.btn(/^예약$/),
    });
    // 화면이 바뀌는 동안 본문이 0번이나 2번으로 읽힐 수 있어, 두 번 연속 모두 맞을 때까지 최대 8초 다시 읽는다. 조건은 그대로다
    let ok, good = 0;
    for (let i = 0; i < 16 && good < 2; i++) {
      ok = check(H.dlg());
      good = Object.values(ok).every(Boolean) ? good + 1 : 0;
      if (good < 2) await H.w(500);
    }
    if (good < 2) return 'STOP ' + JSON.stringify(ok);
    H.btn(/^예약$/).click();
    for (let i = 0; i < 30; i++) { await H.w(700); if (!H.all('[role=dialog]').length) break }
    await H.w(2000);
    return `SCHEDULED ${m}/${d} dialogs=${H.all('[role=dialog]').length} alerts=` + [...document.querySelectorAll('[role=alert]')].map(e => e.innerText).join('|').slice(0, 150);
  },
};
'H ready';
