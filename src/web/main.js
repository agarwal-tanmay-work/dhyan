// Routes and the parts of the page that never change.

import { h } from "./dom.js";
import { check } from "./check.js";
import { home } from "./home.js";
import { notice } from "./notice.js";
import { results } from "./results.js";
import { INTERFACE, language, setLanguage, t } from "./strings.js";

const main = document.getElementById("main");

function mark() {
  const box = h("span", { "aria-hidden": "true" });
  box.innerHTML = '<svg width="34" height="30" viewBox="0 0 34 30"><path d="M2 8h30" stroke="currentColor" stroke-width="4.5"/><path d="M2 18h8.5M23.5 18H32" stroke="currentColor" stroke-width="4.5"/><path d="M13 27.5l4-8.5 4 8.5M17 19v8.5" fill="none" stroke="#c9182b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  return box;
}

function frame(page) {
  const link = (id, href) => h("a", { href, "aria-current": page === id ? "page" : null }, t(`nav.${id}`));
  document.documentElement.lang = language();
  document.querySelector(".skip").textContent = t("skip");
  document.getElementById("top").replaceChildren(
    h("a", { class: "brand", href: "#/" }, mark(), "Tulya"),
    h("nav", { class: "nav", "aria-label": t("nav.label") }, link("home", "#/"), link("check", "#/check"), link("results", "#/results")),
    h("select", { class: "pick", "aria-label": t("nav.language"), onchange: (e) => { setLanguage(e.target.value); show(); } },
      Object.entries(INTERFACE).map(([code, name]) => h("option", { value: code, selected: code === language() }, name))));
  document.getElementById("bottom").replaceChildren(
    h("strong", {}, t("foot.title")),
    h("p", {}, t("foot.model")),
    h("p", {}, t("foot.credit")));
}

async function show() {
  const [, page = "", id, code] = location.hash.split("/");
  const name = { check: "check", results: "results", notice: "notice" }[page] || "home";
  frame(name);
  try {
    const content = await { home, check, results, notice }[name](id, code);
    main.replaceChildren(...content);
    document.title = `${name === "home" ? t("title") : `${main.querySelector("h1").textContent} · Tulya`}`;
  } catch (problem) {
    console.error(problem);
    main.replaceChildren(h("div", { class: "wrap page-head" }, h("h1", {}, t("broken")), h("p", { class: "lead" }, t("broken.text")), h("p", {}, h("a", { href: "#/" }, t("back")))));
  }
  document.getElementById("tip").classList.remove("on");
}

let last = "";
addEventListener("hashchange", async () => {
  const [, page = "", id = ""] = location.hash.split("/");
  const same = `${page}/${id}` === last && page === "notice";
  last = `${page}/${id}`;
  const y = scrollY;
  await show();
  if (same) scrollTo(0, y); else { scrollTo(0, 0); main.focus({ preventScroll: true }); }
});
addEventListener("click", (event) => {
  const jump = event.target.closest("[data-scroll]");
  if (!jump) return;
  event.preventDefault();
  document.getElementById(jump.dataset.scroll).scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
});
show();
