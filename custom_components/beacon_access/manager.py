"""Core logic: devices, links, actions, boosts, activity log."""

from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    BAD_TOKEN_LIMIT,
    BAD_TOKEN_WINDOW,
    DEFAULT_BOOST_MINUTES,
    DEFAULT_CHECKIN,
    DEFAULT_CHECKOUT,
    EVENT_ACTION,
    GATE_COOLDOWN_SECONDS,
    KINDS,
    MAX_LOG,
    ROLES,
    STORAGE_KEY,
    STORAGE_VERSION,
    TOKEN_ALPHABET,
    TOKEN_LENGTH,
)

_LOGGER = logging.getLogger(__name__)

UTC = timezone.utc
BAD_STATES = ("unavailable", "unknown", None)


class ActionError(Exception):
    """An action could not be done; message is safe to show to a guest."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


def parse_local(s: str) -> datetime:
    """Parse a local 'YYYY-MM-DDTHH:MM' string in the HA timezone to UTC."""
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_util.get_default_time_zone())
    return dt.astimezone(UTC)


def link_status(link: dict[str, Any], now: datetime) -> str:
    """Return active / upcoming / ended / revoked."""
    if link.get("revoked"):
        return "revoked"
    start = link.get("starts_at")
    end = link.get("ends_at")
    if start and now < datetime.fromisoformat(start):
        return "upcoming"
    if end and now >= datetime.fromisoformat(end):
        return "ended"
    return "active"


def suggest_devices(entities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Guess a sensible device list from entity names (admin reviews it)."""

    def text(e: dict[str, Any]) -> str:
        return f"{e['name']} {e['entity_id']} {e.get('device_name', '')}".lower()

    def pick(pred) -> list[dict[str, Any]]:
        return [e for e in entities if pred(e)]

    out: list[dict[str, Any]] = []

    def add(name, kind, icon, ents, roles, **extra) -> None:
        if ents:
            out.append(
                {
                    "name": name,
                    "kind": kind,
                    "icon": icon,
                    "entity_ids": [e["entity_id"] for e in ents],
                    "roles": roles,
                    **extra,
                }
            )

    both = ["family", "guest"]
    fam = ["family"]

    gates = pick(
        lambda e: e["domain"] == "cover"
        and ("gate" in text(e) or "security" in text(e) or "centsys" in e.get("platform", ""))
    )
    if not gates:
        covers = pick(lambda e: e["domain"] == "cover")
        gates = covers if len(covers) == 1 else []
    add("Driveway gate", "gate", "gate", gates[:1], both)

    add(
        "Pedestrian gate",
        "button",
        "gate",
        pick(lambda e: e["domain"] == "button" and "pedestrian" in text(e))[:1],
        both,
        press_label="Open",
    )

    light_like = ("light", "switch", "input_boolean")
    for word, label, icon in (
        ("deck", "Deck lights", "light"),
        ("driveway", "Driveway lights", "driveway"),
        ("garden", "Garden lights", "garden"),
    ):
        matches = pick(
            lambda e, w=word: e["domain"] in light_like
            and w in text(e)
            and "geyser" not in text(e)
            and "camera" not in text(e)
        )
        # Smart lights often come with extra switches (timers, settings);
        # when a real light matches, use only the light(s).
        lights = [e for e in matches if e["domain"] == "light"]
        add(label, "toggle", icon, lights or matches, both)

    geysers = pick(
        lambda e: e["domain"] in ("switch", "input_boolean")
        and "geyser" in text(e)
        and not any(b in text(e) for b in ("countdown", "child", "lock", "schedule"))
    )
    for i, g in enumerate(geysers, 1):
        add(g.get("device_name") or f"Geyser {i}", "toggle", "geyser", [g], both)

    cams = pick(
        lambda e: e["domain"] in ("switch", "input_boolean")
        and "homekit" not in e.get("platform", "")
        and (
            ("camera" in text(e))
            or ("eufy" in e.get("platform", "") and "enable" in text(e))
        )
        and "geyser" not in text(e)
    )
    add("Cameras", "toggle", "camera", cams, fam)
    return out


class Manager:
    """Owns all persisted data and performs actions."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.data: dict[str, Any] = {
            "devices": [],
            "links": [],
            "log": [],
            "boosts": {},
            "settings": {
                "base_url": "",
                "checkin": DEFAULT_CHECKIN,
                "checkout": DEFAULT_CHECKOUT,
            },
        }
        self._bad: dict[str, deque[float]] = defaultdict(deque)
        self._last_gate: dict[str, float] = {}

    # ---- persistence -------------------------------------------------
    async def async_load(self) -> None:
        stored = await self._store.async_load()
        if stored:
            for key in self.data:
                if key in stored:
                    if isinstance(self.data[key], dict):
                        self.data[key].update(stored[key])
                    else:
                        self.data[key] = stored[key]

    def _save(self) -> None:
        self._store.async_delay_save(lambda: self.data, 0.5)

    async def async_flush(self) -> None:
        await self._store.async_save(self.data)

    # ---- devices -----------------------------------------------------
    def get_device(self, device_id: str) -> dict[str, Any] | None:
        return next((d for d in self.data["devices"] if d["id"] == device_id), None)

    def save_device(self, raw: dict[str, Any]) -> dict[str, Any]:
        kind = raw.get("kind")
        if kind not in KINDS:
            raise ActionError("Unknown device type")
        roles = [r for r in raw.get("roles", []) if r in ROLES]
        entity_ids = [e for e in raw.get("entity_ids", []) if isinstance(e, str) and "." in e]
        name = str(raw.get("name", "")).strip()[:60]
        if not name:
            raise ActionError("Give the device a name")
        if not entity_ids:
            raise ActionError("Pick at least one device")
        try:
            minutes = int(raw.get("boost_minutes") or DEFAULT_BOOST_MINUTES)
        except (TypeError, ValueError):
            minutes = DEFAULT_BOOST_MINUTES
        minutes = max(5, min(minutes, 360))
        dev = self.get_device(raw["id"]) if raw.get("id") else None
        if dev is None:
            dev = {"id": secrets.token_hex(4)}
            self.data["devices"].append(dev)
        dev.update(
            name=name,
            kind=kind,
            icon=str(raw.get("icon") or "light")[:20],
            entity_ids=entity_ids,
            roles=roles,
            boost_minutes=minutes,
            press_label=str(raw.get("press_label") or "")[:60],
        )
        self._save()
        return dev

    def delete_device(self, device_id: str) -> None:
        self.data["devices"] = [d for d in self.data["devices"] if d["id"] != device_id]
        self.data["boosts"].pop(device_id, None)
        self._save()

    # ---- links -------------------------------------------------------
    def save_link(self, raw: dict[str, Any]) -> dict[str, Any]:
        role = raw.get("role")
        if role not in ROLES:
            raise ActionError("Unknown link type")
        name = str(raw.get("name", "")).strip()[:60]
        if not name:
            raise ActionError("Give the link a name")
        starts = ends = None
        if role == "guest":
            if not raw.get("start") or not raw.get("end"):
                raise ActionError("Guest links need check-in and check-out times")
            try:
                s, e = parse_local(raw["start"]), parse_local(raw["end"])
            except ValueError as err:
                raise ActionError("Those dates don't look right") from err
            if e <= s:
                raise ActionError("Check-out must be after check-in")
            starts, ends = s.isoformat(), e.isoformat()
        link = next((l for l in self.data["links"] if l["id"] == raw.get("id")), None)
        if link is None:
            link = {
                "id": secrets.token_hex(4),
                "token": "".join(
                    secrets.choice(TOKEN_ALPHABET) for _ in range(TOKEN_LENGTH)
                ),
                "created": dt_util.utcnow().isoformat(),
                "last_used": None,
                "revoked": False,
            }
            self.data["links"].append(link)
        link.update(name=name, role=role, starts_at=starts, ends_at=ends)
        self._save()
        return link

    def revoke_link(self, link_id: str) -> None:
        for link in self.data["links"]:
            if link["id"] == link_id:
                link["revoked"] = True
        self._save()

    def delete_link(self, link_id: str) -> None:
        self.data["links"] = [l for l in self.data["links"] if l["id"] != link_id]
        self._save()

    def find_link(self, token: str, ip: str) -> dict[str, Any]:
        """Find a link by token.

        A correct token always works (tokens are 192-bit random, so guessing is
        infeasible). Wrong guesses are throttled per address to keep logs quiet;
        behind a proxy many visitors can share an address, so a lock-out must
        never stop a valid link.
        """
        for link in self.data["links"]:
            if secrets.compare_digest(link["token"], token):
                return link
        now = time.monotonic()
        q = self._bad[ip]
        while q and now - q[0] > BAD_TOKEN_WINDOW:
            q.popleft()
        if len(q) >= BAD_TOKEN_LIMIT:
            raise ActionError("Too many attempts. Try again later.", 429)
        q.append(now)
        raise ActionError("This link isn't valid.", 404)

    # ---- state / description -----------------------------------------
    def _states(self, device: dict[str, Any]) -> list[str | None]:
        out = []
        for eid in device["entity_ids"]:
            st = self.hass.states.get(eid)
            out.append(st.state if st else None)
        return out

    def _dimmable(self, device: dict[str, Any]) -> bool:
        """True when every entity is a light that supports brightness."""
        ids = device["entity_ids"]
        if not ids or not all(e.startswith("light.") for e in ids):
            return False
        for e in ids:
            st = self.hass.states.get(e)
            modes = (st.attributes.get("supported_color_modes") if st else None) or []
            if not any(m != "onoff" for m in modes):
                return False
        return True

    def describe(self, device: dict[str, Any]) -> dict[str, Any]:
        states = self._states(device)
        kind = device["kind"]
        info: dict[str, Any] = {
            "id": device["id"],
            "name": device["name"],
            "icon": device.get("icon", "light"),
            "kind": kind,
        }
        if kind == "gate":
            s = states[0] if states else None
            # "unknown" = the motor gives no position feedback; still usable.
            info["state"] = s if s not in ("unavailable", None) else "unavailable"
        elif kind == "button":
            # Buttons report "unknown" until first pressed, which is normal.
            avail = bool(states) and states[0] not in ("unavailable", None)
            info["state"] = "ready" if avail else "unavailable"
            info["label"] = device.get("press_label") or device["name"]
        else:
            live = [s for s in states if s not in BAD_STATES]
            if not live:
                info["state"] = "unavailable"
            elif all(s == "on" for s in live):
                info["state"] = "on"
            elif any(s == "on" for s in live):
                info["state"] = "mixed"
            else:
                info["state"] = "off"
            if kind == "toggle" and self._dimmable(device):
                info["dimmable"] = True
                levels = [
                    st.attributes.get("brightness")
                    for e in device["entity_ids"]
                    if (st := self.hass.states.get(e)) and st.state == "on"
                ]
                levels = [b for b in levels if isinstance(b, (int, float))]
                info["brightness"] = round(max(levels) * 100 / 255) if levels else None
            if kind == "boost":
                boost = self._boost(device["id"])
                info["minutes"] = device.get("boost_minutes", DEFAULT_BOOST_MINUTES)
                if boost:
                    left = (datetime.fromisoformat(boost["end"]) - dt_util.utcnow()).total_seconds()
                    info["remaining_min"] = max(0, int(left // 60) + 1)
                    info["state"] = "on"
                elif info["state"] in ("on", "mixed"):
                    info["state"] = "off"  # heating from elsewhere; not our boost
        return info

    def view_for_link(self, link: dict[str, Any]) -> dict[str, Any]:
        now = dt_util.utcnow()
        status = link_status(link, now)
        link["last_used"] = now.isoformat()
        out: dict[str, Any] = {
            "name": link["name"],
            "role": link["role"],
            "status": status,
            "devices": [],
        }
        if link.get("starts_at"):
            out["starts_at"] = dt_util.as_local(
                datetime.fromisoformat(link["starts_at"])
            ).strftime("%a %d %b, %H:%M")
        if link.get("ends_at"):
            out["ends_at"] = dt_util.as_local(
                datetime.fromisoformat(link["ends_at"])
            ).strftime("%a %d %b, %H:%M")
        if status == "active":
            out["devices"] = [
                self.describe(d)
                for d in self.data["devices"]
                if link["role"] in d["roles"]
            ]
        return out

    # ---- actions -----------------------------------------------------
    async def _call(
        self, domain: str, service: str, entity_ids: list[str], extra: dict | None = None
    ) -> None:
        try:
            await self.hass.services.async_call(
                domain, service, {"entity_id": entity_ids, **(extra or {})}, blocking=True
            )
        except (HomeAssistantError, TimeoutError) as err:
            _LOGGER.warning("Action %s.%s failed: %s", domain, service, err)
            raise ActionError("That didn't work. Please try again in a moment.", 502) from err

    async def async_perform(
        self,
        link: dict[str, Any] | None,
        device_id: str,
        action: str,
        who: str | None = None,
        value: Any = None,
    ) -> str:
        """Perform an action for a link (or admin). Returns a friendly message."""
        if link is not None:
            if link_status(link, dt_util.utcnow()) != "active":
                raise ActionError("This link isn't active.", 403)
            role = link["role"]
        else:
            role = None
        dev = self.get_device(device_id)
        if dev is None or (role and role not in dev["roles"]):
            raise ActionError("Not available.", 404)
        kind = dev["kind"]
        ids = dev["entity_ids"]
        result = "ok"
        try:
            if kind == "toggle" and action == "brightness":
                if not self._dimmable(dev):
                    raise ActionError("These lights can't be dimmed.")
                try:
                    pct = max(1, min(100, int(value)))
                except (TypeError, ValueError) as err:
                    raise ActionError("Unknown brightness") from err
                await self._call("light", "turn_on", ids, {"brightness_pct": pct})
                action = f"brightness {pct}%"
                msg = f"{dev['name']} {pct}%"
            elif kind == "toggle":
                if action not in ("on", "off"):
                    raise ActionError("Unknown action")
                await self._call("homeassistant", f"turn_{action}", ids)
                msg = f"{dev['name']} {action}"
            elif kind == "boost":
                if action == "start":
                    prev = self.data["boosts"].get(dev["id"])
                    if isinstance(prev, dict):
                        was_off = prev["was_off"]  # extending a running boost
                    else:
                        was_off = [
                            e for e in ids
                            if (st := self.hass.states.get(e)) is None or st.state != "on"
                        ]
                    await self._call("homeassistant", "turn_on", ids)
                    end = dt_util.utcnow() + timedelta(
                        minutes=dev.get("boost_minutes", DEFAULT_BOOST_MINUTES)
                    )
                    self.data["boosts"][dev["id"]] = {
                        "end": end.isoformat(),
                        "was_off": was_off,
                    }
                    self._save()
                    msg = f"{dev['name']} started"
                elif action == "stop":
                    boost = self._boost(dev["id"])
                    off = boost["was_off"] if boost else ids
                    if off:
                        await self._call("homeassistant", "turn_off", off)
                    self.data["boosts"].pop(dev["id"], None)
                    self._save()
                    msg = f"{dev['name']} cancelled"
                else:
                    raise ActionError("Unknown action")
            elif kind == "button":
                if action != "press":
                    raise ActionError("Unknown action")
                await self._call("button", "press", ids[:1])
                msg = f"{dev['name']} pressed"
            else:  # gate
                if action not in ("open", "close", "toggle"):
                    raise ActionError("Unknown action")
                st = self.hass.states.get(ids[0])
                state = st.state if st else None
                if state in ("unavailable", None):
                    raise ActionError("The gate isn't reachable right now.", 503)
                if state == "unknown":
                    action = "open"  # no position feedback: acts like the remote button
                elif action == "toggle":
                    action = "close" if state == "open" else "open"
                if state in ("opening", "closing"):
                    raise ActionError("The gate is moving. Wait a moment.", 409)
                if action == "open" and state == "open":
                    raise ActionError("The gate is already open.", 409)
                if action == "close" and state == "closed":
                    raise ActionError("The gate is already closed.", 409)
                last = self._last_gate.get(dev["id"], 0)
                if time.monotonic() - last < GATE_COOLDOWN_SECONDS:
                    raise ActionError("Please wait a few seconds.", 429)
                self._last_gate[dev["id"]] = time.monotonic()
                await self._call("cover", f"{action}_cover", ids[:1])
                msg = f"{dev['name']} {action}"
        except ActionError as err:
            result = err.message
            self._log(link, who, dev, action, result)
            raise
        self._log(link, who, dev, action, result)
        return msg

    def _log(self, link, who, dev, action, result) -> None:
        entry = {
            "t": dt_util.utcnow().isoformat(),
            "who": link["name"] if link else (who or "Admin"),
            "device": dev["name"],
            "action": action,
            "result": result,
        }
        self.data["log"].append(entry)
        del self.data["log"][:-MAX_LOG]
        self.hass.bus.async_fire(EVENT_ACTION, entry)
        self._save()

    # ---- boost expiry ------------------------------------------------
    def _boost(self, device_id: str) -> dict[str, Any] | None:
        b = self.data["boosts"].get(device_id)
        if isinstance(b, str):  # older format: an end time; assume all were off
            dev = self.get_device(device_id)
            b = {"end": b, "was_off": dev["entity_ids"] if dev else []}
            self.data["boosts"][device_id] = b
        return b

    async def async_check_boosts(self, _now=None) -> None:
        """Turn off any boost whose time is up (also run at startup)."""
        now = dt_util.utcnow()
        for dev_id in list(self.data["boosts"]):
            boost = self._boost(dev_id)
            if datetime.fromisoformat(boost["end"]) > now:
                continue
            dev = self.get_device(dev_id)
            if dev is None:
                self.data["boosts"].pop(dev_id, None)
                continue
            # Only switch off what the boost switched on; leave the rest as found.
            off = [e for e in boost["was_off"] if e in dev["entity_ids"]]
            if off:
                try:
                    await self._call("homeassistant", "turn_off", off)
                except ActionError:
                    continue  # retry next minute
            self.data["boosts"].pop(dev_id, None)
            self._log(None, "Auto", dev, "boost ended", "ok")
        self._save()
