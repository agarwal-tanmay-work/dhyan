// Routes and the parts of the page that never change.

import { audit, benchSet, home as benchHome, method } from "./bench.js";
import { desk, live, routes } from "./dhyan.js";
import { check } from "./check.js";
import { h } from "./dom.js";
import { home as notices } from "./home.js";
import { notice } from "./notice.js";
import { results } from "./results.js";
import { t } from "./strings.js";

const main = document.getElementById("main");

// #/route/argument/argument -> the page that draws it. The notices are Dhyan's first use.
const PAGES = {
  "": { draw: live, nav: "live" },
  desk: { draw: desk, nav: "desk" },
  routes: { draw: routes, nav: "routes" },
  audits: { draw: benchHome, nav: "audits" },
  bench: { draw: benchSet, nav: "audits" },
  audit: { draw: audit, nav: "audits" },
  method: { draw: method, nav: "audits" },
  notices: { draw: notices, nav: "notices", card: true },
  notice: { draw: notice, nav: "notices", card: true },
  check: { draw: check, nav: "notices", card: true },
  results: { draw: results, nav: "notices", card: true },
};

function mark() {
  const box = h("span", { "aria-hidden": "true" });
  box.innerHTML = '<svg width="30" height="26" viewBox="0 0 34 30"><path d="M2 8h30" stroke="currentColor" stroke-width="4.5"/><path d="M2 18h8.5M23.5 18H32" stroke="currentColor" stroke-width="4.5"/><path d="M13 27.5l4-8.5 4 8.5M17 19v8.5" fill="none" stroke="#ff4a1c" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  return box;
}

function frame(page) {
  const link = (id, href) => h("a", { href, "aria-current": page === id ? "page" : null }, t(`nav.${id}`));
  document.querySelector(".skip").textContent = t("skip");
  document.getElementById("top").replaceChildren(
    h("a", { class: "brand", href: "#/" }, mark(), "Dhyan", h("span", { class: "brand-sub" }, "on Param 2")),
    h("nav", { class: "nav", "aria-label": t("nav.label") },
      link("live", "#/"), link("desk", "#/desk"), link("routes", "#/routes"), link("audits", "#/audits"), link("notices", "#/notices")));
  document.getElementById("bottom").replaceChildren(
    h("strong", {}, t("foot.title")),
    h("p", {}, t("foot.model")),
    h("p", {}, "Dhyan (ध्यान) means attention. Example calls on this site were written by us; topic tests use MASSIVE by Amazon, CC BY 4.0."),
    h("p", {}, "Benchmarks: sarvamai/mmlu-indic and openai/MMMLU on Hugging Face, with cais/mmlu. Notices: Press Information Bureau, Government of India. Test set: IN22-Gen by AI4Bharat, CC BY 4.0. Type: Inter, Anek and Noto, SIL Open Font License."));
}

/** The notices pages were drawn as plain sections; give each one the card it sits on. */
function asCards(nodes) {
  for (const node of nodes) {
    if (node.nodeType === 1 && !node.classList.contains("card") && (node.classList.contains("wrap") || node.tagName === "SECTION")) {
      node.classList.add("card", "wrap");
    }
  }
  return nodes;
}

async function show() {
  const [, route = "", ...rest] = location.hash.split("/");
  const page = PAGES[route] || PAGES[""];
  frame(page.nav);
  try {
    const content = await page.draw(...rest);
    main.replaceChildren(...(page.card ? asCards(content) : content));
    const title = main.querySelector("h1");
    document.title = route === "" ? t("title") : `${title ? title.textContent : "Dhyan"} · Dhyan`;
  } catch (problem) {
    console.error(problem);
    main.replaceChildren(h("section", { class: "card wrap page-head" }, h("h1", {}, t("broken")), h("p", { class: "lead" }, t("broken.text")), h("p", {}, h("a", { href: "#/" }, "Back to the start"))));
  }
  document.getElementById("tip").classList.remove("on");
}

let last = "";
addEventListener("hashchange", async () => {
  const [, route = "", id = ""] = location.hash.split("/");
  const same = `${route}/${id}` === last && route === "notice";
  last = `${route}/${id}`;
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
