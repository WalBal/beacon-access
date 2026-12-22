"""Beacon Access: private guest and family links for Home Assistant."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.frontend import async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from . import websocket
from .const import DOMAIN, PANEL_URL, STATIC_URL
from .manager import Manager
from .views import ActionView, GuestPageView, ShortPageView, StateView

FRONTEND = Path(__file__).parent / "frontend"
VERSION = "1.2.1"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    domain_data = hass.data.setdefault(DOMAIN, {})

    mgr = Manager(hass)
    await mgr.async_load()
    domain_data["manager"] = mgr

    if not domain_data.get("registered"):
        html = await hass.async_add_executor_job(
            (FRONTEND / "guest.html").read_text, "utf-8"
        )
        html = html.replace("{{VERSION}}", VERSION)
        hass.http.register_view(GuestPageView(html))
        hass.http.register_view(ShortPageView(html))
        hass.http.register_view(StateView())
        hass.http.register_view(ActionView())
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND), False)]
        )
        websocket.async_register(hass)
        domain_data["registered"] = True

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name="beacon-access-panel",
        frontend_url_path=PANEL_URL,
        module_url=f"{STATIC_URL}/panel.js?v={VERSION}",
        sidebar_title="Beacon Access",
        sidebar_icon="mdi:key-variant",
        require_admin=True,
        config={},
    )

    await mgr.async_check_boosts()
    entry.async_on_unload(
        async_track_time_interval(hass, mgr.async_check_boosts, timedelta(minutes=1))
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    async_remove_panel(hass, PANEL_URL)
    mgr: Manager | None = hass.data.get(DOMAIN, {}).pop("manager", None)
    if mgr:
        await mgr.async_flush()
    return True
