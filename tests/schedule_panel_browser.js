// Open the HTML fixture from a local HTTP server rooted at the checkout.
(async () => {
  const result = document.getElementById('result');
  const manifest = await (await fetch('../custom_components/mytesy/manifest.json')).json();
  const tag = 'mytesy-schedule-panel-' + manifest.version.replaceAll('.', '-');
  const passed = [];
  function check(condition, message) {
    if (!condition) throw new Error(message);
  }
  const entity = (mac, name) => ({entity_id: 'sensor.editor_' + mac.toLowerCase(), state: 'Open', attributes: {
    mytesy_schedule_editor: true, editor_url: '/mytesy-schedules?mac=' + mac, device_name: name,
    program_data_available: true, program_editable: true, program_intervals: []
  }});
  const calls = [];
  const ha = {states: {a: entity('AA', 'Heater A'), b: entity('BB', 'Heater B')},
    callService: async (domain, service, data) => calls.push({domain, service, data})};
  const visit = mac => history.pushState({}, '', '/mytesy-schedules' + (mac ? '?mac='+mac : ''));
  visit('AA');
  const panel = document.createElement(tag);
  document.body.append(panel);
  panel.hass = ha;
  const el = selector => panel.shadowRoot.querySelector(selector);
  const form = () => el('form');
  const set = fields => {
    for (const [name, value] of Object.entries(fields)) form().elements[name].value = String(value);
  };
  const time = minutes => [Math.floor(minutes / 60), minutes % 60].map(n => String(n).padStart(2, '0')).join(':');

  check(Number(form().elements.day.value) === (new Date().getDay()+6)%7, 'New interval did not start on the local weekday');
  check(form().elements.from.value === '00:00' && form().elements.to.value === '23:59' && form().elements.temp.value === '10', 'New interval defaults diverged from MyTESY');
  for (let day=0; day<7; day++) {
    for (let start=0; start<1440; start+=30) {
      set({day, from: time(start), to: time(start+30)});
      form().requestSubmit();
      await Promise.resolve();
      const expected = day * 48 + start / 30 + 1;
      const call = calls.at(-1);
      check(calls.length === expected && call.domain === 'mytesy' && call.service === 'set_program_interval'
        && call.data.program_number === expected && call.data.mac === 'AA' && call.data.to === time(start+30)
        && call.data.native_day === day && !('day' in call.data) && call.data.from === time(start) && !('previous_program_number' in call.data),
        'Incorrect form payload for slot ' + expected);
    }
  }
  passed.push('336 create payloads including Sunday 23:30–24:00');
  calls.length = 0;
  ha.states.a.attributes.program_intervals = [
    {day: 0, from: '08:00', to: '10:00', temp: 22, program_number: '17'},
    {day: 0, from: '11:00', to: '12:00', temp: 20, program_number: '23'},
  ];
  panel.hass = ha;
  el('.edit[data-id="17"]').click();
  for (const [to, temp] of [['09:17',22], ['10:00',5], ['10:00',31], ['10:00',20.5]]) {
    set({to, temp});
    check(!form().checkValidity(), 'Invalid form accepted ' + to + '/' + temp);
    form().requestSubmit();
  }
  set({to: '11:30', temp: 23});
  form().requestSubmit();
  check(!calls.length && panel.shadowRoot.textContent.includes('Interval overlaps'), 'Conflicting edit accepted');
  set({to: '11:00', temp: 23});
  form().requestSubmit();
  await Promise.resolve();
  check(calls.length === 1 && calls[0].data.previous_program_number === 17
    && calls[0].data.program_number === 17 && calls[0].data.temp === 23, 'Adjacent edit lost original slot');
  passed.push('temperature, end times, overlaps and adjacent edits');

  calls.length = 0;
  el('.edit[data-id="17"]').click();
  visit('BB');
  form().requestSubmit();
  check(!calls.length && el('button[type="submit"]').textContent === 'Add interval', 'Draft crossed heaters');
  visit('');
  panel.hass = ha;
  const cards = () => [...panel.shadowRoot.querySelectorAll('a.heater-card')];
  const card = mac => cards().find(node => new URL(node.href).searchParams.get('mac') === mac);
  check(cards().length === 2 && card('AA').querySelector('.room-name').textContent === 'Heater A'
    && card('BB').querySelector('.room-name').textContent === 'Heater B', 'Missing sidebar device link');
  check(el('.model').textContent === 'TESY convector', 'Unreported model was invented');
  check(getComputedStyle(el('.address')).display === 'none', 'MAC visible by default');
  el('#show-addresses').click();
  check(getComputedStyle(el('.address')).display !== 'none', 'MAC disclosure failed');

  ha.states.a.attributes.device_name = 'living';
  ha.states.a.attributes.device_model = 'Convector CN06AS';
  ha.states.b.attributes.device_name = 'dormitor';
  ha.states.c = entity('CC', 'Study <img src=x>');
  ha.states.invalid = entity('DD', 'Should not appear');
  ha.states.invalid.attributes.editor_url = 'https://other.invalid/mytesy-schedules?mac=DD';
  panel.hass = ha;
  check(cards().length === 3 && !card('DD'), 'External editor link accepted');
  check(card('AA').classList.contains('living') && card('BB').classList.contains('bedroom') && card('CC').classList.contains('neutral'), 'Incorrect room emblems');
  check(card('CC').querySelector('.room-name').textContent === 'Study <img src=x>' && !el('img'), 'Device name interpreted as markup');
  check(card('AA').querySelector('.model').textContent === 'TESY CN06AS convector', 'Missing reported model');
  check(el('#show-addresses').checked, 'Refresh reset disclosure choice');
  ha.entities = {[ha.states.c.entity_id]: {device_id: 'office', area_id: 'sleep'}};
  ha.devices = {office: {name_by_user: 'Spare heater'}};
  ha.areas = {sleep: {name: 'Bedroom'}};
  panel.hass = ha;
  check(card('CC').classList.contains('bedroom') && card('CC').querySelector('.room-name').textContent === 'Spare heater', 'Device registry name or area lost');
  panel.style.width = '320px';
  check(getComputedStyle(el('.cards')).gridTemplateColumns.split(' ').length === 1 && el('main').scrollWidth <= 320, 'Mobile cards overflowed');
  panel.style.width = '1000px';
  check(getComputedStyle(el('.cards')).gridTemplateColumns.split(' ').length === 2, 'Desktop cards did not form two columns');
  panel.style.width = '';
  card('BB').click();
  check(location.search === '?mac=BB' && form(), 'Card did not open real editor');
  el('a[data-panel-link]').click();
  check(!location.search && card('BB') === panel.shadowRoot.activeElement, 'All heaters link lost selection or focus');
  card('CC').click();
  check(el('.side h2').textContent === 'Spare heater', 'Device name changed in the editor');
  const back = new Promise(resolve => window.addEventListener('popstate', resolve, {once: true}));
  history.back();
  await back;
  check(!location.search && card('CC') === panel.shadowRoot.activeElement, 'Browser Back failed to return focus to heater');
  visit('UNKNOWN');
  panel.hass = ha;
  check(panel.shadowRoot.textContent.includes('Device not found') && el('button[type="submit"]').disabled, 'Unknown MAC is editable');
  el('a[data-panel-link]').click();
  check(!location.search && cards().length === 3, 'Unknown deep link could not return to the picker');
  passed.push('responsive device cards, optional MACs, model/area fallbacks, navigation and draft isolation');

  ha.states.b.attributes.editor_url += '&entry_id=account1';
  ha.states.b2 = entity('BB', 'Other account');
  ha.states.b2.entity_id = 'sensor.editor_bb_2';
  ha.states.b2.attributes.editor_url += '&entry_id=account2';
  visit('BB');
  panel.hass = ha;
  check(cards().length === 2 && !form(), 'Ambiguous old link silently selected one account');
  const scoped = cards().find(link => new URL(link.href).searchParams.get('entry_id') === 'account2');
  scoped.click();
  set({day: 0, from: '08:00', to: '09:00', temp: 21});
  form().requestSubmit();
  await Promise.resolve();
  check(calls.length === 1 && calls[0].data.entry_id === 'account2' && calls[0].data.mac === 'BB', 'Card wrote to the wrong Home Assistant config entry');
  calls.length = 0;
  delete ha.states.b2;
  passed.push('duplicate MAC disambiguation and account-scoped actions');

  visit('AA');
  ha.states.a.attributes.program_intervals = [{day: 6, from: '23:30', to: '24:00', temp: 22, program_number: '336'}];
  panel.hass = ha;
  const originalConfirm = window.confirm;
  try {
    window.confirm = () => true;
    el('.delete').click();
    await Promise.resolve();
  } finally {
    window.confirm = originalConfirm;
  }
  check(calls.length === 1 && calls[0].service === 'delete_program_interval'
    && calls[0].data.program_number === 336 && calls[0].data.mac === 'AA', 'Wrong delete action');
  ha.states.a.attributes.program_editable = false;
  panel.hass = ha;
  check(el('.delete').disabled && el('button[type="submit"]').disabled, 'Unreported schedule was writable');
  passed.push('single-slot deletion and disabled writes');
  panel.remove();
  result.dataset.status = 'passed';
  result.textContent = passed.join('\n');
})().catch(error => {
  const result = document.getElementById('result');
  result.dataset.status = 'failed';
  result.textContent = String(error.stack || error);
});
