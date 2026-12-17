// The front page: one notice in 15 languages, then all the notices, then how it works.

import { h, load, marked } from "./dom.js";
import { base, native, spoken } from "./languages.js";
import { foot, key, leftOut, lines } from "./lines.js";
import { said } from "./reader.js";
import { language, t } from "./strings.js";

const SPECIMEN = { notice: "2216718", code: "ta", point: 12 };       // Atal Pension Yojana, Tamil
const ORDER = ["hi", "ur", "pa", "gu", "or", "as", "mni", "te", "kn", "ml", "ne", "mr", "bn", "bn-TR", "ta"];

/** Share of points each language carries, over all the notices it exists for. */
export function totals(notices) {
  const sum = {};
  for (const notice of notices) {
    for (const [code, v] of Object.entries(notice.versions)) {
      const s = (sum[code] ||= { carried: 0, of: 0, notices: 0 });
      s.carried += v.carried + v.to_check;
      s.of += notice.counted;
      s.notices += 1;
    }
  }
  return sum;
}

const share = (s) => Math.floor((100 * s.carried) / s.of);

function specimen(notice) {
  const version = notice.versions[SPECIMEN.code];
  // The left-out point in the reader's own language, if that official version has it.
  const own = notice.versions[language()] && said(notice, language(), SPECIMEN.point);
  return h("figure", { class: "specimen" },
    h("div", { class: "specimen-head" },
      h("h2", { style: "font-size:1.22rem;letter-spacing:-.01em" }, t("home.specimen")),
      key({ figures: false })),
    h("div", { class: "specimen-body" },
      lines(notice, { current: SPECIMEN.code, link: (code) => `#/notice/${notice.id}/${code}`, lead: true }),
      h("div", { class: "note" },
        h("span", { class: "tag" }, foot(), t("gap.in", { language: spoken(SPECIMEN.code) })),
        h("q", { lang: own ? language() : "en" }, (own || notice.points[SPECIMEN.point].text).replace(/^[^:]{0,40}:\s*/, "")),
        h("p", {}, t("home.note", { n: Object.values(notice.versions).filter((v) => ["there", "check"].includes(v.source_status[SPECIMEN.point])).length })),
        h("p", { style: "margin-top:12px" }, h("a", { href: `#/notice/${notice.id}/${SPECIMEN.code}` }, t("home.read", { n: leftOut(version).length }))))));
}

function grid(notices) {
  const sum = totals(notices);
  const codes = ORDER.filter((c) => sum[c]);
  const cell = (notice, code) => {
    const v = notice.versions[code];
    if (!v) return h("td", {}, h("span", { class: "quiet", title: t("grid.none") }, "·"));
    const out = notice.counted - v.carried - v.to_check;
    const part = out / notice.counted;
    const label = `${spoken(code)}: ${out ? t("left.out", { n: out }) : t("all")}${v.figures ? `, ${t("key.figure")}` : ""}`;
    return h("td", {}, h("a", { href: `#/notice/${notice.id}/${code}`, "aria-label": label, title: label },
      out ? h("span", { class: `cell-some${part > 0.5 ? " deep" : ""}`, style: `--share:${part.toFixed(2)}` }, v.figures ? `${out} ≠` : out)
        : v.figures ? h("span", { class: "cell-fig" }, "≠") : h("span", { class: "cell-all" })));
  };
  const box = h("div", { class: "grid-scroll", tabindex: "0", role: "region", "aria-label": t("grid.decision") },
    h("table", { class: "grid" },
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, t("grid.decision")), codes.map((c) => h("th", { scope: "col", lang: base(c), title: spoken(c) }, native(c))))),
      h("tbody", {}, notices.map((notice) => h("tr", {},
        h("th", { scope: "row" }, h("a", { href: `#/notice/${notice.id}`, lang: "en" }, notice.title.replace(/^Cabinet approves\s+(the\s+)?/i, "").replace(/^./, (c) => c.toUpperCase()))),
        codes.map((code) => cell(notice, code))))),
      h("tfoot", {}, h("tr", {}, h("th", { scope: "row" }, t("grid.share")),
        codes.map((c) => h("td", { class: share(sum[c]) < 90 ? "low" : null }, `${share(sum[c])}%`))))));
  // On a phone the table is wider than the screen: start at the end where the gaps are.
  requestAnimationFrame(() => { box.scrollLeft = box.scrollWidth; });
  return box;
}

/** About `room` characters of a long sentence around one figure, cut at spaces. */
function excerpt(text, figure, room = 190) {
  const at = text.indexOf(figure);
  if (text.length <= room) return [text, at];
  let from = Math.max(0, at - Math.round(room * 0.62));
  let to = Math.min(text.length, from + room);
  from = from && text.indexOf(" ", from) + 1;
  to = to < text.length ? text.lastIndexOf(" ", to) : to;
  const cut = `${from ? "… " : ""}${text.slice(from, to)}${to < text.length ? " …" : ""}`;
  return [cut, cut.indexOf(figure)];
}

function slipRow(slip) {
  const [text, at] = excerpt(slip.text.replace(/^\d+\.\s*·\s*/, ""), slip.source);
  return h("a", { class: "slip", href: `#/notice/${slip.notice}/${slip.language}` },
    h("span", { class: "slip-figs" }, slip.source, " ", h("small", {}, t("slip.became")), " ", h("s", {}, slip.target)),
    h("span", { lang: "en" }, marked(text, [[at, at + slip.source.length, "fig ok"]])),
    h("span", { class: "quiet" }, t("slip.votes", { language: spoken(slip.language), n: slip.agree.length })));
}

/** The mistakes that would mislead a reader most come first. A headline and its body count once. */
const FIRST = ["2295480 bn", "2245096 hi", "2323264 mni", "2260617 as 4.44", "2216718 mni", "2258111 mni", "2268342 mni"];

function slipList(slips) {
  const seen = new Set();
  const once = slips.filter((s) => {
    const key = `${s.notice} ${s.language} ${s.source}`;
    return !seen.has(key) && seen.add(key);
  });
  const rank = (s) => { const at = FIRST.findIndex((f) => `${s.notice} ${s.language} ${s.source}`.startsWith(f)); return at < 0 ? 99 : at; };
  once.sort((a, b) => rank(a) - rank(b));
  const rest = h("div", { hidden: true }, once.slice(FIRST.length).map(slipRow));
  const more = h("button", { type: "button", class: "btn plain", style: "margin-top:22px", onclick: () => { rest.hidden = false; more.remove(); } }, t("slips.all", { n: once.length }));
  return [once.length, h("div", {}, h("div", { class: "slips" }, once.slice(0, FIRST.length).map(slipRow), rest), more)];
}

function steps() {
  const line = (text, name = "") => h("mark", { class: name }, text);
  return h("ol", { class: "steps" },
    h("li", {}, h("div", { class: "demo" },
      // A real pair from IN22-Gen, down to the date in Ol Chiki digits.
      h("p", {}, line("The last date for applying online was 31.01.2020."), " ", line("The initial response has been very good.")),
      h("p", { lang: "sat" }, line("ᱚᱱᱞᱟᱭᱤᱱ ᱮᱯᱞᱟᱹᱭ ᱨᱮᱭᱟᱜ ᱢᱩᱪᱟᱹᱫ ᱢᱟᱹᱦᱤᱛᱽ ᱫᱚ ᱛᱟᱦᱮᱸᱠᱟᱱᱟ ᱓᱑ᱹ᱐᱑ᱹ᱒᱐᱒᱐ ᱾"), " ", line("ᱯᱩᱭᱞᱩ ᱛᱮᱞᱟ ᱫᱚ ᱟᱹᱰᱤ ᱢᱚᱡᱽ ᱜᱤ ᱛᱟᱦᱮᱸᱠᱟᱱᱟ ᱾"))),
    h("h3", {}, t("how.1")), h("p", {}, t("how.1.text"))),
    h("li", {}, h("div", { class: "demo" },
      h("p", {}, line("Apply by 31 March.", "hot")),
      h("p", { lang: "ta" }, line("மார்ச் 31-க்குள் விண்ணப்பிக்கவும்.", "hot")),
      h("p", { lang: "or" }, line("ମାର୍ଚ୍ଚ ୩୧ ସୁଦ୍ଧା ଆବେଦନ କରନ୍ତୁ।", "hot"))),
    h("h3", {}, t("how.2")), h("p", {}, t("how.2.text"))),
    h("li", {}, h("div", { class: "demo" },
      h("p", {}, line("85% of the cost is lent."), " ", line("85% of the loan is guaranteed.", "gone")),
      h("p", { lang: "hi" }, line("लागत का 85% ऋण मिलेगा।"))),
    h("h3", {}, t("how.3")), h("p", {}, t("how.3.text"))));
}

export async function home() {
  const [{ notices, slips }, first] = await Promise.all([load("api/notices"), load(`api/notices/${SPECIMEN.notice}`)]);
  const sum = totals(notices);
  const translations = notices.reduce((n, x) => n + Object.keys(x.versions).length, 0);
  const [wrong, list] = slipList(slips);
  const full = Object.values(sum).filter((s) => share(s) >= 99).length;
  return [
    h("section", { class: "hero wrap" },
      h("div", { class: "hero-head" },
        h("h1", {}, t("home.title")),
        h("div", {}, h("p", { class: "lead" }, t("home.lead")),
          h("div", { class: "row" },
            h("a", { class: "btn", href: "#/check" }, t("home.check")),
            h("a", { class: "btn plain", href: "#notices", "data-scroll": "notices" }, t("home.see", { n: notices.length }))))),
      specimen(first)),
    h("section", { class: "band", id: "notices" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" },
        h("h2", {}, t("grid.title", { n: notices.length, m: translations })),
        h("p", { class: "lead" }, t("grid.lead", { full, tamil: share(sum.ta), bengali: share(sum.bn) })),
        h("p", { class: "quiet small" }, t("grid.fair"))),
      grid(notices))),
    h("section", { class: "band desk" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("slips.title", { n: wrong })), h("p", { class: "lead" }, t("slips.lead"))),
      list)),
    h("section", { class: "band" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("how.title"))),
      steps())),
  ];
}
