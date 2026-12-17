"""Admin-only websocket commands used by the setup panel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    network,
)
from homeassistant.util import dt as dt_util

from .const import DOMAIN, GUEST_PAGE_URL
from .manager import ActionError, Manager, link_status, suggest_devices

DOMAINS = ("switch", "light", "cover", "button", "input_boolean")


def _mgr(hass: HomeAssistant) -> Manager:
    return hass.data[DOMAIN]["manager"]


def base_url(hass: HomeAssistant, mgr: Manager) -> str:
    override = (mgr.data["settings"].get("base_url") or "").strip().rstrip("/")
    if override:
        return override
    try:
        return network.get_url(hass, allow_internal=False, prefer_cloud=True).rstrip("/")
    except network.NoURLAvailableError:
        pass
    try:
        return network.get_url(hass, prefer_external=True).rstrip("/")
    except network.NoURLAvailableError:
        return ""


def list_entities(hass: HomeAssistant) -> list[dict[str, Any]]:
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    area_reg = ar.async_get(hass)
    out = []
    for state in hass.states.async_all():
        domain = state.entity_id.split(".")[0]
        if domain not in DOMAINS:
            continue
        entry = ent_reg.async_get(state.entity_id)
        platform = entry.platform if entry else ""
        if entry and (entry.entity_category or entry.hidden_by or entry.disabled_by):
            continue
        device_name = area = ""
        if entry and entry.device_id:
            dev = dev_reg.async_get(entry.device_id)
            if dev:
                device_name = dev.name_by_user or dev.name or ""
                if dev.area_id and (a := area_reg.async_get_area(dev.area_id)):
                    area = a.name
        out.append(
            {
                "entity_id": state.entity_id,
                "name": state.attributes.get("friendly_name") or state.entity_id,
                "domain": domain,
                "platform": platform or "",
                "device_name": device_name,
                "area": area,
                "state": state.state,
            }
        )
    out.sort(key=lambda e: (e["domain"], e["name"].lower()))
    return out


def _link_out(hass: HomeAssistant, mgr: Manager, link: dict[str, Any], base: str) -> dict[str, Any]:
    now = dt_util.utcnow()
    from datetime import datetime

    def local(v):
        return dt_util.as_local(datetime.fromisoformat(v)).strftime("%Y-%m-%dT%H:%M") if v else None

    return {
        "id": link["id"],
        "name": link["name"],
        "role": link["role"],
        "status": link_status(link, now),
        "start": local(link.get("starts_at")),
        "end": local(link.get("ends_at")),
        "url": f"{base}{GUEST_PAGE_URL}/{link['token']}" if base else f"{GUEST_PAGE_URL}/{link['token']}",
        "last_used": link.get("last_used"),
    }


def _overview(hass: HomeAssistant) -> dict[str, Any]:
    mgr = _mgr(hass)
    base = base_url(hass, mgr)
    return {
        "devices": mgr.data["devices"],
        "links": [_link_out(hass, mgr, l, base) for l in reversed(mgr.data["links"])],
        "log": list(reversed(mgr.data["log"][-80:])),
        "settings": mgr.data["settings"],
        "base_url": base,
        "time_zone": hass.config.time_zone,
    }


@callback
def async_register(hass: HomeAssistant) -> None:
    for cmd in (
        ws_overview,
        ws_entities,
        ws_suggest,
        ws_save_device,
        ws_delete_device,
        ws_save_link,
        ws_revoke_link,
        ws_delete_link,
        ws_save_settings,
    ):
        websocket_api.async_register_command(hass, cmd)


def _admin(schema: dict):
    """Decorator stack: admin-only async command that returns an overview."""

    def deco(fn):
        @websocket_api.websocket_command(schema)
        @websocket_api.require_admin
        @websocket_api.async_response
        async def handler(hass, connection, msg):
            try:
                result = fn(hass, msg)
            except ActionError as err:
                connection.send_error(msg["id"], "beacon_error", err.message)
                return
            connection.send_result(msg["id"], result)

        return handler

    return deco


@_admin({vol.Required("type"): "beacon_access/overview"})
def ws_overview(hass, msg):
    return _overview(hass)


@_admin({vol.Required("type"): "beacon_access/entities"})
def ws_entities(hass, msg):
    return list_entities(hass)


@_admin({vol.Required("type"): "beacon_access/suggest"})
def ws_suggest(hass, msg):
    return suggest_devices(list_entities(hass))


@_admin({vol.Required("type"): "beacon_access/save_device", vol.Required("device"): dict})
def ws_save_device(hass, msg):
    _mgr(hass).save_device(msg["device"])
    return _overview(hass)


@_admin({vol.Required("type"): "beacon_access/delete_device", vol.Required("device_id"): str})
def ws_delete_device(hass, msg):
    _mgr(hass).delete_device(msg["device_id"])
    return _overview(hass)


@_admin({vol.Required("type"): "beacon_access/save_link", vol.Required("link"): dict})
def ws_save_link(hass, msg):
    link = _mgr(hass).save_link(msg["link"])
    out = _overview(hass)
    out["saved_link_id"] = link["id"]
    return out


@_admin({vol.Required("type"): "beacon_access/revoke_link", vol.Required("link_id"): str})
def ws_revoke_link(hass, msg):
    _mgr(hass).revoke_link(msg["link_id"])
    return _overview(hass)


@_admin({vol.Required("type"): "beacon_access/delete_link", vol.Required("link_id"): str})
def ws_delete_link(hass, msg):
    _mgr(hass).delete_link(msg["link_id"])
    return _overview(hass)


@_admin({vol.Required("type"): "beacon_access/save_settings", vol.Required("settings"): dict})
def ws_save_settings(hass, msg):
    mgr = _mgr(hass)
    s = msg["settings"]
    for key in ("checkin", "checkout"):
        val = str(s.get(key, ""))
        if len(val) == 5 and val[2] == ":" and val[:2].isdigit() and val[3:].isdigit():
            mgr.data["settings"][key] = val
    base = str(s.get("base_url", "")).strip().rstrip("/")
    if base and not base.startswith("https://"):
        raise ActionError("The public address must start with https://")
    mgr.data["settings"]["base_url"] = base
    mgr._save()
    return _overview(hass)
