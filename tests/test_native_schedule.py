"""Executable schedule regressions, without Home Assistant or physical writes."""
import ast
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import runpy
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from test_power_state_regression import module as status

COMP = Path(__file__).resolve().parents[1] / 'custom_components' / 'mytesy'

class HomeAssistantError(Exception):
    pass


def load_schedule():
    tree = ast.parse((COMP / 'schedule.py').read_text())
    tree.body = [n for n in tree.body if not isinstance(n, ast.ImportFrom) or (n.module == '__future__' or n.module == 'datetime')]
    ns = {'__name__': 'schedule_test', 'HomeAssistantError': HomeAssistantError, 'DOMAIN': 'mytesy',
          'supports_convector': runpy.run_path(str(COMP/'device_families.py'))['supports_convector'],
          'is_state_fresh': status.is_state_fresh, 'cloud_connected': status.cloud_connected}
    exec(compile(tree, str(COMP/'schedule.py'), 'exec'), ns)
    return ns, SimpleNamespace(**ns)

NS, S = load_schedule()


def item(day=0, start='08:00', end='10:00', temp=22):
    return S.interval(day, start, end, temp)


class Contract(unittest.TestCase):
    def test_all_336_slots_unique(self):
        slots = [S.program_number(d, f'{h:02d}:{m:02d}') for d in range(7) for h in range(24) for m in (0,30)]
        self.assertEqual(slots, list(range(1,337)))
        self.assertEqual(item()['program_number'], '17')
        self.assertEqual(item(6, '23:30', '24:00')['program_number'], '336')

    def test_invalid_times_and_temperature(self):
        for args in [(7,'08:00','10:00',22), (0,'08:15','10:00',22), (0,'24:00','24:00',22),
                     (0,'23:30','01:00',22), (0,'08:00','08:00',22), (0,'08:00','10:00',float('nan')),
                     (0,'08:00','10:00',36), (0,'08:00','24:01',22), (True,'08:00','10:00',22)]:
            with self.subTest(args=args), self.assertRaises((ValueError,TypeError)):
                S.interval(*args)
        self.assertEqual(item(6,'23:30','23:59')['to'],'23:59')

    def test_overlap_containment_and_adjacent(self):
        existing = [item()]
        for start,end in [('07:00','08:30'),('08:00','10:00'),('08:30','09:00'),('09:30','11:00'),('07:00','11:00')]:
            with self.subTest(start=start,end=end), self.assertRaises(ValueError):
                S.validate_overlap(item(0,start,end), existing)
        S.validate_overlap(item(0,'10:00','11:00'), existing)
        S.validate_overlap(item(0,'07:00','08:00'), existing)
        S.validate_overlap(item(1,'08:00','10:00'), existing)
        S.validate_overlap(item(0,'08:00','11:00'), existing, previous='17')

    def test_missing_and_malformed_schedule_is_not_empty(self):
        for raw in (None, '', [None], [{'day':1}], {'17':dict(item(),program_number='1')},
                    [item(),item()], [dict(item(),day=1)], {'program': [], 'unexpected': 1}):
            with self.subTest(raw=raw), self.assertRaises((ValueError,TypeError)):
                S.checked_items(raw)
        self.assertEqual(S.checked_items({}),[])
        self.assertEqual(S.checked_items({'program':[]}),[])
        self.assertEqual(S.checked_items({'17':{k:v for k,v in item().items() if k!='program_number'}}),[item()])

    def test_timezone_and_midnight_conversion(self):
        tz=ZoneInfo('Europe/Bucharest')
        start=datetime(2026,12,6,21,30,tzinfo=timezone.utc)  # Sunday 23:30 local
        end=datetime(2026,12,6,22,0,tzinfo=timezone.utc)
        self.assertEqual(S.calendar_interval(start,end,22,tz), item(6,'23:30','24:00'))
        with self.assertRaises(ValueError):
            S.calendar_interval(start,datetime(2026,12,6,23,0,tzinfo=timezone.utc),22,tz)

    def test_native_end_choices_and_temperature_limits(self):
        for end in ('00:30', '12:00', '23:30', '23:59', '24:00'):
            for temp in (10, 22, 30):
                with self.subTest(end=end, temp=temp):
                    self.assertEqual(item(0, '00:00', end, temp)['temp'], temp)
        for end, temp in [('10:17', 22), ('23:58', 22), ('10:00', 9),
                          ('10:00', 31), ('10:00', 22.5), ('10:00', True)]:
            with self.subTest(end=end, temp=temp), self.assertRaises(ValueError):
                item(0, '00:00', end, temp)

    def test_service_numbers_are_never_silently_truncated(self):
        for value in (True, False, 6.5, '17.5', float('nan'), float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                S.schedule_integer(value)
        for value in (17, 17.0, '17'):
            self.assertEqual(S.schedule_integer(value), 17)

    def test_full_reported_week_accepts_all_native_ids(self):
        rows = {}
        for day in range(7):
            for start in range(0, 1440, 30):
                first = f'{start // 60:02d}:{start % 60:02d}'
                last = f'{(start + 30) // 60:02d}:{(start + 30) % 60:02d}'
                row = item(day, first, last)
                rows[row.pop('program_number')] = row
        self.assertEqual([x['program_number'] for x in S.checked_items(rows)],
                         [str(n) for n in range(1, 337)])


class Writes(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.commands=[]
        self.rows={'AA':{'device':{'mac':'AA','model':'cn05uv'},'state':{'program':[item()]}}}
        self.coordinator=SimpleNamespace(data=self.rows,last_update_success=True,async_refresh=AsyncMock(),
                                         hass=SimpleNamespace(data={'mytesy': {}}))
        self.apply=True
        self.fail_set=False
        async def send(device, command, payload):
            self.commands.append((command,payload.copy()))
            if self.fail_set and command=='setProgram':
                raise RuntimeError('unconfirmed write')
            if self.apply:
                rows=self.rows['AA']['state']['program']
                if command=='deleteProgram':
                    rows[:]=[r for r in rows if r['program_number']!=payload['program_number']]
                else:
                    rows.append(payload.copy())
        self.coordinator.api=SimpleNamespace(async_send_command=send)
        self.sleep=AsyncMock()
        self.patcher=patch.object(S.asyncio,'sleep',self.sleep)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    async def test_move_deletes_then_waits_then_creates_new_slot(self):
        new=item(6,'23:30','24:00')
        await S.async_write_interval(self.coordinator,'AA',new,previous=17)
        self.assertEqual(self.commands,[('deleteProgram',{'program_number':'17'}),('setProgram',new)])
        self.assertEqual(self.rows['AA']['state']['program'],[new])
        self.sleep.assert_awaited()

    async def test_same_slot_edit_still_deletes_old(self):
        new=item(temp=23)
        await S.async_write_interval(self.coordinator,'AA',new,previous=17)
        self.assertEqual(self.commands,[('deleteProgram',{'program_number':'17'}),('setProgram',new)])

    async def test_noop_does_not_send(self):
        await S.async_write_interval(self.coordinator,'AA',item(),previous=17)
        self.assertEqual(self.commands,[])

    async def test_failed_delete_never_creates_replacement(self):
        self.apply=False
        with self.assertRaisesRegex(HomeAssistantError,'Deletion was not confirmed'):
            await S.async_write_interval(self.coordinator,'AA',item(1),previous=17)
        self.assertEqual(self.commands,[('deleteProgram',{'program_number':'17'})])

    async def test_replacement_failure_is_explicit(self):
        self.fail_set=True
        with self.assertRaisesRegex(HomeAssistantError,'Original interval was deleted'):
            await S.async_write_interval(self.coordinator,'AA',item(1),previous=17)
        self.assertEqual(len(self.commands),2)

    async def test_overlap_and_wrong_supplied_number_block_writes(self):
        with self.assertRaises(HomeAssistantError):
            await S.async_write_interval(self.coordinator,'AA',item(0,'09:00','11:00'))
        with self.assertRaisesRegex(HomeAssistantError,'must match'):
            await S.async_write_interval(self.coordinator,'AA',item(1),supplied_number=1)
        self.assertEqual(self.commands,[])

    async def test_missing_schedule_and_water_heater_block_writes(self):
        self.rows['AA']['state']['program']=None
        with self.assertRaises(HomeAssistantError):
            await S.async_write_interval(self.coordinator,'AA',item(1))
        self.rows['AA']['state']['program']=[]
        self.rows['AA']['device']['model']='B15'
        with self.assertRaisesRegex(HomeAssistantError,'read-only'):
            await S.async_write_interval(self.coordinator,'AA',item(1))
        self.assertEqual(self.commands,[])

    async def test_last_slot_create_then_delete(self):
        new=item(6,'23:30','24:00')
        await S.async_write_interval(self.coordinator,'AA',new)
        await S.async_remove_interval(self.coordinator,'AA',336)
        self.assertEqual(self.commands,[('setProgram',new),('deleteProgram',{'program_number':'336'})])

    async def test_unconfirmed_write_never_replayed(self):
        self.apply=False
        with self.assertRaisesRegex(HomeAssistantError,'not confirmed'):
            await S.async_write_interval(self.coordinator,'AA',item(1))
        self.assertEqual(len(self.commands),1)

    async def test_confirmed_online_first_use_and_retry(self):
        state = self.rows['AA']['state']
        state['program'] = None
        self.rows['AA']['device']['hasInternet'] = True
        async def send(device, command, payload):
            self.commands.append((command, payload))
            state['program'] = [payload]
        self.coordinator.api.async_send_command = send
        await S.async_write_interval(self.coordinator, 'AA', item())
        await S.async_write_interval(self.coordinator, 'AA', item())
        self.assertEqual(self.commands, [('setProgram', item())])

    async def test_null_does_not_make_an_unknown_or_stale_heater_editable(self):
        row = self.rows['AA']
        row['state']['program'] = None
        with self.assertRaises(HomeAssistantError):
            await S.async_write_interval(self.coordinator, 'AA', item())
        row['device']['hasInternet'] = True
        del row['state']['program']
        with self.assertRaises(HomeAssistantError):
            await S.async_write_interval(self.coordinator, 'AA', item())
        row['state'].update(program=None, heating='on', updated_at='2024-01-01 01:00:00')
        with self.assertRaises(HomeAssistantError):
            await S.async_write_interval(self.coordinator, 'AA', item())
        self.assertEqual(self.commands, [])

    async def test_last_slot_can_require_two_consecutive_online_null_reads(self):
        state = self.rows['AA']['state']
        self.rows['AA']['device']['hasInternet'] = True
        responses = iter(([item()], None, [item()], None, None))
        async def refresh():
            state['program'] = next(responses)
        self.coordinator.async_refresh.side_effect = refresh
        await S.async_remove_interval(self.coordinator, 'AA', 17)
        self.assertEqual(self.coordinator.async_refresh.await_count, 5)
        self.assertEqual(self.commands, [('deleteProgram', {'program_number': '17'})])

    async def test_null_cannot_confirm_a_deletion_from_a_multi_interval_schedule(self):
        state = self.rows['AA']['state']
        state['program'] = [item(), item(1)]
        self.rows['AA']['device']['hasInternet'] = True
        async def refresh():
            if self.commands:
                state['program'] = None
        self.coordinator.async_refresh.side_effect = refresh
        with self.assertRaisesRegex(HomeAssistantError, 'Deletion was not confirmed'):
            await S.async_write_interval(self.coordinator, 'AA', item(temp=23), previous=17)
        self.assertEqual(self.commands, [('deleteProgram', {'program_number': '17'})])

    async def test_concurrent_accounts_share_one_physical_write(self):
        remote = []
        sending, finish, second_started = asyncio.Event(), asyncio.Event(), asyncio.Event()
        def account(mac):
            state = {'program': []}
            async def refresh():
                state['program'] = remote.copy()
            async def send(device, command, payload):
                self.commands.append((command, payload))
                sending.set()
                await finish.wait()
                remote.append(payload)
            return SimpleNamespace(
                hass=self.coordinator.hass, data={mac:{'device':{'model':'cn05uv','mac':mac},'state':state}},
                async_refresh=AsyncMock(side_effect=refresh), api=SimpleNamespace(async_send_command=send),
            )
        a = account('AA:BB')
        b = account('aa-bb')
        async def edit_other_account():
            second_started.set()
            await S.async_write_interval(b, 'aa-bb', item(0, '09:00', '11:00'))
        first = asyncio.create_task(S.async_write_interval(a, 'AA:BB', item()))
        await sending.wait()
        second = asyncio.create_task(edit_other_account())
        await second_started.wait()
        try:
            b.async_refresh.assert_not_called()
        finally:
            finish.set()
            results = await asyncio.gather(first, second, return_exceptions=True)
        self.assertIsNone(results[0])
        self.assertIsInstance(results[1], HomeAssistantError)
        self.assertEqual(self.commands, [('setProgram', item())])

    async def test_mismatched_device_identity_blocks_all_commands(self):
        self.rows['AA']['device']['mac'] = 'BB'
        with self.assertRaisesRegex(HomeAssistantError, 'matching device MAC'):
            await S.async_remove_interval(self.coordinator, 'AA', 17)
        with self.assertRaisesRegex(HomeAssistantError, 'matching device MAC'):
            await S.async_write_interval(self.coordinator, 'AA', item(temp=23), previous=17)
        self.assertEqual(self.commands, [])

    async def test_invalid_new_values_and_fractional_ids_never_publish(self):
        for changes in ({'temp': 5}, {'temp': 35}, {'temp': 22.5}, {'to': '10:17'}, {'day': True}):
            with self.subTest(changes=changes), self.assertRaises(HomeAssistantError):
                await S.async_write_interval(self.coordinator, 'AA', {**item(), **changes}, previous=17)
        for bad_id in (17.9, True):
            with self.subTest(bad_id=bad_id), self.assertRaises(HomeAssistantError):
                await S.async_remove_interval(self.coordinator, 'AA', bad_id)
        self.assertEqual(self.commands, [])

    async def test_legacy_value_remains_readable_and_replaceable(self):
        old = {**item(), 'to': '10:17', 'temp': 31.5}
        self.rows['AA']['state']['program'] = [old]
        self.assertEqual(S.checked_items([old]), [old])
        with self.assertRaisesRegex(HomeAssistantError, 'overlaps'):
            await S.async_write_interval(self.coordinator, 'AA', item(0, '10:00', '11:00'))
        self.assertEqual(self.commands, [])
        await S.async_write_interval(self.coordinator, 'AA', item(), previous=17)
        self.assertEqual(self.commands, [('deleteProgram', {'program_number': '17'}), ('setProgram', item())])

    async def test_fractional_cloud_readback_does_not_confirm_a_whole_degree(self):
        self.apply = False
        candidate = item(1)
        async def change_state():
            if self.commands:
                self.rows['AA']['state']['program'] = [{**candidate, 'temp': 22.4}]
        self.coordinator.async_refresh.side_effect = change_state
        with self.assertRaisesRegex(HomeAssistantError, 'not confirmed'):
            await S.async_write_interval(self.coordinator, 'AA', candidate)
        self.assertEqual(self.commands, [('setProgram', candidate)])

    async def test_new_overlap_after_delete_blocks_replacement(self):
        new = item(1, '08:00', '10:00')
        conflict = item(1, '09:30', '10:30')
        async def change_state():
            if self.commands:
                self.rows['AA']['state']['program'] = [conflict]
        self.coordinator.async_refresh.side_effect = change_state
        with self.assertRaisesRegex(HomeAssistantError, 'replacement blocked'):
            await S.async_write_interval(self.coordinator, 'AA', new, previous=17)
        self.assertEqual(self.commands, [('deleteProgram', {'program_number': '17'})])

    async def test_concurrent_overlapping_writes_serialize(self):
        a=item(1,'08:00','10:00')
        b=item(1,'09:00','11:00')
        results=await asyncio.gather(S.async_write_interval(self.coordinator,'AA',a), S.async_write_interval(self.coordinator,'AA',b),return_exceptions=True)
        self.assertEqual(sum(isinstance(x,HomeAssistantError) for x in results),1)
        self.assertEqual(len(self.commands),1)
