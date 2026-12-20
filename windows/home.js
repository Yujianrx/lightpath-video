'use strict';

(() => {
  const bridge = window.chrome?.webview;
  const $ = id => document.getElementById(id);
  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
  const composer = $('composer');
  const request = $('request');
  const query = $('query');
  const taskLabels = {
    idle: '', starting: '正在连接 Codex…', running: 'Codex 正在制作视频…',
    error: '启动失败，请检查 Codex 后重试。', done: 'Codex 已完成任务。'
  };
  let active = 'films-tab';
  let busy = false;
  let scanning = !!bridge;
  let state = 'idle';
  let canJump = false;
  let filmCount = 0;
  let lastRecent = '';
  let lastFilms = '';

  function text(value) {
    return typeof value === 'string' ? value.trim() : '';
  }

  function notify(element, message) {
    element.textContent = text(message);
    element.hidden = !element.textContent;
  }

  function pending() {
    return state === 'starting' || state === 'running';
  }

  function send(action, detail = {}) {
    if ((busy || pending()) && action !== 'jump') return false;
    const alert = composer.open ? $('compose-error') : $('error');
    if (!bridge) {
      notify(alert, '请从 Windows 光迹导演台打开。');
      return false;
    }
    try {
      bridge.postMessage(JSON.stringify({action, ...detail}));
      return true;
    } catch {
      notify(alert, '无法连接到导演台，请重新打开应用。');
      return false;
    }
  }

  function icon(id) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const use = document.createElementNS(svg.namespaceURI, 'use');
    use.setAttribute('href', '#' + id);
    svg.setAttribute('aria-hidden', 'true');
    svg.append(use);
    return svg;
  }

  function select(id) {
    active = id;
    for (const tab of tabs) {
      const selected = tab.id === active;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      $(tab.getAttribute('aria-controls')).hidden = !selected;
    }
    $('film-tools').hidden = active !== 'films-tab';
    $('library').hidden = active !== 'recent-tab';
    // When the library is empty, the four samples are a useful first project.
    const showSamples = active === 'films-tab' && filmCount === 0;
    if (showSamples) $('examples-panel').hidden = false;
    $('examples-panel').setAttribute('role', showSamples ? 'region' : 'tabpanel');
  }

  function updateRecent(rows) {
    const value = JSON.stringify(rows);
    if (lastRecent === value) return;
    lastRecent = value;
    const items = document.createDocumentFragment();
    rows.forEach((item, index) => {
      if (!item || typeof item !== 'object') return;
      const button = document.createElement('button');
      button.className = 'project';
      button.type = 'button';
      const content = document.createElement('span');
      const title = document.createElement('b');
      const folder = document.createElement('small');
      const date = document.createElement('time');
      title.textContent = text(item.title) || '未命名工程';
      folder.textContent = text(item.path).split(/[\\/]/).filter(Boolean).pop() || '';
      folder.hidden = !folder.textContent || folder.textContent === title.textContent;
      date.textContent = text(item.date);
      content.append(title, folder);
      button.title = [title.textContent, text(item.path)].filter(Boolean).join('\n');
      button.append(icon('file'), content, date, icon('edit'));
      button.addEventListener('click', () => send('recent', {index}));
      items.append(button);
    });
    $('recent').replaceChildren(items);
  }

  function filmImage(value) {
    if (typeof value !== 'string' || value.length > 4000000) return '';
    // Accept local raster data only. A project filename is never a URL.
    if (/^data:image\/(jpeg|png);base64,[a-z0-9+/]+=*$/i.test(value)) return value;
    if (/^\/9j\/[a-z0-9+/]+=*$/i.test(value)) return 'data:image/jpeg;base64,' + value;
    return '';
  }

  function filmCard(row, index) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'film';
    const poster = document.createElement('span');
    poster.className = 'poster';
    const title = text(row.title) || text(row.path).split(/[\\/]/).pop()?.replace(/\.mp4$/i, '') || '未命名视频';
    const playable = filmImage(row.poster);
    if (playable) {
      const image = document.createElement('img');
      image.alt = '';
      image.loading = index < 8 ? 'eager' : 'lazy';
      image.decoding = 'async';
      image.addEventListener('error', () => image.remove(), {once:true});
      image.src = playable;
      poster.append(image);
    }
    poster.append(icon('file'));
    const body = document.createElement('span');
    body.className = 'details';
    const name = document.createElement('b');
    name.textContent = title;
    const line = document.createElement('span');
    const date = document.createElement('time');
    date.textContent = text(row.date);
    const edit = document.createElement('span');
    edit.className = 'edit';
    edit.append(icon('edit'), '编辑');
    line.append(date, edit);
    body.append(name, line);
    button.title = [title, text(row.path)].filter(Boolean).join('\n');
    button.setAttribute('aria-label', ['编辑', title, text(row.date)].join(' '));
    button.append(poster, body);
    button.addEventListener('click', () => {
      if (!scanning) send('film', {index});
    });
    return button;
  }

  function filterFilms() {
    const term = query.value.trim().toLowerCase();
    let matches = 0;
    for (const button of $('films').children) {
      const show = button.querySelector('b').textContent.toLowerCase().includes(term);
      button.hidden = !show;
      if (show) ++matches;
    }
    $('not-found').hidden = !filmCount || matches !== 0;
  }

  function updateFilms(rows) {
    const value = JSON.stringify(rows);
    if (lastFilms === value) return;
    lastFilms = value;
    const items = document.createDocumentFragment();
    rows.forEach((row, index) => {
      if (!row || typeof row !== 'object') return;
      items.append(filmCard(row, index));
    });
    filmCount = items.childElementCount;
    $('films').replaceChildren(items);
    $('films').classList.toggle('solo', filmCount === 1);
    $('count').textContent = String(filmCount);
    $('count').hidden = filmCount === 0;
    $('search').hidden = filmCount < 4;
    if ($('search').hidden) query.value = '';
    filterFilms();
    select(active);
  }

  function status(id, ready, label, missing) {
    if (typeof ready !== 'boolean') return;
    const badge = $(id);
    badge.hidden = false;
    badge.classList.toggle('missing', !ready);
    badge.textContent = ready ? label : missing;
  }

  function controls() {
    $('progress').hidden = !busy;
    $('open-label').textContent = busy ? '正在打开…' : '打开文件';
    document.body.setAttribute('aria-busy', String(busy));
    $('films').setAttribute('aria-busy', String(scanning));
    $('welcome').hidden = filmCount !== 0;
    $('greeting').textContent = scanning ? '正在查找 Codex 成片…' : '还没找到可编辑的成片';
    $('choose').hidden = $('hint').hidden = scanning;
    $('pick').hidden = !filmCount;
    $('scan-status').textContent = scanning ? '正在查找成片' : '已匹配 ' + filmCount + ' 条成片';
    document.querySelector('[data-action="refresh"]').classList.toggle('scanning', scanning);
    for (const button of document.querySelectorAll('button')) {
      const action = button.dataset.action;
      const waitsForScan = action === 'workspace' || action === 'refresh' || button.classList.contains('film');
      if (button.id === 'dismiss' || button.id === 'cancel') continue;
      const usesHost = action || button.matches('.film, .project, [data-sample], #new');
      button.disabled = (busy || (pending() && usesHost)) && action !== 'jump' ||
        (scanning && waitsForScan);
    }
    $('submit').disabled = busy || pending() || !request.value.trim();
    const hasMessage = !!$('task-message').textContent;
    $('task').hidden = !canJump && !hasMessage;
    $('task').dataset.state = state;
    document.querySelector('[data-action="jump"]').hidden = !canJump;
  }

  function receive(event) {
    let data = event.data;
    if (typeof data === 'string') {
      try { data = JSON.parse(data); } catch { return; }
    }
    if (!data || typeof data !== 'object') return;
    if (Array.isArray(data.recent)) updateRecent(data.recent);
    if (Array.isArray(data.films)) updateFilms(data.films);
    if (typeof data.scanning === 'boolean') scanning = data.scanning;
    else if (Array.isArray(data.films)) scanning = false;
    if (typeof data.busy === 'boolean') busy = data.busy;
    if (typeof data.canJump === 'boolean') canJump = data.canJump;
    if (Object.hasOwn(data, 'error')) notify($('error'), data.error);
    if (Object.hasOwn(taskLabels, data.codexState)) {
      if (pending() && data.codexState === 'done') request.value = '';
      state = data.codexState;
      notify($('task-message'), text(data.codexMessage) || taskLabels[state] || (canJump ? '上次新建的视频' : ''));
    } else if (typeof data.codexMessage === 'string') {
      notify($('task-message'), data.codexMessage);
    }
    status('ffmpeg', data.ffmpeg, '视频导出', '未找到 FFmpeg');
    status('voice', data.voice, '本地配音', '未配置本地配音');
    controls();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => select(tab.id));
    tab.addEventListener('keydown', event => {
      const direction = event.key === 'ArrowLeft' ? -1 : event.key === 'ArrowRight' ? 1 : 0;
      if (!direction) return;
      event.preventDefault();
      const next = tabs[(index + direction + tabs.length) % tabs.length];
      select(next.id);
      next.focus();
    });
  });
  for (const button of document.querySelectorAll('button[data-action]')) {
    button.addEventListener('click', () => send(button.dataset.action));
  }
  for (const sample of document.querySelectorAll('button[data-sample]')) {
    sample.addEventListener('click', () => send('new', {sample: sample.dataset.sample}));
  }

  query.addEventListener('input', filterFilms);
  $('clear').addEventListener('click', () => {
    query.value = '';
    filterFilms();
    query.focus();
  });
  $('back-to-films').addEventListener('click', () => {
    select('films-tab');
    $('films-tab').focus();
  });

  $('new').addEventListener('click', () => {
    notify($('compose-error'), '');
    composer.showModal();
    request.focus();
  });
  for (const id of ['dismiss','cancel']) $(id).addEventListener('click', () => composer.close());
  request.addEventListener('input', () => {
    $('submit').disabled = busy || !request.value.trim() || pending();
  });
  $('submit').addEventListener('click', () => {
    const message = request.value.trim();
    if (!message || busy || !composer.open || pending()) return;
    if (send('codex', {request: message})) {
      state = 'starting';
      canJump = false;
      notify($('task-message'), taskLabels.starting);
      composer.close();
      controls();
    }
  });

  document.addEventListener('keydown', event => {
    if (composer.open || event.isComposing) return;
    const action = event.ctrlKey && !event.altKey && event.key.toLowerCase() === 'o'
      ? 'open' : event.key === 'F1' ? 'help' : null;
    if (action) {
      event.preventDefault();
      if (!event.repeat) send(action);
    }
  });

  controls();
  if (bridge) {
    bridge.addEventListener('message', receive);
    send('ready');
  } else {
    notify($('error'), '请从 Windows 光迹导演台打开。');
  }
})();
