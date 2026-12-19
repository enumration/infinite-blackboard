(() => {
  'use strict';
  const board = document.querySelector('#board');
  // Every non-inline figure can be resized, even inside proof, pinbox or math.
  // For block TikZ use the viewport-relative display width, not the PDF's
  // physical page dimensions (which may include blank page geometry).
  function initFigureSizing() {
    const candidates = board.querySelectorAll('figure, .rendered-tikz-block, .rendered-math-image-block, .blackboard-math-block');
    let ordinal = 0;
    candidates.forEach(container => {
      if (container.closest('.inline-rendered-fragment'))return;
      // A figure may wrap a rendered TikZ/math block. Only the innermost
      // owner gets controls, otherwise two '図の大きさ' buttons overlap.
      if (!container.classList.contains('rendered-tikz-block') &&
          !container.classList.contains('rendered-math-image-block') &&
          container.querySelector('.rendered-tikz-block img, .rendered-math-image-block img'))return;
      // Do not skip an image block merely because it has both classes:
      // closest() includes the element itself. This previously left math
      // images without zoom controls or font-relative sizing.
      if (container.classList.contains('blackboard-math-block') &&
          !container.classList.contains('rendered-math-image-block') &&
          container.parentElement?.closest('.rendered-math-image-block'))return;
      const imgs = [...container.querySelectorAll('img')].filter(img =>
        !img.closest('.inline-rendered-fragment') &&
        (img.closest('figure') === container || img.closest('.rendered-tikz-block') === container ||
         img.closest('.rendered-math-image-block') === container || img.parentElement === container));
      if (!imgs.length)return;
      if (container.querySelector('.figure-size-controls'))return;
      const img=imgs[0], index=ordinal++;
      const blockTikz=img.classList.contains('tikz-image');
      const mathImage=img.classList.contains('rendered-math-image') ||
                      container.classList.contains('rendered-math-image-block');
      if(blockTikz && !mathImage)container.classList.add('blackboard-wide-tikz');
      container.classList.add('blackboard-resizable-figure');
      const controls=document.createElement('div');controls.className='figure-size-controls';
      const toggle=document.createElement('button');toggle.type='button';toggle.textContent='図の大きさ';
      toggle.setAttribute('aria-expanded','false');
      const range=document.createElement('input');range.type='range';range.min='20';range.max='600';range.step='5';range.value='100';range.hidden=true;
      range.setAttribute('aria-label','図の大きさ');
      const value=document.createElement('output');value.textContent='100%';value.hidden=true;
      const reset=document.createElement('button');reset.type='button';reset.textContent='初期化';reset.hidden=true;
      controls.append(toggle,range,value,reset);
      container.prepend(controls);
      const key=`infinite-blackboard-figure-size-v2:${location.pathname}:${container.id||index}`;
      let scale=100;
      try {const saved=Number(localStorage.getItem(key));if(saved>=20&&saved<=600)scale=saved;} catch(_) {}
      range.value=String(scale);
      let authorWidth=null;
      function adjust() {
        if(!img.complete || !img.naturalWidth)return;
        if(mathImage) {
          // A standalone TeX equation is authored at 10pt, while the lecture
          // body may be 12--70pt. Width in em follows the text size exactly;
          // it must not be expanded to 85% of the blackboard like a diagram.
          const pdfWidth=Number(img.dataset.tikzPdfWidthPt||'0');
          const rasterDpi=Number(img.dataset.tikzRasterDpi||'0');
          const fallbackPt=rasterDpi>0 ? img.naturalWidth*72/rasterDpi
                                      : img.naturalWidth*72/96;
          const widthPt=pdfWidth>0 ? pdfWidth : fallbackPt;
          // A 10pt standalone math PDF must be readable at presentation
          // sizes (12--70pt). The former factor 2.2 left matrices/cases tiny.
          // A 4x baseline, with a modest minimum for small formulas and an
          // upper bound for exceptionally long equations, preserves aspect.
          const widthEm=Math.max(12,Math.min(72,widthPt/10*4.0));
          const zoom=scale/100;
          // min() preserves proportions on narrower viewports, while an
          // explicit zoom above 100% permits horizontal scrolling.
          img.style.width=zoom>1
            ? `${(widthEm*zoom).toFixed(3)}em`
            : `min(100%, ${(widthEm*zoom).toFixed(3)}em)`;
          img.style.maxWidth='none';
        } else if(blockTikz) {
          img.style.width=`${(85*scale/100).toFixed(2)}%`;
          img.style.maxWidth='none';
        } else {
          if(authorWidth===null){
            // Preserve explicit includegraphics dimensions at the default zoom.
            authorWidth=img.getBoundingClientRect().width || img.naturalWidth;
          }
          img.style.width=`${Math.round(authorWidth*scale/100)}px`;
          img.style.maxWidth='none';
        }
        img.style.height='auto';img.style.maxHeight='none';
        value.textContent=`${scale}%`;
      }
      toggle.addEventListener('click',()=>{
        const visible=range.hidden;range.hidden=!visible;value.hidden=!visible;reset.hidden=!visible;
        toggle.setAttribute('aria-expanded',String(visible));
      });
      range.addEventListener('input',()=>{
        scale=Number(range.value);adjust();
        try{localStorage.setItem(key,String(scale));}catch(_){}
      });
      reset.addEventListener('click',()=>{
        scale=100;range.value='100';adjust();
        try{localStorage.removeItem(key);}catch(_){}
      });
      if(img.complete)adjust();else img.addEventListener('load',adjust,{once:true});
    });
  }
  initFigureSizing();
  // TikZ standalone renders at 10pt, independently from the presentation
  // font.  Match one TeX 10pt em to one HTML em, so inline diagram labels
  // grow with the prose instead of remaining tiny 10pt drawings.
  // Raster pixels are converted back to TeX points using their actual DPI.
  function initInlineTikzSizing() {
    board.querySelectorAll('.inline-rendered-fragment img.tikz-image').forEach(img => {
      function adjust() {
        if (!img.naturalWidth)return;
        const dpi=Number(img.dataset.tikzRasterDpi||'0');
        // SVG intrinsic CSS pixels resolve at 96px/in. A 10pt TeX em
        // corresponds to 13.333px in that coordinate system.
        const pdfWidth=Number(img.dataset.tikzPdfWidthPt||'0');
        const widthInTeXPoints=pdfWidth>0
          ? pdfWidth
          : dpi>0 ? img.naturalWidth*72/dpi : img.naturalWidth*72/96;
        const emWidth=widthInTeXPoints/10;
        if (!Number.isFinite(emWidth) || emWidth<=0)return;
        img.style.width=`${Math.round(emWidth*1000)/1000}em`;
        img.style.height='auto';
      }
      if(img.complete)adjust();else img.addEventListener('load',adjust,{once:true});
    });
  }
  initInlineTikzSizing();
  const toc = document.querySelector('#toc-links');
  const pinsLayer = document.querySelector('#pins-layer');
  const status = document.querySelector('#pin-status');
  const events = [...board.querySelectorAll('.pin-event')];
  const folds = [...board.querySelectorAll('details.fold-block')];
  const foldAllButton = document.querySelector('#fold-all');
  let printFoldStates = null;
  function updateFoldButton() {
    if(!folds.length) {foldAllButton.hidden=true;return;}
    foldAllButton.textContent=folds.every(f=>f.open) ? '証明・詳細を閉じる' : '証明・詳細を展開';
  }
  folds.forEach(f => f.addEventListener('toggle', () => {updateFoldButton();requestUpdate();}));
  foldAllButton.addEventListener('click', () => {
    const expand=folds.some(f=>!f.open);
    folds.forEach(f=>f.open=expand);
    updateFoldButton();
    requestUpdate();
  });
  addEventListener('beforeprint', () => {
    printSectionStates=sections.map(sec=>sec.dataset.collapsed !== 'true');
    sections.forEach(sec=>setSectionOpen(sec,true,false));
    printFoldStates=folds.map(f=>f.open);
    folds.forEach(f=>f.open=true);
  });
  addEventListener('afterprint', () => {
    if(printSectionStates) sections.forEach((sec,i)=>setSectionOpen(sec,printSectionStates[i],false));
    printSectionStates=null;updateSectionButton();
    if(printFoldStates) folds.forEach((f,i)=>f.open=printFoldStates[i]);
    printFoldStates=null;
    requestUpdate();
  });
  const blocks = new Map();
  const manual = new Set();
  const automatic = new Set();
  const dismissed = new Set();
  const cards = new Map();
  const memoCards = new Map();
  const getWindowCard = id => cards.get(id) || memoCards.get(id);
  const geometry = new Map();
  const sections = [...board.querySelectorAll('section.level1, section.level2')];
  const sectionToggleAll = document.querySelector('#section-all');
  let printSectionStates = null;
  function directHeading(sec) {
    return [...sec.children].find(el => el.matches('h1,h2'));
  }
  function updateSectionButton() {
    if (!sections.length) {sectionToggleAll.hidden = true;return;}
    sectionToggleAll.textContent = sections.some(sec => sec.dataset.collapsed === 'true')
      ? '章をすべて開く' : '章をすべて閉じる';
  }
  function setSectionOpen(sec, open, repaint = true) {
    const content = [...sec.children].find(el => el.classList.contains('section-body'));
    const button = directHeading(sec)?.querySelector('.section-fold-toggle');
    if (!content || !button) return;
    content.hidden = !open;
    sec.dataset.collapsed = String(!open);
    button.setAttribute('aria-expanded', String(open));
    button.setAttribute('aria-label', `${sec.dataset.sectionTitle}${open ? ' を折りたたむ' : ' を展開する'}`);
    button.title = open ? '本文を折りたたむ' : '本文を展開する';
    button.textContent = open ? '− 折りたたむ' : '+ 展開する';
    if (repaint) {updateSectionButton();requestUpdate();}
  }
  function initSectionFolds() {
    for (const sec of sections) {
      const heading = directHeading(sec);
      if (!heading) continue;
      sec.dataset.sectionTitle = heading.textContent.trim();
      const body = document.createElement('div');
      body.className = 'section-body';
      while (heading.nextSibling) body.appendChild(heading.nextSibling);
      sec.appendChild(body);
      const toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = 'section-fold-toggle';
      toggle.addEventListener('click', () => setSectionOpen(sec, sec.dataset.collapsed === 'true'));
      heading.append(toggle);
      setSectionOpen(sec, true, false);
    }
    updateSectionButton();
  }
  sectionToggleAll.addEventListener('click', () => {
    const expand = sections.some(sec => sec.dataset.collapsed === 'true');
    for (const sec of sections) setSectionOpen(sec, expand, false);
    updateSectionButton();requestUpdate();
  });
  const root = document.documentElement;
  const settingsPanel = document.querySelector('#settings-panel');
  const defaults = {
    dark: {page:'#0c1916',ink:'#e8f3ed',accent:'#91e2c4'},
    light: {page:'#f9faf6',ink:'#172820',accent:'#146d58'}
  };
  // v2 uses typographical pt for the board; v1 stored CSS px.
  const storageKey = 'infinite-blackboard-display-v2';
  const legacyStorageKey = 'infinite-blackboard-display-v1';
  const bodyFontStacks = Object.freeze({
    standard:'ui-sans-serif,system-ui,-apple-system,"Hiragino Kaku Gothic ProN","Yu Gothic","Noto Sans CJK JP",sans-serif',
    gothic:'"Hiragino Kaku Gothic ProN","Hiragino Sans","Yu Gothic","Noto Sans CJK JP","Meiryo",sans-serif',
    mincho:'"Hiragino Mincho ProN","Yu Mincho","Noto Serif CJK JP","MS Mincho",serif',
    serif:'Georgia,"Times New Roman","Hiragino Mincho ProN","Yu Mincho",serif',
    sans:'Arial,"Helvetica Neue","Hiragino Kaku Gothic ProN","Yu Gothic",sans-serif'
  });
  const mathFontStacks = Object.freeze({
    standard:'"STIX Two Math","Cambria Math","Latin Modern Math",serif',
    stix:'"STIX Two Math","STIX Math","Cambria Math",serif',
    latinmodern:'"Latin Modern Math","STIX Two Math","Cambria Math",serif',
    cambria:'"Cambria Math","STIX Two Math","Latin Modern Math",serif'
  });
  const fontBounds = {board:[12,70],pin:[12,36]};
  const widthBounds = [45,100];
  const mathGapBounds = [40,180]; // hundredths of an em
  const colorIsValid = value => typeof value === 'string' && /^#[0-9a-fA-F]{6}$/.test(value);
  const clampNumber = (value,min,max,fallback) => Number.isFinite(Number(value)) ? Math.min(max,Math.max(min,Math.round(Number(value)))) : fallback;
  function loadSettings() {
    const initial = {theme:'dark',board:20,pin:17,rightEdge:78,mathGap:70,bodyFont:'standard',mathFont:'standard',citationStyle:'author-year',citeDefault:'parenthetical',citationTooltips:true,footnoteTooltips:true,popupsEnabled:true,colors:{dark:{...defaults.dark},light:{...defaults.light}}};
    try {
      const current = localStorage.getItem(storageKey);
      const migrated = current === null;
      const saved = JSON.parse(current ?? localStorage.getItem(legacyStorageKey) ?? 'null');
      if(!saved || typeof saved !== 'object') return initial;
      if(['dark','light'].includes(saved.theme)) initial.theme=saved.theme;
      // 1 CSS px = 0.75 pt. Keep previously chosen visual sizes approximately intact.
      initial.board=clampNumber(migrated ? Number(saved.board)*0.75 : saved.board,12,70,20);
      initial.pin=clampNumber(saved.pin,12,36,17);
      initial.rightEdge=clampNumber(saved.rightEdge,...widthBounds,78);
      initial.mathGap=clampNumber(saved.mathGap,...mathGapBounds,70);
      if(Object.hasOwn(bodyFontStacks,saved.bodyFont)) initial.bodyFont=saved.bodyFont;
      if(Object.hasOwn(mathFontStacks,saved.mathFont)) initial.mathFont=saved.mathFont;
      if(['author-year','numeric'].includes(saved.citationStyle)) initial.citationStyle=saved.citationStyle;
      if(['parenthetical','textual'].includes(saved.citeDefault)) initial.citeDefault=saved.citeDefault;
      if(typeof saved.citationTooltips==='boolean') initial.citationTooltips=saved.citationTooltips;
      if(typeof saved.footnoteTooltips==='boolean') initial.footnoteTooltips=saved.footnoteTooltips;
      if(typeof saved.popupsEnabled==='boolean') initial.popupsEnabled=saved.popupsEnabled;
      for(const mode of ['dark','light']) for(const k of ['page','ink','accent']) {
        if(colorIsValid(saved.colors?.[mode]?.[k])) initial.colors[mode][k]=saved.colors[mode][k];
      }
    } catch (_) {} // Browsers may disallow localStorage on file:// URLs.
    return initial;
  }
  const settings = loadSettings();
  const pinFontOffsets = new Map();
  function saveSettings() {try {localStorage.setItem(storageKey,JSON.stringify(settings));} catch (_) {}}
  function refreshPinFonts() {for(const id of [...cards.keys(), ...memoCards.keys()]) updatePinFont(id);}
  function updatePinFont(id) {
    const card=getWindowCard(id);
    if(!card) return;
    const px=clampNumber(settings.pin+(pinFontOffsets.get(id)||0),12,44,settings.pin);
    card.style.setProperty('--pin-font-size',`${px}px`);
    for(const control of card.querySelectorAll('[data-size-step]')) {
      control.title=`この固定ウィンドウの文字サイズ：${px}px（${control.dataset.sizeStep==='-2'?'縮小':'拡大'}）`;
      control.disabled=Number(control.dataset.sizeStep)<0 ? px<=12 : px>=44;
    }
  }
  function applySettings() {
    root.dataset.theme=settings.theme;
    root.style.setProperty('--board-font-size',`${settings.board}pt`);
    root.style.setProperty('--pin-font-size',`${settings.pin}px`);
    root.style.setProperty('--board-right-edge',`${settings.rightEdge}vw`);
    root.style.setProperty('--math-block-gap',`${(settings.mathGap/100).toFixed(2)}em`);
    root.style.setProperty('--body-font-stack',bodyFontStacks[settings.bodyFont]);
    root.style.setProperty('--math-font-stack',mathFontStacks[settings.mathFont]);
    document.querySelector('#body-font-family').value=settings.bodyFont;
    document.querySelector('#math-font-family').value=settings.mathFont;
    for(const k of ['page','ink','accent']) root.style.setProperty(`--${k}`,settings.colors[settings.theme][k]);
    document.querySelector('#board-font-size').value=String(settings.board);
    document.querySelector('#board-font-value').textContent=`${settings.board} pt`;
    document.querySelector('#pin-font-size').value=String(settings.pin);
    document.querySelector('#pin-font-value').textContent=`${settings.pin} px`;
    document.querySelector('#board-right-edge').value=String(settings.rightEdge);
    document.querySelector('#board-right-value').textContent=`${settings.rightEdge}%`;
    document.querySelector('#math-gap').value=String(settings.mathGap);
    document.querySelector('#math-gap-value').textContent=`${(settings.mathGap/100).toFixed(2)} em`;
    for(const k of ['page','ink','accent']) document.querySelector(`#color-${k}`).value=settings.colors[settings.theme][k];
    document.querySelector('#theme-toggle').textContent=settings.theme==='dark'?'明暗切替（暗）':'明暗切替（明）';
    document.querySelector('#citation-style').value=settings.citationStyle;
    document.querySelector('#cite-default').value=settings.citeDefault;
    document.querySelector('#citation-tooltips').checked=settings.citationTooltips;
    document.querySelector('#footnote-tooltips').checked=settings.footnoteTooltips;
    document.querySelector('#popups-enabled').checked=settings.popupsEnabled;
    document.querySelector('#citation-tooltips').disabled=!settings.popupsEnabled;
    document.querySelector('#footnote-tooltips').disabled=!settings.popupsEnabled;
    renderCitationLabels();
    refreshPinFonts();
    requestUpdate();
  }
  function setPanel(open) {
    settingsPanel.hidden=!open;
    document.querySelector('#settings-toggle').setAttribute('aria-expanded',String(open));
  }

  let previousPassedEvents = new Set();
  let zIndex = 1;
  let nextPosition = 0;
  let scheduled = false;

  const clamp = (value, lo, hi) => Math.max(lo, Math.min(value, Math.max(lo, hi)));
  const minWidth = () => Math.min(245, Math.max(160, innerWidth - 16));
  const minHeight = () => Math.min(145, Math.max(90, innerHeight - 16));
  const activeIds = () => [...new Set([...automatic, ...manual])]
    .filter(id => blocks.has(id) && (manual.has(id) || !dismissed.has(id)));
  const buttonOf = id => blocks.get(id)?.button;

  function initialGeometry() {
    const number = nextPosition++;
    const width = Math.min(385, Math.max(minWidth(), Math.round(innerWidth * .31)), innerWidth - 16);
    const height = Math.min(290, Math.max(minHeight(), Math.round(innerHeight * .31)), innerHeight - 16);
    return {
      width, height,
      x: clamp(innerWidth - width - 22 - (number % 3) * 24, 8, innerWidth - width - 8),
      y: clamp(235 + (number % 5) * 56, 8, innerHeight - height - 8)
    };
  }
  function fitGeometry(g) {
    g.width = clamp(g.width, minWidth(), Math.max(minWidth(), innerWidth - 16));
    g.height = clamp(g.height, minHeight(), Math.max(minHeight(), innerHeight - 16));
    g.x = clamp(g.x, 8, innerWidth - g.width - 8);
    g.y = clamp(g.y, 8, innerHeight - g.height - 8);
    return g;
  }
  function applyGeometry(id) {
    const card = getWindowCard(id);
    const g = geometry.get(id);
    if (!card || !g) return;
    fitGeometry(g);
    card.style.left = `${g.x}px`;
    card.style.top = `${g.y}px`;
    card.style.width = `${g.width}px`;
    card.style.height = `${g.height}px`;
  }
  function raise(card) {card.style.zIndex = String(++zIndex);}

  function setupPointerInteraction(handle, id, mode) {
    handle.addEventListener('pointerdown', event => {
      if (event.button !== 0 || !getWindowCard(id)) return;
      event.preventDefault();
      const card = getWindowCard(id);
      raise(card);
      const original = {...geometry.get(id)};
      const x0 = event.clientX, y0 = event.clientY;
      document.body.classList.add('pin-interacting');
      handle.setPointerCapture(event.pointerId);
      function move(e) {
        if (e.pointerId !== event.pointerId) return;
        const dx = e.clientX - x0, dy = e.clientY - y0;
        const g = geometry.get(id);
        if (mode === 'drag') {
          g.x = original.x + dx;
          g.y = original.y + dy;
        } else {
          g.width = original.width + dx;
          g.height = original.height + dy;
        }
        applyGeometry(id);
      }
      function finish(e) {
        if (e.pointerId !== event.pointerId) return;
        handle.removeEventListener('pointermove', move);
        handle.removeEventListener('pointerup', finish);
        handle.removeEventListener('pointercancel', finish);
        document.body.classList.remove('pin-interacting');
        if (memoCards.has(id)) saveMemos();
        if (handle.hasPointerCapture(e.pointerId)) handle.releasePointerCapture(e.pointerId);
      }
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', finish);
      handle.addEventListener('pointercancel', finish);
    });
  }

  function createCard(id) {
    const {kind, source} = blocks.get(id);
    const card = document.createElement('div');
    card.className = 'pinned-card';
    card.dataset.pinId = id;
    card.setAttribute('role', 'region');
    card.setAttribute('aria-label', `${kind}: ${id}`);
    const header = document.createElement('div');
    header.className = 'pinned-card-header';
    const drag = document.createElement('div');
    drag.className = 'pin-drag-handle';
    drag.textContent = `${kind} · ${id}`;
    drag.title = 'ドラッグして移動';
    const controls = document.createElement('div');
    controls.className = 'pin-controls';
    const reset = document.createElement('button');
    reset.className = 'pin-control'; reset.type = 'button';
    reset.textContent = '↺'; reset.title = '位置とサイズを初期化';
    reset.setAttribute('aria-label', `${id} の位置とサイズを初期化`);
    reset.addEventListener('click', () => {
      geometry.set(id, initialGeometry());
      applyGeometry(id);
      raise(card);
    });
    const close = document.createElement('button');
    close.className = 'pin-control'; close.type = 'button';
    close.textContent = '×'; close.title = '固定を解除';
    close.setAttribute('aria-label', `${id} の固定を解除`);
    close.addEventListener('click', () => {
      manual.delete(id);
      dismissed.add(id);
      syncPins();
    });
    const smaller = document.createElement('button');
    smaller.className='pin-control pin-font-button';smaller.type='button';smaller.textContent='A−';
    smaller.dataset.sizeStep='-2';smaller.setAttribute('aria-label',`${id} の文字を縮小`);
    smaller.addEventListener('click',()=>{
      const current=clampNumber(settings.pin+(pinFontOffsets.get(id)||0),12,44,settings.pin);
      pinFontOffsets.set(id,clampNumber(current-2,12,44,current)-settings.pin);
      updatePinFont(id);
    });
    const larger = document.createElement('button');
    larger.className='pin-control pin-font-button';larger.type='button';larger.textContent='A+';
    larger.dataset.sizeStep='2';larger.setAttribute('aria-label',`${id} の文字を拡大`);
    larger.addEventListener('click',()=>{
      const current=clampNumber(settings.pin+(pinFontOffsets.get(id)||0),12,44,settings.pin);
      pinFontOffsets.set(id,clampNumber(current+2,12,44,current)-settings.pin);
      updatePinFont(id);
    });
    controls.append(smaller,larger,reset,close);
    header.append(drag, controls);
    const content = document.createElement('div');
    content.className = 'pinned-content';
    // Clone the already-parsed MathML nodes, preserving namespaces and avoiding
    // MathJax's asynchronous typesetting and duplicate-ID problems.
    const clone = source.cloneNode(true);
    clone.removeAttribute('id');
    clone.querySelectorAll('[id]').forEach(el => el.removeAttribute('id'));
    clone.querySelectorAll('.pin-add').forEach(el => el.remove());
    content.append(clone);
    const resize = document.createElement('div');
    resize.className = 'pin-resize-handle';
    resize.setAttribute('role','separator');
    resize.setAttribute('aria-label','ドラッグしてサイズを変更');
    resize.title = 'ドラッグしてサイズを変更';
    card.append(header,content,resize);
    cards.set(id,card);
    if(!geometry.has(id)) geometry.set(id,initialGeometry());
    pinsLayer.append(card);
    applyGeometry(id);
    updatePinFont(id);
    raise(card);
    setupPointerInteraction(drag,id,'drag');
    setupPointerInteraction(resize,id,'resize');
    card.addEventListener('pointerdown',() => raise(card));
  }


  // Ad-hoc presentation notes: stored in this browser, never in the LaTeX source.
  // Input is inserted only as textContent or passed to an offline TeX renderer,
  // not interpreted as HTML. MathJax SVG output needs no external font files.
  const memoToggle = document.getElementById('memo-toggle');
  const memoMenu = document.getElementById('memo-menu');
  const memoList = document.getElementById('memo-list');
  const memoRecords = new Map();
  let memoSerial = 0;
  const memoStorageKey = 'infinite-blackboard-memos-v1:' + location.pathname;
  let memoPersistence = 'unavailable';
  const memoTimers = new Map();
  const memoEpoch = new Map();
  function memoSummary() {
    document.querySelector('#memo-save-status').textContent = memoPersistence==='saved'
      ? 'このブラウザに自動保存します。HTMLファイル自体には書き込みません。'
      : 'ブラウザの制限により自動保存はできません。メモ内の「コピー」で控えてください。';
  }
  function saveMemos() {
    const data = [...memoRecords.values()].map(m=>({...m,geometry:geometry.get(m.id) || null}));
    try {localStorage.setItem(memoStorageKey,JSON.stringify(data));memoPersistence='saved';}
    catch (_) {memoPersistence='unavailable';}
    memoSummary();
  }
  function restoreMemos() {
    try {
      const data=JSON.parse(localStorage.getItem(memoStorageKey)||'[]');
      if(!Array.isArray(data)) return;
      for(const entry of data.slice(0,40)) {
        if(!entry || typeof entry.id!=='string' || !/^user-memo-\d+$/.test(entry.id)) continue;
        if(memoRecords.has(entry.id)) continue;
        const index=Number(entry.id.replace('user-memo-',''));
        memoSerial=Math.max(memoSerial,index);
        memoRecords.set(entry.id,{id:entry.id,title:String(entry.title||`メモ ${index}`).slice(0,120),text:String(entry.text||'').slice(0,20000),open:!!entry.open});
        if(entry.geometry && Object.values(entry.geometry).every(v=>typeof v==='number'&&Number.isFinite(v)))
          geometry.set(entry.id,{...entry.geometry});
      }
      memoPersistence='saved';
    } catch (_) {memoPersistence='unavailable';}
  }
  function parseMemoMath(source) {
    // $$...$$, \[...\] (display) and $...$, \(...\) (inline).
    const re=/\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\]|(?<!\\)\$(?!\$)[^$\n]+?(?<!\\)\$/g;
    const result=[];let cursor=0;let match;
    while((match=re.exec(source))!==null) {
      if(match.index>cursor) result.push({text:source.slice(cursor,match.index)});
      const raw=match[0];const display=raw.startsWith('$$')||raw.startsWith('\\[');
      const delimLength=raw.startsWith('$$')||raw.startsWith('\\[')||raw.startsWith('\\(')?2:1;
      result.push({tex:raw.slice(delimLength,-delimLength),display});
      cursor=re.lastIndex;
    }
    if(cursor<source.length) result.push({text:source.slice(cursor)});
    return result;
  }
  async function renderMemo(memo) {
    const card=memoCards.get(memo.id);
    if(!card) return;
    const output=card.querySelector('.memo-rendered');
    const epoch=(memoEpoch.get(memo.id)||0)+1;
    memoEpoch.set(memo.id,epoch);
    const frag=document.createDocumentFragment();
    try {
      if(!window.MathJax?.tex2svgPromise) throw new Error('数式描画機能を読み込めません');
      await window.MathJax.startup.promise;
      for(const item of parseMemoMath(memo.text)) {
        if(memoEpoch.get(memo.id)!==epoch) return;
        if(Object.hasOwn(item,'text')) {
          const span=document.createElement('span');span.className='memo-plain';
          span.textContent=item.text;frag.append(span);
        } else {
          const span=document.createElement(item.display?'div':'span');
          span.className=item.display?'memo-display-math':'memo-inline-math';
          try {
            const rendered=await window.MathJax.tex2svgPromise(item.tex,{display:item.display});
            span.append(rendered);
          } catch (err) {
            span.className='memo-math-error';
            span.textContent=(item.display?'$$':'$')+item.tex+(item.display?'$$':'$');
            span.title='数式の解釈に失敗しました: '+String(err).slice(0,250);
          }
          frag.append(span);
        }
      }
    } catch (err) {
      const msg=document.createElement('p');msg.className='memo-math-error';
      msg.textContent='数式のプレビューを表示できません: '+String(err);
      frag.append(msg);
      const safe=document.createElement('pre');safe.textContent=memo.text;frag.append(safe);
    }
    if(memoEpoch.get(memo.id)===epoch && output.isConnected) output.replaceChildren(frag);
  }
  function scheduleMemoRender(memo) {
    clearTimeout(memoTimers.get(memo.id));
    memoTimers.set(memo.id,setTimeout(()=>renderMemo(memo),170));
  }
  function openMemo(memo,editing=false) {
    memo.open=true;
    if(memoCards.has(memo.id)) {
      raise(memoCards.get(memo.id));
      if(editing) switchMemoMode(memo.id,true);
      return;
    }
    const card=document.createElement('div');
    card.className='pinned-card memo-card';card.dataset.memoId=memo.id;
    card.setAttribute('role','region');card.setAttribute('aria-label',memo.title);
    const header=document.createElement('div');header.className='pinned-card-header';
    const drag=document.createElement('div');drag.className='pin-drag-handle';drag.textContent=memo.title;
    drag.title='ドラッグして移動';
    const buttons=document.createElement('div');buttons.className='pin-controls';
    function button(label,title,callback,cls='') {
      const b=document.createElement('button');b.type='button';b.className='pin-control '+cls;
      b.textContent=label;b.title=title;b.setAttribute('aria-label',title);b.addEventListener('click',callback);
      buttons.append(b);return b;
    }
    button('A−','メモを縮小',()=>{pinFontOffsets.set(memo.id,(pinFontOffsets.get(memo.id)||0)-2);updatePinFont(memo.id)},'pin-font-button');
    button('A+','メモを拡大',()=>{pinFontOffsets.set(memo.id,(pinFontOffsets.get(memo.id)||0)+2);updatePinFont(memo.id)},'pin-font-button');
    const toggle=button('編集','編集・表示を切り替え',()=>switchMemoMode(memo.id,!card.classList.contains('is-editing')),'memo-mode-toggle');
    button('複','メモ本文をコピー',()=>{
      const plain=memo.text;
      if(navigator.clipboard?.writeText) navigator.clipboard.writeText(plain).catch(()=>fallbackCopy(plain));
      else fallbackCopy(plain);
    },'pin-font-button');
    button('↺','位置とサイズを初期化',()=>{geometry.set(memo.id,initialGeometry());applyGeometry(memo.id);saveMemos();});
    button('×','メモを閉じる（メモ一覧から再表示できます）',()=>closeMemo(memo.id));
    header.append(drag,buttons);
    const content=document.createElement('div');content.className='pinned-content memo-content';
    const editor=document.createElement('div');editor.className='memo-edit-pane';
    const titleLabel=document.createElement('label');titleLabel.textContent='メモのタイトル';
    const titleInput=document.createElement('input');titleInput.type='text';titleInput.maxLength=120;
    titleInput.value=memo.title;titleLabel.append(titleInput);
    const bodyLabel=document.createElement('label');bodyLabel.textContent='本文（$...$、$$...$$、\\(...\\)、\\[...\\]）';
    const area=document.createElement('textarea');area.spellcheck=false;area.value=memo.text;
    area.placeholder='例：一次独立性を確認する。\n$$\\dim V=\\dim\\ker T+\\dim\\operatorname{Im}T$$';
    bodyLabel.append(area);editor.append(titleLabel,bodyLabel);
    const previewWrap=document.createElement('div');previewWrap.className='memo-preview-wrap';
    const previewTitle=document.createElement('div');previewTitle.className='memo-preview-label';previewTitle.textContent='プレビュー';
    const preview=document.createElement('div');preview.className='memo-rendered';
    previewWrap.append(previewTitle,preview);content.append(editor,previewWrap);
    const resize=document.createElement('div');resize.className='pin-resize-handle';resize.title='サイズを変更';
    card.append(header,content,resize);
    memoCards.set(memo.id,card);pinsLayer.append(card);
    if(!geometry.has(memo.id)) geometry.set(memo.id,initialGeometry());
    applyGeometry(memo.id);updatePinFont(memo.id);raise(card);
    setupPointerInteraction(drag,memo.id,'drag');setupPointerInteraction(resize,memo.id,'resize');
    card.addEventListener('pointerdown',()=>raise(card));
    titleInput.addEventListener('input',()=>{memo.title=titleInput.value.slice(0,120)||'無題のメモ';drag.textContent=memo.title;card.setAttribute('aria-label',memo.title);saveMemos();refreshMemoList();});
    area.addEventListener('input',()=>{memo.text=area.value.slice(0,20000);scheduleMemoRender(memo);saveMemos();});
    card.dataset.mode=editing?'edit':'view';
    switchMemoMode(memo.id,editing);
    if(!editing) renderMemo(memo);
    if(editing) area.focus();
  }
  function fallbackCopy(text) {
    const area=document.createElement('textarea');area.value=text;area.style.cssText='position:fixed;left:-9999px;top:0';
    document.body.append(area);area.select();
    try{document.execCommand('copy');}catch(_){}
    area.remove();
  }
  function switchMemoMode(id,editing) {
    const card=memoCards.get(id);if(!card)return;
    card.classList.toggle('is-editing',editing);
    card.querySelector('.memo-mode-toggle').textContent=editing?'表示':'編集';
    card.querySelector('.memo-preview-label').hidden=true;
    if(editing) card.querySelector('textarea').focus();
    else renderMemo(memoRecords.get(id));
  }
  function closeMemo(id) {
    memoCards.get(id)?.remove();memoCards.delete(id);
    memoEpoch.set(id,(memoEpoch.get(id)||0)+1);
    const memo=memoRecords.get(id);if(memo)memo.open=false;
    saveMemos();refreshMemoList();
  }
  function refreshMemoList() {
    memoList.replaceChildren();
    for(const memo of memoRecords.values()) {
      const row=document.createElement('div');row.className='memo-menu-row';
      const label=document.createElement('span');label.textContent=memo.title;
      const open=document.createElement('button');open.type='button';open.textContent=memoCards.has(memo.id)?'表示中':'開く';
      open.addEventListener('click',()=>{openMemo(memo);refreshMemoList();memoMenu.hidden=true;});
      const del=document.createElement('button');del.type='button';del.textContent='削除';
      del.title='メモを削除';del.addEventListener('click',()=>{
        if(!confirm(`「${memo.title}」を削除しますか？`))return;
        memoCards.get(memo.id)?.remove();memoCards.delete(memo.id);
        memoRecords.delete(memo.id);geometry.delete(memo.id);
        memoEpoch.delete(memo.id);clearTimeout(memoTimers.get(memo.id));
        saveMemos();refreshMemoList();
      });
      row.append(label,open,del);memoList.append(row);
    }
    memoToggle.textContent=`メモ ${memoRecords.size ? `(${memoRecords.size})` : '＋'}`;
  }
  function addMemo() {
    if(memoRecords.size>=40){alert('メモは最大40件です。不要なメモを削除してください。');return;}
    const id=`user-memo-${++memoSerial}`;
    const memo={id,title:`メモ ${memoSerial}`,text:'',open:true};
    memoRecords.set(id,memo);openMemo(memo,true);saveMemos();refreshMemoList();memoMenu.hidden=true;
  }
  document.getElementById('memo-new').addEventListener('click',addMemo);
  memoToggle.addEventListener('click',()=>{memoMenu.hidden=!memoMenu.hidden;refreshMemoList();});
  document.addEventListener('pointerdown',event=>{
    if(!memoMenu.hidden && !memoMenu.contains(event.target) && !memoToggle.contains(event.target)) memoMenu.hidden=true;
  });
  document.addEventListener('keydown',event=>{if(event.key==='Escape') memoMenu.hidden=true;});
  restoreMemos();memoSummary();refreshMemoList();
  for(const memo of memoRecords.values()) if(memo.open) openMemo(memo,false);

  function syncPins() {
    const desired = new Set(activeIds());
    for(const [id, card] of cards) {
      if(!desired.has(id)) {card.remove();cards.delete(id);}
    }
    for(const id of desired) if(!cards.has(id)) createCard(id);
    for(const [id, data] of blocks) {
      const pressed = desired.has(id);
      data.button.textContent = pressed ? '固定中' : '固定';
      data.button.setAttribute('aria-pressed',String(pressed));
    }
    status.textContent = desired.size ? `${desired.size} 件固定中 · 見出しをドラッグして移動／右下でサイズ変更` : '固定中の資料はありません';
  }

  function initBlocks() {
    board.querySelectorAll('.definition,.theorem,.proposition,.lemma,.corollary,.example,.remark,.blackboard-theorem,.pinbox,figure').forEach((el, i) => {
      const id = el.id || `block-${i}`;
      const kind = el.matches('figure') ? 'Figure' : ['theorem','definition','proposition','lemma','corollary','example','remark','blackboard-theorem','pinbox'].find(cls => el.classList.contains(cls)) || 'Block';
      el.dataset.boardId = id;
      const button = document.createElement('button');
      button.className = 'pin-add';button.type = 'button';
      button.setAttribute('aria-pressed','false');
      button.setAttribute('aria-label',`${kind} を固定`);
      button.textContent = '固定';
      blocks.set(id,{kind,source:el,button});
      button.addEventListener('click',() => {
        if (cards.has(id)) {manual.delete(id);dismissed.add(id);}
        else {manual.add(id);dismissed.delete(id);}
        syncPins();
      });
      el.append(button);
    });
  }

  function updateAutomaticPins() {
    const threshold = Math.max(80, innerHeight * .15);
    const next = new Set();
    const passed = new Set();
    for(const el of events) {
      // Markers in closed folds are not part of the visible blackboard.
      // They must not activate/deactivate pinned references.
      if(el.closest('details.fold-block:not([open]), .section-body[hidden]')) continue;
      if(el.getBoundingClientRect().top > threshold) break;
      passed.add(el);
      if(el.dataset.pin) next.add(el.dataset.pin);
      if(el.dataset.unpin) next.delete(el.dataset.unpin);
    }
    for(const el of passed) {
      if(!previousPassedEvents.has(el) && el.dataset.pin) dismissed.delete(el.dataset.pin);
    }
    previousPassedEvents=passed;
    const old = [...automatic].join('|');
    const updated = [...next].join('|');
    if(old !== updated || cards.size !== activeIds().length) {
      automatic.clear();next.forEach(id=>automatic.add(id));
      syncPins();
    }
  }

  function initTOC() {
    sections.forEach((sec,i) => {
      const head = directHeading(sec);
      if(!head) return;
      const id = sec.id || head.id || `section-${i}`;
      sec.id=id;
      const a=document.createElement('a');
      a.href='#'+id;
      a.textContent=sec.dataset.sectionTitle.slice(0,52);
      if (sec.classList.contains('level2')) a.classList.add('toc-subsection');
      a.addEventListener('click', event => {
        event.preventDefault();
        // Expand the target and all closed ancestors; the TOC remains usable.
        const ancestors = [];
        for (let el = sec; el; el = el.parentElement) {
          if (el.matches?.('section.level1, section.level2')) ancestors.unshift(el);
        }
        ancestors.forEach(el => setSectionOpen(el, true, false));
        updateSectionButton();
        sec.scrollIntoView({behavior:'smooth',block:'start'});
        try {history.replaceState(null, '', '#'+encodeURIComponent(id));} catch (_) {}
        requestUpdate();
      });
      toc.append(a);
    });
  }
  function updateProgress() {
    const end = document.documentElement.scrollHeight - innerHeight;
    document.querySelector('#top-progress').style.width = `${end ? Math.min(100,scrollY/end*100) : 0}%`;
    let current = sections[0];
    for(const sec of sections) if(sec.getClientRects().length && sec.getBoundingClientRect().top < innerHeight*.28) current = sec;
    toc.querySelectorAll('a').forEach(a => a.classList.toggle('current',a.getAttribute('href') === '#'+current?.id));
    updateAutomaticPins();
  }
  function requestUpdate() {
    if(scheduled) return;
    scheduled=true;
    requestAnimationFrame(()=>{scheduled=false;updateProgress();});
  }
  // The source bibliography remains in the final References section. Citation
  // typography changes in the browser; no extra Pandoc run or network request.
  const referenceRecords = new Map([...board.querySelectorAll('.references-list [data-ref-key]')]
    .map(el=>[el.dataset.refKey,{el,number:el.dataset.refIndex,
      author:el.dataset.refAuthor,year:el.dataset.refYear}]));
  function citationText(element) {
    let keys=[];
    try { keys=JSON.parse(element.dataset.citationKeys||'[]'); } catch(_) {}
    const found=keys.map(key=>referenceRecords.get(key)).filter(Boolean);
    if(!found.length) return '[? ' + keys.join(', ') + ']';
    const kind=element.dataset.citationKind==='cite' ?
       (settings.citeDefault==='textual' ? 'citet':'citep') : element.dataset.citationKind;
    const prefix=(element.dataset.citationPrefix||'').replaceAll('~',' ').trim();
    const suffix=(element.dataset.citationSuffix||'').replaceAll('~',' ').trim();
    let result='';
    if(settings.citationStyle==='numeric') {
      result=kind==='citet'
        ? found.map(ref=>`${ref.author} [${ref.number}]`).join('; ')
        : '['+found.map(ref=>ref.number).join(', ')+']';
    } else if(kind==='citet') {
      result=found.map(ref=>`${ref.author} (${ref.year})`).join('; ');
    } else {
      result='('+found.map(ref=>`${ref.author}, ${ref.year}`).join('; ')+')';
    }
    if(prefix) result=prefix+' '+result;
    if(suffix) result+=' '+suffix;
    return result;
  }
  function renderCitationLabels() {
    document.querySelectorAll('[data-citation-keys]').forEach(el=>el.textContent=citationText(el));
    document.querySelectorAll('.references-list > li').forEach(li=>{
      li.dataset.citationStyle=settings.citationStyle;
    });
  }
  const popup = document.querySelector('#annotation-popover');
  let popupAnchor = null;
  let popupPinned = false;
  let popupTimeout = null;
  function dismissPopup(force=false) {
    if(popupTimeout) {clearTimeout(popupTimeout);popupTimeout=null;}
    if(popupPinned && !force) return;
    popup.hidden=true;popup.replaceChildren();popupAnchor=null;popupPinned=false;
  }
  function scheduleDismiss() {
    if(popupTimeout) clearTimeout(popupTimeout);
    popupTimeout=setTimeout(()=>dismissPopup(),170);
  }
  function revealEndnote(link) {
    const id=decodeURIComponent((link.getAttribute('href')||'').slice(1));
    const item=document.getElementById(id);
    if(!item) return;
    const parentFold=item.closest('details');
    if(parentFold) parentFold.open=true;
    item.scrollIntoView({behavior:'smooth',block:'center'});
  }
  function showPopup(anchor,pinned=false) {
    const isFootnote=anchor.classList.contains('footnote-ref');
    if(!settings.popupsEnabled || (isFootnote ? !settings.footnoteTooltips : !settings.citationTooltips)) return false;
    if(popupTimeout) {clearTimeout(popupTimeout);popupTimeout=null;}
    const body=document.createElement('div');body.className='annotation-popover-body';
    const title=document.createElement('div');title.className='annotation-popover-title';
    if(isFootnote) {
      const id=decodeURIComponent((anchor.getAttribute('href')||'').slice(1));
      const original=document.getElementById(id);
      if(!original) return false;
      title.textContent='脚注 '+anchor.textContent.trim();
      const content=original.cloneNode(true);
      content.removeAttribute('id');
      content.querySelectorAll('.footnote-back').forEach(a=>a.remove());
      body.append(content);
      const go=document.createElement('button');go.className='annotation-goto';
      go.type='button';go.textContent='脚注一覧へ移動';
      go.addEventListener('click',()=>{dismissPopup(true);revealEndnote(anchor);});
      body.append(go);
    } else {
      title.textContent='参考文献';
      let keys=[];
      try {keys=JSON.parse(anchor.dataset.citationKeys||'[]');}catch(_){}
      for(const key of keys) {
        const record=referenceRecords.get(key);
        if(!record) continue;
        const item=record.el.cloneNode(true);
        item.removeAttribute('id');
        body.append(item);
      }
      if(!body.children.length) return false;
    }
    const close=document.createElement('button');close.type='button';
    close.className='annotation-close';close.textContent='×';close.title='閉じる';
    close.setAttribute('aria-label','ポップアップを閉じる');
    close.addEventListener('click',()=>dismissPopup(true));
    popup.replaceChildren(title,close,body);
    popup.hidden=false;popupAnchor=anchor;popupPinned=pinned;
    popup.setAttribute('role',pinned?'dialog':'tooltip');
    popup.setAttribute('aria-label',title.textContent);
    // Keep the popup inside the viewport; a pointer hover must not shift layout.
    const bounds=anchor.getBoundingClientRect();
    const width=popup.getBoundingClientRect().width;
    const height=popup.getBoundingClientRect().height;
    let left=Math.min(Math.max(8,bounds.left),Math.max(8,innerWidth-width-8));
    let top=bounds.bottom+9;
    if(top+height>innerHeight-8) top=Math.max(8,bounds.top-height-9);
    popup.style.left=`${left}px`;popup.style.top=`${top}px`;
    return true;
  }
  // Bind on both the main board and pinned clones. Mouse/focus previews;
  // clicking a footnote explicitly opens it (also on touch devices).
  document.addEventListener('pointerover',event=>{
    const a=event.target.closest?.('.citation-link,.footnote-ref');
    if(a && event.pointerType==='mouse') showPopup(a,false);
  });
  document.addEventListener('pointerout',event=>{
    const a=event.target.closest?.('.citation-link,.footnote-ref');
    if(a && !a.contains(event.relatedTarget)) scheduleDismiss();
  });
  document.addEventListener('focusin',event=>{
    const a=event.target.closest?.('.citation-link,.footnote-ref');
    if(a) showPopup(a,false);
  });
  document.addEventListener('focusout',event=>{
    const a=event.target.closest?.('.citation-link,.footnote-ref');
    if(a) scheduleDismiss();
  });
  popup.addEventListener('pointerenter',()=>{if(popupTimeout)clearTimeout(popupTimeout);});
  popup.addEventListener('pointerleave',()=>scheduleDismiss());
  // LaTeX references reveal their targets even inside collapsed sections or
  // proof/details. Highlight the referenced heading briefly after navigation.
  document.addEventListener('click',event=>{
    const link=event.target.closest?.('a.crossref-link');
    if(!link) return;
    const hash=link.getAttribute('href')||'';
    if(!hash.startsWith('#')) return;
    let id;
    try{id=decodeURIComponent(hash.slice(1));}catch(_){return;}
    const target=document.getElementById(id);
    if(!target) return;
    event.preventDefault();
    for(let node=target;node;node=node.parentElement){
      if(node.matches?.('details'))node.open=true;
      if(node.matches?.('section.level1,section.level2'))setSectionOpen(node,true,false);
    }
    updateSectionButton();
    const focus=target.matches('section') ? (target.querySelector('h1,h2,h3,h4,h5,h6')||target) : target;
    document.querySelectorAll('.blackboard-ref-highlight').forEach(node=>node.classList.remove('blackboard-ref-highlight'));
    focus.classList.add('blackboard-ref-highlight');
    target.scrollIntoView({behavior:'smooth',block:'center'});
    try{history.replaceState(null,'','#'+encodeURIComponent(id));}catch(_){}
    setTimeout(()=>focus.classList.remove('blackboard-ref-highlight'),1800);
    requestUpdate();
  });
  document.addEventListener('click',event=>{
    const anchor=event.target.closest?.('.citation-link,.footnote-ref');
    if(anchor) {
      const footnote=anchor.classList.contains('footnote-ref');
      if(footnote) {
        event.preventDefault();
        if(settings.popupsEnabled && settings.footnoteTooltips) {
          if(popupAnchor===anchor && popupPinned) dismissPopup(true);
          else showPopup(anchor,true);
        } else revealEndnote(anchor);
      } else {
        if(window.matchMedia('(hover:none)').matches && settings.popupsEnabled && settings.citationTooltips && popupAnchor!==anchor) {
          event.preventDefault();showPopup(anchor,true);return;
        }
        // Mouse click navigates to the final references section.
        const target=document.getElementById(decodeURIComponent(anchor.hash.slice(1)));
        if(target) {
          event.preventDefault();
          for(let el=target;el;el=el.parentElement) {
            if(el.matches?.('section.level1,section.level2')) setSectionOpen(el,true,false);
          }
          updateSectionButton();target.scrollIntoView({behavior:'smooth',block:'center'});
          requestUpdate();dismissPopup(true);
        }
      }
    } else if(!popup.contains(event.target)) dismissPopup(true);
  });
  document.addEventListener('keydown',event=>{
    if(event.key==='Escape') dismissPopup(true);
  });
  document.querySelector('#citation-style').addEventListener('change',event=>{
    settings.citationStyle=event.target.value;applySettings();saveSettings();
  });
  document.querySelector('#cite-default').addEventListener('change',event=>{
    settings.citeDefault=event.target.value;applySettings();saveSettings();
  });
  document.querySelector('#popups-enabled').addEventListener('change',event=>{
    settings.popupsEnabled=event.target.checked;dismissPopup(true);applySettings();saveSettings();
  });
  for(const [id,key] of [['citation-tooltips','citationTooltips'],['footnote-tooltips','footnoteTooltips']]) {
    document.getElementById(id).addEventListener('change',event=>{
      settings[key]=event.target.checked;dismissPopup(true);applySettings();saveSettings();
    });
  }

  document.querySelector('#settings-toggle').addEventListener('click',()=>setPanel(settingsPanel.hidden));
  document.querySelector('#settings-close').addEventListener('click',()=>setPanel(false));
  for(const target of ['board','pin']) {
    document.querySelector(`#${target}-font-size`).addEventListener('input',event=>{
      settings[target]=clampNumber(event.target.value,...fontBounds[target],settings[target]);
      applySettings();saveSettings();
    });
  }
  document.querySelector('#board-right-edge').addEventListener('input',event=>{
    settings.rightEdge=clampNumber(event.target.value,...widthBounds,settings.rightEdge);
    applySettings();saveSettings();
  });
  document.querySelector('#math-gap').addEventListener('input',event=>{
    settings.mathGap=clampNumber(event.target.value,...mathGapBounds,settings.mathGap);
    applySettings();saveSettings();
  });
  document.querySelector('#reset-math-gap').addEventListener('click',()=>{
    settings.mathGap=70;applySettings();saveSettings();
  });
  for(const [id,key,choices] of [['body-font-family','bodyFont',bodyFontStacks],['math-font-family','mathFont',mathFontStacks]]) {
    document.getElementById(id).addEventListener('change',event=>{
      if(!Object.hasOwn(choices,event.target.value)) return;
      settings[key]=event.target.value;applySettings();saveSettings();
    });
  }
  document.querySelector('#reset-font-families').addEventListener('click',()=>{
    settings.bodyFont='standard';settings.mathFont='standard';applySettings();saveSettings();
  });
  document.querySelector('#reset-width').addEventListener('click',()=>{
    settings.rightEdge=78;applySettings();saveSettings();
  });
  for(const k of ['page','ink','accent']) {
    document.querySelector(`#color-${k}`).addEventListener('input',event=>{
      if(!colorIsValid(event.target.value))return;
      settings.colors[settings.theme][k]=event.target.value;
      applySettings();saveSettings();
    });
  }
  document.querySelector('#reset-fonts').addEventListener('click',()=>{
    settings.board=20;settings.pin=17;pinFontOffsets.clear();applySettings();saveSettings();
  });
  document.querySelector('#reset-colors').addEventListener('click',()=>{
    settings.colors[settings.theme]={...defaults[settings.theme]};applySettings();saveSettings();
  });
  document.addEventListener('pointerdown',event=>{
    if(!settingsPanel.hidden && !settingsPanel.contains(event.target) && !document.querySelector('#settings-toggle').contains(event.target)) setPanel(false);
  });
  document.addEventListener('keydown',event=>{if(event.key==='Escape')setPanel(false);});
  // Pandoc texmath can reject valid TeX such as a custom inline macro.
  // Render both inline and block fallbacks using the bundled, offline MathJax.
  // Keep the source text on any failure instead of duplicating or hiding it.
  (async function renderMathFallbacks(){
    const nodes=[...document.querySelectorAll('.blackboard-math-fallback')];
    if(!nodes.length || !window.MathJax?.tex2svgPromise)return;
    try {
      await window.MathJax.startup.promise;
      for(const node of nodes) {
        let source=node.textContent.trim();
        const inline=node.dataset.displayTex==='false' || node.classList.contains('inline');
        if(source.startsWith('$$') && source.endsWith('$$'))source=source.slice(2,-2);
        else if(source.startsWith('$') && source.endsWith('$'))source=source.slice(1,-1);
        else if(source.startsWith('\\(') && source.endsWith('\\)'))source=source.slice(2,-2);
        else if(source.startsWith('\\[') && source.endsWith('\\]'))source=source.slice(2,-2);
        try {
          const svg=await window.MathJax.tex2svgPromise(source,{display:!inline});
          const container=document.createElement(inline?'span':'span');
          container.className=inline?'blackboard-inline-math-fallback-rendered':'blackboard-math-fallback-rendered';
          container.append(svg);
          node.replaceWith(container);
        } catch(err) {
          node.classList.add('math-render-error');
          node.title='数式の解釈に失敗しました: '+String(err).slice(0,220);
        }
      }
    } catch(err) {console.warn('Fallback math rendering unavailable',err);}
  })();
  initSectionFolds();
  initBlocks();
  initTOC();
  updateFoldButton();
  applySettings();
  syncPins();
  updateProgress();
  addEventListener('scroll',requestUpdate,{passive:true});
  addEventListener('resize',()=>{for(const id of cards.keys()) applyGeometry(id);requestUpdate();});
  document.querySelector('#theme-toggle').addEventListener('click',()=>{
    settings.theme=settings.theme==='light'?'dark':'light';applySettings();saveSettings();
  });
  document.querySelector('#toc-toggle').addEventListener('click',()=>document.body.classList.toggle('toc-open'));
  document.querySelector('#reset-pins').addEventListener('click',()=>{
    nextPosition = 0;
    for(const id of cards.keys()) {geometry.set(id,initialGeometry());applyGeometry(id);}
  });
  document.addEventListener('keydown',event => {
    if(event.altKey || event.ctrlKey || event.metaKey || event.target.closest('button,input,textarea,summary,[contenteditable]')) return;
    if(event.key==='j' || event.key==='ArrowDown') {event.preventDefault();scrollBy({top:Math.round(innerHeight*.7),behavior:'smooth'});}
    if(event.key==='k' || event.key==='ArrowUp') {event.preventDefault();scrollBy({top:-Math.round(innerHeight*.7),behavior:'smooth'});}
  });
})();
