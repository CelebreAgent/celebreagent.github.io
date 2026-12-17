'use strict';
(() => {
  const root = document.documentElement;
  const sizes = [18, 20, 22];
  let mode = 'auto', size = 0;
  let timer;
  function refreshTheme() {
    const now = new Date();
    const hour = now.getHours();
    const dark = mode === 'night' || (mode === 'auto' && (hour >= 20 || hour < 7));
    root.dataset.readingTheme = dark ? 'night' : 'day';
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = dark ? '#202020' : '#F4F1EA';
    clearTimeout(timer);
    if (mode === 'auto') {
      const next = new Date(now);
      if (hour < 7) next.setHours(7, 0, 0, 0);
      else if (hour < 20) next.setHours(20, 0, 0, 0);
      else { next.setDate(next.getDate() + 1); next.setHours(7, 0, 0, 0); }
      timer = setTimeout(refreshTheme, Math.max(100, Math.min(60000, next - now)));
    }
  }
  refreshTheme();
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refreshTheme(); });
  window.addEventListener('pageshow', refreshTheme);
  document.addEventListener('DOMContentLoaded', () => {
    // Open only the explicitly requested information section, including the header shortcut.
    function revealInfoSection() {
      const section = document.getElementById(location.hash.slice(1));
      if (!section || !section.matches('details.info-section')) return;
      section.open = true;
      section.scrollIntoView({block: 'start'});
    }
    if (document.querySelector('.info-sections')) {
      window.addEventListener('hashchange', revealInfoSection);
      window.addEventListener('pageshow', revealInfoSection);
      revealInfoSection();
    }
    const tools = document.getElementById('reading-tools');
    const select = document.getElementById('reading-theme');
    const small = document.getElementById('reading-smaller');
    const large = document.getElementById('reading-larger');
    const status = document.getElementById('reading-status');
    const progress = document.getElementById('reading-progress');
    const article = document.querySelector('article');
    const header = document.querySelector('header');
    // Do not rely solely on overlapping sticky layers to conceal the portrait.
    // In particular, WebKit can briefly repaint the underlying image on a scroll reversal.
    const portrait = header && header.querySelector('.hero');
    const identity = header && header.querySelector('.identity');
    if (portrait && identity) {
      function syncPortrait() {
        const imageBounds = portrait.getBoundingClientRect();
        const identityBounds = identity.getBoundingClientRect();
        const retracted = window.scrollY > 0 && imageBounds.bottom <= identityBounds.bottom + 1;
        header.toggleAttribute('data-portrait-retracted', retracted);
      }
      window.addEventListener('scroll', syncPortrait, {passive: true});
      window.addEventListener('resize', syncPortrait);
      window.addEventListener('pageshow', syncPortrait);
      window.addEventListener('load', syncPortrait);
      document.addEventListener('visibilitychange', () => { if (!document.hidden) syncPortrait(); });
      syncPortrait();
    }
    const topButton = document.getElementById('back-to-top');
    if (article && topButton) {
      function syncBackToTop() {
        topButton.hidden = window.scrollY < Math.max(240, window.innerHeight * 0.65);
      }
      topButton.addEventListener('click', () => {
        const masthead = header && header.querySelector('.masthead');
        if (masthead) {
          masthead.setAttribute('tabindex', '-1');
          masthead.focus({preventScroll: true});
        }
        window.scrollTo(0, 0);
        syncBackToTop();
      });
      window.addEventListener('scroll', syncBackToTop, {passive: true});
      window.addEventListener('resize', syncBackToTop);
      window.addEventListener('pageshow', syncBackToTop);
      syncBackToTop();
    }
    const audio = document.getElementById('discourse-audio');
    const audioControls = document.getElementById('audio-controls');
    const audioToggle = document.getElementById('audio-toggle');
    const audioFloat = document.getElementById('audio-float');
    const audioStatus = document.getElementById('audio-status');
    if (article && audio && audioControls && audioToggle && audioFloat && audioStatus) {
      const title = article.querySelector('h1');
      if (title) title.after(audioControls);
      function syncAudio() {
        const playing = !audio.paused && !audio.ended;
        const label = playing ? 'Mettre en pause' : 'Écouter le Général';
        const symbol = playing ? 'Ⅱ' : '▶';
        for (const button of [audioToggle, audioFloat]) {
          button.setAttribute('aria-label', label);
          button.title = label;
          button.querySelector('span[aria-hidden]').textContent = symbol;
        }
        audioToggle.querySelector('.audio-label').textContent = label;
      }
      async function toggleAudio() {
        audioStatus.textContent = '';
        if (!audio.paused && !audio.ended) { audio.pause(); return; }
        try { await audio.play(); }
        catch (_) { audioStatus.textContent = 'Lecture audio momentanément indisponible.'; syncAudio(); }
      }
      audioToggle.addEventListener('click', toggleAudio);
      audioFloat.addEventListener('click', toggleAudio);
      for (const event of ['play','pause','ended','playing']) audio.addEventListener(event,syncAudio);
      audio.addEventListener('error', () => { audioStatus.textContent = 'Lecture audio momentanément indisponible.'; syncAudio(); });
      audioControls.hidden = false;
      audioFloat.hidden = false;
      syncAudio();
    }
    if (!tools || !select) return;
    if (article && article.querySelector('.date')) article.querySelector('.date').after(tools);
    tools.hidden = false;
    select.value = mode;
    select.addEventListener('change', () => { mode = select.value; refreshTheme(); });
    function updateProgress() {
      if (!article || !progress) return;
      const r = article.getBoundingClientRect();
      const top = header ? Math.max(0, header.getBoundingClientRect().bottom) : 0;
      const total = article.offsetHeight - Math.max(1, window.innerHeight - top);
      progress.value = 100 * (total <= 0 ? (r.top <= top ? 1 : 0) : Math.max(0, Math.min(1, (top - r.top) / total)));
    }
    function applySize() {
      root.style.setProperty('--lgh-reading-size', sizes[size] + 'px');
      if (small && large) {
        small.disabled = size === 0;
        large.disabled = size === sizes.length - 1;
        status.textContent = 'Taille du texte : ' + sizes[size] + ' pixels';
      }
      updateProgress();
    }
    if (small && large) {
      small.addEventListener('click', () => { if (size > 0) { size--; applySize(); } });
      large.addEventListener('click', () => { if (size < sizes.length - 1) { size++; applySize(); } });
    }
    const search = document.getElementById('archive-search');
    if (search) {
      search.closest('.archive-search').hidden = false;
      const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('fr');
      const groups = [...document.querySelectorAll('.archive-month')];
      const teachingGroups = [...document.querySelectorAll('.teaching-month')];
      const toggle = document.querySelector('.archive-views');
      const discoursePanel = document.getElementById('archive-discourses');
      const teachingPanel = document.getElementById('archive-teachings');
      let teachingMode = false;
      const status = document.getElementById('archive-search-status');
      const filter = () => {
        const words = normalize(search.value).trim().split(/\s+/).filter(Boolean);
        let count = 0;
        for (const group of groups) {
          let visible = 0;
          for (const item of group.querySelectorAll('li')) {
            const copy = item.querySelector('.archive-copy');
            const value = normalize(copy.textContent + ' ' + copy.querySelector('time').dateTime);
            item.hidden = !words.every(word => value.includes(word));
            if (!item.hidden) { visible++; count++; }
          }
          group.hidden = visible === 0;
        }
        let teachingCount = 0;
        for (const group of teachingGroups) {
          let visible = 0;
          for (const item of group.querySelectorAll('tbody tr')) {
            const value = normalize(item.textContent + ' ' + item.querySelector('time').dateTime);
            item.hidden = !words.every(word => value.includes(word));
            if (!item.hidden) { visible++; teachingCount++; }
          }
          group.hidden = visible === 0;
        }
        const n = teachingMode ? teachingCount : count;
        const noun = teachingMode ? 'enseignement' : 'discours';
        status.textContent = words.length ? (n ? n + ' ' + noun + (teachingMode && n > 1 ? 's' : '') + ' trouvé' + (n > 1 ? 's' : '') : 'Aucun ' + noun + ' trouvé') : '';
      };
      if (toggle && discoursePanel && teachingPanel) {
        const buttons = [...toggle.querySelectorAll('button')];
        const selectView = mode => {
          teachingMode = mode === 'archive-teachings';
          discoursePanel.hidden = teachingMode;
          teachingPanel.hidden = !teachingMode;
          for (const button of buttons) button.setAttribute('aria-pressed', String(button.getAttribute('aria-controls') === mode));
          search.placeholder = teachingMode ? 'Titre, date ou message…' : 'Titre ou date…';
          const label = search.closest('.archive-search').querySelector('label');
          label.textContent = teachingMode ? 'Rechercher un enseignement' : 'Rechercher un discours';
          filter();
        };
        for (const button of buttons) button.addEventListener('click', () => selectView(button.getAttribute('aria-controls')));
        toggle.hidden = false;
        selectView('archive-discourses');
      }
      search.addEventListener('input', filter);
      window.addEventListener('pageshow', filter);
      filter();
    }
    let scheduled = false;
    function requestProgress() {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => { scheduled = false; updateProgress(); });
    }
    window.addEventListener('scroll', requestProgress, {passive: true});
    window.addEventListener('resize', requestProgress);
    window.addEventListener('load', requestProgress);
    applySize();
  });
})();
