# Beacon Access

Private, expiring web links that let family and holiday guests control a few
chosen Home Assistant devices (gate, lights, hot water) from their phone, with
no app or login. Everything runs inside Home Assistant itself.

| Guest view | Family view |
|---|---|
| <img src="docs/guest.png" width="260"> | <img src="docs/family.png" width="260"> |

## What it does

- **Guest links** work from check-in (default 14:00) until check-out (default 11:00),
  then stop by themselves. Before check-in the page says when access starts.
- **Family links** never expire until you revoke them.
- Each device is marked **Family**, **Guests** or both. Cameras are family only.
- **Gate**: shows Open / Closed / Moving and offers only the sensible button.
  It refuses double taps while the gate is moving, with a 15-second cooldown.
- **Geysers**: family and guests see whether each geyser is on and can switch
  it on or off.
- **Optional timed boost**: a device that switches something on for a set time
  (default 90 minutes). When time's up it switches off only what it turned on,
  so a geyser that was already on stays on. This also holds across a restart.
- **Activity log** of who pressed what, plus a `beacon_access_action` event you
  can use in automations (for example, notify me when a guest opens the gate).
- Links are long random secrets, and any link can be revoked instantly. A link
  can never see or do anything beyond its listed devices; it gives no access
  to Home Assistant itself.

## Install

1. In Home Assistant, open **Marketplace**, choose **Add from link**, and paste
   this repository's GitHub address. Install **Beacon Access**.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration**, search for
   **Beacon Access**, and press **Submit**.
4. **Beacon Access** now appears in the sidebar (admins only).

## Set up (about five minutes, best done on a computer)

1. **Devices** tab → **Find my devices automatically**. Untick anything wrong
   and press **Add the ticked ones**. Use **Add a device** for anything missed:
   search by name, tick it and choose who may use it.
2. **Links** tab → enter a name, choose **Guest** or **Family**, check the
   dates, then **Create link**. Use **Copy welcome message** to paste into Airbnb
   or WhatsApp.
3. Test the link on your phone with Wi-Fi switched off.

Links use your Home Assistant Link (Nabu Casa) address automatically. If it
isn't detected, enter it under **Settings** in the panel.

## Development

Tests run against a real Home Assistant core:

```bash
pip install pytest-homeassistant-custom-component
pytest
```
