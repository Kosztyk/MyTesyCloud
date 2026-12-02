"""Exercise schedule panel setup with staggered frontend and config entry startup."""

import ast
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock


COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "mytesy"


class EditorStartupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        path = COMPONENT / "schedule_frontend.py"
        source = ast.parse(path.read_text())
        # Supply HA's I/O boundaries while running the production lifecycle functions.
        source.body = [node for node in source.body if not (
            isinstance(node, ast.ImportFrom)
            and (node.level or (node.module or "").startswith("homeassistant"))
        )]
        self.storage = Mock()
        self.storage.async_load = AsyncMock(side_effect=self.load_preference)
        self.storage.async_save = AsyncMock()
        self.frontend = Mock()
        self.frontend.async_panel_exists.return_value = False
        self.hass = SimpleNamespace(
            data={}, config=SimpleNamespace(components=set()), bus=Mock(),
            http=SimpleNamespace(async_register_static_paths=AsyncMock(side_effect=self.register_paths)),
        )
        self.api = {
            "__file__": str(path), "DOMAIN": "mytesy", "frontend": self.frontend,
            "EVENT_COMPONENT_LOADED": "component_loaded", "callback": lambda fn: fn,
            "StaticPathConfig": lambda *args: args, "Store": Mock(return_value=self.storage),
        }
        exec(compile(source, str(path), "exec"), self.api)

    async def load_preference(self):
        await asyncio.sleep(0)
        return {"visible": False}

    async def register_paths(self, paths):
        await asyncio.sleep(0)
        self.assertEqual(len(paths), 2)

    async def test_concurrent_entries_register_routes_once_and_keep_visibility(self):
        self.assertIn("frontend", json.loads((COMPONENT / "manifest.json").read_text())["after_dependencies"])
        self.hass.config.components.add("frontend")
        setup = self.api["async_setup_editor"]
        await asyncio.gather(setup(self.hass), setup(self.hass))
        self.storage.async_load.assert_awaited_once()
        self.hass.http.async_register_static_paths.assert_awaited_once()
        self.frontend.async_register_built_in_panel.assert_called_once()
        self.assertFalse(self.frontend.async_register_built_in_panel.call_args.kwargs["show_in_sidebar"])
        await self.api["async_unload_editor"](self.hass)
        await setup(self.hass)
        self.hass.http.async_register_static_paths.assert_awaited_once()
        self.assertEqual(self.frontend.async_register_built_in_panel.call_count, 2)

    async def test_late_frontend_registers_once_unloaded_entry_stays_unloaded(self):
        setup = self.api["async_setup_editor"]
        await asyncio.gather(setup(self.hass), setup(self.hass))
        self.hass.bus.async_listen.assert_called_once()
        _, old_handler, matches = self.hass.bus.async_listen.call_args.args
        self.assertFalse(matches({"component": "climate"}))
        self.assertTrue(matches({"component": "frontend"}))
        self.hass.http.async_register_static_paths.assert_not_awaited()
        await self.api["async_unload_editor"](self.hass)
        self.hass.bus.async_listen.return_value.assert_called_once()
        await old_handler(None)
        self.hass.http.async_register_static_paths.assert_not_awaited()

        await setup(self.hass)
        self.hass.config.components.add("frontend")
        _, active_handler, _ = self.hass.bus.async_listen.call_args.args
        await asyncio.gather(active_handler(None), setup(self.hass))
        self.hass.http.async_register_static_paths.assert_awaited_once()
        self.frontend.async_register_built_in_panel.assert_called_once()
