"""Regression checks for the original cloud communication contract."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_http_error_privacy import API, Request, Response

COMP = Path(__file__).resolve().parents[1] / 'custom_components' / 'mytesy'


class CloudOnly(unittest.IsolatedAsyncioTestCase):
    async def test_schedule_write_uses_only_original_cloud_route(self):
        session = SimpleNamespace(get=Mock(), post=Mock(return_value=Request(Response(data={}))))
        api = API.TesyCloudApi(session, 'test@example.invalid', 'test', '123', 'test-app')
        api._mqtt.publish = Mock()
        device = {'mac': 'AA', 'model': 'cn05uv', 'token': 'test-token'}
        payload = {'day': 6, 'from': '23:30', 'to': '24:00', 'temp': 22, 'program_number': '336'}
        await api.async_send_command(device, 'setProgram', payload)
        api._mqtt.publish.assert_called_once_with(mac='AA', model='cn05uv', token='test-token',
                                                  command='setProgram', payload=payload, request_type='request')
        session.get.assert_not_called()
        session.post.assert_called_once()
        self.assertEqual(session.post.call_args.args[0], f'{API.TESY_API_BASE}/app-log')

    def test_publisher_uses_original_static_tls_websocket_configuration(self):
        client = Mock()
        client.publish.return_value = SimpleNamespace(rc=0)
        def connected():
            client.on_connect(client, None, None, 0)
            client.on_publish(client, None, 1)
        client.loop_start.side_effect = connected
        mqtt = SimpleNamespace(Client=Mock(return_value=client), CallbackAPIVersion=SimpleNamespace(VERSION2=2), MQTTv311=4)
        with patch.dict(API._TesyMqttPublisher.publish.__globals__, {'mqtt': mqtt}):
            API._TesyMqttPublisher('test-app').publish(mac='AA', model='cn05uv', token='test-token',
                                                     command='getStatus', payload={})
        client.connect.assert_called_once_with(API.TESY_MQTT_HOST, API.TESY_MQTT_PORT, keepalive=20)
        client.username_pw_set.assert_called_once_with(API.TESY_MQTT_USERNAME, API.TESY_MQTT_PASSWORD)
        client.tls_set.assert_called_once()
        client.ws_set_options.assert_called_once_with(path='/')
        self.assertEqual(mqtt.Client.call_args.kwargs['transport'], 'websockets')
        self.assertEqual(client.publish.call_args.args[0], 'v1/AA/request/cn05uv/test-token/getStatus')
        self.assertEqual(json.loads(client.publish.call_args.args[1]), {'app_id': 'test-app'})
        client.subscribe.assert_not_called()

    def test_cloud_only_configuration(self):
        manifest = json.loads((COMP/'manifest.json').read_text())
        self.assertEqual(manifest['iot_class'], 'cloud_polling')
        flow = ast.parse((COMP/'config_flow.py').read_text())
        classes = [n for n in flow.body if isinstance(n, ast.ClassDef)]
        self.assertEqual([n.name for n in classes], ['TesyCloudConfigFlow'])
        self.assertFalse(any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == 'async_get_options_flow'
                             for n in ast.walk(flow)))
        self.assertEqual(json.loads((COMP/'strings.json').read_text()), json.loads((COMP/'translations/en.json').read_text()))
