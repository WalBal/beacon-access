/* Beacon Access – owner-only setup panel (plain web component, no build step). */
const KIND_LABEL = {
  toggle: "On / off switch",
  gate: "Gate (open / close)",
  button: "Single press button",
  boost: "Timed boost (turns itself off)",
};
const ICON_LABEL = {
  light: "💡 Lights", driveway: "🚗 Driveway", garden: "🌿 Garden",
  geyser: "🔥 Geyser / hot water", camera: "📷 Camera", gate: "🚪 Gate",
};
const STATUS_LABEL = {
  active: "Active now", upcoming: "Waiting for check-in",
  ended: "Ended", revoked: "Revoked",
};

function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    e.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return e;
}

const CSS = `
:host{display:block;background:var(--primary-background-color);color:var(--primary-text-color);min-height:100vh;font-family:var(--paper-font-body1_-_font-family,system-ui,sans-serif)}
.wrap{max-width:860px;margin:0 auto;padding:16px 16px 80px}
h1{font-size:1.5rem;margin:8px 0 4px;font-weight:500}
h2{font-size:1.1rem;margin:24px 0 8px;font-weight:600}
.muted{color:var(--secondary-text-color);font-size:.9rem}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--divider-color);margin:12px 0 8px;overflow-x:auto}
.tab{padding:10px 14px;cursor:pointer;border:0;background:none;color:var(--secondary-text-color);font:inherit;border-bottom:3px solid transparent;white-space:nowrap}
.tab.on{color:var(--primary-color);border-color:var(--primary-color);font-weight:600}
.card{background:var(--card-background-color);border-radius:12px;padding:14px 16px;margin:10px 0;box-shadow:var(--ha-card-box-shadow,0 1px 3px rgba(0,0,0,.15))}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.grow{flex:1;min-width:140px}
label{display:block;font-size:.85rem;color:var(--secondary-text-color);margin:8px 0 3px}
input,select{font:inherit;padding:9px 10px;border-radius:8px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color);width:100%;box-sizing:border-box}
input[type=checkbox]{width:auto}
button.b{font:inherit;padding:9px 14px;border-radius:8px;border:0;cursor:pointer;background:var(--primary-color);color:var(--text-primary-color,#fff)}
button.b.alt{background:transparent;color:var(--primary-color);border:1px solid var(--divider-color)}
button.b.red{background:transparent;color:var(--error-color,#c00);border:1px solid var(--divider-color)}
.pill{display:inline-block;padding:2px 9px;border-radius:99px;font-size:.78rem;background:var(--secondary-background-color)}
.pill.active{background:#d9f2e3;color:#116b3a}.pill.upcoming{background:#fff1c9;color:#7a5600}
.pill.ended,.pill.revoked{background:#eee;color:#666}
.url{word-break:break-all;font-size:.82rem;color:var(--secondary-text-color);margin-top:6px}
.list{max-height:340px;overflow:auto;border:1px solid var(--divider-color);border-radius:8px;margin-top:8px}
.item{display:flex;gap:10px;align-items:flex-start;padding:8px 10px;border-bottom:1px solid var(--divider-color);cursor:pointer}
.item:last-child{border:0}
.msg{padding:10px 12px;border-radius:8px;background:var(--secondary-background-color);margin:8px 0}
.msg.err{color:var(--error-color,#c00)}
table{width:100%;border-collapse:collapse;font-size:.88rem}
td,th{text-align:left;padding:6px 6px;border-bottom:1px solid var(--divider-color)}
.chip{display:inline-flex;align-items:center;gap:6px;background:var(--secondary-background-color);border-radius:6px;padding:3px 8px;margin:2px 4px 2px 0;font-size:.82rem}
.chip .st{color:var(--secondary-text-color)}
.chip button{border:0;background:none;color:var(--error-color,#c00);cursor:pointer;font:inherit;padding:0 0 0 2px}
`;

class BeaconAccessPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "links";
    this._data = null;
    this._error = "";
    this._notice = "";
    this._entities = null;
    this._picker = null;      // {device, search}
    this._suggest = null;     // array being reviewed
    this._editing = null;     // device id
    this._shown = null;       // link id with revealed message
  }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._load();
  }
  async _ws(msg) {
    try {
      this._error = "";
      return await this._hass.callWS(msg);
    } catch (e) {
      this._error = (e && e.message) || "Something went wrong";
      this._render();
      throw e;
    }
  }
  async _load() {
    try { this._data = await this._ws({ type: "beacon_access/overview" }); } catch (_) {}
    this._render();
  }
  async _apply(msg, notice) {
    try {
      const r = await this._ws(msg);
      if (r && r.devices) this._data = r;
      this._notice = notice || "";
      this._render();
      return r;
    } catch (_) {}
  }
  async _entityList() {
    if (!this._entities) this._entities = await this._ws({ type: "beacon_access/entities" });
    return this._entities;
  }

  // ---------------- rendering ----------------
  _render() {
    const root = this.shadowRoot;
    root.textContent = "";
    root.append(h("style", {}, CSS));
    const wrap = h("div", { class: "wrap" });
    root.append(wrap);
    wrap.append(
      h("h1", {}, "Beacon Access"),
      h("div", { class: "muted" }, "Private links for family and guests. Only you can see this page.")
    );
    if (this._error) wrap.append(h("div", { class: "msg err" }, this._error));
    if (this._notice) wrap.append(h("div", { class: "msg" }, this._notice));
    if (!this._data) { wrap.append(h("p", {}, "Loading…")); return; }
    const tabs = [["links", "Links"], ["devices", "Devices"], ["log", "Activity"], ["settings", "Settings"]];
    wrap.append(h("div", { class: "tabs" }, tabs.map(([k, l]) =>
      h("button", { class: "tab" + (this._tab === k ? " on" : ""), onclick: () => { this._tab = k; this._notice = ""; this._render(); } }, l))));
    ({ links: () => this._links(wrap), devices: () => this._devices(wrap), log: () => this._log(wrap), settings: () => this._settings(wrap) })[this._tab]();
  }

  // ---------------- links ----------------
  _links(wrap) {
    const d = this._data;
    const s = d.settings;
    const pad = (n) => String(n).padStart(2, "0");
    const dayStr = (off) => { const t = new Date(); t.setDate(t.getDate() + off); return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`; };
    const name = h("input", { placeholder: "e.g. Smith family, 12–15 Jan" });
    const role = h("select", {}, h("option", { value: "guest" }, "Guest (check-in to check-out)"), h("option", { value: "family" }, "Family (never expires)"));
    const start = h("input", { type: "datetime-local", value: `${dayStr(0)}T${s.checkin}` });
    const end = h("input", { type: "datetime-local", value: `${dayStr(1)}T${s.checkout}` });
    const times = h("div", { class: "row" },
      h("div", { class: "grow" }, h("label", {}, "Check-in"), start),
      h("div", { class: "grow" }, h("label", {}, "Check-out"), end));
    role.addEventListener("change", () => { times.style.display = role.value === "guest" ? "" : "none"; });
    wrap.append(h("div", { class: "card" },
      h("h2", { style: "margin-top:0" }, "New link"),
      h("label", {}, "Name"), name,
      h("label", {}, "Type"), role, times,
      h("div", { class: "muted", style: "margin-top:6px" }, `Times are in ${d.time_zone}.`),
      h("div", { class: "row", style: "margin-top:12px" },
        h("button", { class: "b", onclick: async () => {
          const r = await this._apply({ type: "beacon_access/save_link", link: { name: name.value, role: role.value, start: start.value, end: end.value } }, "Link created. Copy it below and send it.");
          if (r) this._shown = r.saved_link_id;
          this._render();
        } }, "Create link"))));
    if (!d.devices.length) wrap.append(h("div", { class: "msg" }, "You haven't set up any devices yet. Open the Devices tab first, or links will show nothing."));
    if (!d.base_url) wrap.append(h("div", { class: "msg err" }, "Home Assistant doesn't know its public address yet, so links below are incomplete. Enter it in Settings."));
    wrap.append(h("h2", {}, "Your links"));
    if (!d.links.length) wrap.append(h("div", { class: "muted" }, "No links yet."));
    for (const l of d.links) wrap.append(this._linkCard(l));
  }

  _welcome(l) {
    const when = l.role === "guest" ? ` It works from check-in (${l.start.replace("T", " ")}) until check-out (${l.end.replace("T", " ")}).` : "";
    return `Welcome to Beacon View! Use this private link to open the gate and control the lights and hot water during your stay:\n${l.url}\n${when}\nPlease don't share it. No app or login needed.`.replace(/\n\n/g, "\n");
  }

  _linkCard(l) {
    const copy = async (txt, label) => {
      try { await navigator.clipboard.writeText(txt); this._notice = `${label} copied.`; }
      catch (_) { this._notice = "Couldn't copy automatically. Press and hold the text to copy it."; }
      this._render();
    };
    const when = l.role === "guest" ? `${l.start.replace("T", " ")} → ${l.end.replace("T", " ")}` : "No expiry";
    const live = l.status === "active" || l.status === "upcoming";
    return h("div", { class: "card" },
      h("div", { class: "row" },
        h("strong", { class: "grow" }, l.name),
        h("span", { class: "pill " + l.status }, STATUS_LABEL[l.status] || l.status)),
      h("div", { class: "muted" }, `${l.role === "guest" ? "Guest" : "Family"} · ${when}${l.last_used ? " · last opened " + new Date(l.last_used).toLocaleString() : " · never opened"}`),
      live ? h("div", { class: "url" }, l.url) : null,
      h("div", { class: "row", style: "margin-top:10px" },
        live ? h("button", { class: "b", onclick: () => copy(l.url, "Link") }, "Copy link") : null,
        live ? h("button", { class: "b alt", onclick: () => copy(this._welcome(l), "Welcome message") }, "Copy welcome message") : null,
        live && navigator.share ? h("button", { class: "b alt", onclick: () => navigator.share({ text: this._welcome(l) }).catch(() => {}) }, "Share…") : null,
        live ? h("button", { class: "b red", onclick: () => confirm(`Revoke "${l.name}"? The link stops working immediately.`) && this._apply({ type: "beacon_access/revoke_link", link_id: l.id }, "Link revoked.") }, "Revoke") : null,
        !live ? h("button", { class: "b red", onclick: () => this._apply({ type: "beacon_access/delete_link", link_id: l.id }, "Link deleted.") }, "Delete") : null));
  }

  // ---------------- devices ----------------
  _devices(wrap) {
    const d = this._data;
    wrap.append(h("div", { class: "card" },
      h("div", { class: "row" },
        h("button", { class: "b", onclick: async () => {
          try { this._suggest = (await this._ws({ type: "beacon_access/suggest" })).map((s) => ({ ...s, keep: true })); } catch (_) { return; }
          this._notice = this._suggest.length ? "" : "I couldn't recognise any devices by name. Use “Add a device” instead.";
          this._render();
        } }, "Find my devices automatically"),
        h("button", { class: "b alt", onclick: () => { this._picker = { device: { kind: "toggle", icon: "light", roles: ["family", "guest"], entity_ids: [], boost_minutes: 90, name: "" }, search: "" }; this._render(); } }, "Add a device")),
      h("div", { class: "muted", style: "margin-top:8px" }, "Devices you add here are what family and guests can control. Each can be limited to family only.")));
    if (this._suggest) wrap.append(this._suggestCard());
    if (this._picker) wrap.append(this._pickerCard());
    if (!d.devices.length) wrap.append(h("div", { class: "muted" }, "No devices yet."));
    for (const dev of d.devices) wrap.append(this._deviceCard(dev));
  }

  _suggestCard() {
    const existing = new Set(this._data.devices.map((x) => x.name.toLowerCase()));
    const list = this._suggest;
    return h("div", { class: "card" },
      h("h2", { style: "margin-top:0" }, "I found these. Untick anything wrong."),
      list.map((s) => h("div", { class: "item", onclick: (e) => { if (e.target.tagName !== "INPUT") { s.keep = !s.keep; this._render(); } } },
        h("input", { type: "checkbox", checked: s.keep, onchange: (e) => { s.keep = e.target.checked; } }),
        h("div", { class: "grow" },
          h("div", {}, h("strong", {}, s.name), " ", h("span", { class: "pill" }, s.roles.includes("guest") ? "family + guests" : "family only"), existing.has(s.name.toLowerCase()) ? h("span", { class: "pill" }, " already added") : null),
          h("div", { class: "muted" }, KIND_LABEL[s.kind], " · ", (s.entity_ids || []).map((id) => this._friendly(id)).join(", "))))),
      h("div", { class: "row", style: "margin-top:10px" },
        h("button", { class: "b", onclick: async () => {
          let n = 0;
          for (const s of list) {
            if (!s.keep || existing.has(s.name.toLowerCase())) continue;
            const { keep, ...device } = s;
            if (await this._apply({ type: "beacon_access/save_device", device })) n++;
          }
          this._suggest = null;
          this._notice = n ? `Added ${n} device${n === 1 ? "" : "s"}. Check each one below, and add any that were missed.` : "Nothing new to add. Those are already set up.";
          this._render();
        } }, "Add the ticked ones"),
        h("button", { class: "b alt", onclick: () => { this._suggest = null; this._render(); } }, "Cancel")));
  }

  _chip(id, onRemove) {
    const st = this._hass && this._hass.states[id];
    const domain = id.split(".")[0];
    const kind = { light: "light", switch: "switch", input_boolean: "toggle", cover: "gate", button: "button" }[domain] || domain;
    return h("span", { class: "chip" }, this._friendly(id),
      h("span", { class: "st" }, `${kind} · ${st ? st.state : "missing"}`),
      onRemove ? h("button", { title: "Remove", onclick: onRemove }, "✕") : null);
  }

  _friendly(entityId) {
    const e = (this._entities || []).find((x) => x.entity_id === entityId);
    if (e) return e.name;
    const st = this._hass && this._hass.states[entityId];
    return (st && st.attributes.friendly_name) || entityId;
  }

  _pickerCard() {
    const p = this._picker;
    const dev = p.device;
    const card = h("div", { class: "card" });
    const name = h("input", { value: dev.name, placeholder: "e.g. Deck lights", oninput: (e) => { dev.name = e.target.value; } });
    const kind = h("select", { onchange: (e) => { dev.kind = e.target.value; this._render(); } },
      Object.entries(KIND_LABEL).map(([k, v]) => h("option", { value: k, selected: dev.kind === k }, v)));
    const icon = h("select", { onchange: (e) => { dev.icon = e.target.value; } },
      Object.entries(ICON_LABEL).map(([k, v]) => h("option", { value: k, selected: dev.icon === k }, v)));
    const search = h("input", { placeholder: "Search your devices by name…", value: p.search, oninput: (e) => { p.search = e.target.value; fill(); } });
    const list = h("div", { class: "list" });
    const single = dev.kind === "gate" || dev.kind === "button";
    const fill = async () => {
      let ents = [];
      try { ents = await this._entityList(); } catch (_) { return; }
      const q = p.search.toLowerCase();
      list.textContent = "";
      const chosen = ents.filter((e) => dev.entity_ids.includes(e.entity_id));
      const others = ents.filter((e) => !dev.entity_ids.includes(e.entity_id) && (!q || `${e.name} ${e.device_name} ${e.area} ${e.entity_id}`.toLowerCase().includes(q)));
      const shown = [...chosen, ...others].slice(0, 80);
      if (!shown.length) list.append(h("div", { class: "item muted" }, "Nothing matches."));
      for (const e of shown) {
        const on = dev.entity_ids.includes(e.entity_id);
        list.append(h("div", { class: "item", onclick: (ev) => {
          if (single) dev.entity_ids = [e.entity_id];
          else dev.entity_ids = on ? dev.entity_ids.filter((x) => x !== e.entity_id) : [...dev.entity_ids, e.entity_id];
          if (!dev.name) dev.name = e.name;
          this._render();
        } },
          h("input", { type: single ? "radio" : "checkbox", checked: on }),
          h("div", {}, h("div", {}, e.name), h("div", { class: "muted" }, `${e.domain}${e.area ? " · " + e.area : ""}${e.device_name && e.device_name !== e.name ? " · " + e.device_name : ""} · now ${e.state}`))));
      }
    };
    fill();
    const roles = ["family", "guest"].map((r) => h("label", { style: "display:inline-flex;gap:6px;align-items:center;margin-right:16px" },
      h("input", { type: "checkbox", checked: dev.roles.includes(r), onchange: (e) => { dev.roles = e.target.checked ? [...new Set([...dev.roles, r])] : dev.roles.filter((x) => x !== r); } }),
      r === "family" ? "Family" : "Guests"));
    card.append(...[
      h("h2", { style: "margin-top:0" }, dev.id ? "Edit device" : "Add a device"),
      h("label", {}, "Name shown on the page"), name,
      h("div", { class: "row" },
        h("div", { class: "grow" }, h("label", {}, "How it behaves"), kind),
        h("div", { class: "grow" }, h("label", {}, "Icon"), icon)),
      dev.kind === "boost" ? [h("label", {}, "Boost length (minutes)"), h("input", { type: "number", min: 5, max: 360, value: dev.boost_minutes, oninput: (e) => { dev.boost_minutes = +e.target.value; } })] : null,
      dev.kind === "button" ? [h("label", {}, "Button text"), h("input", { value: dev.press_label || "", oninput: (e) => { dev.press_label = e.target.value; } })] : null,
      h("label", {}, `Which ${single ? "device" : "device(s)"}? (${dev.entity_ids.length} chosen)`),
      dev.entity_ids.length ? h("div", {}, dev.entity_ids.map((id) => this._chip(id, () => { dev.entity_ids = dev.entity_ids.filter((x) => x !== id); this._render(); }))) : null,
      dev.entity_ids.length > 1 ? h("div", { class: "muted" }, "More than one item: the page shows “Partly on” if they disagree, and offers a brightness slider only if all are dimmable lights. Remove any that aren't the actual light with ✕.") : null,
      search, list,
      h("label", {}, "Who can use it"), h("div", {}, roles),
      h("div", { class: "row", style: "margin-top:12px" },
        h("button", { class: "b", onclick: async () => {
          const r = await this._apply({ type: "beacon_access/save_device", device: dev }, "Saved.");
          if (r) { this._picker = null; this._render(); }
        } }, "Save"),
        h("button", { class: "b alt", onclick: () => { this._picker = null; this._render(); } }, "Cancel"))].flat().filter((x) => x != null));
    return card;
  }

  _deviceCard(dev) {
    return h("div", { class: "card" },
      h("div", { class: "row" },
        h("strong", { class: "grow" }, dev.name),
        h("span", { class: "pill" }, dev.roles.length === 2 ? "Family + guests" : dev.roles[0] === "guest" ? "Guests only" : dev.roles[0] === "family" ? "Family only" : "Nobody")),
      h("div", { class: "muted" }, KIND_LABEL[dev.kind], dev.kind === "boost" ? ` · ${dev.boost_minutes} min` : ""),
      h("div", {}, dev.entity_ids.map((id) => this._chip(id))),
      h("div", { class: "row", style: "margin-top:8px" },
        h("button", { class: "b alt", onclick: () => { this._picker = { device: JSON.parse(JSON.stringify(dev)), search: "" }; this._render(); } }, "Edit"),
        h("button", { class: "b red", onclick: () => confirm(`Remove "${dev.name}"?`) && this._apply({ type: "beacon_access/delete_device", device_id: dev.id }, "Removed.") }, "Remove")));
  }

  // ---------------- log ----------------
  _log(wrap) {
    const rows = this._data.log;
    wrap.append(h("h2", {}, "Recent activity"));
    if (!rows.length) { wrap.append(h("div", { class: "muted" }, "Nothing yet.")); return; }
    wrap.append(h("div", { class: "card", style: "overflow:auto" }, h("table", {},
      h("tr", {}, ["When", "Who", "What", "Result"].map((x) => h("th", {}, x))),
      rows.map((r) => h("tr", {}, h("td", {}, new Date(r.t).toLocaleString()), h("td", {}, r.who), h("td", {}, `${r.device}: ${r.action}`), h("td", {}, r.result))))));
  }

  // ---------------- settings ----------------
  _settings(wrap) {
    const d = this._data;
    const s = d.settings;
    const base = h("input", { value: s.base_url || "", placeholder: d.base_url || "https://…" });
    const cin = h("input", { type: "time", value: s.checkin });
    const cout = h("input", { type: "time", value: s.checkout });
    wrap.append(h("div", { class: "card" },
      h("label", {}, "Public address used in links"),
      base,
      h("div", { class: "muted" }, d.base_url ? `Currently using: ${d.base_url}` : "Not detected."),
      h("div", { class: "muted" }, "Leave blank to use your Home Assistant Link (Nabu Casa) address automatically."),
      h("div", { class: "row" },
        h("div", { class: "grow" }, h("label", {}, "Default check-in"), cin),
        h("div", { class: "grow" }, h("label", {}, "Default check-out"), cout)),
      h("div", { class: "row", style: "margin-top:12px" },
        h("button", { class: "b", onclick: () => this._apply({ type: "beacon_access/save_settings", settings: { base_url: base.value, checkin: cin.value, checkout: cout.value } }, "Settings saved.") }, "Save"))));
  }
}

customElements.define("beacon-access-panel", BeaconAccessPanel);
