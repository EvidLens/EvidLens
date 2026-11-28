(function () {
  'use strict';

  const EvidLens = {};
  window.EvidLens = EvidLens;
  window.app = EvidLens;
  EvidLens.VERSION = '2.0.1';
  console.log('[EvidLens] app.js version', EvidLens.VERSION);

  EvidLens.getToken = function () {
    try { return localStorage.getItem('token') || ''; } catch (e) { return ''; }
  };

  EvidLens.setToken = function (t) {
    try { if (t) localStorage.setItem('token', t); else localStorage.removeItem('token'); } catch (e) {}
  };

  EvidLens.getCookie = function (name) {
    const m = document.cookie.match(new RegExp('(^| )' + name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '=([^;]+)'));
    return m ? decodeURIComponent(m[2]) : null;
  };

  EvidLens.isLoggedIn = function () {
    return !!(EvidLens.getToken() || EvidLens.getCookie('user_id') || EvidLens.getCookie('access_token'));
  };

  EvidLens.formatNumber = function (n) {
    if (n == null || isNaN(n)) return '—';
    return Number(n).toLocaleString('en-KE');
  };

  EvidLens.formatMoney = function (n) {
    if (n == null || isNaN(n)) return '—';
    return 'KES ' + Number(n).toLocaleString('en-KE');
  };

  EvidLens.formatDate = function (d) {
    if (!d) return '—';
    try { return new Date(d).toLocaleDateString('en-KE', { year: 'numeric', month: 'short', day: 'numeric' }); }
    catch (e) { return String(d); }
  };

  EvidLens.escape = function (s) {
    return String(s ?? '').replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; });
  };

  EvidLens.attr = function (s) {
    return encodeURIComponent(String(s ?? ''));
  };

  EvidLens.toast = function (msg, type) {
    let el = document.getElementById('global-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'global-toast';
      el.className = 'fixed top-20 right-4 z-[100] bg-[#0A1F44] text-white px-4 py-3 rounded-lg shadow-lg max-w-xs text-sm';
      el.setAttribute('role', 'status');
      document.body.appendChild(el);
    }
    el.style.display = 'block';
    el.style.background = type === 'error' ? '#DC2626' : type === 'success' ? '#059669' : '#0A1F44';
    el.textContent = msg;
    clearTimeout(el._t);
    el._t = setTimeout(function () { el.style.display = 'none'; }, 4000);
  };

  EvidLens.api = async function (url, options) {
    options = options || {};
    const headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
    const token = EvidLens.getToken();
    if (token) headers['Authorization'] = 'Bearer ' + token;
    const controller = new AbortController();
    const timeoutId = setTimeout(function () { controller.abort(); }, options.timeout || 30000);
    try {
      const res = await fetch(url, Object.assign({}, options, { headers: headers, credentials: 'same-origin', signal: controller.signal }));
      if (res.status === 401) {
        console.log('[EvidLens] 401 on', url, '- showing public view, not redirecting');
      }
      return res;
    } catch (e) {
      if (e && e.name === 'AbortError') {
        throw new Error('Request timed out. Check connection and try again.');
      }
      throw e;
    } finally {
      clearTimeout(timeoutId);
    }
  };

  EvidLens.apiJSON = async function (url, options) {
    const r = await EvidLens.api(url, options);
    const data = await r.json().catch(function () { return {}; });
    return { ok: r.ok, status: r.status, data: data };
  };

  EvidLens.requireLogin = function (actionName) {
    if (!EvidLens.isLoggedIn()) {
      EvidLens.toast('Please login to ' + (actionName || 'continue') + ' — or continue browsing as Trial.', 'error');
      setTimeout(function () {
        if (window.confirm('Login to ' + (actionName || 'continue') + '?')) {
          window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname);
        }
      }, 300);
      return false;
    }
    return true;
  };

  EvidLens.logout = async function () {
    EvidLens.setToken('');
    try { await fetch('/logout', { method: 'POST', credentials: 'same-origin' }); } catch (e) {}
    window.location.href = '/login?logged_out=1';
  };

  EvidLens.fillSelect = function (selectEl, list, placeholder) {
    if (!selectEl) return [];
    selectEl.innerHTML = '<option value="">' + EvidLens.escape(placeholder) + '</option>' + list.map(function (item) {
      const name = typeof item === 'string' ? item : (item.name || item.sector || item.county || item.subcounty || item);
      return '<option value="' + EvidLens.escape(name) + '">' + EvidLens.escape(name) + '</option>';
    }).join('');
    return list;
  };

  EvidLens.loadSectors = async function (selectEl) {
    if (!selectEl) return [];
    try {
      const res = await EvidLens.apiJSON('/api/meta/sectors');
      const list = (res.data.sectors || res.data || []);
      return EvidLens.fillSelect(selectEl, Array.isArray(list) ? list : [], 'All Sectors');
    } catch (e) { console.log('sectors fail', e); return []; }
  };

  EvidLens.loadCounties = async function (selectEl) {
    if (!selectEl) return [];
    try {
      const res = await EvidLens.apiJSON('/api/meta/counties');
      const list = (res.data.counties || res.data || []);
      return EvidLens.fillSelect(selectEl, Array.isArray(list) ? list : [], 'All Counties');
    } catch (e) { console.log('counties fail', e); return []; }
  };

  EvidLens.loadSubcounties = async function (county, selectEl) {
    if (!selectEl) return [];
    if (!county) { selectEl.innerHTML = '<option value="">All Subcounties</option>'; return []; }
    try {
      const res = await EvidLens.apiJSON('/api/meta/subcounties?county=' + encodeURIComponent(county));
      const list = (res.data.subcounties || res.data.sub_counties || res.data || []);
      return EvidLens.fillSelect(selectEl, Array.isArray(list) ? list : [], 'All Subcounties');
    } catch (e) { console.log('subcounties fail', e); return []; }
  };

  EvidLens.loadPrices = async function (params, containerId) {
    const el = document.getElementById(containerId || 'prices-container');
    if (el) el.innerHTML = '<p class="text-gray-500 text-sm py-4">Loading prices...</p>';
    try {
      const q = new URLSearchParams(params || { search: '', page: 1, limit: 15, sort_by: 'id', order: 'desc' });
      const res = await EvidLens.apiJSON('/api/data/prices?' + q.toString());
      const rows = res.data.prices || res.data.items || (Array.isArray(res.data) ? res.data : []);
      if (!el) return rows;
      if (!rows.length) { el.innerHTML = '<p class="text-gray-500 text-sm py-4">No prices found. Try another search.</p>'; return rows; }
      el.innerHTML = rows.map(function (r) {
        return '<div class="flex justify-between items-center border-b py-2 text-sm">'
          + '<div><div class="font-bold">' + EvidLens.escape(r.product || r.name || 'Product') + '</div>'
          + '<div class="text-gray-500 text-xs">' + EvidLens.escape(r.county || '') + (r.subcounty ? ' • ' + EvidLens.escape(r.subcounty) : '') + ' • ' + EvidLens.escape(r.market || r.retail_outlet || '') + '</div></div>'
          + '<div class="font-bold text-[#0A1F44]">' + EvidLens.formatMoney(r.price || r.price_kes) + '</div></div>';
      }).join('');
      return rows;
    } catch (e) {
      if (el) el.innerHTML = '<p class="text-red-500 text-sm py-4">Failed to load prices. Refresh page.</p>';
      return [];
    }
  };

  EvidLens.analyze = async function (payload, resultContainerId) {
    const el = resultContainerId ? document.getElementById(resultContainerId) : null;
    if (el) el.innerHTML = '<p class="text-gray-500 text-sm py-4">Analyzing...</p>';
    const clean = {};
    Object.keys(payload || {}).forEach(function (k) {
      const v = payload[k];
      if (v !== '' && v !== null && v !== undefined) clean[k] = v;
    });
    try {
      const r = await EvidLens.api('/api/analyze', { method: 'POST', body: JSON.stringify(clean) });
      const data = await r.json().catch(function () { return {}; });
      if (r.status === 401) {
        if (el) el.innerHTML = '<p class="text-gray-600 text-sm py-4">Login to analyze, or continue browsing as Trial.</p>';
        EvidLens.toast('Login to analyze.', 'error');
        return { ok: false, data: data };
      }
      if (r.status === 402) {
        if (el) el.innerHTML = '<p class="text-red-600 text-sm py-4">Out of credits. Buy credits or upgrade to continue.</p>';
        EvidLens.toast('Out of credits. Buy credits or upgrade.', 'error');
        return { ok: false, data: data };
      }
      if (r.status === 422) {
        const detail = data.detail;
        const msg = (Array.isArray(detail) && detail[0] && detail[0].msg) ? detail[0].msg : (typeof detail === 'string' ? detail : 'Please fill County and Sector, then try again.');
        if (el) el.innerHTML = '<p class="text-red-600 text-sm py-4">⚠️ ' + EvidLens.escape(msg) + ' — pick a County + Sector and click Analyze again.</p>';
        EvidLens.toast(msg, 'error');
        return { ok: false, data: data };
      }
      if (!r.ok) {
        if (el) el.innerHTML = '<p class="text-red-600 text-sm py-4">Analysis failed (' + r.status + '). Try again.</p>';
        return { ok: false, data: data };
      }
      if (el) {
        const text = data.summary || data.analysis || data.result || JSON.stringify(data, null, 2);
        el.innerHTML = '<div class="bg-white rounded-lg border p-4 text-sm whitespace-pre-wrap">' + EvidLens.escape(text) + '</div>';
      }
      return { ok: true, data: data };
    } catch (e) {
      if (el) el.innerHTML = '<p class="text-red-600 text-sm py-4">Network error. Check connection and try again.</p>';
      return { ok: false, error: String(e) };
    }
  };

  EvidLens.generateReport = async function (payload, onUpdate) {
    try {
      const r = await EvidLens.api('/reports/generate', { method: 'POST', body: JSON.stringify(payload || {}) });
      const data = await r.json().catch(function () { return {}; });
      if (r.status === 402) { EvidLens.toast('Report Builder is Pro only. Upgrade to Pro KES 1,500/mo.', 'error'); return { ok: false, status: 402, data: data }; }
      if (r.status === 401) { EvidLens.toast('Login to generate a report.', 'error'); return { ok: false, status: 401, data: data }; }
      if (!r.ok) { EvidLens.toast(data.detail || 'Report generation failed', 'error'); return { ok: false, status: r.status, data: data }; }
      const id = data.report_id;
      if (!id) { EvidLens.toast('Report generation failed: no report id.', 'error'); return { ok: false, data: data }; }
      if (onUpdate) onUpdate({ status: 'generating', report_id: id });
      for (let i = 0; i < 36; i++) {
        await new Promise(function (res) { setTimeout(res, 5000); });
        const st = await EvidLens.apiJSON('/reports/status/' + encodeURIComponent(id));
        const s = String(st.data.status || '').toUpperCase();
        if (onUpdate) onUpdate({ status: s, report_id: id, data: st.data });
        if (s.includes('READY')) { EvidLens.toast('Report ready! Click Download.', 'success'); return { ok: true, report_id: id, data: st.data }; }
        if (s.includes('FAIL')) { EvidLens.toast('Report failed: ' + (st.data.error || 'Generator error'), 'error'); return { ok: false, report_id: id, data: st.data }; }
      }
      EvidLens.toast('Still generating - check Reports List in a minute.', 'error');
      return { ok: false, report_id: id, timeout: true };
    } catch (e) { EvidLens.toast('Network error generating report', 'error'); return { ok: false, error: String(e) }; }
  };

  EvidLens.downloadReport = function (reportId) {
    if (!reportId) return;
    window.location.href = '/reports/download/' + encodeURIComponent(reportId);
  };

  // ===== FIND BUYERS =====
  window.findBuyers = async function (q, hs, country) {
    q = (q || '').toString();
    hs = (hs || '').toString();
    country = (country || '').toString();
    console.log('[Buyers] click', q, hs, country);
    let box = document.getElementById('buyerResults');
    if (!box) {
      box = document.createElement('div');
      box.id = 'buyerResults';
      box.className = 'mt-6 bg-white rounded-lg border p-4';
      const exportEl = document.getElementById('exportResults');
      if (exportEl) exportEl.parentNode.insertBefore(box, exportEl.nextSibling);
      else if (document.querySelector('main')) document.querySelector('main').appendChild(box);
      else document.body.appendChild(box);
    }
    box.innerHTML = '<p class="text-gray-500 text-sm py-4">Finding buyers for ' + EvidLens.escape(q) + ' in ' + EvidLens.escape(country || 'all markets') + '...</p>';
    try { box.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (e) {}
    try {
      const url = '/market/api/buyers?q=' + encodeURIComponent(q) + '&hs=' + encodeURIComponent(hs) + '&country=' + encodeURIComponent(country);
      const res = await EvidLens.apiJSON(url, { timeout: 60000 });
      const data = res.data || {};
      console.log('[Buyers] status', res.status, 'data', data);
      if (data.error) {
        box.innerHTML = '<p class="text-red-600 text-sm py-4">Buyers: ' + EvidLens.escape(data.error) + '</p>';
        return;
      }
      const buyers = data.buyers || data.results || data.data || [];
      const keproba = data.keproba || null;
      const fairs = data.fairs || data.trade_fairs || [];
      let html = '<h3 class="font-bold text-lg">Buyers for ' + EvidLens.escape(q) + ' — ' + EvidLens.escape(country || 'All') + '</h3>';
      if (!buyers.length && !keproba && !fairs.length) {
        html += '<p class="text-gray-500 text-sm py-4">No buyers found in our sources for this market yet. Use KEPROBA request below to get an introduction.</p>';
      }
      if (buyers.length) {
        html += '<div class="overflow-x-auto mt-3"><table class="w-full text-sm"><thead><tr class="text-left border-b-2"><th class="py-2">Company</th><th class="py-2">Country</th><th class="py-2">Source</th><th class="py-2">Contact</th></tr></thead><tbody>'
          + buyers.map(function (b) {
            return '<tr class="border-b"><td class="py-2 font-semibold">' + EvidLens.escape(b.company || b.name || '-') + '</td><td class="py-2">' + EvidLens.escape(b.country || country || '-') + '</td><td class="py-2">' + EvidLens.escape(b.source || '-') + '</td><td class="py-2">' + (b.contact_locked ? '<span class="text-xs bg-yellow-100 px-2 py-1 rounded">Login to unlock</span>' : EvidLens.escape(b.contact_email || b.email || b.contact || 'See source')) + '</td></tr>';
          }).join('') + '</tbody></table></div>';
      }
      if (keproba) {
        html += '<div class="mt-4 bg-blue-50 border p-3 rounded text-sm"><b>KEPROBA:</b> ' + EvidLens.escape(keproba.message || keproba.url || 'Contact KEPROBA / Make It Kenya for vetted buyer list.') + ' <a href="' + EvidLens.escape(keproba.url || 'https://www.makeitkenya.com') + '" target="_blank" class="text-blue-700 underline">Open KEPROBA</a></div>';
      }
      if (fairs && fairs.length) {
        html += '<h4 class="font-bold mt-4">Trade Fairs</h4><ul class="text-sm list-disc pl-5">' + fairs.map(function (f) { return '<li>' + EvidLens.escape(f.name || f.fair_name || f) + ' — ' + EvidLens.escape(f.city || f.country || '') + '</li>'; }).join('') + '</ul>';
      }
      html += '<div class="mt-4"><button type="button" data-keproba-btn="1" data-q="' + EvidLens.attr(q) + '" data-hs="' + EvidLens.attr(hs) + '" data-country="' + EvidLens.attr(country) + '" class="bg-[#0A1F44] text-white px-3 py-2 rounded text-sm">Request via KEPROBA</button></div>';
      box.innerHTML = html;
    } catch (e) {
      box.innerHTML = '<p class="text-red-600 text-sm py-4">Buyers error: ' + EvidLens.escape(String(e.message || e)) + '</p>';
    }
  };
  EvidLens.findBuyers = window.findBuyers;

  // ===== EXPORT NAVIGATOR =====
  EvidLens.exportSearch = async function (q, resultsEl, btn, country) {
    if (!resultsEl) return [];
    if (!q) { EvidLens.toast('Type a product first', 'error'); return []; }
    const oldText = btn ? btn.textContent : '';
    if (btn) { btn.disabled = true; btn.textContent = 'Searching...'; }
    resultsEl.innerHTML = '<p class="text-gray-500 text-sm py-4">Loading live from UN Comtrade for: ' + EvidLens.escape(q) + '...</p>';
    try {
      const url = '/market/api/export?q=' + encodeURIComponent(q) + (country ? '&country=' + encodeURIComponent(country) : '');
      const res = await EvidLens.apiJSON(url, { timeout: 60000 });
      const data = res.data || {};
      console.log('[Export] status', res.status, 'data', data);
      const rows = data.results || data.data || data.rows || (Array.isArray(data) ? data : []);
      if (data.error) {
        resultsEl.innerHTML = '<p class="text-red-600 text-sm py-4">Backend: ' + EvidLens.escape(data.error) + ' (status ' + res.status + '). Try again in 1 min, or check Render Logs for COMTRADE.</p>';
        return [];
      }
      if (!res.ok) {
        resultsEl.innerHTML = '<p class="text-red-600 text-sm py-4">Comtrade failed (' + res.status + '): ' + EvidLens.escape(data.error || data.detail || 'Backend error') + '</p>';
        return [];
      }
      if (!rows.length) {
        resultsEl.innerHTML = '<p class="text-gray-500 text-sm py-4">No live Comtrade records found for: ' + EvidLens.escape(q) + '. Try another product name. No dummy data is shown.</p>';
        return [];
      }
      resultsEl.innerHTML = '<h3 class="font-bold py-2">Live results for ' + EvidLens.escape(q) + ' — ' + rows.length + ' markets</h3>'
        + '<div class="overflow-x-auto"><table class="w-full text-sm"><thead><tr class="text-left border-b-2"><th class="py-2">Market</th><th class="py-2">Score</th><th class="py-2">Value ($M)</th><th class="py-2">Growth</th><th class="py-2">$/kg</th><th class="py-2"></th></tr></thead><tbody>'
        + rows.map(function (r) {
          const partner = r.partner || r.partnerDesc || r.country || r.destination || '-';
          const valueM = r.value_m != null ? r.value_m : ((r.value ?? r.primaryValue ?? r.value_usd ?? 0) / 1000000);
          const year = r.year || r.period || 2024;
          const hs = r.hs || '';
          const score = r.opportunity_score != null ? r.opportunity_score : (r.score != null ? r.score : '');
          const growth = r.growth != null ? r.growth + '%' : 'Unknown';
          const unit = r.unit_value != null ? '$' + r.unit_value : 'Unknown';
          return '<tr class="border-b"><td class="py-2 font-semibold">' + EvidLens.escape(partner) + '<div class="text-xs text-gray-400">HS ' + EvidLens.escape(hs) + ' • ' + EvidLens.escape(year) + '</div></td><td class="py-2 font-bold">' + EvidLens.escape(score) + '</td><td class="py-2 font-bold">$' + EvidLens.escape(Number(valueM).toFixed(2)) + 'M</td><td class="py-2">' + EvidLens.escape(growth) + '</td><td class="py-2">' + EvidLens.escape(unit) + '</td><td class="py-2 text-right"><button type="button" data-buyer-btn="1" data-q="' + EvidLens.attr(q) + '" data-hs="' + EvidLens.attr(hs) + '" data-country="' + EvidLens.attr(partner) + '" class="bg-[#0A1F44] text-white px-2 py-1 rounded text-xs">Find Buyers</button></td></tr>';
        }).join('')
        + '</tbody></table></div><p class="text-gray-400 text-xs py-2">Source: UN Comtrade live via backend. No preview / dummy data.</p>';
      return rows;
    } catch (e) {
      resultsEl.innerHTML = '<p class="text-red-600 text-sm py-4">Error: ' + EvidLens.escape(String(e.message || e)) + '</p>';
      return [];
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = oldText || 'Search Live →'; }
    }
  };

  document.addEventListener('DOMContentLoaded', function () {
    document.addEventListener('click', function (e) {
      const btn = e.target.closest('[data-buyer-btn="1"]');
      if (btn) {
        e.preventDefault();
        const q = decodeURIComponent(btn.getAttribute('data-q') || '');
        const hs = decodeURIComponent(btn.getAttribute('data-hs') || '');
        const country = decodeURIComponent(btn.getAttribute('data-country') || '');
        window.findBuyers(q, hs, country);
        return;
      }
      const kBtn = e.target.closest('[data-keproba-btn="1"]');
      if (kBtn) {
        e.preventDefault();
        const q2 = decodeURIComponent(kBtn.getAttribute('data-q') || '');
        const hs2 = decodeURIComponent(kBtn.getAttribute('data-hs') || '');
        const country2 = decodeURIComponent(kBtn.getAttribute('data-country') || '');
        const box = document.getElementById('buyerResults');
        if (!box) return;
        box.innerHTML = '<h3 class="font-bold text-lg">Request via KEPROBA - ' + EvidLens.escape(q2) + ' to ' + EvidLens.escape(country2) + '</h3>'
          + '<p class="text-gray-500 text-sm py-2">KEPROBA / Make It Kenya will forward your profile to vetted buyers. Fill this, we save it as a pending request.</p>'
          + '<div class="grid gap-2 mt-3"><input id="keproba-company" placeholder="Your company name" class="border rounded px-3 py-2 w-full">'
          + '<input id="keproba-email" type="email" placeholder="Your email" class="border rounded px-3 py-2 w-full">'
          + '<input id="keproba-volume" placeholder="Volume e.g. 10 MT / month" class="border rounded px-3 py-2 w-full">'
          + '<textarea id="keproba-msg" placeholder="Message to buyer - e.g. We export AA grade, Nyeri, certified" class="border rounded px-3 py-2 w-full"></textarea>'
          + '<button type="button" id="keproba-submit" class="bg-[#0A1F44] text-white px-3 py-2 rounded">Send Request</button>'
          + '<div id="keproba-result" class="text-sm"></div></div>';
        document.getElementById('keproba-submit').addEventListener('click', async function () {
          const resEl = document.getElementById('keproba-result');
          const payload = {
            company: document.getElementById('keproba-company').value.trim(),
            product: q2,
            hs: hs2,
            country: country2,
            volume: document.getElementById('keproba-volume').value.trim(),
            message: document.getElementById('keproba-msg').value.trim(),
            user_email: document.getElementById('keproba-email').value.trim()
          };
          if (!payload.product || !payload.user_email) { resEl.innerHTML = '<p class="text-red-600">Product + email required.</p>'; return; }
          resEl.innerHTML = '<p class="text-gray-500">Sending...</p>';
          try {
            const r = await EvidLens.apiJSON('/market/api/buyers/keproba-request', { method: 'POST', body: JSON.stringify(payload) });
            console.log('[KEPROBA] status', r.status, 'data', r.data);
            if (r.status === 404 || r.status === 405) {
              const subject = encodeURIComponent('Buyer Request: ' + payload.product + ' to ' + payload.country);
              const body = encodeURIComponent('Company: ' + payload.company + '\nEmail: ' + payload.user_email + '\nProduct: ' + payload.product + ' HS ' + payload.hs + '\nMarket: ' + payload.country + '\nVolume: ' + payload.volume + '\nMessage: ' + payload.message);
              resEl.innerHTML = '<p class="text-amber-700">KEPROBA endpoint not yet on server (404). Copy this and email KEPROBA directly:</p><p class="text-sm mt-2">Company: ' + EvidLens.escape(payload.company) + '<br>Email: ' + EvidLens.escape(payload.user_email) + '<br>Product: ' + EvidLens.escape(payload.product) + ' HS ' + EvidLens.escape(payload.hs) + ' to ' + EvidLens.escape(payload.country) + '</p><a href="mailto:info@makeitkenya.com?subject=' + subject + '&body=' + body + '" class="inline-block mt-2 bg-[#0A1F44] text-white px-3 py-2 rounded">Email KEPROBA</a>';
              return;
            }
            if (r.data && (r.data.ok || r.data.success || r.data.id)) {
              resEl.innerHTML = '<p class="text-green-700 font-bold">Saved. Request ID #' + EvidLens.escape(r.data.id || r.data.request_id || '-') + '. Forward this to KEPROBA / Make It Kenya with your company profile.</p>';
            } else {
              resEl.innerHTML = '<p class="text-red-600">' + EvidLens.escape((r.data && (r.data.error || r.data.detail)) || 'Failed. Login and try again.') + '</p>';
            }
          } catch (err) {
            resEl.innerHTML = '<p class="text-red-600">Error: ' + EvidLens.escape(String(err.message || err)) + '</p>';
          }
        });
        return;
      }
    });

    const countySel = document.querySelector('[data-county-select]');
    const subcountySel = document.querySelector('[data-subcounty-select]');
    if (countySel && subcountySel) {
      countySel.addEventListener('change', function () { EvidLens.loadSubcounties(countySel.value, subcountySel); });
    }
    document.querySelectorAll('[data-load-sectors]').forEach(function (el) { EvidLens.loadSectors(el); });
    document.querySelectorAll('[data-load-counties]').forEach(function (el) { EvidLens.loadCounties(el); });

    document.querySelectorAll('[data-prices-form]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        const fd = new FormData(form);
        EvidLens.loadPrices({ search: fd.get('search') || '', page: 1, limit: 15, sort_by: 'id', order: 'desc' }, form.getAttribute('data-target') || 'prices-container');
      });
    });

    document.querySelectorAll('[data-analyze-form]').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        const fd = new FormData(form);
        const payload = {};
        fd.forEach(function (v, k) { payload[k] = v; });
        EvidLens.analyze(payload, form.getAttribute('data-target') || 'analyze-result');
      });
    });

    document.querySelectorAll('[data-report-form]').forEach(function (form) {
      form.addEventListener('submit', async function (e) {
        e.preventDefault();
        const btn = form.querySelector('button[type="submit"]');
        const old = btn ? btn.innerText : '';
        if (btn) { btn.disabled = true; btn.innerText = 'Generating...'; }
        try {
          const fd = new FormData(form);
          const payload = {};
          fd.forEach(function (v, k) { payload[k] = v; });
          const res = await EvidLens.generateReport(payload, function (u) {
            if (btn) btn.innerText = 'Generating... (' + u.status + ')';
          });
          if (res.ok) {
            const dl = document.getElementById('download-btn');
            if (dl) { dl.href = '/reports/download/' + encodeURIComponent(res.report_id); dl.classList.remove('hidden'); }
          }
        } finally {
          if (btn) { btn.disabled = false; btn.innerText = old || 'Generate Report'; }
        }
      });
    });

    document.querySelectorAll('[data-download-report]').forEach(function (btn) {
      btn.addEventListener('click', function () { EvidLens.downloadReport(btn.getAttribute('data-download-report')); });
    });

    const exportForm = document.querySelector('form[action="/market/export"]') || document.querySelector('[data-export-form]');
    if (exportForm && !exportForm.dataset.bound) {
      exportForm.dataset.bound = '1';
      exportForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const fd = new FormData(exportForm);
        const q = (fd.get('q') || fd.get('query') || fd.get('product') || '').toString().trim();
        const country = (fd.get('country') || '').toString().trim();
        let resultsEl = document.getElementById('exportResults');
        if (!resultsEl) {
          resultsEl = document.createElement('div');
          resultsEl.id = 'exportResults';
          resultsEl.className = 'mt-6';
          exportForm.parentNode.insertBefore(resultsEl, exportForm.nextSibling);
        }
        const btn = exportForm.querySelector('button[type="submit"], button');
        EvidLens.exportSearch(q, resultsEl, btn, country);
      });
    }
  });

})();
