// Check your own notice: paste, upload, load an example or give a PIB link.

import { h, load, post } from "./dom.js";
import { CODES, native, spoken } from "./languages.js";
import { key, leftOut, lines } from "./lines.js";
import { reader, verdict } from "./reader.js";
import { t } from "./strings.js";

// What is on the desk. Kept while the visitor moves around the site.
const desk = { original: { language: "", text: "" }, versions: [{ language: "", text: "" }], known: false, name: "tulya", title: "" };
let ownKey = "";                 // the visitor's own key lives in this variable only

const EXAMPLES = [
  ["pension", "2216718", ["ta"]],
  ["epfo", "2310811", ["bn", "ta"]],
  ["msp", "2260617", ["as"]],
];
const textOf = (points) => points.map((p) => p.text).join("\n");

export function openInCheck(report, codes) {
  desk.original = { language: report.language, text: textOf(report.points) };
  desk.versions = codes.map((c) => ({ language: report.versions[c].language, text: textOf(report.versions[c].points) }));
  desk.known = true;
  desk.name = report.id ? `pib-${report.id}` : "tulya";
  desk.title = report.title || "";
  location.hash = "#/check";
}

function fileButton(onText, onError) {
  const input = h("input", {
    type: "file", accept: ".txt,.docx,.odt,.pdf,.html,.htm,.md", "aria-label": t("check.upload"),
    onchange: async () => {
      const [file] = input.files;
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      button.classList.add("busy");
      const reply = await fetch("api/read", { method: "POST", body: form }).catch(() => null);
      const body = reply ? await reply.json().catch(() => ({})) : {};
      button.classList.remove("busy");
      input.value = "";
      if (reply && reply.ok) onText(body); else onError(typeof body.detail === "string" ? body.detail : t("check.failed"));
    },
  });
  const button = h("label", { class: "btn plain slim file" }, t("check.upload"), input);
  return button;
}

function languagePicker(text) {
  return h("select", { class: "pick", "aria-label": t("check.language"), onchange: (e) => { text.language = e.target.value; } },
    h("option", { value: "" }, t("check.auto")),
    CODES.map((c) => h("option", { value: c, selected: c === text.language }, `${spoken(c)} · ${native(c)}`)));
}

export function check() {
  const sheets = h("div", { class: "sheets" });
  const result = h("div", { "aria-live": "polite" });
  const problem = h("div", {});
  const hint = h("p", { class: "quiet small", style: "max-width:62ch" });

  const warn = (...content) => problem.replaceChildren(h("div", { class: "alert", role: "alert" }, ...content));
  const changed = () => { problem.replaceChildren(); };

  const sheet = (text, title, remove) => {
    const area = h("textarea", { spellcheck: "false", dir: "auto", "aria-label": title, placeholder: t(remove === undefined ? "check.paste.original" : "check.paste.version"), oninput: () => { text.text = area.value; changed(); } });
    area.value = text.text;
    return h("div", { class: "sheet" },
      h("div", { class: "sheet-head" }, h("h2", {}, title), languagePicker(text),
        fileButton((body) => { text.text = body.text; text.language = body.language || text.language; desk.known = false; draw(); }, (m) => warn(h("p", {}, m))),
        remove && h("button", { type: "button", class: "btn plain slim", onclick: remove }, t("check.remove"))),
      area);
  };

  function draw() {
    sheets.replaceChildren(
      sheet(desk.original, t("check.original")),
      ...desk.versions.map((v, i) => sheet(v, desk.versions.length > 1 ? t("check.version.n", { n: i + 1 }) : t("check.version"),
        desk.versions.length > 1 ? () => { desk.versions.splice(i, 1); draw(); } : null)));
    hint.textContent = desk.known ? t("check.known") : "";
  }

  async function example(id) {
    const found = EXAMPLES.find((e) => e[0] === id);
    result.replaceChildren();
    problem.replaceChildren();
    try {
      await fill(id, found);
    } catch {
      warn(h("p", {}, t("check.failed")));
    }
    draw();
  }

  async function fill(id, found) {
    if (found) {
      const report = await load(`api/notices/${found[1]}`);
      desk.original = { language: "en", text: textOf(report.points) };
      desk.versions = found[2].map((c) => ({ language: c, text: textOf(report.versions[c].points) }));
      Object.assign(desk, { known: true, name: `pib-${found[1]}`, title: report.title });
    } else if (id === "all22") {
      const sample = await load("sample22.json");
      Object.assign(desk, { original: { ...sample.original }, versions: sample.versions.map((v) => ({ ...v })), known: true, name: "sample-22", title: sample.title });
    } else {
      Object.assign(desk, { original: { language: "", text: "" }, versions: [{ language: "", text: "" }], known: false, name: "tulya", title: "" });
    }
  }

  const tries = [...EXAMPLES.map(([id]) => id), "all22"].map((id) =>
    h("button", { type: "button", class: "chip try", "aria-pressed": "false", "data-id": id, onclick: () => { press(id); example(id); } }, t(`example.${id}`)));
  const press = (id) => tries.forEach((chip) => chip.setAttribute("aria-pressed", String(chip.dataset.id === id)));

  const linkBox = h("input", { id: "pib", type: "url", inputmode: "url", placeholder: "https://pib.gov.in/PressReleasePage.aspx?PRID=…" });
  const fetchLink = h("button", {
    type: "button", class: "btn plain", onclick: async () => {
      if (!linkBox.value.trim()) return linkBox.focus();
      fetchLink.classList.add("busy");
      fetchLink.disabled = true;
      problem.replaceChildren();
      status.textContent = t("check.getting");
      const [ok, body] = await post("api/pib", { link: linkBox.value });
      fetchLink.classList.remove("busy");
      fetchLink.disabled = false;
      status.textContent = "";
      if (!ok) return warn(h("p", {}, typeof body.detail === "string" ? body.detail : t("check.failed")));
      press("");
      Object.assign(desk, { original: body.original, versions: body.versions, known: false, name: "pib", title: body.title });
      draw();
    },
  }, t("check.fetch"));

  const status = h("p", { class: "quiet small status", role: "status" });
  const run = h("button", {
    type: "button", class: "btn", onclick: async () => {
      const versions = desk.versions.filter((v) => v.text.trim());
      if (!desk.original.text.trim() || !versions.length) return warn(h("p", {}, t("check.empty")));
      run.classList.add("busy");
      run.disabled = true;
      problem.replaceChildren();
      status.textContent = t("check.busy");
      const [ok, body] = await post("api/check", { original: desk.original, versions, key: ownKey });
      run.classList.remove("busy");
      run.disabled = false;
      status.textContent = "";
      if (ok) return show(body);
      result.replaceChildren();
      if (body.code) return needModel(body);
      warn(h("p", {}, typeof body.detail === "string" ? body.detail : t("check.failed")));
    },
  }, t("check.run"));

  function needModel(body) {
    const box = h("input", { type: "password", autocomplete: "off", "aria-label": t("key.label"), placeholder: "sk-…", style: "min-height:44px;border:1px solid var(--ink-3);border-radius:4px;padding:8px 12px;flex:1 1 220px" });
    warn(
      h("p", {}, h("strong", {}, t("need.model", { n: body.sentences })), " ", body.reason),
      h("p", {}, t("need.known")),
      h("div", { class: "row" }, box, h("button", { type: "button", class: "btn slim", onclick: () => { ownKey = box.value.trim(); run.click(); } }, t("key.use"))),
      h("p", { class: "small" }, t("key.note")));
  }

  function show(report) {
    const codes = Object.keys(report.versions);
    const worst = codes.reduce((a, b) => (leftOut(report.versions[b]).length > leftOut(report.versions[a]).length ? b : a));
    const pane = h("div", {});
    const used = report.usage;
    const open = (code) => {
      const board = lines(report, { current: code, link: () => "#/check" });
      board.addEventListener("click", (event) => {
        const row = event.target.closest("a.line");
        if (row) { event.preventDefault(); open(row.dataset.code); }
      });
      pane.replaceChildren(
        h("div", { class: "wrap" }, h("div", { class: "board" }, board, key()),
          h("p", { class: "usage", style: "padding:0 0 22px" }, used.calls
            ? t("usage.calls", { calls: used.calls, sent: used.sent, tokens: used.tokens, known: used.known, seconds: used.seconds })
            : t("usage.none", { known: used.known + used.borrowed, seconds: used.seconds }),
          used.borrowed > 0 && h("span", {}, t("usage.borrowed", { n: used.borrowed })))),
        verdict(report, code),
        reader(report, code, { title: desk.title, name: desk.name }));
    };
    open(worst);
    result.replaceChildren(pane);
    pane.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }

  draw();
  return [
    h("div", { class: "wrap" },
      h("div", { class: "page-head" }, h("h1", {}, t("check.title")), h("p", { class: "lead" }, t("check.lead"))),
      h("div", { class: "desk-form" },
        h("div", { class: "start" },
          h("div", { class: "field wide", role: "group", "aria-labelledby": "try" },
            h("div", { class: "field-head" }, h("span", { id: "try" }, t("check.example")),
              h("button", { type: "button", class: "textbtn", onclick: () => { press(""); example(""); } }, t("check.clear"))),
            h("div", { class: "chips" }, tries)),
          h("div", { class: "field grow" }, h("label", { for: "pib" }, t("check.link")), linkBox),
          fetchLink),
        hint,
        sheets,
        h("div", { class: "run" }, run,
          h("button", { type: "button", class: "btn plain", onclick: () => { desk.versions.push({ language: "", text: "" }); draw(); } }, t("check.add")),
          status),
        problem)),
    result,
  ];
}
