  // 后端地址：来自 config.js 的 window.API_BASE
  // 本地为空（同源）；GitHub Pages 线上指向云平台后端地址
  const API_BASE = (window.API_BASE || '').replace(/\/+$/, '');

  const chat = document.getElementById('chat');
  const welcome = document.getElementById('welcome');
  const messages = document.getElementById('messages');
  const input = document.getElementById('q');
  const btn = document.getElementById('btn');
  const inputBox = document.getElementById('inputBox');
  const composerInner = document.getElementById('composerInner');
  const schoolSelect = document.getElementById('schoolSelect');
  const collegeSelect = document.getElementById('collegeSelect');
  const scopeBar = document.querySelector('.scope-bar');
  const historyList = document.getElementById('historyList');
  const newChatBtn = document.getElementById('newChat');
  const themeBtn = document.getElementById('themeBtn');
  const themeMenu = document.getElementById('themeMenu');
  const sidebar = document.getElementById('sidebar');
  const resize = document.getElementById('resize');
  const app = document.getElementById('app');
  const collapseBtn = document.getElementById('collapseBtn');
  const expandBtn = document.getElementById('expandBtn');

  const STORE_KEY = 'teacher_search_state';   // 存对话历史 + 当前对话
  const THEME_KEY = 'teacher_search_theme';
  const WIDTH_KEY = 'teacher_search_sidebar_width';
  const COLLAPSE_KEY = 'teacher_search_sidebar_collapsed';
  const FAV_KEY = 'teacher_search_favorites';  // 收藏/候选名单（localStorage，暂不登录）

  // ===== 状态：对话列表 + 当前对话 id =====
  // 一条"对话" = { id, title, messages:[{role,text|answer,sources}], time }
  let conversations = [];
  let activeId = null;   // null 表示当前是还没内容的新对话
  let compareSet = [];   // 对比选中的导师（最多4个）
  let lastSources = [];  // 最近一次渲染卡片的来源，供勾选时查找完整数据
  let teacherInfo = {};  // 名字 → 导师完整信息（收藏/套磁信时按名字查）
  let favorites = [];    // 收藏名单：[{name,title,direction,email,url,note}]

  // ===== 收藏名单（localStorage 本地存储，暂不做登录） =====
  function loadFavs() {
    try { favorites = JSON.parse(localStorage.getItem(FAV_KEY)) || []; }
    catch (e) { favorites = []; }
  }
  function saveFavs() { localStorage.setItem(FAV_KEY, JSON.stringify(favorites)); }
  function isFav(name) { return favorites.some(f => f.name === name); }
  function toggleFav(t) {
    if (isFav(t.name)) {
      favorites = favorites.filter(f => f.name !== t.name);
    } else {
      favorites.push({ name: t.name, title: t.title || '', direction: t.direction || '',
                       email: t.email || '', url: t.url || '', note: '' });
    }
    saveFavs();
  }

  function loadState() {
    try {
      const s = JSON.parse(localStorage.getItem(STORE_KEY));
      conversations = (s && s.conversations) || [];
      activeId = (s && s.activeId) || null;
    } catch (e) { conversations = []; activeId = null; }
  }
  function saveState() {
    localStorage.setItem(STORE_KEY, JSON.stringify({ conversations, activeId }));
  }
  function getActive() {
    return conversations.find(c => c.id === activeId) || null;
  }

  // ===== 主题切换 =====
  function applyTheme(theme) {
    document.body.classList.toggle('dark', theme === 'dark');
    // 高亮当前主题选项（打勾）
    themeMenu.querySelectorAll('.theme-option').forEach(o => {
      o.classList.toggle('active', o.dataset.theme === theme);
    });
    localStorage.setItem(THEME_KEY, theme);
  }
  // 点图标 → 开/关滑动窗口
  themeBtn.addEventListener('click', e => {
    e.stopPropagation();
    themeMenu.classList.toggle('open');
  });
  // 点某个主题 → 切换并关闭
  themeMenu.querySelectorAll('.theme-option').forEach(o => {
    o.addEventListener('click', () => {
      applyTheme(o.dataset.theme);
      themeMenu.classList.remove('open');
    });
  });
  // 点页面其他地方 → 关闭窗口
  document.addEventListener('click', () => themeMenu.classList.remove('open'));

  // ===== 渲染历史列表（一条对话 = 一条；置顶在前，其余按时间倒序） =====
  function renderHistory() {
    const list = conversations.slice().sort((a, b) =>
      ((b.pinned ? 1 : 0) - (a.pinned ? 1 : 0)) || (b.time - a.time));
    historyList.innerHTML = list.map(c => {
      const t = String(c.title || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      return '<div class="history-item' + (c.id === activeId ? ' active' : '') + (c.pinned ? ' pinned' : '') +
        '" data-id="' + c.id + '">' +
        (c.pinned ? '<span class="item-pin-tag">置顶</span>' : '') +
        '<span class="item-title">' + t + '</span>' +
        '<span class="item-actions">' +
          '<button class="item-act item-rename" title="重命名">✎</button>' +
          '<button class="item-act item-pin" title="' + (c.pinned ? '取消置顶' : '置顶') + '">' + (c.pinned ? '↓' : '↑') + '</button>' +
          '<button class="item-act item-del" title="删除">×</button>' +
        '</span>' +
      '</div>';
    }).join('');
  }

  // 历史对话重命名（原地输入框，回车/失焦保存，Esc 取消）
  function startRenameHistory(id) {
    const el = historyList.querySelector('.history-item[data-id="' + id + '"]');
    const c = conversations.find(x => x.id === id);
    if (!el || !c) return;
    const titleEl = el.querySelector('.item-title');
    if (!titleEl) return;
    const inp = document.createElement('input');
    inp.className = 'item-edit';
    inp.value = c.title || '';
    titleEl.replaceWith(inp);
    inp.focus();
    inp.select();
    let done = false;
    const finish = save => {
      if (done) return;
      done = true;
      if (save) {
        const v = inp.value.trim();
        if (v) { c.title = v; saveState(); }
      }
      renderHistory();
    };
    inp.addEventListener('keydown', e => {
      e.stopPropagation();
      if (e.key === 'Enter') { e.preventDefault(); finish(true); }
      else if (e.key === 'Escape') finish(false);
    });
    inp.addEventListener('click', e => e.stopPropagation());
    inp.addEventListener('blur', () => finish(true));
  }

  historyList.addEventListener('click', e => {
    const el = e.target.closest('.history-item');
    if (!el) return;
    const id = Number(el.dataset.id);
    // 点了删除按钮：删掉这条对话
    if (e.target.closest('.item-del')) {
      conversations = conversations.filter(c => c.id !== id);
      if (activeId === id) activeId = null;
      saveState();
      renderChat();
      renderHistory();
      return;
    }
    // 置顶 / 取消置顶
    if (e.target.closest('.item-pin')) {
      const c = conversations.find(x => x.id === id);
      if (c) { c.pinned = !c.pinned; saveState(); renderHistory(); }
      return;
    }
    // 重命名
    if (e.target.closest('.item-rename')) { startRenameHistory(id); return; }
    // 否则：打开这条对话
    activeId = id;
    saveState();
    renderChat();
    renderHistory();
  });

  // ===== 新对话：切换到一个全新的空对话 =====
  newChatBtn.addEventListener('click', () => {
    activeId = null;
    input.value = '';
    saveState();
    renderChat();
    renderHistory();
  });

  // ===== 简易 markdown 渲染 =====
  function renderMarkdown(text) {
    let html = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    const lines = html.split('\n');
    let out = '', inList = false;
    for (const line of lines) {
      const m = line.match(/^\s*[-*]\s+(.*)$/);
      if (m) {
        if (!inList) { out += '<ul>'; inList = true; }
        out += '<li>' + m[1] + '</li>';
      } else {
        if (inList) { out += '</ul>'; inList = false; }
        if (line.trim()) out += '<p>' + line + '</p>';
      }
    }
    if (inList) out += '</ul>';
    return out;
  }

  function scrollBottom() { chat.scrollTop = chat.scrollHeight; }
  function userDOM(text) {
    const d = document.createElement('div');
    d.className = 'msg user'; d.textContent = text; return d;
  }
  // 职称排序：教授 > 副教授 > 讲师 > 助教 > 实验教师 > 未知
  const TITLE_ORDER = { '教授': 0, '研究员': 0, '副教授': 1, '副研究员': 1, '讲师': 2, '助教': 3, '实验教师': 4 };
  function byTitle(a, b) {
    const ra = (a.title in TITLE_ORDER) ? TITLE_ORDER[a.title] : 5;
    const rb = (b.title in TITLE_ORDER) ? TITLE_ORDER[b.title] : 5;
    if (ra !== rb) return ra - rb;
    return a.name.localeCompare(b.name, 'zh');
  }

  function assistantDOM(answer, sources) {
    let html = '<div class="answer">' + renderMarkdown(answer) + '</div>';
    if (sources && sources.length) {
      lastSources = sources;   // 记住来源，供对比勾选查找
      sources.forEach(s => { teacherInfo[s.name] = s; });  // 收藏/套磁信按名字查完整信息
    }
    if (sources && sources.length >= 1) {
      // 所有来源都渲染成结构化信息卡片（单个导师也一样是卡片）
      const sorted = sources.slice().sort(byTitle);
      const collapse = sorted.length > 8;  // 超过 8 个（约两行以上）就折叠
      html += '<div class="cards' + (collapse ? ' collapsed' : '') + '">' + sorted.map(s => {
        const fav = isFav(s.name);
        return '<div class="tcard">' +
          '<div class="tcard-head">' +
            '<span class="tcard-name">' + s.name + '</span>' +
            '<span class="tcard-badge">' + (s.title || '职称未知') + '</span>' +
          '</div>' +
          (s.college ? '<div class="tcard-college">' + s.college + '</div>' : '') +
          '<div class="tcard-dir"><span class="label">研究方向</span>' + (s.direction || '未知') + '</div>' +
          '<div class="tcard-foot">' +
            '<a href="' + s.url + '" target="_blank">查看主页 →</a>' +
            '<div class="tcard-acts">' +
              '<button class="fav-btn' + (fav ? ' on' : '') + '" data-fav="' + s.name + '" title="收藏/取消收藏">' + (fav ? '★' : '☆') + '</button>' +
              '<label class="tcard-cmp"><input type="checkbox" class="cmp-check" data-name="' + s.name + '"> 对比</label>' +
            '</div>' +
          '</div>' +
        '</div>';
      }).join('') + '</div>';
      if (collapse) {
        html += '<button class="cards-toggle" data-total="' + sorted.length + '">展开全部 ' + sorted.length + ' 位导师</button>';
      }
    }
    const d = document.createElement('div');
    d.className = 'msg assistant';
    d.innerHTML = html;
    return d;
  }

  // 根据当前对话重新渲染整个聊天区
  function renderChat() {
    messages.innerHTML = '';
    const conv = getActive();
    if (!conv || conv.messages.length === 0) {
      welcome.style.display = '';
      welcome.appendChild(inputBox);   // 输入框放回欢迎页（居中）
      welcome.appendChild(scopeBar);   // 学校/学院选择器跟着输入框走
      return;
    }
    welcome.style.display = 'none';
    composerInner.insertBefore(inputBox, composerInner.firstChild);  // 输入框移到下方
    composerInner.insertBefore(scopeBar, inputBox);                // 选择器放在输入框上方
    conv.messages.forEach(m => {
      if (m.role === 'user') messages.appendChild(userDOM(m.text));
      else messages.appendChild(assistantDOM(m.answer, m.sources));
    });
    scrollBottom();
  }

  async function ask(q) {
    const question = (q || input.value).trim();
    if (!question) return;
    input.value = '';

    // 当前没有对话就新建一个（标题用第一个问题）
    let conv = getActive();
    if (!conv) {
      conv = { id: Date.now(), title: question, messages: [], time: Date.now() };
      conversations.push(conv);
      activeId = conv.id;
    }
    conv.title = conv.title || question;
    // 把当前对话已有的消息转成后端要的 history 格式（只取最近 20 条，防止越来越长）
    const history = conv.messages.slice(-20).map(m => {
      if (m.role === 'user') return { role: 'user', content: m.text };
      // assistant：把该回答引用的导师资料也带上（职称/方向），
      // 这样后续追问"他是什么职称"时，AI 能从历史里查到，不用重新检索
      let content = m.answer;
      if (m.sources && m.sources.length) {
        content += '\n\n[本条回答引用的导师资料] ' + m.sources.map(s =>
          s.name + '（职称：' + (s.title || '未知') + '；方向：' + (s.direction || '未知') + '）'
        ).join('；');
      }
      return { role: 'assistant', content };
    });
    conv.messages.push({ role: 'user', text: question });

    renderChat();
    // 加"检索中…"
    const typing = document.createElement('div');
    typing.className = 'msg assistant';
    typing.innerHTML = '<span class="typing">检索中…</span>';
    messages.appendChild(typing);
    scrollBottom();
    btn.disabled = true;

    try {
      const resp = await fetch(API_BASE + '/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, history, college: collegeSelect.value })
      });
      const data = await resp.json();
      conv.messages.push({ role: 'assistant', answer: data.answer, sources: data.sources });
    } catch (e) {
      conv.messages.push({ role: 'assistant', answer: '请求失败：' + e.message, sources: [] });
    } finally {
      conv.time = Date.now();
      saveState();
      renderChat();
      renderHistory();
      btn.disabled = false;
    }
  }

  btn.addEventListener('click', () => ask());
  input.addEventListener('keydown', e => { if (e.key === 'Enter') ask(); });
  // 卡片"展开/收起"
  document.addEventListener('click', e => {
    const btn = e.target.closest('.cards-toggle');
    if (!btn) return;
    const cards = btn.previousElementSibling;
    if (!cards) return;
    if (cards.classList.contains('collapsed')) {
      cards.classList.remove('collapsed');
      btn.textContent = '收起';
    } else {
      cards.classList.add('collapsed');
      btn.textContent = '展开全部 ' + btn.dataset.total + ' 位导师';
    }
  });

  // ===== 导师对比（可选：悬停卡片才显示勾选框，默认不影响卡片） =====
  // 勾选/取消勾选卡片上的"对比"
  document.addEventListener('change', e => {
    const cb = e.target.closest('.cmp-check');
    if (!cb) return;
    const teacher = lastSources.find(s => s.name === cb.dataset.name);
    if (cb.checked) {
      if (compareSet.length >= 4) {
        cb.checked = false;
        alert('最多对比 4 位导师');
        return;
      }
      if (teacher) compareSet.push(teacher);
    } else {
      compareSet = compareSet.filter(t => t.name !== cb.dataset.name);
    }
    updateCompareBar();
  });

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function updateCompareBar() {
    const bar = document.getElementById('compareBar');
    if (compareSet.length >= 2) {
      bar.classList.remove('hidden');
      document.getElementById('compareCount').textContent = compareSet.length;
    } else {
      bar.classList.add('hidden');
    }
  }
  function cmpRow(label, fn) {
    return '<tr><td>' + label + '</td>' + compareSet.map(t => '<td>' + fn(t) + '</td>').join('') + '</tr>';
  }
  function openCompare() {
    const body = document.getElementById('compareBody');
    let html = '<table class="cmp-table"><thead><tr><th>项目</th>';
    compareSet.forEach(t => { html += '<th>' + esc(t.name) + '</th>'; });
    html += '</tr></thead><tbody>';
    html += cmpRow('职称', t => esc(t.title || '未知'));
    html += cmpRow('研究方向', t => esc(t.direction || '未知'));
    html += cmpRow('邮箱', t => t.email ? esc(t.email) : '—');
    html += cmpRow('简介摘要', t => t.intro ? esc(t.intro.slice(0, 150)) + '…' : '—');
    html += cmpRow('主页', t => '<a href="' + t.url + '" target="_blank">查看 →</a>');
    html += '</tbody></table>';
    body.innerHTML = html;
    document.getElementById('compareModal').classList.remove('hidden');
  }

  document.getElementById('compareBar').addEventListener('click', openCompare);
  document.getElementById('compareClose').addEventListener('click', () => {
    document.getElementById('compareModal').classList.add('hidden');
  });
  document.getElementById('compareModal').addEventListener('click', e => {
    if (e.target === e.currentTarget) e.currentTarget.classList.add('hidden');
  });

  // ===== 浏览（方向 / 画像推荐） =====
  const browseBtn = document.getElementById('browseBtn');
  const browseModal = document.getElementById('browseModal');
  browseBtn.addEventListener('click', () => {
    browseModal.classList.remove('hidden');
    dirCollege = collegeSelect.value;   // 方向页默认跟随输入框选的学院
    loadDirections();
  });
  document.getElementById('browseClose').addEventListener('click', () => browseModal.classList.add('hidden'));
  browseModal.addEventListener('click', e => { if (e.target === e.currentTarget) browseModal.classList.add('hidden'); });

  document.querySelectorAll('.btab').forEach(t => {
    t.addEventListener('click', () => {
      document.querySelectorAll('.btab').forEach(x => x.classList.remove('active'));
      t.classList.add('active');
      const tab = t.dataset.tab;
      document.getElementById('tab-dir').classList.toggle('hidden', tab !== 'dir');
      document.getElementById('tab-rec').classList.toggle('hidden', tab !== 'rec');
    });
  });

  // 生成一张导师信息卡片
  function teacherCard(t) {
    return '<div class="dirt-card">' +
      '<div class="tcard-head"><span class="tcard-name">' + t.name + '</span>' +
      '<span class="tcard-title">' + (t.title || '职称未标注') + '</span></div>' +
      '<div class="tcard-dir">' + (t.direction || '') + '</div>' +
      (t.intro ? '<div class="tcard-intro">' + t.intro + '</div>' : '') +
      (t.url ? '<a class="tcard-link" href="' + t.url + '" target="_blank" rel="noopener">查看主页 ↗</a>' : '') +
      '</div>';
  }

  let dirList = [];  // 当前加载的导师分组
  let dirCollege = '';  // 方向页当前选的学院

  async function loadDirections() {
    const el = document.getElementById('tab-dir');
    el.innerHTML = '加载中…';
    const colleges = (schoolList[0] && schoolList[0].colleges) || [];
    // 没选学院时默认显示第一个（数学与统计学学院）
    if (!dirCollege || !colleges.some(c => c.name === dirCollege)) {
      dirCollege = collegeSelect.value || (colleges[0] ? colleges[0].name : '');
    }
    const r = await fetch(API_BASE + '/directions?college=' + encodeURIComponent(dirCollege));
    const d = await r.json();
    dirList = d.directions;

    // 选学院下拉 + 该院导师卡片（按职称排序）
    const selHtml = '<select id="dirCollegeSel" class="dir-college-sel">' +
      colleges.map(c => '<option value="' + c.name + '"' + (c.name === dirCollege ? ' selected' : '') + '>' + c.name + '</option>').join('') +
      '</select>';
    const teachers = (dirList[0] && dirList[0].teachers) || [];
    el.innerHTML = selHtml +
      '<div id="dir-detail">' +
      (teachers.length ? teachers.slice().sort(byTitle).map(teacherCard).join('') : '暂无数据') +
      '</div>';

    const dirSel = document.getElementById('dirCollegeSel');
    upgradeSelect(dirSel);   // 原生下拉 → 自定义样式下拉
    dirSel.addEventListener('change', e => {
      dirCollege = e.target.value;
      loadDirections();
    });
  }

  document.getElementById('recBtn').addEventListener('click', async () => {
    const body = {
      direction: document.getElementById('recDir').value,
      goal: document.getElementById('recGoal').value,
      college: document.getElementById('recCollege').value
    };
    const r = await fetch(API_BASE + '/recommend', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const d = await r.json();
    const el = document.getElementById('recResult');
    if (!d.recommendations.length) { el.innerHTML = '未找到匹配的导师'; return; }
    el.innerHTML = d.recommendations.map(x =>
      '<div class="rec-item"><div class="r-name">' + x.name + '（' + (x.title || '未知') + '）</div>' +
      '<div class="r-meta">' + (x.college ? x.college + ' · ' : '') + (x.direction || '') + '</div>' +
      '<div class="r-reason">' + x.reasons.join('；') + '</div></div>'
    ).join('');
  });

  // ===== 收藏 / 候选名单 =====
  const favModal = document.getElementById('favModal');
  const favListBtn = document.getElementById('favListBtn');
  const favBody = document.getElementById('favBody');

  // 预设状态：比自由输入更简洁，点选即保存
  const FAV_STATUSES = ['未处理', '已发邮件', '等回复', '已回复'];

  function renderFavList() {
    if (!favorites.length) {
      favBody.innerHTML = '<div class="fav-empty">还没有收藏导师，在聊天里的导师卡片上点 ☆ 加入。</div>';
      return;
    }
    favBody.innerHTML = favorites.map((f, i) =>
      '<div class="modal-row">' +
        (f.url ? '<a class="fav-name" href="' + f.url + '" target="_blank" title="打开主页">' + f.name + '</a>'
               : '<span class="fav-name">' + f.name + '</span>') +
        '<span class="fav-meta">' + (f.title || '') + '</span>' +
        '<select class="note" data-i="' + i + '">' +
          FAV_STATUSES.map(s => '<option' + (s === f.note ? ' selected' : '') + '>' + s + '</option>').join('') +
        '</select>' +
        '<button class="fav-del" data-del="' + i + '" title="移除">×</button>' +
      '</div>'
    ).join('');
  }

  favListBtn.addEventListener('click', () => { renderFavList(); favModal.classList.remove('hidden'); });

  // 状态改动即保存
  favBody.addEventListener('change', e => {
    const sel = e.target.closest('select.note');
    if (!sel) return;
    const i = Number(sel.dataset.i);
    if (favorites[i]) { favorites[i].note = sel.value; saveFavs(); }
  });
  // 移除收藏
  favBody.addEventListener('click', e => {
    const del = e.target.closest('[data-del]');
    if (!del) return;
    favorites.splice(Number(del.dataset.del), 1);
    saveFavs();
    renderFavList();
    renderChat();   // 同步更新卡片上的星标
  });

  // ===== 写套磁信：选学院 → 选导师 → 给出导师邮箱 + 上传简历/套磁信两份 Word =====
  const emailModal = document.getElementById('emailModal');
  const emailCollegeSel = document.getElementById('emailCollegeSel');
  const emailTeacherSel = document.getElementById('emailTeacherSel');
  const emailAddr = document.getElementById('emailAddr');
  const emailAddrText = document.getElementById('emailAddrText');
  const emailCopyBtn = document.getElementById('emailCopyBtn');
  let emailTeachers = [];   // 当前学院下的导师列表
  let emailTarget = null;   // 当前选中的导师（含 name/title/direction/email）

  function setEmailTarget(t) {
    emailTarget = t;
    document.getElementById('emailTeacher').textContent = t
      ? '收件导师：' + t.name + (t.title ? '（' + t.title + '）' : '') + (t.direction ? '，方向：' + t.direction : '')
      : '';
    if (t && t.email) {
      emailAddr.classList.remove('hidden');
      emailAddrText.textContent = t.email;
      emailCopyBtn.textContent = '复制';
    } else if (t) {
      emailAddr.classList.remove('hidden');
      emailAddrText.textContent = '该导师页面未提供邮箱，可点开导师主页查看联系方式';
      emailCopyBtn.style.display = 'none';
    } else {
      emailAddr.classList.add('hidden');
      emailAddrText.textContent = '';
    }
    if (t && t.email) emailCopyBtn.style.display = '';
    // 换导师/换学院时清掉上次的 AI 生成结果
    const rw = document.getElementById('emailMergeResultWrap');
    if (rw) rw.classList.add('hidden');
  }

  async function loadEmailTeachers(college) {
    emailTeachers = [];
    emailTeacherSel.innerHTML = '<option value="">选择导师</option>';
    refreshCustom(emailTeacherSel);
    setEmailTarget(null);
    if (!college) return;
    try {
      const r = await fetch(API_BASE + '/directions?college=' + encodeURIComponent(college));
      const d = await r.json();
      const list = (d.directions && d.directions[0] && d.directions[0].teachers) || [];
      emailTeachers = list.slice().sort(byTitle);
      emailTeacherSel.innerHTML = '<option value="">选择导师</option>' +
        emailTeachers.map((t, i) => '<option value="' + i + '">' + t.name + (t.title ? '（' + t.title + '）' : '') + '</option>').join('');
      refreshCustom(emailTeacherSel);
    } catch (e) { /* 加载失败忽略 */ }
  }

  emailCollegeSel.addEventListener('change', e => loadEmailTeachers(e.target.value));
  emailTeacherSel.addEventListener('change', e => {
    const i = Number(e.target.value);
    setEmailTarget(e.target.value !== '' && emailTeachers[i] ? emailTeachers[i] : null);
  });

  emailCopyBtn.addEventListener('click', () => {
    const txt = emailAddrText.textContent || '';
    if (!txt || !txt.includes('@')) return;
    const done = () => { emailCopyBtn.textContent = '已复制 ✓'; setTimeout(() => { emailCopyBtn.textContent = '复制'; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(done, () => fallbackCopy(txt, done));
    } else { fallbackCopy(txt, done); }
  });
  function fallbackCopy(txt, done) {
    const ta = document.createElement('textarea');
    ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); done(); } catch (e) {}
    document.body.removeChild(ta);
  }

  // 上传两份 Word：校验格式、显示文件名，并记住文件对象（供 AI 合并用）
  let resumeObj = null, templateObj = null;
  function bindWordUpload(inputId, nameId, setFile) {
    const inp = document.getElementById(inputId);
    const nm = document.getElementById(nameId);
    inp.addEventListener('change', () => {
      const f = inp.files && inp.files[0];
      setFile(null);
      if (!f) { nm.textContent = '未选择文件'; return; }
      if (!/\.(doc|docx)$/i.test(f.name)) {
        nm.textContent = '只支持 .doc / .docx 文件';
        inp.value = '';
        return;
      }
      nm.textContent = f.name;
      setFile(f);
    });
  }
  bindWordUpload('resumeFile', 'resumeName', f => { resumeObj = f; });
  bindWordUpload('templateFile', 'templateName', f => { templateObj = f; });

  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => {
        const s = String(r.result || '');
        resolve(s.includes(',') ? s.split(',')[1] : s);
      };
      r.onerror = reject;
      r.readAsDataURL(file);
    });
  }

  // 上传的两份 Word 合并 → AI 生成最终套磁信
  document.getElementById('emailMergeBtn').addEventListener('click', async () => {
    const wrap = document.getElementById('emailMergeResultWrap');
    const out = document.getElementById('emailMergeResult');
    wrap.classList.remove('hidden');
    if (!emailTarget) { out.textContent = '请先选择学院和导师'; return; }
    if (!resumeObj || !templateObj) { out.textContent = '请先上传「个人简历」和「套磁信模板」两份 Word 文件'; return; }
    if (!/\.docx$/i.test(resumeObj.name) || !/\.docx$/i.test(templateObj.name)) {
      out.textContent = 'AI 合并只支持 .docx 格式（旧版 .doc 请先用 Word 另存为 .docx）';
      return;
    }
    out.textContent = 'AI 生成中…（约 10 秒）';
    try {
      const [rb, tb] = await Promise.all([fileToBase64(resumeObj), fileToBase64(templateObj)]);
      const r = await fetch(API_BASE + '/merge_email', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: emailTarget.name, title: emailTarget.title || '',
          direction: emailTarget.direction || '', email: emailTarget.email || '',
          resume_b64: rb, template_b64: tb
        })
      });
      const d = await r.json();
      out.textContent = d.error ? d.error : (d.draft || '生成失败，请重试');
    } catch (e) { out.textContent = '请求失败：' + e.message; }
  });
  document.getElementById('emailResultCopyBtn').addEventListener('click', () => {
    const txt = document.getElementById('emailMergeResult').textContent || '';
    if (!txt) return;
    const btnEl = document.getElementById('emailResultCopyBtn');
    const done = () => { btnEl.textContent = '已复制 ✓'; setTimeout(() => { btnEl.textContent = '复制'; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(done, () => fallbackCopy(txt, done));
    } else { fallbackCopy(txt, done); }
  });

  document.getElementById('emailMenuBtn').addEventListener('click', () => {
    emailModal.classList.remove('hidden');
  });

  // 弹窗关闭（带 data-close 的 × 按钮） + 点空白处关闭
  document.querySelectorAll('[data-close]').forEach(b => {
    b.addEventListener('click', () => document.getElementById(b.dataset.close).classList.add('hidden'));
  });
  [favModal, emailModal].forEach(m => {
    m.addEventListener('click', e => { if (e.target === e.currentTarget) m.classList.add('hidden'); });
  });

  // ===== 事件委托：收藏星标 =====
  document.addEventListener('click', e => {
    // 收藏 / 取消收藏
    const favBtn = e.target.closest('[data-fav]');
    if (favBtn) {
      const name = favBtn.dataset.fav;
      const t = teacherInfo[name] || { name };
      toggleFav(t);
      const on = isFav(name);
      favBtn.classList.toggle('on', on);
      favBtn.textContent = on ? '★' : '☆';
      return;
    }
  });

  // ===== 左侧栏拖动伸缩 =====
  let startX = 0, startW = 0;
  resize.addEventListener('mousedown', e => {
    e.preventDefault();
    startX = e.clientX;
    startW = sidebar.offsetWidth;
    sidebar.classList.add('resizing');
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  });
  function onMove(e) {
    const w = Math.min(480, Math.max(180, startW + (e.clientX - startX)));
    app.style.setProperty('--sidebar-w', w + 'px');
  }
  function onUp() {
    document.removeEventListener('mousemove', onMove);
    document.removeEventListener('mouseup', onUp);
    sidebar.classList.remove('resizing');
    localStorage.setItem(WIDTH_KEY, sidebar.style.width);
  }

  // ===== 侧栏收起 / 展开 =====
  collapseBtn.addEventListener('click', () => {
    app.classList.add('collapsed');
    localStorage.setItem(COLLAPSE_KEY, '1');
  });
  expandBtn.addEventListener('click', () => {
    app.classList.remove('collapsed');
    localStorage.setItem(COLLAPSE_KEY, '0');
  });

  // ===== 学校/学院选择器 =====
  let schoolList = [];   // 学校列表（从 /colleges 加载）

  // 把原生 <select> 升级成统一样式的自定义下拉（原 select 隐藏但保留，逻辑不变）
  function upgradeSelect(sel) {
    if (!sel || sel.dataset.upgraded) return;
    sel.dataset.upgraded = '1';
    sel.classList.add('native-hidden');
    const wrap = document.createElement('div');
    wrap.className = 'cselect';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'cselect-btn';
    btn.innerHTML = '<span class="cselect-label"></span>' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>';
    const menu = document.createElement('div');
    menu.className = 'cselect-menu hidden';
    wrap.appendChild(btn);
    wrap.appendChild(menu);
    sel.parentNode.insertBefore(wrap, sel.nextSibling);

    function refresh() {
      const opts = Array.from(sel.options);
      menu.innerHTML = opts.map(o => {
        const val = (o.value || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;');
        return '<div class="cselect-opt' + (o.value === sel.value ? ' selected' : '') +
          '" data-value="' + val + '"><span class="cselect-opt-label">' + o.textContent + '</span></div>';
      }).join('');
      const cur = opts.find(o => o.value === sel.value) || opts[0];
      btn.querySelector('.cselect-label').textContent = cur ? cur.textContent : '';
      fitWidth();
    }

    // 让「按钮」和「选项菜单」等宽：按最长选项文字的宽度算一个统一宽度
    function fitWidth() {
      const cs = getComputedStyle(btn);
      const meas = document.createElement('span');
      meas.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap;font-weight:600;';
      meas.style.fontSize = cs.fontSize;
      meas.style.fontFamily = cs.fontFamily;
      document.body.appendChild(meas);
      let maxW = 0;
      Array.from(sel.options).forEach(o => {
        meas.textContent = o.textContent || '';
        maxW = Math.max(maxW, meas.offsetWidth);
      });
      document.body.removeChild(meas);
      wrap.style.width = Math.max(maxW + 56, 120) + 'px';   // 文字 + 左右内边距 + 箭头/勾
    }
    sel._refreshCustom = refresh;

    function onScroll(e) {
      if (menu.contains(e.target)) return;   // 菜单自己滚动时不关
      closeMenu();
    }

    function closeMenu() {
      if (!wrap.classList.contains('open')) return;
      wrap.classList.remove('open');
      menu.classList.add('hidden');
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', closeMenu);
    }

    function openMenu() {
      // 菜单挂到 body 上用 fixed 定位：避免在弹窗（overflow: auto）里被裁剪、显示不全
      document.body.appendChild(menu);
      menu.classList.remove('hidden');
      menu.style.position = 'fixed';
      const r = btn.getBoundingClientRect();
      menu.style.left = r.left + 'px';
      menu.style.width = r.width + 'px';
      const menuH = menu.offsetHeight;
      const spaceBelow = window.innerHeight - r.bottom;
      if (spaceBelow < menuH + 8 && r.top > menuH + 8) {
        // 下方放不下且上方放得下 → 向上弹出
        menu.style.top = 'auto';
        menu.style.bottom = (window.innerHeight - r.top + 6) + 'px';
      } else {
        menu.style.bottom = 'auto';
        menu.style.top = (r.bottom + 6) + 'px';
      }
      wrap.classList.add('open');
      window.addEventListener('scroll', onScroll, true);
      window.addEventListener('resize', closeMenu);
    }

    btn.addEventListener('click', e => {
      e.stopPropagation();
      // 关掉其它已打开的下拉
      document.querySelectorAll('.cselect.open').forEach(w => { if (w !== wrap) w.classList.remove('open'); });
      document.querySelectorAll('.cselect-menu').forEach(m => { if (m !== menu) m.classList.add('hidden'); });
      if (wrap.classList.contains('open')) closeMenu(); else openMenu();
    });
    menu.addEventListener('click', e => {
      const opt = e.target.closest('.cselect-opt');
      if (!opt) return;
      sel.value = opt.dataset.value;
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      closeMenu();
      refresh();
    });
    document.addEventListener('click', closeMenu);
    refresh();
  }

  function refreshCustom(sel) {
    if (sel && sel._refreshCustom) sel._refreshCustom();
  }

  function fillCollegeOptions(school) {
    const cols = school.colleges || [];
    const opts = '<option value="">全部学院</option>' +
      cols.map(c => '<option value="' + c.name + '">' + c.name + '</option>').join('');
    collegeSelect.innerHTML = opts;
    refreshCustom(collegeSelect);
    const recCollege = document.getElementById('recCollege');
    if (recCollege) { recCollege.innerHTML = opts; refreshCustom(recCollege); }
    // 写套磁信弹窗里的「选择学院」下拉（默认项文字不同）
    const eCol = document.getElementById('emailCollegeSel');
    if (eCol) {
      eCol.innerHTML = '<option value="">选择学院</option>' +
        cols.map(c => '<option value="' + c.name + '">' + c.name + '</option>').join('');
      refreshCustom(eCol);
    }
  }

  async function loadColleges() {
    try {
      const r = await fetch(API_BASE + '/colleges');
      const d = await r.json();
      schoolList = d.schools || [];
      schoolSelect.innerHTML = schoolList.map((s, i) => '<option value="' + i + '">' + s.name + '</option>').join('');
      refreshCustom(schoolSelect);
      if (schoolList.length) fillCollegeOptions(schoolList[0]);
    } catch (e) { /* 加载失败不阻塞主流程 */ }
  }

  schoolSelect.addEventListener('change', () => {
    const s = schoolList[Number(schoolSelect.value)];
    if (s) fillCollegeOptions(s);
  });

  // ===== 初始化 =====
  applyTheme(localStorage.getItem(THEME_KEY) || 'light');
  const savedW = localStorage.getItem(WIDTH_KEY);
  if (savedW) app.style.setProperty('--sidebar-w', savedW);
  if (localStorage.getItem(COLLAPSE_KEY) === '1') app.classList.add('collapsed');
  // 把原生下拉升级成统一样式的自定义下拉
  upgradeSelect(schoolSelect);
  upgradeSelect(collegeSelect);
  upgradeSelect(document.getElementById('recCollege'));
  upgradeSelect(document.getElementById('recGoal'));
  upgradeSelect(document.getElementById('emailCollegeSel'));
  upgradeSelect(document.getElementById('emailTeacherSel'));
  loadState();
  loadFavs();
  loadColleges();
  renderChat();
  renderHistory();
