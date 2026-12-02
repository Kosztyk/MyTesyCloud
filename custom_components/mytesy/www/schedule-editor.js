/* MyTESY visual weekly schedule editor. Service calls use the signed-in HA session. */
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const PANEL_PATH = '/mytesy-schedules';
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, character => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[character]);

// A schedule sensor is the source of truth for both device discovery and editing.
// A user-assigned Home Assistant area can supply the room even if the device has a nickname.
function roomStyle(area, name) {
  for (const label of [area, name]) {
    const words = String(label || '').toLowerCase().replace(/[_-]/g, ' ');
    if (/\b(living(?:\s*room)?|lounge|sufragerie)\b/.test(words)) return 'living';
    if (/\b(bed\s*room|dormitor)\b/.test(words)) return 'bedroom';
  }
  return 'neutral';
}

function scheduleDevices(hass) {
  const devices = [];
  for (const entity of Object.values(hass?.states || {})) {
    const attributes = entity.attributes;
    if (attributes?.mytesy_schedule_editor !== true || typeof attributes.editor_url !== 'string') continue;
    let url;
    try {
      url = new URL(attributes.editor_url, location.origin);
    } catch {
      continue;
    }
    const mac = url.searchParams.get('mac');
    if (url.origin !== location.origin || url.pathname !== PANEL_PATH || !mac) continue;
    const entryId = url.searchParams.get('entry_id') || attributes.entry_id || '';
    const registration = hass.entities?.[entity.entity_id];
    const device = hass.devices?.[registration?.device_id];
    const area = hass.areas?.[registration?.area_id || device?.area_id]?.name;
    const name = device?.name_by_user || attributes.device_name || device?.name || 'TESY heater';
    const model = String(attributes.device_model || device?.model || '').replace(/\b(TESY|convector)\b/gi, '').trim();
    const query = new URLSearchParams({mac});
    if (entryId) query.set('entry_id', entryId);
    devices.push({mac, entryId, entity, name, model: ['TESY', model, 'convector'].filter(Boolean).join(' '),
      room: roomStyle(area, name), href: `${PANEL_PATH}?${query}`});
  }
  return devices;
}

const PICKER_STYLES = `
  :host {
    display: block;
    min-height: 100%;
    --ink: var(--primary-text-color, #1d292b);
    --muted: var(--secondary-text-color, #546365);
    --line: var(--divider-color, #dce1de);
    --paper: var(--card-background-color, #fff);
    --canvas: var(--primary-background-color, #f6f7f6);
    --focus: var(--primary-color, #116881);
    background: var(--canvas);
    color: var(--ink);
    font-family: var(--ha-font-family-body, var(--primary-font-family, system-ui, sans-serif));
  }
  *, *::before, *::after { box-sizing: border-box; }
  h1, h2, p { margin: 0; }
  .wrap { width: min(calc(100% - clamp(2.25rem,8vw,7.5rem)),65rem); margin-inline: auto; }
  .mast { background: var(--paper); border-bottom: 1px solid var(--line); }
  .mast .wrap { min-height: 4.7rem; display: flex; align-items: center; }
  .wordmark { display: inline-flex; align-items: center; gap: .65rem; font-size: 1.4rem; letter-spacing: -.06em; font-weight: 720; }
  .my { font-weight: 475; }
  .brandmark { width: 2.1rem; height: 2.1rem; border-radius: .64rem; background: #ab4b30; display: inline-flex; align-items: center; justify-content: center; gap: 2px; }
  .brandmark i { width: 4px; height: 17px; background: #fff0dd; transform: skewX(-9deg); clip-path: polygon(68% 0,100% 0,76% 21%,43% 38%,41% 48%,80% 61%,90% 72%,72% 86%,32% 100%,0 100%,27% 82%,49% 72%,48% 65%,11% 52%,4% 41%,25% 24%); }
  .brandmark i:nth-child(2) { height: 21px; }
  .picker { padding-block: clamp(2.5rem,5.6vw,5rem) 4rem; }
  .page-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 1.4rem; margin-bottom: clamp(1.6rem,3vw,2.4rem); }
  h1 { font-size: clamp(2.25rem,4.35vw,3.55rem); line-height: 1.05; font-weight: 650; letter-spacing: -.06em; }
  .intro, .empty { color: var(--muted); line-height: 1.55; }
  .intro { margin-top: .75rem; }
  .address-control { position: relative; display: inline-flex; align-items: center; gap: .65rem; min-height: 44px; cursor: pointer; color: var(--muted); font-size: .88rem; font-weight: 550; }
  .address-control input { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .switch { display: inline-flex; align-items: center; width: 2.13rem; height: 1.24rem; border: 1px solid #aeb9b3; border-radius: 1rem; background: #dae0dc; padding: 2px; }
  .switch::before { content: ''; width: .85rem; height: .85rem; border-radius: 50%; background: white; box-shadow: 0 1px 3px #34403847; transition: transform .16s ease; }
  .address-control input:checked + .switch { background: #516b5d; border-color: #516b5d; }
  .address-control input:checked + .switch::before { transform: translateX(.82rem); }
  a:focus-visible, .address-control input:focus-visible + .switch { outline: 3px solid var(--focus); outline-offset: 3px; }
  .cards { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: clamp(1rem,2.3vw,1.5rem); }
  .heater-card {
    --room-ink: #405e50; --pale: #eaf1ec; --wall-a: #ecf0e2; --wall-b: #ccd6c8; --wall-c: #a7b5a5;
    --skirt: #d3ddce; --skirt-edge: #98a596; --device-shadow: #35473960;
    display: flex; flex-direction: column; min-width: 0; position: relative; border: 1px solid var(--line); border-radius: 1.35rem; overflow: hidden;
    background: var(--paper); color: var(--ink); text-decoration: none; box-shadow: 0 2px 3px #273a3105, 0 8px 20px -10px #253c301c;
    transition: transform .18s ease, box-shadow .18s ease;
  }
  .living { --room-ink: #8f432c; --pale: #f8eee6; --wall-a: #f1ddc6; --wall-b: #e2c6a9; --wall-c: #caab90; --skirt: #e4ceb9; --skirt-edge: #b79c84; --device-shadow: #59403160; }
  .bedroom { --room-ink: #385e77; --pale: #ebf0f3; --wall-a: #e1ebed; --wall-b: #c0d0d5; --wall-c: #a3b8c0; --skirt: #c9d6d9; --skirt-edge: #93a6ac; --device-shadow: #33464f61; }
  @media (hover: hover) {
    a.heater-card:hover { transform: translateY(-3px); box-shadow: 0 13px 30px -13px #273a313c; }
    a.heater-card:hover .action-label { background: var(--room-ink); color: white; }
  }
  .art { position: relative; width: 100%; aspect-ratio: 2.18/1; isolation: isolate; overflow: hidden; background: linear-gradient(112deg,var(--wall-a),var(--wall-b) 56%,var(--wall-c)); }
  .art::before { content: ''; position: absolute; inset: 0; z-index: -1; background: linear-gradient(119deg,transparent 11%,#fff5 11.6% 23%,transparent 23.8% 25%,#ffffff34 25.7% 36.5%,transparent 37.5%); filter: blur(1.1px); }
  .bedroom .art::before { background: repeating-linear-gradient(130deg,transparent 0 28px,#ffffff1e 31px 40px,transparent 44px 68px); mask-image: linear-gradient(100deg,transparent 43%,#000); }
  .art::after { content: ''; position: absolute; inset: auto 0 0; height: 9.5%; z-index: -1; background: linear-gradient(180deg,#ffffff55,transparent 23%),linear-gradient(95deg,var(--skirt),var(--wall-b)); border-top: 1px solid #ffffff85; box-shadow: 0 -1px 0 var(--skirt-edge); }
  .room-emblem { position: absolute; left: 1rem; top: 1rem; width: 2.24rem; height: 2.24rem; display: grid; place-items: center; color: var(--room-ink); background: #ffffffa6; border: 1px solid #ffffff9e; border-radius: .7rem; }
  .room-icon { position: relative; width: 19px; height: 16px; }
  .room-icon::before, .room-icon::after, .room-icon i { content: ''; position: absolute; }
  .sofa::before { inset: 1px 3px auto; height: 9px; border: 1.5px solid currentColor; border-radius: 4px 4px 1px 1px; }
  .sofa::after { inset: 7px 0 3px; border: 1.5px solid currentColor; border-radius: 2px 2px 3px 3px; background: #f4e3d1; }
  .sofa i, .bed i { left: 3px; right: 3px; height: 3px; bottom: 1px; border-inline: 1.5px solid currentColor; }
  .bed::before { top: 3px; left: 0; width: 19px; height: 8px; border: 1.5px solid currentColor; border-radius: 3px 3px 0 0; background: linear-gradient(90deg,transparent 48%,currentColor 50% 54%,transparent 56%) center bottom/80% 3px no-repeat; }
  .bed::after { left: 0; right: 0; top: 9px; height: 5px; border: 1.5px solid currentColor; background: #dfe9eb; border-radius: 2px 2px 0 0; }
  .bed i { left: 0; right: 0; }
  .home::before { width: 11px; height: 11px; top: 1px; left: 4px; border-top: 1.5px solid currentColor; border-left: 1.5px solid currentColor; transform: rotate(45deg); }
  .home::after { inset: 7px 3px 1px; border: 1.5px solid currentColor; border-top: 0; }
  /* Original illustration drawn in CSS so the picker also works without internet access. */
  .product { position: absolute; width: 57%; aspect-ratio: 2.25/1; left: 51.8%; top: 53%; transform: translate(-50%,-50%) perspective(620px) rotateY(-12deg) rotateZ(-2.2deg); isolation: isolate; }
  .product::before { content: ''; position: absolute; inset: 10% -1% -7% 2%; z-index: -1; background: var(--device-shadow); filter: blur(7px); transform: translate(1.5%,3%); border-radius: 8%; }
  .casing { position: absolute; inset: 2% 0 3% 3%; background: linear-gradient(90deg,#d9dcd7 80%,#b4bab6 98%,#9da5a2); border-radius: 3.5% 3.5% 4% 2%; border: 1px solid #8e96905e; }
  .outlet { position: absolute; top: 0; left: 2.2%; right: 1.1%; height: 13%; border: 1px solid #b1b8b2; border-radius: 5px 7px 1px 1px; background: linear-gradient(#e9ebe5,#d6dbd5); transform: skewX(-16deg); }
  .outlet::before { content: ''; position: absolute; inset: 16% 13% 17% 3%; border-radius: 2px; background: repeating-linear-gradient(96deg,#858c89 0 2px,#dce1d9 2px 4px); }
  .outlet::after { content: ''; position: absolute; right: 3%; top: 20%; width: 7.5%; height: 45%; border-radius: 2px; background: #a5ada6; }
  .face { position: absolute; inset: 8% 3% 0 0; border-radius: 3%; background: linear-gradient(157deg,#fff 3%,#f9faf7 53%,#e9ebe5); border: 1px solid #dce0d9; box-shadow: inset 0 2px 1px white,inset 0 -2px 2px #cbd0c8; }
  .face::after { content: 'TESY'; position: absolute; right: 4.7%; bottom: 8%; color: #676374; font: 700 clamp(5px,.57vw,8px)/1 Arial,sans-serif; }
  .card-body { padding: 1.45rem 1.65rem 1.5rem; display: flex; flex-direction: column; align-items: flex-start; min-width: 0; flex: 1; overflow-wrap: anywhere; }
  .room-name { font-size: clamp(1.6rem,2.7vw,2.13rem); font-weight: 650; line-height: 1.1; letter-spacing: -.05em; }
  .room-name::first-letter { text-transform: uppercase; }
  .model, .account { font-size: .96rem; line-height: 1.5; color: var(--muted); margin-top: .3rem; }
  .address { margin-top: .7rem; color: var(--muted); font-size: .8rem; }
  .address code { font: 500 .83rem/1.35 ui-monospace,monospace; }
  .action-label { display: inline-flex; align-items: center; gap: .55rem; margin-top: 1.16rem; padding: .56rem .8rem; border-radius: .58rem; background: var(--pale); color: var(--room-ink); font-size: .89rem; font-weight: 650; }
  .calendar-icon { display: inline-block; flex: none; position: relative; width: 15px; height: 14px; border: 1.5px solid currentColor; border-radius: 3px; }
  .calendar-icon::before { content: ''; position: absolute; inset: 3px 0 auto; border-top: 1.3px solid currentColor; }
  .calendar-icon::after { content: ''; position: absolute; inset: -3px 2px auto; height: 4px; border-inline: 1.5px solid currentColor; }
  .calendar-icon i { position: absolute; left: 3px; top: 6.5px; width: 2px; height: 2px; background: currentColor; box-shadow: 4px 0 currentColor; }
  .cards:not(.show-addresses) .address { display: none; }
  @container (max-width: 680px) {
    .mast .wrap { min-height: 4.1rem; }
    .picker { padding-top: 2.2rem; }
    .page-head { display: block; margin-bottom: 1.15rem; }
    .address-control { margin-top: .6rem; }
    .wrap { width: min(calc(100% - 2.25rem),34rem); }
    .cards { grid-template-columns: minmax(0,1fr); gap: 1rem; }
    .heater-card { display: grid; grid-template-columns: minmax(0,38%) minmax(0,1fr); border-radius: 1.07rem; min-height: 10.1rem; }
    .art { height: 100%; aspect-ratio: auto; }
    .product { width: 82%; left: 51%; top: 54%; }
    .room-emblem { left: .65rem; top: .65rem; width: 1.8rem; height: 1.8rem; }
    .card-body { align-self: center; padding: 1.05rem .95rem; }
    .room-name { font-size: 1.56rem; }
    .model { font-size: .88rem; }
    .action-label { margin-top: .9rem; }
  }
  @container (max-width: 360px) {
    .wrap { width: calc(100% - 1.5rem); }
    .heater-card { grid-template-columns: minmax(0,33%) minmax(0,1fr); }
    .card-body { padding: .95rem .75rem; }
  }
  :host { container-type: inline-size; }
  @media (prefers-reduced-motion: reduce) { *, *::before { transition: none !important; } }
  @media (forced-colors: active) { .switch, .action-label { border: 1px solid ButtonText; } .product { forced-color-adjust: none; } }
`;

function heaterCard(device, index, devices, showAddresses) {
  const {name, room, model, mac, href, entryId, entity} = device;
  const matches = devices.filter(other => other.mac === mac);
  const ambiguous = matches.length > 1;
  const selectable = !ambiguous || (entryId && matches.filter(other => other.entryId === entryId).length === 1);
  const icon = {living: 'sofa', bedroom: 'bed', neutral: 'home'}[room];
  const tag = selectable ? 'a' : 'article';
  const link = selectable ? ` href="${escapeHTML(href)}" data-panel-link` : '';
  const id = `heater-${index}`;
  const accountLabel = ambiguous && entity.entity_id ? ` ${id}-account` : '';
  return `<${tag} class="heater-card ${room}"${link} aria-labelledby="${id}-name${accountLabel} ${id}-action" aria-describedby="${id}-model${showAddresses ? ` ${id}-mac` : ''}">
    <div class="art" aria-hidden="true"><span class="room-emblem"><span class="room-icon ${icon}"><i></i></span></span>
      <span class="product"><span class="casing"></span><span class="outlet"></span><span class="face"></span></span></div>
    <div class="card-body"><h2 class="room-name" id="${id}-name">${escapeHTML(name)}</h2>
      <p class="model" id="${id}-model">${escapeHTML(model)}</p>
      ${ambiguous && entity.entity_id ? `<p class="account" id="${id}-account">${escapeHTML(entity.entity_id)}</p>` : ''}
      <p class="address" id="${id}-mac"><strong>MAC</strong> <code>${escapeHTML(mac)}</code></p>
      <span class="action-label" id="${id}-action"><span class="calendar-icon" aria-hidden="true"><i></i></span>${selectable ? 'Open schedule' : 'Account unavailable'}</span>
    </div></${tag}>`;
}

class TesySchedulePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this._busy = false;
    this._message = '';
    this._editing = null;
    this._draft = null;
    this._showAddresses = false;
    this._devices = [];
    this._routeChanged = () => {
      if (location.pathname !== PANEL_PATH) return;
      const previous = this._formRoute;
      this.updateView();
      if (previous !== this._formRoute) {
        const cards = this.shadowRoot.querySelectorAll('a.heater-card');
        const returning = Array.from(cards).find(card => card.getAttribute('href') === this._lastCard);
        (returning || this.shadowRoot.querySelector('h1'))?.focus();
      }
    };
    this.shadowRoot.addEventListener('click', event => {
      const link = event.target.closest?.('a[data-panel-link]');
      if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (link.classList.contains('heater-card')) this._lastCard = link.getAttribute('href');
      history.pushState(null, '', link.href);
      window.dispatchEvent(new CustomEvent('location-changed', {detail: {replace: false}}));
    });
  }
  set hass(value) {
    this._hass = value;
    this._devices = scheduleDevices(value);
    this.updateView();
  }
  get hass() { return this._hass; }
  connectedCallback() {
    window.addEventListener('popstate', this._routeChanged);
    window.addEventListener('location-changed', this._routeChanged);
    this.updateView();
  }
  disconnectedCallback() {
    window.removeEventListener('popstate', this._routeChanged);
    window.removeEventListener('location-changed', this._routeChanged);
  }
  get mac() { return new URLSearchParams(location.search).get('mac') || ''; }
  get entryId() { return new URLSearchParams(location.search).get('entry_id') || ''; }
  get routeKey() { return JSON.stringify([this.mac, this.entryId]); }
  get matches() {
    const mac = this.mac, entryId = this.entryId;
    return this._devices.filter(device => device.mac === mac && (!entryId || device.entryId === entryId));
  }
  get selectedDevice() {
    const matches = this.matches;
    return matches.length === 1 ? matches[0] : undefined;
  }
  get editKey() { return JSON.stringify([this.mac, this.entryId || this.selectedDevice?.entryId || '']); }
  get source() { return this.selectedDevice?.entity; }
  get intervals() {
    const items = this.source?.attributes?.program_intervals;
    return Array.isArray(items) ? items.filter(item => item && typeof item === 'object') : [];
  }
  get scheduleReported() {
    const source = this.source;
    return source && source.state !== 'unavailable' && source.attributes.program_data_available === true && source.attributes.program_editable === true;
  }
  updateView() {
    if (!this.isConnected || !this._hass) return;
    const selected = this.selectedDevice;
    const signature = JSON.stringify([this.routeKey, selected ? [selected.name, selected.entryId, selected.entity.state, selected.entity.attributes] :
      this._devices.map(device => [device.href, device.name, device.model, device.room, device.entity.entity_id])]);
    if (signature !== this._sourceSignature) {
      this._sourceSignature = signature;
      this.draw();
    }
  }
  drawPicker(devices, ambiguous) {
    const focused = this.shadowRoot.activeElement;
    const focusedHref = focused?.getAttribute('href');
    this.shadowRoot.innerHTML = `<style>${PICKER_STYLES}</style>
      <header class="mast"><div class="wrap"><span class="wordmark" aria-label="MyTESY"><span class="brandmark" aria-hidden="true"><i></i><i></i><i></i></span><span><span class="my">My</span>TESY</span></span></div></header>
      <main class="wrap picker"><div class="page-head"><div><h1 tabindex="-1">Weekly schedules</h1>
        ${devices.length ? `<p class="intro">${ambiguous ? 'Select the Home Assistant schedule entity for this heater.' : 'Select a heater to open its weekly schedule.'}</p>` : ''}</div>
        ${devices.length ? `<label class="address-control"><input type="checkbox" id="show-addresses"${this._showAddresses ? ' checked' : ''}><span class="switch" aria-hidden="true"></span>Show MAC addresses</label>` : ''}
      </div>${devices.length ? `<div class="cards${this._showAddresses ? ' show-addresses' : ''}" role="group" aria-label="Heaters">${devices.map((device, index) => heaterCard(device, index, devices, this._showAddresses)).join('')}</div>` :
        '<p class="empty">No TESY schedule editors are available.</p>'}</main>`;
    const toggle = this.shadowRoot.getElementById('show-addresses');
    if (toggle) toggle.onchange = () => {
      this._showAddresses = toggle.checked;
      this.shadowRoot.querySelector('.cards').classList.toggle('show-addresses', toggle.checked);
      this.shadowRoot.querySelectorAll('.heater-card').forEach(card => {
        const model = card.querySelector('.model').id;
        const address = card.querySelector('.address').id;
        card.setAttribute('aria-describedby', toggle.checked ? `${model} ${address}` : model);
      });
    };
    if (focused?.id === 'show-addresses') toggle?.focus();
    else if (focusedHref) Array.from(this.shadowRoot.querySelectorAll('a.heater-card')).find(card => card.getAttribute('href') === focusedHref)?.focus();
  }
  draw() {
    if (!this.isConnected || !this._hass) return;
    const mac = this.mac;
    const route = this.editKey;
    if (this._formRoute !== route) {
      this._formRoute = route;
      this._draft = null;
      this._editing = null;
      this._message = '';
    }
    if (!mac || this.matches.length > 1) {
      this.drawPicker(mac ? this.matches : this._devices, Boolean(mac));
      return;
    }
    const source=this.source, entries=this.intervals;
    const form=this._draft || this._editing || {};
    const currentDay = form.day ?? (new Date().getDay() + 6) % 7;

    this.shadowRoot.innerHTML=`<style>
      :host{display:block;background:var(--primary-background-color);color:var(--primary-text-color);min-height:100vh;font-family:var(--paper-font-body1_-_font-family,Arial,sans-serif)}
      main{max-width:1400px;margin:auto;padding:24px 18px 65px}.layout{display:grid;grid-template-columns:250px minmax(0,1fr);gap:20px;margin-top:18px}.side{align-self:start;position:sticky;top:18px}.side section{margin-top:0}.content{min-width:0}.toggle{position:relative;display:inline-flex;align-items:center;width:56px;height:30px;flex:none}.toggle input{opacity:0;position:absolute;width:100%;height:100%;margin:0;cursor:pointer;z-index:2}.track{display:block;width:56px;height:30px;border-radius:30px;background:var(--disabled-text-color,#aaa);transition:background .2s}.track:before{content:"";display:block;width:24px;height:24px;border-radius:50%;margin:3px;background:white;box-shadow:0 1px 3px #0003;transition:transform .2s}.toggle input:checked+.track{background:var(--success-color,#39a36a)}.toggle input:checked+.track:before{transform:translateX(26px)}.toggle input:disabled{cursor:wait}.toggleRow{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:18px 0}.status{font-size:13px;color:var(--secondary-text-color)}header{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}
      h1{font-size:28px;margin:0}p{color:var(--secondary-text-color)}section{background:var(--card-background-color,#fff);border:1px solid var(--divider-color,#ddd);border-radius:18px;padding:18px;margin-top:18px}
      .days{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:10px;margin-top:16px}.day{border:1px solid var(--divider-color,#aaa);border-radius:12px;padding:12px;min-height:180px}
      .title{font-weight:700;margin-bottom:14px}.event{background:var(--secondary-background-color,#e8f0f8);padding:8px;border-radius:9px;margin:6px 0;font-size:13px;overflow-wrap:anywhere}
      button{padding:9px 14px;border-radius:9px;background:var(--primary-color,#1976d2);color:white;border:0;cursor:pointer}nav{display:flex;align-items:center;gap:12px;flex-wrap:wrap}nav a{color:var(--primary-text-color);padding:10px 0}button.secondary{background:var(--secondary-background-color,#ddd);color:var(--primary-text-color)}button.danger{background:#a33239}button:disabled{opacity:.5}
      form{display:flex;gap:12px;align-items:end;flex-wrap:wrap}label{display:grid;gap:6px;font-size:13px}input,select{padding:9px;background:var(--card-background-color,#fff);color:var(--primary-text-color);border:1px solid var(--divider-color,#999);border-radius:8px}
      .actions{display:flex;gap:8px;margin-top:9px}small{color:var(--secondary-text-color)}.notice{padding:10px;border-radius:8px;background:var(--secondary-background-color,#eee)}
      @media(max-width:950px){.layout{grid-template-columns:1fr}.side{position:static}.days{grid-template-columns:repeat(2,1fr)}}@media(max-width:500px){.days{grid-template-columns:1fr}}
    </style><main><header><div><h1 tabindex="-1">TESY weekly schedules</h1><p>${escapeHTML(this.mac)} · ${source?'Connected to Home Assistant':'Device not found'}</p></div><nav><a data-panel-link href="/mytesy-schedules">All heaters</a><button class="secondary" id="back">Back to Home Assistant</button></nav></header>
    <div class="layout"><aside class="side"><section><h2>${escapeHTML(this.selectedDevice?.name || "Heater")}</h2><small>Weekly program editor</small><p class="status">Schedule availability: ${this.scheduleReported ? "Reported by TESY" : "Not reported by TESY"}</p></section></aside><div class="content">
    <section><b>Weekly program status:</b> ${escapeHTML(source?.attributes?.program_status_display || "Status unavailable")}
    ${!this.scheduleReported ? `<p class="notice">Schedule not reported or not in native format. Review the timetable in MyTESY; editing and deleting are disabled until a valid schedule is reported.</p>` : `<p>Intervals repeat weekly. Changes are sent to TESY via Home Assistant actions.</p>`}
    ${this._message?`<div class="notice">${escapeHTML(this._message)}</div>`:''}</section>
    <section><h2>Weekly timetable</h2><div class="days">${DAYS.map((day,i)=>`<div class="day"><div class="title">${day}</div>${entries.filter(e=>Number(e.day)===i).sort((a,b)=>String(a.from).localeCompare(String(b.from))).map(e=>`<div class="event"><b>${escapeHTML(e.from)}–${escapeHTML(e.to)}</b><div>${escapeHTML(e.temp)} °C</div><div class="actions"><button ${this._busy || !this.scheduleReported?'disabled':''} class="secondary edit" data-id="${escapeHTML(e.program_number)}">Edit</button><button ${this._busy || !this.scheduleReported?'disabled':''} class="danger delete" data-id="${escapeHTML(e.program_number)}">Delete</button></div></div>`).join('')||(this.scheduleReported?'<small>No intervals</small>':'<small>Schedule not reported</small>')}</div>`).join('')}</div></section>
    <section><h2>${this._editing?'Edit interval':'Add interval'}</h2><form id="interval"><label>Day<select name="day">${DAYS.map((d,i)=>`<option value="${i}" ${Number(currentDay)===i?'selected':''}>${d}</option>`).join('')}</select></label><label>From<input name="from" type="time" step="1800" value="${escapeHTML(form.from||'00:00')}" required></label><label>To<input name="to" type="text" placeholder="HH:MM" pattern="(?:[01][0-9]|2[0-3]):(?:00|30)|23:59|24:00" title="Use a half-hour boundary, 23:59 or 24:00" value="${escapeHTML(form.to||'23:59')}" required></label><label>Temperature °C<input name="temp" type="number" min="10" max="30" step="1" value="${escapeHTML(form.temp??10)}" required></label><button type="submit" ${this._busy || !this.scheduleReported?'disabled':''}>${this._editing?'Save changes':'Add interval'}</button>${this._editing?'<button class="secondary" type="button" id="cancel">Cancel</button>':''}</form></section></div></div></main>`;
    const root=this.shadowRoot;root.getElementById('back').onclick=()=>location.assign('/');
    root.getElementById('cancel')?.addEventListener('click',()=>{this._editing=null;this._draft=null;this.draw();});
    root.querySelectorAll('.edit').forEach(b=>b.onclick=()=>{this._editing=entries.find(e=>String(e.program_number)===b.dataset.id);this._draft=null;this.draw();});
    root.querySelectorAll('.delete').forEach(b=>b.onclick=async()=>{const item=entries.find(e=>String(e.program_number)===b.dataset.id);if(route!==this.editKey){this.draw();return;}if(!item||!this.scheduleReported||!confirm('Delete this interval on the TESY heater?'))return;await this.call('delete_program_interval',{mac:this.mac,program_number:Number(item.program_number)});});
    root.getElementById('interval').oninput=e=>{this._draft=Object.fromEntries(new FormData(e.currentTarget));};
    root.getElementById('interval').onsubmit=async e=>{e.preventDefault();if(route!==this.editKey){this.draw();return;}const data=Object.fromEntries(new FormData(e.currentTarget));if(!this.scheduleReported){this._message='Cannot edit: TESY has not reported the current schedule.';this.draw();return;}if(data.to<=data.from){this._message='End time must be later than start time';this.draw();return;}
      if(this._busy)return;
      const [hour,minute]=data.from.split(':').map(Number);
      if(minute%30){this._message='Start time must be on the hour or half-hour';this.draw();return;}
      const num=Number(data.day)*48+hour*2+minute/30+1;
      const previous=this._editing?.program_number;
      if(entries.some(x=>String(x.program_number)!==String(previous)&&Number(x.day)===Number(data.day)&&data.from<x.to&&x.from<data.to)){this._message='Interval overlaps an existing weekly program';this.draw();return;}
      await this.call('set_program_interval',{mac:this.mac,native_day:Number(data.day),from:data.from,to:data.to,temp:Number(data.temp),program_number:num,...(previous!=null?{previous_program_number:Number(previous)}:{})});
    };
  }
  async call(service,data){
    const device = this.selectedDevice;
    if(this._busy || !device)return;
    const route = this.editKey;
    if (device.entryId) data.entry_id = device.entryId;
    this._busy=true;
    this._message='Sending change to TESY…';
    this.draw();
    try {
      await this._hass.callService('mytesy',service,data);
      if(this.editKey===route){
        this._message='MyTESY cloud confirmed the schedule change.';
        this._editing=null;
        this._draft=null;
      }
    } catch(e) {
      if(this.editKey===route)this._message=String(e.message||e);
    } finally {
      this._busy=false;
      this.draw();
    }
  }
}
if (!customElements.get('mytesy-schedule-panel-1-2-14')) customElements.define('mytesy-schedule-panel-1-2-14',TesySchedulePanel);
