// How well it works: the numbers, where they come from, and what Dhyan cannot do.

import { h, load } from "./dom.js";
import { native, spoken } from "./languages.js";
import { t } from "./strings.js";

const percent = (x) => `${(100 * x).toFixed(x > 0.995 || x < 0.1 ? 1 : 0)}%`.replace("100.0%", "100%");

function plot(results) {
  const codes = Object.keys(results.by_language).sort((a, b) => results.by_language[b].tulya.f1 - results.by_language[a].tulya.f1);
  const dot = (name, value) => h("i", { class: `dot ${name}`, style: `left:${100 * value}%` });
  return h("div", { class: "plot", role: "img", "aria-label": t("plot.label") },
    h("div", { class: "plot-row axis" }, h("span"), h("div", { class: "plot-track" }, [0, 0.25, 0.5, 0.75, 1].map((x) => h("span", { style: `left:${100 * x}%` }, `${100 * x}%`))), h("span")),
    codes.map((code) => {
      const row = results.by_language[code];
      return h("div", { class: "plot-row", title: `${spoken(code)}: Dhyan ${percent(row.tulya.f1)}, ${t("plot.nearest")} ${percent(row.nearest.f1)}, ${t("plot.keyword")} ${percent(row.keyword.f1)}` },
        h("span", {}, spoken(code)),
        h("div", { class: "plot-track" }, dot("keyword", row.keyword.f1), dot("nearest", row.nearest.f1), dot("tulya", row.tulya.f1)),
        h("span", { class: "num" }, percent(row.tulya.f1)));
    }));
}

export async function results() {
  const r = await load("results.json");
  const o = r.seeded.overall;
  const slips = Object.values(r.slips).reduce((a, x) => [a[0] + x.caught, a[1] + x.tried], [0, 0]);
  const row = (name, x, extra) => h("tr", {}, h("th", { scope: "row" }, name), h("td", { class: "num" }, percent(x.found)), h("td", { class: "num" }, percent(x.right)), h("td", {}, extra));
  return [
    h("div", { class: "wrap" },
      h("div", { class: "page-head" }, h("h1", {}, t("results.title")), h("p", { class: "lead" }, t("results.lead"))),
      h("div", { class: "facts", style: "margin-bottom:clamp(54px,9vh,104px)" },
        h("div", { class: "fact" }, h("b", {}, percent(o.tulya.found)), h("p", {}, t("fact.found", { gaps: o.tulya.gaps.toLocaleString("en-IN") }))),
        h("div", { class: "fact" }, h("b", {}, percent(o.tulya.right)), h("p", {}, t("fact.right"))),
        h("div", { class: "fact" }, h("b", {}, `${r.review.alarms_right} / ${r.review.alarms}`), h("p", {}, t("fact.real", { versions: r.review.versions, found: r.review.gaps_found, gaps: r.review.gaps }))))),
    h("section", { class: "band" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("plot.title")), h("p", { class: "lead" }, t("plot.lead"))),
      h("div", { class: "key", style: "margin-bottom:14px" },
        h("span", {}, h("i", { class: "dot tulya", style: "position:static;transform:none;height:14px;width:14px" }), "Dhyan"),
        h("span", {}, h("i", { class: "dot nearest", style: "position:static;transform:none;height:11px;width:11px" }), t("plot.nearest")),
        h("span", {}, h("i", { class: "dot keyword", style: "position:static;transform:none;height:10px;width:10px" }), t("plot.keyword"))),
      plot(r.seeded))),
    h("section", { class: "band desk" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("table.title")), h("p", { class: "lead" }, t("table.lead"))),
      h("div", { class: "grid-scroll" }, h("table", { class: "plain-table", style: "min-width:620px" },
        h("thead", {}, h("tr", {}, h("th", { scope: "col" }, t("table.method")), h("th", { scope: "col", class: "num" }, t("table.found")), h("th", { scope: "col", class: "num" }, t("table.right")), h("th", { scope: "col" }, t("table.what")))),
        h("tbody", {}, row("Dhyan", o.tulya, t("method.tulya")), row(t("plot.nearest"), o.nearest, t("method.nearest")), row(t("plot.keyword"), o.keyword, t("method.keyword")), row(t("method.length.name"), o.length, t("method.length"))))))),
    h("section", { class: "band" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("figures.title")), h("p", { class: "lead" }, t("figures.lead", { caught: percent(slips[0] / slips[1]), tried: slips[1].toLocaleString("en-IN") }))),
      h("table", { class: "plain-table", style: "max-width:620px" },
        h("thead", {}, h("tr", {}, h("th", { scope: "col" }, t("figures.kind")), h("th", { scope: "col", class: "num" }, t("figures.noticed")))),
        h("tbody", {}, Object.entries(r.slips).map(([kind, x]) => h("tr", {}, h("th", { scope: "row", style: "font-weight:450" }, t(`slip.${kind}`)), h("td", { class: "num" }, percent(x.caught / x.tried)))))))),
    h("section", { class: "band" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("model.title")), h("p", { class: "lead" }, t("model.lead"))),
      h("table", { class: "plain-table", style: "max-width:620px" },
        h("thead", {}, h("tr", {}, h("th", { scope: "col" }, t("model.pair")), h("th", { scope: "col", class: "num" }, t("model.raw")), h("th", { scope: "col", class: "num" }, t("model.fixed")))),
        h("tbody", {}, [["mni", "sat", "ks"].map((c) => [t("model.with", { language: spoken(c) }), r.model[c]]), [[t("model.all", { n: r.model.pairs }), r.model.all]]].flat().map(([name, x]) =>
          h("tr", {}, h("th", { scope: "row", style: "font-weight:450" }, name), x.map((v) => h("td", { class: "num" }, (100 * v).toFixed(1))))))))),
    h("section", { class: "band" }, h("div", { class: "wrap" },
      h("div", { class: "band-head" }, h("h2", {}, t("limits.title"))),
      h("ul", { class: "limits" }, [1, 2, 3, 4].map((n) => h("li", {}, h("h3", {}, t(`limit.${n}`)), h("p", {}, t(`limit.${n}.text`))))))),
  ];
}
