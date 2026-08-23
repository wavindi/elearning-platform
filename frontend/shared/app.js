/* Step Academy — shared application core.
   One canonical English implementation; ar/ and fr/ localize at runtime
   through window.I18N + shared/localize.js. */
'use strict';

const LOCAL_API = /^(localhost|127\.0\.0\.1)$/.test(location.hostname) && location.port === '8000';
const API = LOCAL_API ? 'http://127.0.0.1:8922/api' : '/elearning/api';
const S = {
  token: localStorage.stepToken || '',
  user: null,
  students: [],
  groups: [],
  testsCache: [],
  badgeTimer: null,
  studentSearch: '',
  resourceChip: 'all'
};

const $ = x => document.getElementById(x);
const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function api(p, o = {}) {
  let h = o.headers || {};
  if (S.token) h.Authorization = 'Bearer ' + S.token;
  if (o.body && !(o.body instanceof FormData)) { h['Content-Type'] = 'application/json'; o.body = JSON.stringify(o.body); }
  let r = await fetch(API + p, { ...o, headers: h });
  let d = await r.json().catch(() => ({ detail: r.statusText }));
  if (!r.ok) throw Error(d.detail || 'Request failed');
  return d;
}

function toast(t) {
  $('toast').textContent = t;
  $('toast').classList.add('show');
  setTimeout(() => $('toast').classList.remove('show'), 2400);
}

function fmt(x) {
  return x ? new Date(x).toLocaleString(['en-GB'], { dateStyle: 'medium', timeStyle: 'short' }) : '—';
}

function obj(f) { return Object.fromEntries(new FormData(f)); }

function openModal(t, b) {
  $('modalTitle').textContent = t;
  $('modalBody').innerHTML = b;
  $('modal').classList.add('open');
}
function closeModal() { $('modal').classList.remove('open'); }
$('modal').onclick = e => { if (e.target === $('modal')) closeModal(); };

/* ---------- UX helpers ---------- */

function skeleton(v) {
  if (typeof v === 'string') v = $(v);
  v.innerHTML = `<div class="skeleton" style="height:110px;border-radius:20px"></div><div class="grid" style="margin-top:14px">${'<div class="skeleton"></div>'.repeat(4)}</div>`;
}

function emptyBox(emoji, msg, ctaLabel, ctaAction) {
  return `<div class="empty-cta"><span class="big">${emoji}</span>${esc(msg)}${ctaLabel ? `<div style="margin-top:12px"><button class="btn primary" onclick="${ctaAction}">${ctaLabel}</button></div>` : ''}</div>`;
}

async function withBusy(btn, fn) {
  if (!btn) return fn();
  const old = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spin"></span>' + old;
  try { await fn(); }
  catch (e) { toast(e.message || 'Something went wrong'); }
  finally { btn.disabled = false; btn.innerHTML = old; }
}

function confetti() {
  let box = document.createElement('div');
  box.className = 'confetti';
  const colors = ['#6758e8', '#9a67f3', '#3f8cff', '#43c8d7', '#42c987', '#ffc85c', '#fa6e87'];
  for (let i = 0; i < 70; i++) {
    let p = document.createElement('i');
    p.style.left = Math.random() * 100 + 'vw';
    p.style.background = colors[i % colors.length];
    p.style.animationDuration = (2.1 + Math.random() * 1.8) + 's';
    p.style.animationDelay = (Math.random() * .5) + 's';
    p.style.transform = `rotate(${Math.random() * 360}deg)`;
    box.appendChild(p);
  }
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 4200);
}

function scoreFace(ratio) {
  if (ratio >= .8) return '🌟 Excellent — great work!';
  if (ratio >= .6) return '👍 Good progress — keep going!';
  return '💪 Keep practising — you will get there!';
}

/* ---------- auth flow ---------- */

async function devEnter(role) {
  try {
    localStorage.removeItem('stepToken');
    S.token = '';
    start(await api('/auth/dev-login/' + role, { method: 'POST' }));
  } catch (e) { alert(e.message); }
}

async function start(d) {
  if (d) { S.token = d.token; localStorage.stepToken = d.token; }
  try {
    S.user = await api('/me');
    S.students = await api('/students');
    S.groups = await api('/groups');
    $('portal').classList.add('hide');
    $('app').classList.remove('hide');
    build();
    go('dashboard');
    startPolling();
  } catch (e) { logout(true); }
}

function logout(silent) {
  if (!silent && !confirm('Log out of Step Academy?')) return;
  stopPolling();
  try {
    if (S.token) fetch(API + '/auth/logout', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + S.token },
      keepalive: true
    }).catch(() => {});
  } catch (e) {}
  localStorage.removeItem('stepToken');
  location.reload();
}

/* ---------- navigation ---------- */

const menus = {
  teacher: [['dashboard', '🏠', 'Dashboard'], ['students', '👧', 'Students'], ['groups', '👥', 'Groups'], ['calendar', '📅', 'Calendar'], ['courses', '📚', 'Courses / Series'], ['tests', '📝', 'Weekly Tests'], ['resources', '📄', 'Resources'], ['messages', '💬', 'Messages'], ['progress', '📊', 'Progress'], ['settings', '⚙️', 'Settings']],
  parent: [['dashboard', '🏠', 'Dashboard'], ['calendar', '📅', 'Calendar'], ['tests', '📝', 'Tests & Results'], ['courses', '📚', 'Courses & Resources'], ['progress', '📊', 'Child Progress'], ['messages', '💬', 'Messages'], ['account', '👤', 'Account']],
  student: [['dashboard', '🏠', 'Home'], ['calendar', '📅', 'My Lessons'], ['courses', '📚', 'My Courses'], ['tests', '📝', 'My Tests'], ['homework', '📄', 'My Homework'], ['videos', '🎥', 'My Videos'], ['resources', '🔗', 'My Resources'], ['messages', '💬', 'Messages'], ['account', '👤', 'Profile']]
};

function role() { return ['admin', 'teacher'].includes(S.user.role) ? 'teacher' : S.user.role }

function build() {
  let m = menus[role()];
  $('views').innerHTML = [...new Set(m.map(x => x[0]).concat(['notifications']))].map(id => `<section id="v-${id}" class="view" role="region" aria-label="${esc(id)}"></section>`).join('');
  $('sideNav').innerHTML = m.map(x => `<button data-page="${x[0]}"><span aria-hidden="true">${x[1]}</span> ${x[2]}</button>`).join('');
  $('mobileNav').innerHTML = m.map(x => `<button data-page="${x[0]}"><i aria-hidden="true">${x[1]}</i>${x[2].split(' ')[0]}</button>`).join('');
  document.querySelectorAll('[data-page]').forEach(b => b.onclick = () => go(b.dataset.page));
  $('whoName').textContent = S.user.name;
  $('whoRole').textContent = role().toUpperCase() + (S.user.grade ? ' · ' + S.user.grade : '');
  $('hello').textContent = `Hello ${S.user.name.split(' ·')[0].split(' ')[0]} 👋`;
  $('unread').textContent = S.user.unread || 0;
}

let currentView = 'dashboard';
async function go(p) {
  currentView = p;
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'v-' + p));
  document.querySelectorAll('[data-page]').forEach(b => b.classList.toggle('active', b.dataset.page === p));
  let x = (menus[role()].find(x => x[0] === p) || [p, '', p])[2];
  $('title').textContent = x;
  skeleton('v-' + p);
  try { await render(p); }
  catch (e) { toast(e.message); $('v-' + p).innerHTML = emptyBox('😕', e.message || 'Could not load this page.', 'Try again', `go('${p}')`); }
}

async function render(p) {
  if (p === 'dashboard') return dashboard();
  if (p === 'students') return students();
  if (p === 'groups') return groups();
  if (p === 'calendar') return calendar();
  if (p === 'courses') return courses();
  if (p === 'tests') return tests();
  if (p === 'resources' || p === 'homework' || p === 'videos') return resources(p);
  if (p === 'messages') return messages();
  if (p === 'progress') return progress();
  if (p === 'settings' || p === 'account') return account(p);
  if (p === 'notifications') return notifications();
}

/* ---------- dynamic badges (polling layer) ---------- */

async function pollBadges() {
  if (document.hidden || !S.token) return;
  try {
    let b = await api('/badges');
    $('unread').textContent = b.unread;
    let btn = document.querySelector('.actions button.btn:not(.danger)');
    if (btn) btn.classList.toggle('has-badge', b.unread > 0);
    if (b.todo > 0 && role() === 'teacher' && !window._todoSeen) { window._todoSeen = true; }
    if (currentView === 'notifications') notifications().catch(() => {});
  } catch (e) { /* silent — badges are best-effort */ }
}

function startPolling() {
  stopPolling();
  pollBadges();
  S.badgeTimer = setInterval(pollBadges, 15000);
}
function stopPolling() { if (S.badgeTimer) clearInterval(S.badgeTimer); S.badgeTimer = null; }
document.addEventListener('visibilitychange', () => { if (!document.hidden) pollBadges(); });

/* ---------- shared form pieces ---------- */

function studentOpts() {
  return S.students.map(s => `<option value="${s.id}">${esc(s.name)} · ${esc(s.grade)}</option>`).join('');
}

function targetFields(multi = false) {
  return `<select name="target_kind" onchange="targetSwap(this)"><option value="student">One student</option><option value="group">A group</option><option value="all">All students</option></select><select name="target_id" ${multi ? 'multiple size="6"' : ''}>${studentOpts()}</select>${multi ? '<small class="muted">Hold Ctrl/Cmd to pick several recipients.</small>' : ''}`;
}

function targetSwap(e) {
  let n = e.nextElementSibling;
  if (e.value === 'student') n.innerHTML = studentOpts();
  else if (e.value === 'group') n.innerHTML = S.groups.map(g => `<option value="${g.id}">${esc(g.name)}</option>`).join('');
  else n.innerHTML = '<option value="0">Everyone</option>';
}

async function assignLoop(e, url) {
  e.preventDefault();
  let f = e.target, kind = f.target_kind.value;
  let ids = [...f.target_id.selectedOptions].map(x => +x.value);
  if (!ids.length) ids = [+f.target_id.value];
  let n = 0;
  for (let id of ids) {
    await api(url, { method: 'POST', body: { target_kind: kind, target_id: id } });
    n++;
  }
  closeModal();
  toast(n > 1 ? `Sent to ${n} recipients` : 'Sent');
  return n;
}

/* ---------- dashboards ---------- */

async function dashboard() {
  let o = await api('/overview'), v = $('v-dashboard');
  if (role() === 'teacher') {
    let slots = await api('/slots');
    v.innerHTML = `<div class="hero-card"><small>TEACHER CONTROL CENTER</small><h2>Good day, ${esc((S.user.name || '').split(' ·')[0])} 👋</h2><p>Everything you need to teach, organize and support your students.</p><div class="star-hero"><button class="btn primary" onclick="lessonForm()">＋ Create lesson</button><button class="btn" onclick="go('tests')">✅ Correction queue${o.tests_to_correct ? ` <span class="badge-dot">${o.tests_to_correct}</span>` : ''}</button><button class="btn" onclick="testForm()">＋ New weekly test</button></div></div><div class="stats" style="margin-top:14px"><div class="stat"><div class="ico">👧</div><b>${o.students}</b><span>Students</span></div><div class="stat"><div class="ico">👥</div><b>${o.groups}</b><span>Groups</span></div><div class="stat"><div class="ico">📅</div><b>${o.today_lessons}</b><span>Today's lessons</span></div><div class="stat"><div class="ico">📝</div><b>${o.tests_to_correct}</b><span>Tests to correct</span></div><div class="stat"><div class="ico">💬</div><b>${o.messages}</b><span>Messages</span></div></div><div class="section-head"><h2>Upcoming calendar</h2><button class="btn" onclick="go('calendar')">View calendar</button></div>${slotList(slots.slice(0, 5), true)}`;
    return;
  }
  let courses = await api('/courses'), res = await api('/resources'), msg = await api('/messages'),
    name = o.student?.name?.split(' ·')[0] || 'Student',
    latest = o.latest_test || {}, next = o.next_lesson || {};
  if (role() === 'parent') {
    let ratio = latest.max_score ? latest.auto_score / latest.max_score : null;
    v.innerHTML = `<div class="hero-card"><small>YOUR CHILD THIS WEEK</small><h2>${esc(name)} · ${esc(o.student?.grade)}</h2><p>Understand progress, lessons and what needs attention.</p></div><div class="summary" style="margin-top:15px"><div class="card"><span class="tag green">📊 This week's summary</span><h2>${esc(latest.title || 'No completed test')}</h2><h1>${latest.max_score ? latest.auto_score + '/' + latest.max_score : '—'} ${latest.max_score ? '⭐️' : ''}</h1>${ratio != null ? `<p class="score-face">${scoreFace(ratio)}</p>` : ''}<p><b>Teacher note</b><br>${esc(o.teacher_note)}</p></div>${next.id ? lessonFeature(next) : `<div class="card empty">${emptyBox('📅', 'No upcoming lesson yet.')}</div>`}</div><div class="section-head"><h2>What's new</h2></div><div class="grid">${courses.slice(0, 1).map(c => courseCard(c)).join('')}${res.slice(0, 2).map(r => resourceCard(r)).join('')}</div>`;
  } else {
    let pr = (await api('/progress'))[0] || { entries: [], attempts: [] };
    let stars = pr.attempts.reduce((t, a) => t + Math.max(1, Math.round((a.auto_score / (a.max_score || 20)) * 5)), 0);
    let points = pr.attempts.reduce((t, a) => t + (a.auto_score || 0), 0);
    let streak = streakWeeks(pr.attempts);
    let bars = latestSkills(pr.entries);
    v.innerHTML = `<div class="hero-card"><small>WELCOME BACK</small><h2>Hi ${esc(name)}! 👋</h2><p>Ready for another fun step in mathematics?</p><div class="star-hero"><span class="pill">⭐ <b>${stars}</b> stars</span><span class="pill">🎯 <b>${points}</b> points</span><span class="pill"><span class="streak-flame">🔥</span> <b>${streak}</b>-week streak</span></div></div><div class="grid two student-home" style="margin-top:15px">${next.id ? lessonFeature(next) : `<div class="card feature empty">${emptyBox('📅', 'No lesson coming up.')}</div>`}<div class="card feature"><span class="tag yellow">📝 This week's test</span><h3>${esc(latest.title || 'No test yet')}</h3><h1>${latest.max_score ? latest.auto_score + '/' + latest.max_score : '—'} ${latest.max_score ? '⭐️' : ''}</h1><p>${esc(latest.teacher_feedback || 'Keep learning!')}</p></div>${courses.slice(0, 1).map(c => `<div class="card feature course"><span class="tag">📚 Continue learning</span><h2 class="arabic">${esc(c.title)}</h2>${c.lessons.slice(0, 3).map((l, i) => `<div class="lesson-row"><span>${l.locked ? '🔒' : '▶️'}</span><div class="grow">Lesson ${i + 1} — ${esc(l.title)}</div></div>`).join('')}</div>`).join('')}${Object.keys(bars).length ? `<div class="card feature"><span class="tag blue">📈 My skills</span>${Object.entries(bars).map(([k, s]) => `<div style="margin-top:10px"><b>${esc(k)}</b><div class="progress"><i style="width:${s}%"></i></div></div>`).join('')}</div>` : ''}${res.filter(x => x.kind === 'video').slice(0, 1).map(r => resourceCard(r)).join('')}${res.filter(x => x.kind === 'homework' || x.kind === 'document').slice(0, 1).map(r => resourceCard(r)).join('')}${msg.slice(0, 1).map(m => `<div class="card feature"><span class="tag green">💬 Teacher message</span><h3>${esc(m.title)}</h3><p>“${esc(m.body)}”</p></div>`).join('')}</div>`;
  }
}

function streakWeeks(attempts) {
  let weeks = new Set((attempts || []).filter(a => a.submitted_at).map(a => {
    let d = new Date(a.submitted_at);
    let onejan = new Date(d.getFullYear(), 0, 1);
    return d.getFullYear() + '-' + Math.ceil(((d - onejan) / 86400000 + onejan.getDay() + 1) / 7);
  }));
  let n = 0, w = new Date(), key;
  for (;;) {
    let onejan = new Date(w.getFullYear(), 0, 1);
    key = w.getFullYear() + '-' + Math.ceil(((w - onejan) / 86400000 + onejan.getDay() + 1) / 7);
    if (weeks.has(key)) { n++; w = new Date(w.getTime() - 7 * 86400000); } else break;
  }
  return n;
}

function latestSkills(entries) {
  let out = {};
  for (let e of entries || []) out[e.subject] = Math.round(e.score);
  return Object.fromEntries(Object.entries(out).slice(-4));
}

function lessonFeature(x) {
  return `<div class="card lesson-card feature"><span class="tag green">📅 Next lesson</span><h2>${esc(x.topic)}</h2><p>${fmt(x.start_at)}</p>${x.meeting_link ? `<a class="join" target="_blank" rel="noopener" href="${esc(x.meeting_link)}">🔵 Join lesson</a>` : ''}</div>`;
}

/* ---------- students ---------- */

async function students() {
  S.students = await api('/students');
  drawStudents();
}

function drawStudents() {
  let q = S.studentSearch.trim().toLowerCase();
  let list = S.students.filter(s => !q || (s.name + ' ' + s.grade + ' ' + s.groups.join(' ')).toLowerCase().includes(q));
  $('v-students').innerHTML = `<div class="section-head"><h2>All students <span class="tag">${list.length}</span></h2><button class="btn primary" onclick="addStudentForm()">＋ Add student</button></div><input class="search-box" type="search" placeholder="🔍 Search by name, grade or group…" value="${esc(S.studentSearch)}" oninput="S.studentSearch=this.value;drawStudents()" aria-label="Search students">${list.length ? `<div class="grid">${list.map(s => `<article class="card profile-card" onclick="studentProfile(${s.id})"><div class="avatar">${esc(s.name.split(' ').map(x => x[0]).slice(0, 2).join(''))}</div><h3>${esc(s.name)}</h3><p class="muted">${esc(s.grade)} · ${esc(s.groups.join(', ') || 'No group')}</p><span class="tag">📝 ${s.tests} tests</span> <span class="tag green">📅 ${s.lessons} lessons</span></article>`).join('')}</div>` : emptyBox('🔍', 'No students match your search.')}`;
}

function addStudentForm() {
  openModal('Add student', `<form onsubmit="addStudent(event,this)"><div class="form-grid"><div class="field"><label>Name</label><input name="name" required></div><div class="field"><label>Grade</label><input name="grade" required></div></div><div class="field"><label>Login email</label><input name="email" type="email" required></div><div class="field"><label>Temporary password</label><input name="password" minlength="6" required></div><div class="field"><label>Existing parent email (optional)</label><input name="parent_email" type="email"></div><button class="btn primary wide">Create student</button></form>`);
}

async function addStudent(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    await api('/students', { method: 'POST', body: obj(e.target) });
    closeModal();
    toast('Student created');
    students();
  });
}

async function studentProfile(id) {
  let s = await api('/students/' + id);
  openModal(s.name, `<div class="grid two"><div class="card"><h3>Personal information</h3><p><b>Grade:</b> ${esc(s.grade)}<br><b>Email:</b> ${esc(s.email)}<br><b>Parent:</b> ${s.parents.map(p => esc(p.name)).join(', ') || 'Not linked'}<br><b>Group:</b> ${s.groups.map(g => esc(g.name)).join(', ') || 'No group'}</p></div><div class="card"><h3>Teacher notes</h3>${s.notes.map(n => `<p>${esc(n.note)}</p>`).join('') || '<p class="muted">No notes.</p>'}<button class="btn" onclick="noteForm(${s.id})">＋ Add note</button></div></div><div class="section-head"><h2>Tests & grades</h2></div>${simpleList(s.tests, t => `${esc(t.title)} · ${t.auto_score}/${t.max_score}`, t => t.teacher_feedback)}<div class="section-head"><h2>Lessons</h2></div>${simpleList(s.lessons, l => `${esc(l.topic)} · ${fmt(l.start_at)}`, l => l.status)}<div class="section-head"><h2>Courses, videos, PDFs & homework</h2></div><div class="grid two">${s.courses.map(c => courseCard(c)).join('')}${s.resources.map(r => resourceCard(r)).join('')}</div>`);
}

function noteForm(id) {
  openModal('Add teacher note', `<form onsubmit="saveNote(event,${id},this)"><div class="field"><label>Private teacher note</label><textarea name="note" required></textarea></div><button class="btn primary wide">Save note</button></form>`);
}

async function saveNote(e, id, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    await api('/students/' + id + '/notes', { method: 'POST', body: obj(e.target) });
    closeModal();
    toast('Note saved');
  });
}

/* ---------- groups ---------- */

async function groups() {
  S.groups = await api('/groups');
  $('v-groups').innerHTML = `<div class="section-head"><h2>Teaching groups</h2><button class="btn primary" onclick="groupForm()">＋ Create group</button></div><div class="grid">${S.groups.map(g => `<article class="card"><div class="ico">👥</div><h2>${esc(g.name)}</h2><p>${esc(g.description)}</p><span class="tag">${g.members.length} students</span><div class="section-head"><h3>Send to everyone</h3></div><div><button class="btn small" onclick="go('courses')">📚 Course</button> <button class="btn small" onclick="go('resources')">🎥 Video/PDF</button> <button class="btn small" onclick="go('tests')">📝 Test</button> <button class="btn small" onclick="go('messages')">📢 Announcement</button></div></article>`).join('')}</div>`;
}

function groupForm() {
  openModal('Create group', `<form onsubmit="saveGroup(event,this)"><div class="field"><label>Group name</label><input name="name" placeholder="Year 5 — Wednesday" required></div><div class="field"><label>Description</label><textarea name="description"></textarea></div><div class="field"><label>Students (hold Ctrl/Cmd for several)</label><select name="student_ids" multiple size="8">${studentOpts()}</select></div><button class="btn primary wide">Create group</button></form>`);
}

async function saveGroup(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let d = obj(e.target);
    d.student_ids = [...e.target.student_ids.selectedOptions].map(x => +x.value);
    await api('/groups', { method: 'POST', body: d });
    closeModal();
    toast('Group created');
    groups();
  });
}

/* ---------- calendar & lessons ---------- */

async function calendar() {
  let ss = await api('/slots'), staff = role() === 'teacher';
  $('v-calendar').innerHTML = `<div class="section-head"><h2>${staff ? 'Lesson calendar' : 'Lessons'}</h2>${staff ? '<button class="btn primary" onclick="lessonForm()">＋ Create lesson</button>' : ''}</div>${slotList(ss, staff)}`;
}

function slotList(ss, staff) {
  return `<div class="list">${ss.length ? ss.map(s => `<article class="item" data-slot="${s.id}"><div class="ico">📅</div><div class="grow"><h3>${esc(s.topic)}</h3><p>${fmt(s.start_at)} · ${esc(s.student_name || 'Available slot')}</p>${s.meeting_link && s.status === 'booked' ? `<a href="${esc(s.meeting_link)}" target="_blank" rel="noopener">Join meeting ↗</a>` : ''}</div><span class="tag status ${s.status === 'available' ? 'green' : s.status === 'cancelled' ? 'red' : 'yellow'}">${s.status}</span>${!staff && s.status === 'available' ? `<button class="btn blue small" onclick="book(${s.id},this)">Book</button>` : ''}</article>`).join('') : emptyBox('📅', staff ? 'No lessons scheduled yet.' : 'No lessons right now — check back soon!', staff ? '＋ Create lesson' : '', staff ? 'lessonForm()' : '')}</div>`;
}

function lessonForm() {
  openModal('Create lesson', `<form onsubmit="saveLesson(event,this)"><div class="field"><label>Assign to</label>${targetFields()}</div><div class="form-grid"><div class="field"><label>Start</label><input name="start_at" type="datetime-local" required></div><div class="field"><label>End</label><input name="end_at" type="datetime-local" required></div></div><div class="field"><label>Lesson topic</label><input name="topic" required></div><div class="field"><label>Zoom / Google Meet link</label><input name="meeting_link" type="url"></div><button class="btn primary wide">Create lesson</button></form>`);
}

async function saveLesson(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let d = obj(e.target);
    d.target_id = +d.target_id;
    await api('/lessons/direct', { method: 'POST', body: d });
    closeModal();
    toast('Lesson created');
    calendar();
  });
}

async function book(id, btn) {
  let item = btn.closest('.item'), tag = item.querySelector('.status');
  tag.textContent = 'booked';
  tag.className = 'tag status yellow';
  btn.replaceWith(Object.assign(document.createElement('span'), { className: 'tag green', textContent: 'Reserved ✓' }));
  toast('Lesson booked');
  try {
    await api('/slots/' + id + '/book', { method: 'POST' });
    calendar();
  } catch (e) {
    toast(e.message);
    calendar();
  }
}

/* ---------- courses ---------- */

async function courses() {
  let cs = await api('/courses'), staff = role() === 'teacher';
  $('v-courses').innerHTML = `<div class="section-head"><h2>${staff ? 'Courses / Series' : 'Assigned courses'}</h2>${staff ? '<button class="btn primary" onclick="courseForm()">＋ Create course</button>' : ''}</div><div class="grid">${cs.length ? cs.map(c => courseCard(c, staff)).join('') : emptyBox('📚', staff ? 'No courses yet — create your first series!' : 'No assigned courses yet.', staff ? '＋ Create course' : '', staff ? 'courseForm()' : '')}</div>`;
}

function courseCard(c, staff = false) {
  return `<article class="card course"><div class="cover">${esc(c.cover || '📚')}</div><span class="tag">${esc(c.grade || 'All levels')}</span><h2 class="arabic">${esc(c.title)}</h2><p>${esc(c.description)}</p>${c.lessons.map((l, i) => `<div class="lesson-row"><span>${l.locked && role() === 'student' ? '🔒' : '▶️'}</span><div class="grow"><b>${esc(l.title)}</b><br><small class="muted">${[l.video_url && 'Video', l.pdf_url && 'PDF', l.link_url && 'Link', l.exercise && 'Exercise', l.homework && 'Homework'].filter(Boolean).join(' · ')}</small></div>${l.video_url && !l.locked ? `<a href="${esc(l.video_url)}" target="_blank" rel="noopener">Open</a>` : ''}</div>`).join('')}${staff ? `<button class="btn primary wide" onclick="assignCourse(${c.id})">Assign → Student / Group</button>` : ''}</article>`;
}

function courseForm() {
  openModal('Create course / series', `<form onsubmit="saveCourse(event,this)"><div class="form-grid"><div class="field"><label>Course title</label><input name="title" required placeholder="الضرب"></div><div class="field"><label>Grade</label><input name="grade" placeholder="Year 5"></div></div><div class="field"><label>Description</label><textarea name="description"></textarea></div><div class="field"><label>Cover emoji</label><input name="cover" value="📚"></div><div id="lessonBuild"></div><button type="button" class="btn" onclick="addCourseLesson()">＋ Add lesson</button> <button class="btn primary">Create course</button></form>`);
  addCourseLesson();
}

function addCourseLesson() {
  let i = document.querySelectorAll('.lesson-build').length + 1;
  $('lessonBuild').insertAdjacentHTML('beforeend', `<div class="card lesson-build"><b>Lesson ${i}</b><div class="field"><input name="ltitle" placeholder="Lesson title" required></div><div class="field"><input name="lvideo" type="url" placeholder="Video URL"></div><div class="field"><input name="lpdf" type="url" placeholder="PDF URL"></div><div class="field"><input name="llink" type="url" placeholder="External link"></div><div class="form-grid"><input name="lexercise" placeholder="Exercise"><input name="lhomework" placeholder="Homework"></div><label><input style="width:auto" name="llocked" type="checkbox"> Lock lesson initially</label></div>`);
}

async function saveCourse(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let f = e.target;
    let lessons = [...f.querySelectorAll('.lesson-build')].map(x => ({
      title: x.querySelector('[name=ltitle]').value,
      video_url: x.querySelector('[name=lvideo]').value,
      pdf_url: x.querySelector('[name=lpdf]').value,
      link_url: x.querySelector('[name=llink]').value,
      exercise: x.querySelector('[name=lexercise]').value,
      homework: x.querySelector('[name=lhomework]').value,
      locked: x.querySelector('[name=llocked]').checked
    }));
    await api('/courses', { method: 'POST', body: { title: f.title.value, grade: f.grade.value, description: f.description.value, cover: f.cover.value, lessons } });
    closeModal();
    toast('Course created');
    courses();
  });
}

function assignCourse(id) {
  openModal('Assign course', `<form onsubmit="doAssignCourse(event,${id},this)"><div class="field"><label>Send to</label>${targetFields(true)}</div><button class="btn primary wide">Assign course</button></form>`);
}

async function doAssignCourse(e, id, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    await assignLoop(e, '/courses/' + id + '/assign');
    courses();
  });
}

/* ---------- tests ---------- */

async function tests() {
  let ts = S.testsCache = await api('/tests'), staff = role() === 'teacher';
  let queue = '';
  if (staff) {
    let pending = [];
    ts.forEach(t => t.attempts.forEach(a => { if (a.status === 'submitted') pending.push({ t, a }); }));
    queue = `<div class="section-head"><h2>⏳ Waiting for correction <span class="tag">${pending.length}</span></h2></div>${pending.length ? `<div class="list">${pending.map(({ t, a }) => `<article class="item queue-card"><div class="ico">🖊️</div><div class="grow"><h3>${esc(a.student_name)} — ${esc(t.title)}</h3><p>Auto-score ${a.auto_score}/${a.max_score} · submitted ${fmt(a.submitted_at)}</p></div><button class="btn primary small" onclick="correctForm(${t.id},${a.student_id},'${esc(a.student_name)}')">Correct now</button></article>`).join('')}</div>` : emptyBox('🎉', 'Nothing to correct — all caught up!')}`;
  }
  $('v-tests').innerHTML = `${queue}<div class="section-head"><h2>${staff ? 'Weekly tests' : 'Tests & Results'}</h2>${staff ? '<button class="btn primary" onclick="testForm()">＋ Create weekly test</button>' : ''}</div><div class="list">${ts.length ? ts.map(t => `<article class="item"><div class="ico">📝</div><div class="grow"><h3>${esc(t.title)}</h3><p>${esc(t.description)} · Deadline ${fmt(t.deadline)}</p>${t.attempts.map(a => `<div><span class="tag ${a.status === 'corrected' ? 'green' : 'yellow'}">${esc(a.student_name)} · ${a.auto_score}/${a.max_score}</span> ${a.teacher_feedback ? esc(a.teacher_feedback) : ''} </div>`).join('')}</div>${staff ? `<button class="btn" onclick="assignTest(${t.id})">Assign</button>` : (t.attempts.length ? '<span class="tag green">Completed ✓</span>' : `<button class="btn blue" onclick="takeTestId(${t.id})">Start ▶</button>`)}</article>`).join('') : emptyBox('📝', staff ? 'No tests yet — create the first weekly test.' : 'No tests assigned yet.', staff ? '＋ Create weekly test' : '', staff ? 'testForm()' : '')}</div>`;
}

function testForm() {
  openModal('Create weekly test', `<form onsubmit="saveTest(event,this)"><div class="field"><label>Title</label><input name="title" value="Weekly Test — Week 4" required></div><div class="form-grid"><div class="field"><label>Grade</label><input name="grade"></div><div class="field"><label>Deadline</label><input name="deadline" type="datetime-local"></div></div><div class="field"><label>Description</label><textarea name="description"></textarea></div><div id="qBuild"></div><button type="button" class="btn" onclick="addQ()">＋ Question</button> <button class="btn primary">Create test</button></form>`);
  addQ();
}

function addQ() {
  $('qBuild').insertAdjacentHTML('beforeend', `<div class="card qbuild"><div class="field"><label>Question</label><input name="qtext" required></div><div class="form-grid"><select name="qtype"><option value="mcq">Multiple choice</option><option value="written">Written</option></select><input name="qpoints" type="number" value="1" min="1"></div><input name="qchoices" placeholder="Choices separated by |"><input name="qanswer" placeholder="Correct MCQ answer"></div>`);
}

async function saveTest(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let f = e.target;
    let questions = [...f.querySelectorAll('.qbuild')].map(q => ({
      text: q.querySelector('[name=qtext]').value,
      type: q.querySelector('[name=qtype]').value,
      points: +q.querySelector('[name=qpoints]').value,
      choices: q.querySelector('[name=qchoices]').value.split('|').map(x => x.trim()).filter(Boolean),
      answer: q.querySelector('[name=qanswer]').value
    }));
    await api('/tests', { method: 'POST', body: { title: f.title.value, grade: f.grade.value, deadline: f.deadline.value || null, description: f.description.value, questions } });
    closeModal();
    toast('Test created');
    tests();
  });
}

function assignTest(id) {
  openModal('Assign weekly test', `<form onsubmit="doAssignTest(event,${id},this)"><div class="field"><label>Send to</label>${targetFields(true)}</div><button class="btn primary wide">Assign test</button></form>`);
}

async function doAssignTest(e, id, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    await assignLoop(e, '/tests/' + id + '/assign');
    tests();
  });
}

function takeTest(t) {
  openModal(t.title, `<form onsubmit="submitTest(event,${t.id})">${t.questions.map((q, i) => `<div class="card"><h3>${i + 1}. ${esc(q.text)}</h3>${q.type === 'mcq' ? q.choices.map(c => `<label><input style="width:auto" type="radio" name="a${i}" value="${esc(c)}" required> ${esc(c)}</label><br>`).join('') : `<textarea name="a${i}" placeholder="Write your answer…"></textarea>`}</div>`).join('')}<button class="btn primary wide">Submit answers ✉️</button></form>`);
}

async function submitTest(e, id) {
  e.preventDefault();
  let answers = {};
  [...new FormData(e.target)].forEach(([k, v]) => answers[k.slice(1)] = v);
  let r;
  try {
    r = await api('/tests/' + id + '/submit', { method: 'POST', body: { answers } });
  } catch (err) {
    toast(err.message);
    return;
  }
  closeModal();
  let ratio = r.score / (r.max_score || 1);
  if (ratio >= .8) confetti();
  openModal(ratio >= .8 ? 'Amazing work! 🎉' : ratio >= .6 ? 'Well done! 👏' : 'Submitted 💪', `<div class="party-card"><div style="font-size:3rem">${ratio >= .8 ? '🏆' : ratio >= .6 ? '⭐' : '🌱'}</div><h1>${r.score}/${r.max_score}</h1><p class="score-face">${scoreFace(ratio)}</p><button class="btn primary wide" onclick="closeModal();go('dashboard')">Back to my dashboard</button></div>`);
  tests();
}

function correctForm(tid, sid, name) {
  openModal('Correct ' + name, `<form onsubmit="saveCorrection(event,${tid},${sid},this)"><div class="form-grid"><div class="field"><label>Score</label><input name="score" type="number" min="0" step=".5" required></div><div class="field"><label>Out of</label><input name="max_score" type="number" min="1" value="20" required></div></div><div class="field"><label>Correction / teacher note</label><textarea name="feedback" required></textarea></div><button class="btn primary wide">Publish result to parent</button></form>`);
}

async function saveCorrection(e, tid, sid, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let d = obj(e.target);
    d.score = +d.score;
    d.max_score = +d.max_score;
    await api(`/tests/${tid}/attempts/${sid}`, { method: 'PATCH', body: d });
    closeModal();
    toast('Result published');
    tests();
  });
}

/* ---------- resources ---------- */

async function resources(mode = 'resources') {
  let rs = await api('/resources');
  let staff = role() === 'teacher', v = $('v-' + mode);
  if (mode !== 'resources') {
    if (mode === 'homework') rs = rs.filter(x => ['homework', 'document'].includes(x.kind));
    if (mode === 'videos') rs = rs.filter(x => x.kind === 'video');
    v.innerHTML = `<div class="section-head"><h2>${mode === 'homework' ? 'My Homework' : mode === 'videos' ? 'My Videos' : 'Resource library'}</h2>${staff ? '<button class="btn primary" onclick="resourceForm()">＋ Add resource</button>' : ''}</div><div class="grid">${rs.length ? rs.map(resourceCard).join('') : emptyBox(mode === 'videos' ? '🎥' : '📄', mode === 'homework' ? 'No homework right now. Enjoy!' : 'Nothing here yet.')}</div>`;
    return;
  }
  const kinds = [['all', 'All'], ['video', 'Videos'], ['document', 'Documents'], ['homework', 'Homework'], ['link', 'Links']];
  v.innerHTML = `<div class="section-head"><h2>Resource library</h2>${staff ? '<button class="btn primary" onclick="resourceForm()">＋ Add resource</button>' : ''}</div><div class="chip-row" role="tablist">${kinds.map(([k, label]) => `<button class="chip ${S.resourceChip === k ? 'active' : ''}" onclick="S.resourceChip='${k}';resources()" role="tab" aria-selected="${S.resourceChip === k}">${label}</button>`).join('')}</div><div class="grid">${(() => { let f = S.resourceChip === 'all' ? rs : rs.filter(x => x.kind === S.resourceChip); return f.length ? f.map(resourceCard).join('') : emptyBox('🗂️', 'No resources in this category yet.'); })()}</div>`;
}

function resourceCard(r) {
  return `<article class="card ${r.kind === 'homework' ? 'homework' : ''}"><div class="ico">${r.kind === 'video' ? '🎥' : r.kind === 'homework' ? '📄' : r.kind === 'document' ? '📄' : '🔗'}</div><span class="tag">${esc(r.kind)}</span><h3>${esc(r.title)}</h3><p>${esc(r.description)}</p>${r.url ? `<a class="join" target="_blank" rel="noopener" href="${esc(r.url)}">${r.kind === 'video' ? '▶️ Watch' : '📥 Open'}</a>` : ''}</article>`;
}

function resourceForm() {
  openModal('Add resource', `<form onsubmit="saveResource(event,this)"><div class="field"><label>Type</label><select name="kind"><option value="video">Video</option><option value="document">PDF / worksheet</option><option value="homework">Homework</option><option value="link">External link</option></select></div><div class="field"><label>Title</label><input name="title" required></div><div class="field"><label>URL</label><input name="url" type="url"></div><div class="field"><label>Description</label><textarea name="description"></textarea></div><div class="field"><label>Assign to</label>${targetFields()}</div><button class="btn primary wide">Send resource</button></form>`);
}

async function saveResource(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let d = obj(e.target);
    d.target_id = +d.target_id;
    await api('/resources', { method: 'POST', body: d });
    closeModal();
    toast('Resource sent');
    resources();
  });
}

/* ---------- messages ---------- */

async function messages() {
  let ms = await api('/messages'), staff = role() === 'teacher';
  $('v-messages').innerHTML = `<div class="section-head"><h2>Messages & announcements</h2><button class="btn primary" onclick="messageForm()">＋ ${staff ? 'New message' : 'Message teacher'}</button></div>${simpleList(ms, m => esc(m.title), m => `“${esc(m.body)}” · ${esc(m.sender_name)} · ${fmt(m.created_at)}`, '💬', staff ? 'No messages yet.' : 'No messages from your teacher yet.')}`;
}

function messageForm() {
  let staff = role() === 'teacher';
  openModal(staff ? 'Send communication' : 'Message your teacher', `<form onsubmit="sendMessage(event,this)">${staff ? `<div class="field"><label>Type</label><select name="title"><option>Message</option><option>Announcement</option><option>Homework reminder</option><option>Lesson reminder</option></select></div><div class="field"><label>Recipient</label>${targetFields()}</div>` : `<input type="hidden" name="title" value="Parent message"><input type="hidden" name="target_kind" value="teacher"><input type="hidden" name="target_id" value="0">`}<div class="field"><label>Content</label><textarea name="body" required></textarea></div><button class="btn primary wide">Send ✉️</button></form>`);
}

async function sendMessage(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let d = obj(e.target);
    d.target_id = +d.target_id;
    await api('/messages', { method: 'POST', body: d });
    closeModal();
    toast('Message sent');
    messages();
  });
}

/* ---------- progress ---------- */

async function progress() {
  let ps = await api('/progress'), staff = role() === 'teacher';
  $('v-progress').innerHTML = `<div class="section-head"><h2>${staff ? 'Student progress' : 'Child progress'}</h2>${staff ? '<button class="btn primary" onclick="progressForm()">＋ Progress update</button>' : ''}</div><div class="grid">${ps.length ? ps.map(p => {
    let skills = {};
    p.entries.forEach(x => skills[x.subject] = Math.round(x.score));
    return `<article class="card"><div class="avatar">${esc(p.name[0])}</div><h2>${esc(p.name)}</h2><p>${esc(p.grade)}</p>${Object.entries(skills).length ? Object.entries(skills).map(([k, s]) => { let stars = Math.max(1, Math.round(s / 20)); return `<div style="margin:14px 0"><b>${esc(k)}</b><span style="float:right" class="stars">${'★'.repeat(stars)}${'☆'.repeat(5 - stars)}</span><div class="progress"><i style="width:${s}%"></i></div></div>`; }).join('') : '<p class="muted">No progress entries.</p>'}${p.entries.some(x => x.note) ? '<small class="muted">' + esc(p.entries.find(x => x.note).note) + '</small>' : ''}</article>`;
  }).join('') : emptyBox('📊', 'No progress tracked yet.', staff ? '＋ Progress update' : '', staff ? 'progressForm()' : '')}</div>`;
}

function progressForm() {
  openModal('Progress update', `<form onsubmit="saveProgress(event,this)"><div class="field"><label>Student</label><select name="student_id">${studentOpts()}</select></div><div class="field"><label>Skill</label><input name="subject" required placeholder="Fractions"></div><div class="field"><label>Score %</label><input name="score" type="number" min="0" max="100" required></div><div class="field"><label>Teacher note</label><textarea name="note"></textarea></div><button class="btn primary wide">Save update</button></form>`);
}

async function saveProgress(e, btn) {
  e.preventDefault();
  await withBusy(btn, async () => {
    let d = obj(e.target);
    d.student_id = +d.student_id;
    d.score = +d.score;
    await api('/progress', { method: 'POST', body: d });
    closeModal();
    toast('Progress updated');
    progress();
  });
}

/* ---------- account & notifications ---------- */

async function account(mode) {
  let me = await api('/me');
  $('v-' + mode).innerHTML = `<div class="card account-box"><div class="avatar">${esc(me.name[0])}</div><h2>${esc(me.name)}</h2><p><b>Role:</b> ${esc(me.role)}<br><b>Email:</b> ${esc(me.email)}${me.grade ? '<br><b>Grade:</b> ' + esc(me.grade) : ''}</p>${me.children && me.children.length ? `<div class="section-head"><h3>My children</h3></div>${me.children.map(c => `<span class="tag green">🧒 ${esc(c.name)} · ${esc(c.grade)}</span>`).join(' ')}` : ''}${mode === 'settings' ? `<div class="settings-list"><div class="item"><span>Development mode</span><span class="tag yellow">Enabled</span></div><div class="item"><span>Email notifications</span><span class="tag">Planned</span></div><div class="item"><span>Academy language</span><span>English / العربية / Français</span></div></div>` : ''}</div>`;
}

async function notifications() {
  let ns = await api('/notifications');
  $('v-notifications').innerHTML = `<div class="section-head"><h2>Notifications</h2><button class="btn" onclick="readAlerts(this)">Mark all read</button></div>${simpleList(ns, n => esc(n.title), n => `${esc(n.body)} · ${fmt(n.created_at)}`, '🔔', 'You are all caught up! 🎈')}`;
}

async function readAlerts(btn) {
  $('unread').textContent = '0';
  await withBusy(btn, async () => {
    await api('/notifications/read', { method: 'POST' });
    notifications();
  });
}

/* ---------- list helper ---------- */

function simpleList(xs, title, sub, emoji = '•', emptyMsg) {
  return `<div class="list">${xs.length ? xs.map(x => `<article class="item"><div class="ico">${emoji}</div><div class="grow"><h3>${title(x)}</h3><p>${sub(x) || ''}</p></div></article>`).join('') : emptyBox(emoji === '•' ? '📭' : emoji, emptyMsg || 'Nothing here yet.')}</div>`;
}

function takeTestId(id) {
  let t = (S.testsCache || []).find(x => x.id === id);
  if (t) takeTest(t);
}

if (S.token) start();
