/* LampBotics intake: Lumi chat + fallback form. Talks to /api/intake/* */
(function () {
  'use strict';
  var API = '/api/intake';
  var $ = function (id) { return document.getElementById(id); };
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var state = { door: null, pkg: null, sid: null, busy: false, done: false };
  var el = {
    intake: $('intake'), log: $('intake-log'), chips: $('intake-chips'), form: $('intake-form'),
    input: $('intake-input'), send: $('intake-send'), finish: $('intake-finish'), restart: $('intake-restart'),
    status: $('intake-status'), lumi: $('lumi'), leadForm: $('lead-form'), leadStatus: $('lead-status')
  };
  if (!el.intake) return;

  function track(name, params) { try { if (window.gtag) window.gtag('event', name, params || {}); } catch (e) {} }
  function mood(m, statusText) { el.lumi.setAttribute('data-mood', m); if (statusText != null) el.status.textContent = statusText; }
  function scrollLog() { el.log.scrollTop = el.log.scrollHeight; }

  function addMsg(kind, text) {
    var d = document.createElement('div');
    d.className = 'msg msg--' + kind;
    d.textContent = text;
    el.log.appendChild(d);
    scrollLog();
    return d;
  }

  function typeInto(node, text, cb) {
    if (reduceMotion || text.length > 900) { node.textContent = text; scrollLog(); return cb(); }
    var i = 0, step = Math.max(1, Math.ceil(text.length / 120));
    (function tick() {
      i = Math.min(text.length, i + step);
      node.textContent = text.slice(0, i);
      scrollLog();
      if (i < text.length) setTimeout(tick, 16); else cb();
    })();
  }

  function botSay(text, then) {
    var node = addMsg('bot', '');
    mood('talking', 'Talking…');
    typeInto(node, text, function () { mood(state.done ? 'happy' : 'idle', state.done ? 'Request sent!' : 'Your turn.'); if (then) then(); });
  }

  function showTyping() {
    var d = document.createElement('div');
    d.className = 'msg msg--bot';
    d.innerHTML = '<span class="typing" aria-label="Lumi is typing"><i></i><i></i><i></i></span>';
    el.log.appendChild(d); scrollLog();
    mood('thinking', 'Thinking…');
    return d;
  }

  function setChips(list) {
    el.chips.textContent = '';
    (list || []).slice(0, 5).forEach(function (c) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'chip'; b.textContent = c;
      b.addEventListener('click', function () { if (!state.busy) sendText(c); });
      el.chips.appendChild(b);
    });
  }

  function lock(on) {
    state.busy = on;
    el.send.disabled = on || state.done;
    el.input.disabled = state.done;
  }

  function fail(res, node) {
    if (node) node.remove();
    var msg = 'Lumi is having trouble right now. The form below reaches the same team, or email lampbotics@gmail.com.';
    if (res && res.status === 429) msg = 'That was a lot of messages in a short time. Please wait a minute and try again, or use the form below.';
    if (res && res.error) msg = res.error;
    addMsg('error', msg);
    mood('idle', 'Something went wrong.');
  }

  function post(path, body) {
    return fetch(API + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin'
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) { j = j || {}; j.status = r.status; throw j; }
        return j;
      });
    });
  }

  function startSession(door) {
    state = { door: door, pkg: state.pkg, sid: null, busy: false, done: false };
    el.log.textContent = ''; setChips([]); el.intake.classList.remove('intake--done'); el.finish.hidden = true; el.input.disabled = false; el.input.value = '';
    el.intake.hidden = false;
    var t = showTyping(); lock(true);
    post('/session', { door: door, package: state.pkg || '' }).then(function (j) {
      t.remove(); state.sid = j.sid; lock(false);
      botSay(j.reply, function () { setChips(j.chips); });
      track('intake_start', { door: door });
    }).catch(function (e) { lock(false); fail(e, t); });
  }

  function sendText(text) {
    text = (text || '').trim();
    if (!text || state.busy || state.done) return;
    if (!state.sid) return startSession(state.door);
    addMsg('me', text); setChips([]); el.input.value = '';
    var t = showTyping(); lock(true);
    post('/message', { sid: state.sid, text: text, website: el.form.website.value }).then(function (j) {
      t.remove(); lock(false);
      botSay(j.reply, function () {
        setChips(j.chips);
        if (j.ready) { el.finish.hidden = false; }
        el.input.focus({ preventScroll: true });
      });
    }).catch(function (e) {
      lock(false);
      if (e && e.expired) { t.remove(); addMsg('note', 'This chat timed out. Starting a fresh one…'); return startSession(state.door); }
      fail(e, t);
    });
  }

  function finish() {
    if (state.busy || state.done || !state.sid) return;
    var t = showTyping(); lock(true);
    post('/finish', { sid: state.sid }).then(function (j) {
      t.remove(); lock(false);
      if (j.needContact) { botSay(j.reply); return; }
      state.done = true; el.finish.hidden = true; setChips([]); el.intake.classList.add('intake--done'); lock(false);
      mood('happy', 'Request sent!');
      botSay(j.reply);
      track('generate_lead', { door: state.door, method: 'chat' });
    }).catch(function (e) { lock(false); fail(e, t); });
  }

  // ---- wiring
  document.querySelectorAll('.door-pick__btn').forEach(function (b) {
    b.addEventListener('click', function () { chooseDoor(b.getAttribute('data-door'), true); });
  });
  function chooseDoor(door, user) {
    if (door !== 'families' && door !== 'business') return;
    document.querySelectorAll('.door-pick__btn').forEach(function (x) {
      x.setAttribute('aria-pressed', String(x.getAttribute('data-door') === door));
    });
    if (el.leadForm) el.leadForm.door.value = door;
    if (state.door !== door || !state.sid) startSession(door);
    if (user) el.intake.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
  }

  el.form.addEventListener('submit', function (e) { e.preventDefault(); sendText(el.input.value); });
  el.input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendText(el.input.value); }
  });
  el.finish.addEventListener('click', finish);
  el.restart.addEventListener('click', function () { if (state.door) startSession(state.door); });

  var qs = new URLSearchParams(location.search);
  var pkg = (qs.get('package') || '').replace(/[^a-z-]/g, '').slice(0, 40);
  if (pkg) {
    state.pkg = pkg;
    if (el.leadForm && el.leadForm.package.querySelector('option[value="' + pkg + '"]')) el.leadForm.package.value = pkg;
  }
  var door = qs.get('for');
  if (door === 'families' || door === 'business') chooseDoor(door, false);

  // ---- fallback form
  if (el.leadForm) {
    el.leadForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var f = el.leadForm, s = el.leadStatus;
      s.className = 'lead-form__status';
      var missing = ['name', 'email', 'project'].filter(function (k) { return !f[k].value.trim(); });
      if (missing.length || !f.consent.checked || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.value.trim())) {
        s.textContent = 'Please add your name, a valid email, what you would like to build, and tick the consent box.';
        s.classList.add('lead-form__status--err'); return;
      }
      var data = {};
      ['name', 'email', 'door', 'organization', 'project', 'audience', 'package', 'timeline', 'budget', 'website'].forEach(function (k) { data[k] = f[k].value; });
      data.followUp = f.querySelector('input[name="followUp"]:checked').value;
      data.consent = true;
      var btn = f.querySelector('button[type="submit"]'); btn.disabled = true;
      s.textContent = 'Sending…';
      post('/form', data).then(function () {
        s.textContent = 'Thank you! Your request is in, and a person on our team will reply by email.';
        s.classList.add('lead-form__status--ok'); f.reset();
        track('generate_lead', { door: data.door, method: 'form' });
      }).catch(function (err) {
        btn.disabled = false;
        s.textContent = (err && err.status === 429)
          ? 'Too many requests from this connection today. Please email lampbotics@gmail.com instead.'
          : 'Sorry, that did not go through. Please email lampbotics@gmail.com and we will get back to you.';
        s.classList.add('lead-form__status--err');
      });
    });
  }
})();
