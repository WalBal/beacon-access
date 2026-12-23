from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.beacon_access.manager import suggest_devices

API = "/beacon/api"


def local(offset_h):
    t = dt_util.now() + timedelta(hours=offset_h)
    return t.strftime("%Y-%m-%dT%H:%M")


@pytest.fixture
def calls(hass):
    return {
        "on": async_mock_service(hass, "homeassistant", "turn_on"),
        "off": async_mock_service(hass, "homeassistant", "turn_off"),
        "open": async_mock_service(hass, "cover", "open_cover"),
        "close": async_mock_service(hass, "cover", "close_cover"),
        "press": async_mock_service(hass, "button", "press"),
    }


@pytest.fixture
async def world(hass, setup, calls):
    mgr = setup
    hass.states.async_set("cover.gate", "closed", {"friendly_name": "Gate"})
    hass.states.async_set("light.deck", "off", {"friendly_name": "Deck"})
    hass.states.async_set("switch.g1", "off", {"friendly_name": "Geyser 1"})
    hass.states.async_set("switch.g2", "off", {"friendly_name": "Geyser 2"})
    hass.states.async_set("switch.cams", "on", {"friendly_name": "Cams"})
    ids = {}
    for key, dev in {
        "gate": dict(name="Gate", kind="gate", icon="gate", entity_ids=["cover.gate"], roles=["family", "guest"]),
        "deck": dict(name="Deck lights", kind="toggle", icon="light", entity_ids=["light.deck"], roles=["family", "guest"]),
        "g1": dict(name="Geyser 1", kind="toggle", icon="geyser", entity_ids=["switch.g1"], roles=["family"]),
        "boost": dict(name="Hot water boost", kind="boost", icon="geyser", entity_ids=["switch.g1", "switch.g2"], roles=["guest", "family"], boost_minutes=60),
        "cams": dict(name="Cameras", kind="toggle", icon="camera", entity_ids=["switch.cams"], roles=["family"]),
    }.items():
        ids[key] = mgr.save_device(dev)["id"]
    return mgr, ids


def mk(mgr, role="guest", start=-1, end=20, name="Test"):
    return mgr.save_link({"name": name, "role": role, "start": local(start), "end": local(end)})


async def test_guest_sees_no_cameras_or_family_only(hass, world, hass_client_no_auth):
    mgr, ids = world
    link = mk(mgr)
    c = await hass_client_no_auth()
    r = await c.get(f"{API}/{link['token']}/state")
    assert r.status == 200
    d = await r.json()
    names = {x["name"] for x in d["devices"]}
    assert names == {"Gate", "Deck lights", "Hot water boost"}
    assert "Cameras" not in names and "Geyser 1" not in names
    # family sees everything
    fam = mgr.save_link({"name": "Us", "role": "family"})
    d = await (await c.get(f"{API}/{fam['token']}/state")).json()
    assert {x["name"] for x in d["devices"]} == {"Gate", "Deck lights", "Geyser 1", "Hot water boost", "Cameras"}


async def test_guest_cannot_act_on_hidden_device(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    link = mk(mgr)
    c = await hass_client_no_auth()
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["cams"], "action": "off"})
    assert r.status == 404
    assert not calls["off"]


async def test_time_window(hass, world, hass_client_no_auth):
    mgr, ids = world
    c = await hass_client_no_auth()
    up = mk(mgr, start=3, end=30)
    d = await (await c.get(f"{API}/{up['token']}/state")).json()
    assert d["status"] == "upcoming" and d["devices"] == []
    r = await c.post(f"{API}/{up['token']}/action", json={"device": ids["deck"], "action": "on"})
    assert r.status == 403
    gone = mk(mgr, start=-30, end=-3)
    d = await (await c.get(f"{API}/{gone['token']}/state")).json()
    assert d["status"] == "ended" and d["devices"] == []
    r = await c.post(f"{API}/{gone['token']}/action", json={"device": ids["deck"], "action": "on"})
    assert r.status == 403


async def test_revoke(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    link = mk(mgr)
    mgr.revoke_link(link["id"])
    c = await hass_client_no_auth()
    d = await (await c.get(f"{API}/{link['token']}/state")).json()
    assert d["status"] == "revoked" and d["devices"] == []
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["deck"], "action": "on"})
    assert r.status == 403 and not calls["on"]


async def test_toggle_and_log_and_event(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    link = mk(mgr, name="Smiths")
    events = []
    hass.bus.async_listen("beacon_access_action", lambda e: events.append(e.data))
    c = await hass_client_no_auth()
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["deck"], "action": "on"})
    assert r.status == 200
    assert calls["on"][0].data["entity_id"] == ["light.deck"]
    await hass.async_block_till_done()
    assert events[-1]["who"] == "Smiths" and events[-1]["device"] == "Deck lights"
    assert mgr.data["log"][-1]["action"] == "on"


async def test_gate_rules(hass, world, hass_client_no_auth, calls, monkeypatch):
    mgr, ids = world
    link = mk(mgr)
    c = await hass_client_no_auth()
    url = f"{API}/{link['token']}/action"
    post = lambda a: c.post(url, json={"device": ids["gate"], "action": a})
    assert (await post("close")).status == 409           # already closed
    assert (await post("open")).status == 200
    assert len(calls["open"]) == 1
    hass.states.async_set("cover.gate", "opening")
    assert (await post("open")).status == 409           # moving
    hass.states.async_set("cover.gate", "open")
    assert (await post("close")).status == 429          # cooldown
    mgr._last_gate.clear()
    assert (await post("open")).status == 409           # already open
    assert (await post("close")).status == 200
    hass.states.async_set("cover.gate", "unavailable")
    mgr._last_gate.clear()
    assert (await post("open")).status == 503


async def test_boost_auto_off_and_restart_safety(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    link = mk(mgr)
    c = await hass_client_no_auth()
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["boost"], "action": "start"})
    assert r.status == 200
    assert calls["on"][-1].data["entity_id"] == ["switch.g1", "switch.g2"]
    hass.states.async_set("switch.g1", "on"); hass.states.async_set("switch.g2", "on")
    d = await (await c.get(f"{API}/{link['token']}/state")).json()
    boost = next(x for x in d["devices"] if x["id"] == ids["boost"])
    assert boost["state"] == "on" and 58 <= boost["remaining_min"] <= 61
    # not due yet
    await mgr.async_check_boosts()
    assert not calls["off"]
    # time passes
    mgr.data["boosts"][ids["boost"]]["end"] = (dt_util.utcnow() - timedelta(minutes=1)).isoformat()
    await mgr.async_check_boosts()
    assert calls["off"][-1].data["entity_id"] == ["switch.g1", "switch.g2"]
    assert ids["boost"] not in mgr.data["boosts"]


async def test_boost_cancel(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    link = mk(mgr)
    c = await hass_client_no_auth()
    await c.post(f"{API}/{link['token']}/action", json={"device": ids["boost"], "action": "start"})
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["boost"], "action": "stop"})
    assert r.status == 200 and calls["off"] and not mgr.data["boosts"]


async def test_bad_tokens_get_rate_limited(hass, setup, hass_client_no_auth):
    c = await hass_client_no_auth()
    codes = [(await c.get(f"{API}/nope{i}/state")).status for i in range(20)]
    assert codes[0] == 404 and codes[-1] == 429
    # a correct link must still work from that same address
    link = setup.save_link({"name": "x", "role": "family"})
    assert (await c.get(f"{API}/{link['token']}/state")).status == 200


async def test_page_is_public_but_static_and_has_no_secrets(hass, setup, hass_client_no_auth):
    c = await hass_client_no_auth()
    r = await c.get("/beacon/g/anything")
    assert r.status == 200
    t = await r.text()
    assert "Beacon View" in t and "anything" not in t
    assert "Beacon Access 1." in t and "{{VERSION}}" not in t
    assert r.headers["Cache-Control"] == "no-store"


async def test_admin_ws_requires_admin(hass, setup, hass_ws_client, hass_admin_user, hass_read_only_user, hass_client_no_auth):
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "beacon_access/overview"})
    assert (await ws.receive_json())["success"]
    # a non-admin user must be refused
    from pytest_homeassistant_custom_component.common import MockUser
    from homeassistant.auth.models import Credentials  # noqa
    token = await hass.auth.async_create_refresh_token(hass_read_only_user, "http://x")
    ws2 = await hass_ws_client(hass, hass.auth.async_create_access_token(token))
    await ws2.send_json({"id": 1, "type": "beacon_access/overview"})
    r = await ws2.receive_json()
    assert not r["success"] and r["error"]["code"] == "unauthorized"


async def test_admin_flow(hass, setup, hass_ws_client):
    hass.states.async_set("light.deck", "off", {"friendly_name": "Beacon Deck"})
    ws = await hass_ws_client(hass)
    async def call(**m):
        m["id"] = call.n = getattr(call, "n", 1) + 1
        await ws.send_json(m)
        return await ws.receive_json()
    r = await call(type="beacon_access/entities")
    assert any(e["name"] == "Beacon Deck" for e in r["result"])
    r = await call(type="beacon_access/save_device", device=dict(name="Deck", kind="toggle", icon="light", entity_ids=["light.deck"], roles=["guest"]))
    assert r["success"] and r["result"]["devices"][0]["name"] == "Deck"
    r = await call(type="beacon_access/save_link", link=dict(name="Jones", role="guest", start="2027-01-12T14:00", end="2027-01-15T11:00"))
    assert r["success"]
    link = r["result"]["links"][0]
    assert link["start"] == "2027-01-12T14:00" and link["end"] == "2027-01-15T11:00"
    assert link["url"].endswith("/b/" + setup.data["links"][0]["token"])
    # stored in UTC: 14:00 SAST = 12:00Z
    assert setup.data["links"][0]["starts_at"].startswith("2027-01-12T12:00")
    r = await call(type="beacon_access/save_link", link=dict(name="Bad", role="guest", start="2027-01-15T11:00", end="2027-01-12T14:00"))
    assert not r["success"]
    r = await call(type="beacon_access/save_settings", settings=dict(base_url="http://insecure.example", checkin="14:00", checkout="11:00"))
    assert not r["success"]


def test_suggestions_find_the_right_things():
    ents = [
        dict(entity_id="cover.security_smart_gate", name="Security Smart Gate", domain="cover", platform="centsys_remote", device_name=""),
        dict(entity_id="button.pedestrian", name="Pedestrian", domain="button", platform="centsys_remote", device_name="Security Smart"),
        dict(entity_id="light.beacon_deck", name="Lights", domain="light", platform="tuya", device_name="Beacon Deck"),
        dict(entity_id="light.beacon_garden", name="Lights", domain="light", platform="tuya", device_name="Beacon Garden"),
        dict(entity_id="switch.driveway", name="Driveway Lights", domain="switch", platform="sonoff", device_name=""),
        dict(entity_id="switch.geyser1", name="Switch", domain="switch", platform="tuya", device_name="Beacon Geyser 1"),
        dict(entity_id="switch.geyser2", name="Switch", domain="switch", platform="tuya", device_name="Beacon Geyser 2"),
        dict(entity_id="switch.geyser1_child", name="Child lock", domain="switch", platform="tuya", device_name="Beacon Geyser 1"),
        dict(entity_id="switch.front_camera_enabled", name="Front camera enabled", domain="switch", platform="eufy_mega", device_name=""),
        dict(entity_id="switch.cam2", name="Camera 2 enabled", domain="switch", platform="homekit", device_name=""),
    ]
    s = {d["name"]: d for d in suggest_devices(ents)}
    assert s["Driveway gate"]["entity_ids"] == ["cover.security_smart_gate"]
    assert s["Pedestrian gate"]["kind"] == "button"
    assert s["Deck lights"]["entity_ids"] == ["light.beacon_deck"]
    assert s["Garden lights"]["entity_ids"] == ["light.beacon_garden"]
    assert s["Driveway lights"]["entity_ids"] == ["switch.driveway"]
    assert "Hot water boost" not in s
    assert s["Beacon Geyser 1"]["entity_ids"] == ["switch.geyser1"]
    assert s["Beacon Geyser 1"]["roles"] == ["family", "guest"]
    assert s["Beacon Geyser 2"]["roles"] == ["family", "guest"]
    assert s["Cameras"]["entity_ids"] == ["switch.front_camera_enabled"]
    assert s["Cameras"]["roles"] == ["family"]


async def test_button_with_unknown_state_is_usable(hass, setup, hass_client_no_auth, calls):
    hass.states.async_set("button.ped", "unknown")
    dev = setup.save_device(dict(name="Pedestrian gate", kind="button", icon="gate", entity_ids=["button.ped"], roles=["guest"], press_label="Open"))
    link = setup.save_link({"name": "g", "role": "family"})
    link2 = mk(setup)
    c = await hass_client_no_auth()
    d = await (await c.get(f"{API}/{link2['token']}/state")).json()
    assert d["devices"][0]["state"] == "ready" and d["devices"][0]["label"] == "Open"
    r = await c.post(f"{API}/{link2['token']}/action", json={"device": dev["id"], "action": "press"})
    assert r.status == 200 and calls["press"]
    hass.states.async_set("button.ped", "unavailable")
    d = await (await c.get(f"{API}/{link2['token']}/state")).json()
    assert d["devices"][0]["state"] == "unavailable"


async def test_boost_leaves_geyser_on_if_it_was_already_on(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    hass.states.async_set("switch.g1", "on")   # normally on
    hass.states.async_set("switch.g2", "off")
    link = mk(mgr)
    c = await hass_client_no_auth()
    await c.post(f"{API}/{link['token']}/action", json={"device": ids["boost"], "action": "start"})
    mgr.data["boosts"][ids["boost"]]["end"] = (dt_util.utcnow() - timedelta(minutes=1)).isoformat()
    await mgr.async_check_boosts()
    assert calls["off"][-1].data["entity_id"] == ["switch.g2"]   # g1 left on


async def test_guest_can_switch_geysers(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    g = mgr.get_device(ids["g1"]); g["roles"] = ["family", "guest"]
    link = mk(mgr)
    c = await hass_client_no_auth()
    d = await (await c.get(f"{API}/{link['token']}/state")).json()
    assert any(x["name"] == "Geyser 1" and x["state"] == "off" for x in d["devices"])
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["g1"], "action": "on"})
    assert r.status == 200 and calls["on"][-1].data["entity_id"] == ["switch.g1"]
    assert not any(x["name"] == "Cameras" for x in d["devices"])


async def test_dimmable_lights(hass, setup, hass_client_no_auth, calls):
    hass.states.async_set("light.deck", "on", {"brightness": 128, "supported_color_modes": ["brightness"]})
    hass.states.async_set("light.plain", "on", {"supported_color_modes": ["onoff"]})
    lt = async_mock_service(hass, "light", "turn_on")
    dim = setup.save_device(dict(name="Deck", kind="toggle", icon="light", entity_ids=["light.deck"], roles=["guest"]))
    plain = setup.save_device(dict(name="Plain", kind="toggle", icon="light", entity_ids=["light.plain"], roles=["guest"]))
    link = mk(setup)
    c = await hass_client_no_auth()
    d = await (await c.get(f"{API}/{link['token']}/state")).json()
    by = {x["name"]: x for x in d["devices"]}
    assert by["Deck"]["dimmable"] and by["Deck"]["brightness"] == 50
    assert "dimmable" not in by["Plain"]
    r = await c.post(f"{API}/{link['token']}/action", json={"device": dim["id"], "action": "brightness", "value": 30})
    assert r.status == 200
    assert lt[-1].data == {"entity_id": ["light.deck"], "brightness_pct": 30}
    r = await c.post(f"{API}/{link['token']}/action", json={"device": plain["id"], "action": "brightness", "value": 30})
    assert r.status == 400
    r = await c.post(f"{API}/{link['token']}/action", json={"device": dim["id"], "action": "brightness", "value": "x"})
    assert r.status == 400


async def test_gate_without_position_feedback(hass, world, hass_client_no_auth, calls):
    mgr, ids = world
    hass.states.async_set("cover.gate", "unknown")
    link = mk(mgr)
    c = await hass_client_no_auth()
    d = await (await c.get(f"{API}/{link['token']}/state")).json()
    gate = next(x for x in d["devices"] if x["name"] == "Gate")
    assert gate["state"] == "unknown"
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["gate"], "action": "toggle"})
    assert r.status == 200 and len(calls["open"]) == 1
    # toggle with a known position picks the right direction
    mgr._last_gate.clear()
    hass.states.async_set("cover.gate", "open")
    r = await c.post(f"{API}/{link['token']}/action", json={"device": ids["gate"], "action": "toggle"})
    assert r.status == 200 and len(calls["close"]) == 1


async def test_short_links_and_old_long_links_both_work(hass, setup, hass_client_no_auth):
    import re
    new = setup.save_link({"name": "new", "role": "family"})
    assert re.fullmatch(r"[2-9a-km-zA-HJ-NP-Z]{12}", new["token"])
    old = setup.save_link({"name": "old", "role": "family"})
    old["token"] = "A" * 32  # a link made by version 1.0/1.1
    c = await hass_client_no_auth()
    for path in ("/b/", "/beacon/g/"):
        r = await c.get(path + new["token"])
        assert r.status == 200 and "Beacon View" in await r.text()
    for tok in (new["token"], old["token"]):
        assert (await c.get(f"{API}/{tok}/state")).status == 200


def test_suggestions_prefer_the_light_over_extra_switches():
    ents = [
        dict(entity_id="light.beacon_garden", name="Lights", domain="light", platform="tuya", device_name="Beacon Garden"),
        dict(entity_id="switch.beacon_garden_timer", name="Timer", domain="switch", platform="tuya", device_name="Beacon Garden"),
        dict(entity_id="switch.driveway_1", name="Driveway Lights", domain="switch", platform="sonoff", device_name="Driveway Lights"),
    ]
    s = {d["name"]: d for d in suggest_devices(ents)}
    assert s["Garden lights"]["entity_ids"] == ["light.beacon_garden"]
    assert s["Driveway lights"]["entity_ids"] == ["switch.driveway_1"]
