// Aircraft board: where 3 aircraft are, from the free adsb.lol ADS-B network. Tap a row for Flightradar24.
const REGS = ["PH-UTL", "ZS-YDE", "ZS-YAE"];
const API = "https://api.adsb.lol/v2/reg/";
const FR24 = reg => "https://www.flightradar24.com/data/aircraft/" + reg.toLowerCase();
const LIVE = 15 * 60000;   // a fix newer than this counts as live
// ICAO code, city, lat, lon. The widget names the nearest one to the last fix
const APTS = ("FAOR Johannesburg -26.14 28.24|FACT Cape Town -33.97 18.60|FALE Durban -29.61 31.12|FAPE Gqeberha -33.98 25.62|FAEL East London -33.04 27.83|FABL Bloemfontein -29.09 26.30|FAGG George -34.01 22.38|FAKN Mbombela -25.38 31.11|FAHS Hoedspruit -24.37 31.05|FALA Lanseria -25.94 27.93|FAGM Rand -26.24 28.15|FAWB Wonderboom -25.65 28.22|FAWK Waterkloof -25.83 28.22|FAGC Grand Central -25.99 28.14|FAPP Polokwane -23.85 29.46|FAUP Upington -28.40 21.26|FAKM Kimberley -28.80 24.77|FARB Richards Bay -28.74 32.09|FAPM Pietermaritzburg -29.65 30.40|FASZ Skukuza -24.96 31.59|FAPH Phalaborwa -23.94 31.16|FAPN Pilanesberg -25.33 27.17|FAMM Mahikeng -25.80 25.55|FASB Springbok -29.69 17.94|FAPG Plettenberg Bay -34.09 23.33|FAMG Margate -30.86 30.34|FAWM Welkom -27.99 26.67|FYWH Windhoek -22.48 17.47|FYWB Walvis Bay -22.98 14.65|FBSK Gaborone -24.56 25.92|FBMN Maun -19.97 23.43|FBKE Kasane -17.83 25.16|FVRG Harare -17.93 31.09|FVFA Victoria Falls -18.10 25.84|FVBU Bulawayo -20.02 28.62|FLKK Lusaka -15.33 28.45|FLHN Livingstone -17.82 25.82|FLSK Ndola -12.99 28.66|FQMA Maputo -25.92 32.57|FQVL Vilankulo -22.02 35.31|FQBR Beira -19.80 34.91|FQNP Nampula -15.11 39.28|FQPB Pemba -12.99 40.52|FQTT Tete -16.10 33.64|FDSK Eswatini -26.36 31.72|FXMM Maseru -29.46 27.55|FWKI Lilongwe -13.79 33.78|FWCL Blantyre -15.68 34.97|FMMI Antananarivo -18.80 47.48|FIMP Mauritius -20.43 57.68|FMEE Reunion -20.89 55.51|FSIA Seychelles -4.67 55.52|FNLU Luanda -8.86 13.23|FZAA Kinshasa -4.39 15.44|FZQA Lubumbashi -11.59 27.53|HTDA Dar es Salaam -6.88 39.20|HTKJ Kilimanjaro -3.43 37.07|HTZA Zanzibar -6.22 39.22|HKJK Nairobi -1.32 36.93|HKMO Mombasa -4.03 39.59|HUEN Entebbe 0.04 32.44|HRYR Kigali -1.97 30.14|HAAB Addis Ababa 8.98 38.80|DNMM Lagos 6.58 3.32|DGAA Accra 5.61 -0.17|FKKD Douala 4.01 9.72|GOBD Dakar 14.67 -17.07|HECA Cairo 30.12 31.41|HEGN Hurghada 27.18 33.80|HESH Sharm el-Sheikh 27.98 34.39|GMMX Marrakesh 31.61 -8.04|GMAD Agadir 30.33 -9.41|OMDB Dubai 25.25 55.36|OMAA Abu Dhabi 24.43 54.65|OTHH Doha 25.27 51.61|OEJN Jeddah 21.68 39.16|" +
  "EHAM Amsterdam 52.31 4.76|EHRD Rotterdam 51.96 4.44|EHEH Eindhoven 51.45 5.37|EHGG Groningen 53.12 6.58|EHBK Maastricht 50.91 5.77|EBBR Brussels 50.90 4.48|EGLL London Heathrow 51.47 -0.45|EGKK London Gatwick 51.15 -0.19|EGSS London Stansted 51.88 0.24|EGCC Manchester 53.35 -2.27|EIDW Dublin 53.42 -6.27|LFPG Paris CDG 49.01 2.55|LFPO Paris Orly 48.72 2.38|EDDF Frankfurt 50.03 8.56|EDDM Munich 48.35 11.79|EDDL Dusseldorf 51.29 6.77|EDDH Hamburg 53.63 9.99|EDDB Berlin 52.37 13.50|LSZH Zurich 47.46 8.55|LSGG Geneva 46.24 6.11|LOWW Vienna 48.11 16.57|EKCH Copenhagen 55.62 12.65|ESSA Stockholm 59.65 17.92|ENGM Oslo 60.19 11.10|EFHK Helsinki 60.32 24.96|EPWA Warsaw 52.17 20.97|LKPR Prague 50.10 14.26|LHBP Budapest 47.44 19.26|LEMD Madrid 40.47 -3.56|LEBL Barcelona 41.30 2.08|LEPA Palma 39.55 2.74|LEMG Malaga 36.67 -4.50|LEAL Alicante 38.28 -0.56|LEIB Ibiza 38.87 1.37|GCTS Tenerife South 28.04 -16.57|GCLP Gran Canaria 27.93 -15.39|GCRR Lanzarote 28.95 -13.61|GCFV Fuerteventura 28.45 -13.86|LPPT Lisbon 38.77 -9.13|LPFR Faro 37.01 -7.97|LPMA Madeira 32.70 -16.77|LIRF Rome 41.80 12.25|LIMC Milan 45.63 8.72|LIPZ Venice 45.51 12.35|LIRN Naples 40.88 14.29|LICC Catania 37.47 15.07|LMML Malta 35.86 14.48|LGAV Athens 37.94 23.94|LGIR Heraklion 35.34 25.18|LGRP Rhodes 36.41 28.09|LGKO Kos 36.79 27.09|LTFM Istanbul 41.26 28.74|LTAI Antalya 36.90 30.80|LTBJ Izmir 38.29 27.16|LCLK Larnaca 34.88 33.62|LBBG Burgas 42.57 27.52|TNCC Curacao 12.19 -68.96|TNCA Aruba 12.50 -70.02|TNCB Bonaire 12.13 -68.27|TNCM Sint Maarten 18.04 -63.11|SMJP Paramaribo 5.45 -55.19")
  .split("|").map(s => { const w = s.split(" "), lon = +w.pop(), lat = +w.pop(); return { code: w[0], city: w.slice(1).join(" "), lat, lon }; });
const km = (a, b) => { const r = Math.PI / 180, x = Math.sin((b.lat - a.lat) * r / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin((b.lon - a.lon) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(x)); };
const nearest = (p, max) => { let best = null, d = max; for (const a of APTS) { const k = km(p, a); if (k < d) { d = k; best = a; } } return best; };

// from start.js, as it is
const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o }), pill = (label, color, { icon, font = 15, ...o }) => HStack({ spacing: 6, clip: "capsule", ...o }, icon ? Icon(icon, { font: 17, weight: "semibold", color }) : null, t(label, font, "semibold", { color, padding: { trailing: icon ? 4 : 0 } }));
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    main: (label, action, args, o) => Button({ action, args, hidden: o?.hidden }, pill(label, ground, { height: 40, padding: { horizontal: 16 }, background: ink, ...o, hidden: undefined })),
    quiet: (label, action, args, o) => Button({ action, args, hidden: o?.hidden }, pill(label, ink, { height: 32, padding: { horizontal: 12 }, border: { color: { color: ink, opacity: 0.2 }, width: 1 }, ...o, hidden: undefined })),
    round: (icon, label, action, args, o) => Button({ action, args, hidden: o?.hidden }, Icon(icon, { label, font: 17, color: gray, width: 32, height: 32, ...o, hidden: undefined })),
    tile: (name, o = {}) => Icon(name, { font: 20, color: accent, width: 36, height: 36, background: well, cornerRadius: 12, ...o }),
    hero: (label, value, font = 34, o = {}) => VStack({ align: "leading", spacing: 2 }, t(label, 15, "regular", { color: gray }), t(value, font, "bold", { contentTransition: "numericText", accentable: true, ...o })),
    pair: (title, line, font = 15, o = {}) => VStack({ align: "leading", spacing: font > 13 ? 6 : 4, maxWidth: "infinity", frameAlign: "leading" }, t(title, font, "semibold", o), line ? t(line, font, "regular", { color: gray, ...o }) : null),
    chip: (value, font = 15, o = {}) => t(value, font, "bold", { color: ground, background: accent, cornerRadius: 10, height: 36, padding: { horizontal: 8 }, ...o }),
    box: (o, ...kids) => VStack({ align: "leading", spacing: 6, padding: 12, background: well, cornerRadius: 16, ...o }, kids),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };

const P = (light, dark) => ({ light, dark }), WIDE = { maxWidth: "infinity" }, LEFT = { ...WIDE, frameAlign: "leading" };
const S = system({ ground: P("#0E1A2B", "#0B1522"), well: P("#1C2C44", "#17253A"), ink: "#FFFFFF", gray: "#FFFFFFB3", accent: "#FFD24A", muted: "#FFFFFF8C" });
const { t, second, hero, pair, round, accent, muted, gray } = S, root = { ...S.root, align: "leading", spacing: 0 };

const count = (n, one, many = one + "s") => n + " " + (+n === 1 ? one : many);
const ago = ms => { const m = Math.max(0, Math.round(ms / 60000)); return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 2880 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " d ago"; };
const height = a => typeof a !== "number" ? "" : a >= 10000 ? "FL" + String(Math.round(a / 100)).padStart(3, "0") : Math.round(a / 100) * 100 + " ft";
// What one aircraft is doing now, in words
const statusOf = (reg, p, now) => {
  if (!p) return { kind: "none", short: "Not seen", title: "Not seen yet", line: "No signal since added" };
  const when = ago(now - p.at), apt = p.apt ? APTS.find(a => a.code === p.apt) : null;
  if (!p.ground && now - p.at < LIVE) return { kind: "up", short: height(p.alt) || "Airborne", title: "Airborne" + (p.alt != null ? " · " + height(p.alt) : ""),
    line: [p.cs, p.gs != null ? Math.round(p.gs) + " kt" : "", apt ? "near " + apt.code : ""].filter(Boolean).join(" · ") };
  if (p.ground) return { kind: "ground", short: "At " + (apt ? apt.code : "airport"), title: apt ? "At " + apt.code + " " + apt.city : "On the ground", line: "Seen " + when };
  return { kind: "lost", short: apt ? "Near " + apt.code : "Lost", title: apt ? "Last seen near " + apt.code : "Out of coverage", line: (p.alt != null ? height(p.alt) + " · " : "") + when };
};
const allStatus = ctx => REGS.map(reg => ({ reg, ...statusOf(reg, ctx.state.planes[reg], ctx.now) }));
const airborne = list => list.filter(s => s.kind === "up").length;

widget = {
  layout: 2,
  initialState: { planes: {}, log: [], checked: 0 },
  refreshMinutes: 15,
  async load(ctx) {
    const got = await Promise.all(REGS.map(async reg => {
      const r = await fetch(API + reg);
      if (!r.ok) throw new Error("HTTP " + r.status + " for aircraft lookup: " + (await r.text()).slice(0, 200));
      const j = await r.json();
      if (!j || !Array.isArray(j.ac)) throw new Error("No aircraft list in the reply");
      return [reg, j.ac.find(a => typeof a.lat === "number" && typeof a.lon === "number") || null];
    }));
    const s = ctx.state, planes = { ...s.planes }, log = [...(s.log || [])];
    for (const [reg, a] of got) {
      if (!a) continue;
      const prev = planes[reg], ground = a.alt_baro === "ground", pos = { lat: a.lat, lon: a.lon };
      const at = ctx.now - 1000 * (a.seen_pos ?? a.seen ?? 0), apt = nearest(pos, ground ? 15 : 150);
      const next = { lat: Math.round(a.lat * 100) / 100, lon: Math.round(a.lon * 100) / 100, ground, at, apt: apt ? apt.code : null,
        alt: ground || typeof a.alt_baro !== "number" ? null : a.alt_baro, gs: typeof a.gs === "number" ? a.gs : null, trk: typeof a.track === "number" ? a.track : null, cs: (a.flight || "").trim(), type: a.t || "" };
      if (!prev) log.push({ reg, at, kind: ground ? "first-ground" : "first-air", apt: next.apt });
      else if (prev.ground !== ground) log.push({ reg, at, kind: ground ? "landed" : "departed", apt: ground ? next.apt : prev.apt });
      planes[reg] = next;
    }
    s.planes = planes; s.log = log.slice(-20); s.checked = ctx.now;
  },
  actions: { async refresh(ctx) { await widget.load(ctx); } },
  leftOut: { small: ["refresh"] },

  render(ctx) {
    const f = ctx.family, list = allStatus(ctx), n = airborne(list);
    const color = k => k === "up" ? accent : k === "ground" ? S.ink : muted;
    const regChip = reg => t(reg, 15, "bold", { design: "monospaced", color: S.ground, background: accent, cornerRadius: 6, height: 26, width: 84 });
    const refresh = round("arrow-clockwise", "Refresh", "refresh", {}, { frameAlign: "topTrailing" });
    const regLine = s => HStack({ spacing: 8, ...LEFT }, t(s.reg, 13, "bold", { design: "monospaced", color: accent, fixedSize: true }), t(s.short, 13, "semibold", { color: color(s.kind) }));
    const shortLine = s => s.kind === "up" ? [s.line.split(" · ")[0], s.line.split(" · ")[1]].filter(Boolean).join(" · ") || "Airborne" : s.line;
    if (f === "small") return VStack(root, List({ id: "planes", spacing: 0 }, Header({ height: 32 }, t("Aircraft", 15, "semibold", { ...LEFT, minScale: 0.8 })),
      list.map(s => VStack({ align: "leading", spacing: 4, height: ctx.height - 72, ...LEFT },
        t(s.reg, 17, "bold", { design: "monospaced", color: accent }), t(s.short, 15, "semibold", { color: color(s.kind) }), Spacer(),
        second(s.kind === "up" ? shortLine(s) : s.kind === "none" ? "No signal yet" : ago(ctx.now - ctx.state.planes[s.reg].at), 13)))));
    if (f === "medium") return ZStack({ ...root, align: "topTrailing" },
      List({ id: "planes", spacing: 0 }, Header({ height: 32, padding: { trailing: 32 } }, t(count(n, "aircraft", "aircraft") + " airborne", 17, "semibold", { ...LEFT, minScale: 0.8, contentTransition: "numericText" })),
        list.map(s => Link(FR24(s.reg), VStack({ align: "leading", spacing: 4, height: Math.floor((ctx.height - 72) / 2), ...LEFT }, regLine(s), second(shortLine(s), 13))))),
      round("arrow-clockwise", "Refresh", "refresh", {}, { frameAlign: "trailing" }));
    const rows = h => list.map(s => Link(FR24(s.reg), HStack({ spacing: 12, height: h, ...LEFT }, regChip(s.reg),
      VStack({ align: "leading", spacing: 8, ...LEFT }, t(s.title, 15, "semibold", { color: color(s.kind) }), second(s.line, 15)))));
    const head = (withRefresh = true) => ZStack({ align: "topTrailing", ...FULL },
      List({ id: "planes", spacing: 0 }, Header({ height: 32, padding: { trailing: withRefresh ? 36 : 0 } }, t("Aircraft", 17, "semibold", { ...LEFT, minScale: 0.8 })), rows(56)), withRefresh ? refresh : null);
    const top = hero("Airborne now", n + " of " + REGS.length, f === "extraLarge" ? 48 : 34);
    const board = (r = true) => VStack({ align: "leading", spacing: 16, ...FULL }, top, head(r));
    if (f === "large") return VStack(root, board());
    if (f === "extraWide") return HStack({ ...root, align: "top", spacing: 32 }, VStack({ align: "leading", ...FULL }, board(false)),
      ZStack({ align: "topTrailing", ...FULL }, VStack({ align: "leading", spacing: 16, ...FULL }, fixes(ctx, list), movements(ctx, 4)), refresh));
    return VStack({ ...root, spacing: 16 }, VStack({ align: "leading", spacing: 16, height: 306 }, top, head()), fixes(ctx, list, 44), Spacer());
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => VStack({ spacing: 0 }, Icon("airplane-tilt", { font: 17, label: "Aircraft airborne" }), Text(airborne(allStatus(ctx)) + "/" + REGS.length, { font: 17, weight: "semibold", lineLimit: 1, minScale: 0.6 })),
    rectangular: ctx => VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" },
      allStatus(ctx).map((s, i) => Text(s.reg + " " + s.short, { font: 15, weight: i === 0 ? "semibold" : "regular", lineLimit: 1 }))),
    inline: ctx => Text(airborne(allStatus(ctx)) + " of " + REGS.length + " airborne"),
  },
};

// The last fix of each aircraft as a table: type, track, position
function fixes(ctx, list, rowH = 32) {
  const col = (s, w, o = {}) => t(s, 13, "regular", { color: gray, width: w, frameAlign: "leading", ...o });
  return VStack({ align: "leading", spacing: 0, ...LEFT },
    HStack({ spacing: 10, height: 32, ...LEFT }, t("Last fix", 17, "semibold", { width: 96, frameAlign: "leading" }), col("Type", 44, { color: muted }), col("Track", 44, { color: muted }), col("Seen", undefined, { color: muted, ...LEFT })),
    list.map(s => { const p = ctx.state.planes[s.reg];
      return HStack({ spacing: 10, height: rowH, ...LEFT }, t(s.reg, 13, "bold", { design: "monospaced", color: accent, width: 96, frameAlign: "leading" }),
        col(p?.type || "—", 44), col(p && !p.ground && p.trk != null ? Math.round(p.trk) + "°" : "—", 44), col(p ? ago(ctx.now - p.at) : "Not yet", undefined, LEFT)); }));
}

// Take-offs and landings that the widget saw, newest first
function movements(ctx, max) {
  const fmt = formatOf(ctx.locale, { weekday: "short", hour: "numeric", minute: "2-digit", hour12: ctx.units.hours === 12 });
  const say = e => { const a = e.apt || "?"; return e.kind === "landed" ? "Landed " + a : e.kind === "departed" ? "Left " + a
    : e.kind === "first-ground" ? "Seen at " + a : "Seen airborne"; };
  const items = [...(ctx.state.log || [])].reverse().slice(0, max);
  return VStack({ align: "leading", spacing: 0, ...(max > 1 ? FULL : LEFT) },
    t("Movements", 17, "semibold", { height: 32, ...LEFT }),
    items.length ? items.map(e => HStack({ spacing: 10, height: 32, ...LEFT },
      t(e.reg, 13, "bold", { design: "monospaced", color: accent, width: 96, frameAlign: "leading" }),
      t(say(e), 13, "semibold", { ...LEFT }), t(fmt.format(e.at), 13, "regular", { color: muted, fixedSize: true })))
      : VStack({ align: "leading", spacing: 6, ...LEFT }, second("None seen yet", 15)),
    max > 1 ? Spacer() : null);
}
