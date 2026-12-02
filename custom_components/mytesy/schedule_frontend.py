"""TESY schedules frontend and persistent, user-controlled sidebar visibility."""
import asyncio
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import EVENT_COMPONENT_LOADED
from homeassistant.core import callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN

PANEL_PATH = "mytesy-schedules"
PANEL_NAME = "mytesy-schedule-panel-1-2-14"
EDITOR_ASSET = "/mytesy/schedule-editor-1.2.14.js"
ENTITY_ASSET = "/mytesy/schedule-entity-1.2.14.js"

def _editor_state(hass):
    state = hass.data.setdefault(DOMAIN, {}).setdefault("_editor", {})
    if "lock" not in state:
        state["lock"] = asyncio.Lock()
    return state


async def async_sidebar_state(hass):
    state = _editor_state(hass)
    async with state["lock"]:
        if "visible" not in state:
            saved = await Store(hass, 1, "mytesy_schedule_sidebar_visibility").async_load()
            if saved is None:
                saved = await Store(hass, 1, "tesy_schedule_sidebar_visibility").async_load()
            state["visible"] = bool(saved.get("visible", True)) if isinstance(saved, dict) else True
    return state


def _register_panel(hass, state):
    if frontend.async_panel_exists(hass, PANEL_PATH):
        if not state.get("panel_owned"):
            return
        frontend.async_remove_panel(hass, PANEL_PATH)
    frontend.async_register_built_in_panel(
        hass, component_name="custom", frontend_url_path=PANEL_PATH,
        sidebar_title="TESY schedules", sidebar_icon="mdi:calendar-edit",
        config={"_panel_custom": {"name": PANEL_NAME,
            "module_url": EDITOR_ASSET, "embed_iframe": False,
            "trust_external": False, "handle_safe_area": False}},
        require_admin=True, show_in_sidebar=state["visible"])
    state["panel_owned"] = True

def _wait_for_frontend(hass, state):
    if "cancel_frontend_listener" in state:
        return

    @callback
    def is_frontend(data):
        return data.get("component") == "frontend"

    async def on_frontend_loaded(event):
        async with state["lock"]:
            if state.get("cancel_frontend_listener") is cancel:
                state.pop("cancel_frontend_listener")()
                await _async_register_editor(hass, state)

    cancel = hass.bus.async_listen(EVENT_COMPONENT_LOADED, on_frontend_loaded, is_frontend)
    state["cancel_frontend_listener"] = cancel


async def async_setup_editor(hass):
    state = await async_sidebar_state(hass)
    async with state["lock"]:
        if "frontend" not in hass.config.components:
            _wait_for_frontend(hass, state)
            return
        if cancel := state.pop("cancel_frontend_listener", None):
            cancel()
        await _async_register_editor(hass, state)


async def _async_register_editor(hass, state):
    # The caller holds the shared editor lock across static path registration.
    if state.get("ready"):
        return
    base = Path(__file__).parent / "www"
    if not state.get("static_paths_registered"):
        await hass.http.async_register_static_paths([
            StaticPathConfig(EDITOR_ASSET, str(base / "schedule-editor.js"), False),
            StaticPathConfig(ENTITY_ASSET, str(base / "schedule-entity.js"), False),
        ])
        state["static_paths_registered"] = True
    frontend.add_extra_js_url(hass, ENTITY_ASSET)
    _register_panel(hass, state)
    state["ready"] = True

async def async_set_sidebar_visible(hass, visible):
    """Change Home Assistant sidebar presence only, never the heater program."""
    state = await async_sidebar_state(hass)
    visible = bool(visible)
    async with state["lock"]:
        if state["visible"] == visible:
            return
        await Store(hass, 1, "mytesy_schedule_sidebar_visibility").async_save({"visible": visible})
        state["visible"] = visible
        if state.get("ready") and state.get("panel_owned"):
            _register_panel(hass, state)
        for entity in list(state.get("switch_entities", [])):
            if entity.hass is not None:
                entity.async_write_ha_state()


async def async_unload_editor(hass):
    state = _editor_state(hass)
    async with state["lock"]:
        if cancel := state.pop("cancel_frontend_listener", None):
            cancel()
        if not state.get("ready"):
            return
        if state.pop("panel_owned", False):
            frontend.async_remove_panel(hass, PANEL_PATH)
        frontend.remove_extra_js_url(hass, ENTITY_ASSET)
        state["ready"] = False
