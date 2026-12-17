// Two versions of a notice side by side, lined up by meaning, with the gaps shown in place.

import { h, marked, save } from "./dom.js";
import { foot, leftOut, state } from "./lines.js";
import { base, direction, native, spoken } from "./languages.js";
import { language, t } from "./strings.js";

const CHIPS = 6;                 // languages offered for a left-out point before "more"
const ASCII = (text) => text.replace(/\p{Nd}/gu, (d) => {
  let zero = d.codePointAt(0);
  while (/\p{Nd}/u.test(String.fromCodePoint(zero - 1)) && d.codePointAt(0) - zero < 9) zero -= 1;
  return String(d.codePointAt(0) - zero);
});

/** Where a figure (given in 0-9) stands in a text that may use any script's digits. */
function find(text, figure, name) {
  const plain = ASCII(text);
  const at = plain.indexOf(figure);
  return at >= 0 && plain.length === text.length ? [[at, at + figure.length, name]] : [];
}

/** Rows in reading order: {kind: pair|missing|repeat|label|extra, s: [...], t: [...], match, clash, absent} */
export function rows(report, code) {
  const version = report.versions[code];
  const done = new Set();
  const list = [];
  report.points.forEach((point, i) => {
    if (done.has(i)) return;
    const match = version.matches.find((m) => m.s.includes(i));
    if (match) {
      match.s.forEach((k) => done.add(k));
      const about = (alerts) => alerts.filter((f) => f.s.some((k) => match.s.includes(k)));
      list.push({ kind: "pair", s: match.s, t: match.t, match, clashes: about(version.figures), absent: about(version.absent).flatMap((f) => f.figures) });
    } else {
      list.push({ kind: version.source_status[i], s: [i], t: [] });
    }
  });
  const placed = new Set(list.flatMap((row) => row.t));
  version.points.forEach((point, j) => {
    if (placed.has(j)) return;
    let after = -1;
    for (let k = j - 1; k >= 0 && after < 0; k -= 1) after = list.findIndex((row) => row.t.includes(k));
    list.splice(after + 1, 0, { kind: point.heading ? "label" : "extra", s: [], t: [j] });
    placed.add(j);
  });
  return list;
}

/** What a version says for point i, in its own words. */
export function said(report, code, i) {
  const match = report.versions[code].matches.find((m) => m.s.includes(i));
  return match ? match.t.map((j) => report.versions[code].points[j].text).join(" ") : "";
}

/** The right-hand side of a left-out point: where else it can be read, and how it was said before. */
function gap(report, code, i) {
  const version = report.versions[code];
  const elsewhere = Object.keys(report.versions).filter((c) => c !== code && report.versions[c].source_status[i] === "there" && said(report, c, i));
  const first = ["hi", "te", "kn", "ml", "mr", "bn"];
  first.unshift(language());
  elsewhere.sort((a, b) => (first.indexOf(a) + 99) % 99 - (first.indexOf(b) + 99) % 99);
  const shown = h("p", { class: "other", hidden: true });
  const chips = elsewhere.map((c) => h("button", {
    class: "chip", type: "button", lang: base(c), "aria-pressed": "false", title: spoken(c),
    onclick: (event) => {
      const on = event.currentTarget.getAttribute("aria-pressed") !== "true";
      chips.forEach((chip) => chip.setAttribute("aria-pressed", "false"));
      event.currentTarget.setAttribute("aria-pressed", String(on));
      shown.hidden = !on;
      shown.lang = base(c);
      shown.dir = direction(c);
      shown.textContent = on ? said(report, c, i) : "";
    },
  }, native(c)));
  // A reader of Hindi sees the Hindi version of the point at once.
  chips[elsewhere.indexOf(language())]?.click();
  const more = h("button", { class: "chip", type: "button", onclick: () => { chips.forEach((chip) => { chip.hidden = false; }); more.remove(); } }, t("more", { n: chips.length - CHIPS }));
  chips.forEach((chip, n) => { chip.hidden = chips.length > CHIPS + 1 && n >= CHIPS; });
  const before = version.before[i] || [];
  return h("div", { class: "gap" },
    h("p", { class: "gap-title" }, foot(), t("gap.in", { language: spoken(code) })),
    chips.length > 0 && h("div", { class: "chips" }, h("span", { class: "small" }, t("read.in")), chips, chips.length > CHIPS + 1 && more),
    shown,
    before.length > 0 && h("div", { class: "before small" },
      h("span", {}, t("before", { language: spoken(code) })),
      before.map((b) => h("p", { class: "other" },
        h("span", { lang: base(code), dir: direction(code) }, b.said), " ",
        h("a", { class: "quiet", href: `#/notice/${b.notice}/${code}` }, t("before.source"))))));
}

/** Does a person need to look at this row? */
function toCheck(version, r) {
  return r.kind === "pair" && (r.clashes.length > 0 || r.absent.length > 0 || r.s.some((i) => state(version, i) === "check"));
}

const listed = (figures) => figures.slice(0, 3).join(", ") + (figures.length > 3 ? ` ${t("and.more", { n: figures.length - 3 })}` : "");

function row(report, code, r) {
  const version = report.versions[code];
  const left = r.s.map((i) => report.points[i]);
  const right = r.t.map((j) => version.points[j]);
  const head = left.some((p) => p.block < 0) || (!left.length && right.some((p) => p.block < 0));
  const label = r.kind === "label" || (left.length > 0 && left.every((p) => p.heading));
  const missing = r.kind === "missing";
  const clashes = r.clashes || [];
  const absent = r.absent || [];
  const source = left.map((p) => p.text).join(" ");
  const text = right.map((p) => p.text).join(" ");

  const original = h("div", { lang: base(report.language), dir: direction(report.language) },
    left.length
      ? h("p", { class: missing ? "said" : null }, marked(source, [...clashes.map((c) => c.source), ...absent].flatMap((f) => find(source, f, "fig ok"))))
      : h("p", { class: "only" }, t("only.in", { language: spoken(code) })));

  const translation = missing
    ? gap(report, code, r.s[0])
    : h("div", {},
      right.length > 0 && h("p", { lang: base(code), dir: direction(code) }, marked(text, clashes.flatMap((c) => find(text, c.target, "fig")))),
      r.kind === "repeat" && h("p", { class: "only" }, t("repeat")),
      r.match && r.s.some((i) => state(version, i) === "check") && h("p", { class: "flag" }, t("check.note")),
      clashes.map((c) => h("p", { class: "flag red" }, clashText(c, code))),
      absent.length > 0 && h("p", { class: "flag" }, t("absent", { figures: listed(absent), language: spoken(code) })));

  return h("div", { class: `cols pair is-${r.kind}${head ? " is-head" : ""}${label ? " is-label" : ""}`, id: r.s.length ? `p${r.s[0]}` : null }, original, translation);
}

function clashText(c, code) {
  return t(c.agree.length ? "clash.votes" : "clash", { source: c.source, target: c.target, n: c.agree.length, language: spoken(code) });
}

/** Left-out points, the ones with an amount, a date or another figure first. */
export function ranked(report, code) {
  const figures = (i) => (report.points[i].figures ? 0 : 1);
  return leftOut(report.versions[code]).sort((a, b) => figures(a) - figures(b) || a - b);
}

export function plainReport(report, code, title = "", link = "") {
  const version = report.versions[code];
  const out = ranked(report, code);
  const lines = [title, t("copy.head", { language: spoken(code), n: out.length, all: version.counted.length }), ""].filter((x, i) => i || x);
  out.forEach((i, n) => lines.push(`${n + 1}. ${report.points[i].text}`));
  version.figures.forEach((f) => lines.push(`≠ ${clashText(f, code)} ${report.points[f.s[0]].text}`));
  version.absent.forEach((f) => lines.push(`? ${t("absent", { figures: listed(f.figures), language: spoken(code) })} ${report.points[f.s[0]].text}`));
  if (link) lines.push("", link);
  return lines.join("\n");
}

/** Clean sentence pairs, ready for a translation memory or for training. */
export function pairs(report, code) {
  const version = report.versions[code];
  return version.matches
    .filter((m) => m.score >= 0.6 && !version.figures.some((f) => f.s.some((i) => m.s.includes(i))))
    .map((m) => ({ source: m.s.map((i) => report.points[i].text).join(" "), target: m.t.map((j) => version.points[j].text).join(" "), score: m.score }));
}

const xml = (text) => text.replace(/[<>&"]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" })[c]);

export function saveTmx(report, code, name) {
  const units = pairs(report, code).map((p) => `<tu><prop type="x-similarity">${p.score}</prop>`
    + `<tuv xml:lang="${base(report.language)}"><seg>${xml(p.source)}</seg></tuv><tuv xml:lang="${base(code)}"><seg>${xml(p.target)}</seg></tuv></tu>`);
  save(`${name}-${code}.tmx`, `<?xml version="1.0" encoding="UTF-8"?>\n<tmx version="1.4"><header creationtool="Dhyan" creationtoolversion="1.0" `
    + `datatype="plaintext" segtype="sentence" adminlang="en" srclang="${base(report.language)}" o-tmf="Dhyan"/><body>\n${units.join("\n")}\n</body></tmx>\n`, "application/xml");
}

/** The reader with its tabs and tools. */
export function reader(report, code, { title = "", name = "tulya", link = "", edit = null } = {}) {
  const version = report.versions[code];
  const all = rows(report, code);
  const gaps = all.filter((r) => r.kind === "missing" && version.counted.includes(r.s[0])).length;
  const look = all.filter((r) => toCheck(version, r)).length;
  const body = h("div", { class: "reader" });
  const views = [
    ["all", t("tab.all"), () => true],
    ["gaps", t("tab.gaps", { n: gaps }), (r) => r.kind === "missing"],
    ["look", t("tab.look", { n: look }), (r) => toCheck(version, r)],
  ].filter(([id]) => id === "all" || (id === "gaps" ? gaps : look));
  const show = (id) => {
    const keep = views.find((v) => v[0] === id)[2];
    tabs.forEach((tab) => tab.setAttribute("aria-pressed", String(tab.dataset.id === id)));
    body.replaceChildren(
      h("div", { class: "cols cols-head" }, h("span", {}, native(report.language)), h("span", { lang: base(code) }, native(code))),
      ...all.filter(keep).map((r) => row(report, code, r)));
  };
  const tabs = views.map(([id, label]) => h("button", { type: "button", "data-id": id, onclick: () => show(id) }, label));
  const copy = h("button", {
    type: "button", class: "btn plain slim", onclick: async () => {
      const text = plainReport(report, code, title, link);
      try { await navigator.clipboard.writeText(text); copy.textContent = t("copied"); } catch { save(`${name}-${code}.txt`, text); }
      setTimeout(() => { copy.textContent = t("copy"); }, 2200);
    },
  }, t("copy"));
  show("all");
  return h("section", { class: "wrap", id: "reader" },
    h("div", { class: "tools" },
      views.length > 1 ? h("div", { class: "tabs", role: "group", "aria-label": t("tabs") }, tabs) : h("span"),
      h("div", { class: "row" },
        edit && h("button", { type: "button", class: "btn plain slim", onclick: edit }, t("edit")),
        copy,
        h("button", { type: "button", class: "btn plain slim", title: t("tmx.hint"), onclick: () => saveTmx(report, code, name) }, t("tmx")))),
    body);
}

/** One sentence that says what this version costs its reader, and the list behind it. */
export function verdict(report, code, extra = []) {
  const version = report.versions[code];
  const n = leftOut(version).length;
  const all = version.counted.length;
  const language = spoken(code);
  const figures = leftOut(version).filter((i) => report.points[i].figures).length;
  return h("div", { class: "verdict" }, h("div", { class: "wrap" },
    h("h2", {}, n ? t("verdict.gap", { language, n, all }) : version.figures.length ? t("verdict.figure", { language, all, n: version.figures.length }) : t("verdict.all", { language, all })),
    h("ul", {},
      figures > 0 && h("li", {}, t("verdict.figures", { n: figures })),
      version.to_check > 0 && h("li", {}, t("verdict.check", { n: version.to_check })),
      version.figures.map((f) => h("li", {}, clashText(f, code))),
      version.absent.length > 0 && h("li", {}, t("verdict.absent", { n: version.absent.length })),
      extra.map((line) => h("li", {}, line)))));
}
