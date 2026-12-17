// One official notice: its lines, and any version read against the original.

import { h, load } from "./dom.js";
import { spoken } from "./languages.js";
import { key, leftOut, lines } from "./lines.js";
import { reader, verdict } from "./reader.js";
import { openInCheck } from "./check.js";
import { t } from "./strings.js";

export async function notice(id, code) {
  const report = await load(`api/notices/${id}`);
  const codes = Object.keys(report.versions);
  const worst = codes.reduce((a, b) => (leftOut(report.versions[b]).length > leftOut(report.versions[a]).length ? b : a));
  const current = report.versions[code] ? code : worst;
  const version = report.versions[current];
  return [
    h("div", { class: "wrap" },
      h("div", { class: "page-head" },
        h("a", { class: "crumb quiet", href: "#/notices" }, `← ${t("back")}`),
        h("h1", { lang: "en" }, report.title),
        h("p", { class: "quiet" }, `${report.date} · `, h("a", { href: report.link, target: "_blank", rel: "noopener" }, t("source.original")), " · ",
          h("a", { href: version.link, target: "_blank", rel: "noopener" }, t("source.version", { language: spoken(current) })))),
      h("div", { class: "board" },
        lines(report, { current, link: (c) => `#/notice/${id}/${c}` }),
        key())),
    verdict(report, current, version.points_back && leftOut(version).length ? [t("points.back")] : []),
    reader(report, current, {
      title: report.title, name: `pib-${id}`, link: version.link,
      edit: () => openInCheck(report, [current]),
    }),
  ];
}
