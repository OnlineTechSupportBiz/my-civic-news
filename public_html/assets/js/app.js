// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
// Front-end helpers: mobile nav, dependent city select, ticker pause.
(function () {
  'use strict';

  var toggle = document.querySelector('.mcn-burger');
  var nav = document.querySelector('.nav');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    });
  }

  // Search pill: state select repopulates the city select; a manual city pick
  // is flagged so a typed city name does not override it.
  var pill = document.querySelector('.search-pill');
  if (pill) {
    var cities = {};
    try {
      cities = JSON.parse(pill.getAttribute('data-cities') || '{}');
    } catch (e) {
      cities = {};
    }
    var stateSel = pill.querySelector('[data-state]');
    var citySel = pill.querySelector('[data-city]');

    if (stateSel && citySel) {
      stateSel.addEventListener('change', function () {
        var list = cities[stateSel.value] || [];
        citySel.innerHTML = '';
        var all = document.createElement('option');
        all.value = '';
        all.textContent = 'All cities';
        citySel.appendChild(all);
        list.forEach(function (c) {
          var o = document.createElement('option');
          o.value = c.slug;
          o.textContent = c.name;
          citySel.appendChild(o);
        });
      });
    }  }

  // comments: fetched so the static article page stays cacheable
  var box = document.getElementById('comments-section');
  if (box) {
    var slug = box.getAttribute('data-slug');
    var load = function () {
      return fetch('/comments/' + slug, { credentials: 'same-origin' })
        .then(function (r) { return r.text(); })
        .then(function (html) { box.innerHTML = html; })
        .catch(function () { box.innerHTML = '<p class="fine">Comments could not load.</p>'; });
    };

    box.addEventListener('click', function (ev) {
      var reply = ev.target.closest('.cmt-reply');
      var del = ev.target.closest('.cmt-del');
      var edit = ev.target.closest('.cmt-edit');
      var save = ev.target.closest('.cmt-save');
      var abort = ev.target.closest('.cmt-cancel-edit');
      var cancel = ev.target.closest('#cmt-cancel');

      if (edit) {
        var item = edit.closest('.cmt');
        if (item.querySelector('.cmt-edit-form')) { return; }
        var body = item.querySelector('.cmt-body');
        var original = body.textContent;
        var ta = document.createElement('textarea');
        ta.className = 'cmt-edit-form';
        ta.value = original;
        ta.rows = 3;
        var bar = document.createElement('p');
        bar.className = 'cmt-tools';
        bar.innerHTML = '<button type="button" class="cmt-link cmt-save cmt-link-strong">Save</button>'
          + '<button type="button" class="cmt-link cmt-cancel-edit">Cancel</button>';
        body.hidden = true;
        body.after(ta);
        ta.after(bar);
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
        return;
      }

      if (abort) {
        var it = abort.closest('.cmt');
        var t = it.querySelector('.cmt-edit-form');
        var bd = it.querySelector('.cmt-body');
        if (t) { t.remove(); }
        var tb = abort.closest('.cmt-tools');
        if (tb && tb.querySelector('.cmt-save')) { tb.remove(); }
        if (bd) { bd.hidden = false; }
        return;
      }

      if (save) {
        var host = save.closest('.cmt');
        var form = host.querySelector('.cmt-edit-form');
        var errBox = host.querySelector('.cmt-edit-error') || document.createElement('p');
        errBox.className = 'cmt-error cmt-edit-error';
        if (!errBox.parentNode) { form.after(errBox); }
        var token2 = box.querySelector('input[name=csrf]');
        var fd2 = new FormData();
        if (token2) { fd2.append('csrf', token2.value); }
        fd2.append('body', form.value);
        fetch('/comment/' + save.closest('.cmt').id.replace('c', '') + '/edit', { method: 'POST', body: fd2, credentials: 'same-origin' })
          .then(function (r) { return r.json(); })
          .then(function (res) {
            if (!res.ok) { errBox.textContent = res.error || 'Could not save.'; return; }
            load();
          })
          .catch(function () { errBox.textContent = 'Could not save. Check your connection.'; });
        return;
      }

      if (reply) {
        var form = document.getElementById('cmt-form');
        if (!form) { return; }
        form.querySelector('#cmt-parent').value = reply.getAttribute('data-id');
        form.querySelector('#cmt-replying-name').textContent = reply.getAttribute('data-name');
        form.querySelector('#cmt-replying').hidden = false;
        form.querySelector('#cmt-body').focus();
      } else if (cancel) {
        var f = document.getElementById('cmt-form');
        f.querySelector('#cmt-parent').value = '';
        f.querySelector('#cmt-replying').hidden = true;
      } else if (del) {
        var token = box.querySelector('input[name=csrf]');
        var fd = new FormData();
        if (token) { fd.append('csrf', token.value); }
        fetch('/comment/' + del.getAttribute('data-id') + '/delete', { method: 'POST', body: fd, credentials: 'same-origin' })
          .then(load);
      }
    });

    box.addEventListener('submit', function (ev) {
      if (ev.target.id !== 'cmt-form') { return; }
      ev.preventDefault();
      var err = document.getElementById('cmt-error');
      err.textContent = '';
      fetch('/comment', { method: 'POST', body: new FormData(ev.target), credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (!res.ok) { err.textContent = res.error || 'Could not post.'; return; }
          load().then(function () {
            var last = box.querySelector('.cmt-list li:last-child');
            if (last) { last.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
          });
        })
        .catch(function () { err.textContent = 'Could not post. Check your connection.'; });
    });

    load();
  }

  // Share row: Facebook opens the sharer (which reads the page's Open Graph tags),
  // Instagram gets a ready caption on the clipboard because it has no web share URL.
  document.addEventListener('click', function (ev) {
    var btn = ev.target.closest ? ev.target.closest('[data-share]') : null;
    if (!btn) { return; }
    var box = btn.closest('.share');
    if (!box) { return; }
    ev.preventDefault();
    var caption = box.getAttribute('data-share-caption') || '';
    var note = box.querySelector('.share-note');
    var kind = btn.getAttribute('data-share');

    function say(msg) {
      if (!note) { return; }
      note.textContent = msg;
      window.setTimeout(function () { note.textContent = ''; }, 7000);
    }

    function copy(text) {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        return navigator.clipboard.writeText(text);
      }
      return new Promise(function (resolve, reject) {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        var ok = false;
        try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
        document.body.removeChild(ta);
        ok ? resolve() : reject(new Error('copy failed'));
      });
    }

    copy(caption).then(function () {
      if (kind === 'instagram') {
        say('Caption copied. Paste it into your Instagram post.');
        window.open('https://www.instagram.com/', '_blank', 'noopener');
      } else {
        say('Caption copied.');
      }
    }).catch(function () {
      say('Could not copy. Select the link and copy it manually.');
    });
  });

  // Delegated handlers, so no inline onclick= is needed and the CSP can run
  // script-src 'self' without 'unsafe-inline'.
  document.addEventListener('click', function (e) {
    var confirmer = e.target.closest ? e.target.closest('[data-confirm]') : null;
    if (confirmer && !window.confirm(confirmer.getAttribute('data-confirm'))) {
      e.preventDefault();
      return;
    }
    var popup = e.target.closest ? e.target.closest('[data-popup]') : null;
    if (popup) {
      e.preventDefault();
      window.open(popup.href, popup.getAttribute('data-popup'), 'width=680,height=580');
    }
  });
})();
