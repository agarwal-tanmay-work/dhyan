// The lines: one row per language, one block per point the original makes.
// Where a version leaves a point out, its line breaks and a crow's foot marks the gap.

import { h } from "./dom.js";
import { base, native, spoken } from "./languages.js";
import { t } from "./strings.js";

const letters = (text) => (text.match(/\p{L}/gu) || []).length;

export function foot() { return h("i", { class: "foot", "aria-hidden": "true" }); }

/** How a version treats point i: there | check | missing, with headlines that repeat counted as there. */
export function state(version, i) {
  const status = version.source_status[i];
  return status === "repeat" ? "there" : status;
}

export const leftOut = (version) => version.counted.filter((i) => version.source_status[i] === "missing");

function saidIn(version, i) {
  const match = version.matches.find((m) => m.s.includes(i));
  return match ? match.t.map((j) => version.points[j].text).join(" ") : "";
}

/**
 * report: {language, points, versions}. options: {current, link(code), only: [codes], lead}
 * With lead, the current language comes first, straight under the original.
 */
export function lines(report, { current = null, link = null, only = null, lead = false } = {}) {
  const codes = (only || Object.keys(report.versions)).slice();
  const counted = report.versions[codes[0]].counted;
  const width = (i) => Math.sqrt(Math.max(letters(report.points[i].text), 12)).toFixed(2);
  const gaps = Object.fromEntries(codes.map((c) => [c, leftOut(report.versions[c]).length]));
  const first = (code) => (lead && code === current ? 0 : 1);
  codes.sort((a, b) => first(a) - first(b) || gaps[a] - gaps[b] || spoken(a).localeCompare(spoken(b)));

  const source = h("div", { class: "line line--source" },
    h("span", { class: "line-name" }, native(report.language)),
    h("span", { class: "line-track" }, counted.map((i) => h("i", { class: "seg", "data-i": i, style: `--w:${width(i)}` }))),
    h("span", { class: "line-count" }, t("points", { n: counted.length })));

  const rows = codes.map((code) => {
    const version = report.versions[code];
    const wrong = new Set(version.figures.flatMap((f) => f.s));
    const label = gaps[code] ? t("row.gap", { language: spoken(code), n: gaps[code], all: counted.length }) : t("row.all", { language: spoken(code) });
    return h(link ? "a" : "div", {
      class: "line", href: link && link(code), "data-code": code, "aria-label": label, "aria-current": code === current ? "true" : null,
    },
    h("span", { class: "line-name", lang: base(code) }, native(code)),
    h("span", { class: "line-track", "aria-hidden": "true" }, counted.map((i) => h("i", {
      class: `seg is-${state(version, i)}${wrong.has(i) ? " is-figure" : ""}`, "data-i": i, style: `--w:${width(i)}`,
    }))),
    h("span", { class: `line-count${gaps[code] || version.figures.length ? " bad" : ""}`, "aria-hidden": "true" },
      gaps[code] ? t("left.out", { n: gaps[code] }) : version.figures.length ? t("figure.count", { n: version.figures.length }) : t("all")));
  });

  const board = h("div", { class: "lines" }, source, rows);
  hover(board, report);
  return board;
}

/** Pointing at a block lights up the same point in every language and says what it is. */
function hover(board, report) {
  const tip = document.getElementById("tip");
  let last = null;
  const clear = () => {
    board.querySelectorAll(".is-hot").forEach((s) => s.classList.remove("is-hot"));
    tip.classList.remove("on");
    last = null;
  };
  board.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch") return;
    const seg = event.target.closest(".seg");
    if (!seg) return clear();
    if (seg !== last) {
      clear();
      last = seg;
      const i = Number(seg.dataset.i);
      const code = seg.closest(".line").dataset.code;
      board.querySelectorAll(`.seg[data-i="${i}"]`).forEach((s) => s.classList.add("is-hot"));
      const about = [h("strong", {}, report.points[i].text)];
      if (code) {
        const version = report.versions[code];
        const said = saidIn(version, i);
        about.push(state(version, i) === "missing"
          ? h("em", {}, t("gap.in", { language: spoken(code) }))
          : said && h("span", { lang: base(code), dir: "auto" }, said));
      }
      tip.replaceChildren(...about.filter(Boolean));
      tip.classList.add("on");
    }
    const box = tip.getBoundingClientRect();
    const x = Math.min(Math.max(12, event.clientX - box.width / 2), innerWidth - box.width - 12);
    const below = event.clientY + 24 + box.height < innerHeight;
    tip.style.left = `${x}px`;
    tip.style.top = `${below ? event.clientY + 22 : event.clientY - box.height - 16}px`;
  });
  board.addEventListener("pointerleave", clear);
}

export function key({ figures = true, check = true } = {}) {
  return h("div", { class: "key" },
    h("span", {}, h("i"), t("key.there")),
    h("span", {}, h("i", { class: "k-missing" }), t("key.missing")),
    check && h("span", {}, h("i", { class: "k-check" }), t("key.check")),
    figures && h("span", {}, h("b", { "aria-hidden": "true" }, "≠"), t("key.figure")));
}
