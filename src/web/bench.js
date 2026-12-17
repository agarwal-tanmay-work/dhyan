// The benchmark pages: the front page, one page per translated benchmark, and "audit your own".

import { h, load, post, save } from "./dom.js";
import { native, spoken } from "./languages.js";
import { sphere } from "./sphere.js";

const LETTERS = "ABCDEFGHIJ";
const number = (n) => n.toLocaleString("en-IN");
const percent = (part, whole) => `${((100 * part) / whole).toFixed(1)}%`;
const LEVEL_WORDS = { broken: "Broken", weakened: "Weakened", check: "Worth a look", clean: "No problem found" };
const KIND_WORDS = {
  "key-collapsed": "Right answer reads like a wrong one", collapsed: "Two wrong options read the same",
  "same-meaning": "Two options mean the same", order: "Options out of order", figure: "Number lost or changed",
  date: "Fraction turned into a date", garbled: "Translation repeats itself", cut: "Part of the question missing",
  drift: "Question drifted in meaning", english: "Left in English", count: "Options missing", empty: "Empty field",
};
const icon = (path) => {
  const box = h("span", { "aria-hidden": "true" });
  box.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
  return box.firstChild;
};
const ICONS = {
  swap: '<path d="M7 7h11l-3-3M17 17H6l3 3"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  check: '<path d="M5 12.5l4.2 4.2L19 7"/>',
  down: '<path d="M12 4v12M6 11l6 6 6-6M5 20h14"/>',
};

function setName(set) {
  return `${spoken(set.language)} · ${set.source === "openai" ? "human" : "machine"}`;
}

// ------------------------------------------------------------------ one item, English beside the translation

/** Which options an issue points at: "AB" → [0, 1]. */
const pointsAt = (where) => [...where].map((c) => LETTERS.indexOf(c)).filter((i) => i >= 0);

export function itemCard(item, { showId = true } = {}) {
  const bad = new Set(item.issues.filter((i) => i.level !== "check").flatMap((i) => pointsAt(i.where)));
  const side = (label, text, language, mark) => h("div", { class: "qa-side" },
    h("h4", {}, label),
    h("p", { class: "qa-q", lang: language, dir: "auto" }, text.question),
    h("ol", { class: "opts" }, text.options.map((o, i) => h("li", { class: `opt${i === item.answer ? " right" : ""}${mark && bad.has(i) ? " bad" : ""}` },
      h("b", { "aria-label": i === item.answer ? `${LETTERS[i]}, the right answer` : LETTERS[i] }, LETTERS[i]),
      h("span", { lang: language, dir: "auto" }, o)))));
  const language = item.id.split(":")[0].split("-").pop();
  return h("article", { class: "qa" },
    h("div", { class: "qa-head" },
      h("span", { class: `level ${item.level}` }, LEVEL_WORDS[item.level]),
      showId && h("span", { class: "quiet" }, `${item.id}${item.subject ? ` · ${item.subject.replaceAll("_", " ")}` : ""}`)),
    item.issues.length > 0 && h("div", { class: "issues" }, item.issues.map((i) => h("span", { class: `issue ${i.level}`, title: i.detail }, KIND_WORDS[i.kind] || i.kind))),
    item.issues.some((i) => i.detail) && h("div", { class: "evidence" }, item.issues.filter((i) => i.detail).map((i) => h("span", { lang: language, dir: "auto" }, `${KIND_WORDS[i.kind] || i.kind}: ${i.detail}`))),
    h("div", { class: "qa-cols" }, side("English", item.english, "en", false), side(spoken(language), item.translated, language, true)));
}

// ------------------------------------------------------------------ the front page

function share(set) {
  return set.rules.broken / set.rules.items;
}

function chart(index) {
  const rows = [...index.sets].sort((a, b) => share(b) - share(a));
  const top = Math.max(...rows.map(share));
  const scale = (Math.ceil((top * 100) / 3) * 3) / 100;
  return h("div", { class: "share", role: "list" },
    rows.map((set, k) => h("a", {
      class: `share-row${set.source === "openai" ? " human" : ""}${k === 0 ? " worst" : ""}`, role: "listitem", href: `#/bench/${set.id}`,
      "aria-label": `${setName(set)}: ${number(set.rules.broken)} of ${number(set.rules.items)} questions broken`,
    },
    h("span", { class: "share-name" }, h("span", { lang: set.language }, native(set.language)), h("small", {}, setName(set))),
    h("span", { class: "share-track" }, h("span", { class: "share-bar", style: `width:${(100 * share(set)) / scale}%` })),
    h("span", { class: "share-value" }, percent(set.rules.broken, set.rules.items)))),
    h("div", { class: "share-axis", "aria-hidden": "true" }, h("span"), h("div", {}, [0, 1, 2, 3].map((k) => h("span", {}, `${Math.round((scale * 100 * k) / 3)}%`))), h("span")));
}

export async function home() {
  const index = await load("api/bench");
  const machine = index.sets.filter((s) => s.source === "sarvam");
  const byId = Object.fromEntries(index.sets.map((s) => [s.id, s]));
  const worst = [...machine].sort((a, b) => share(b) - share(a))[0];
  const human = index.sets.filter((s) => s.source === "openai");
  const humanBroken = human.reduce((n, s) => n + s.rules.broken, 0);
  const humanItems = human.reduce((n, s) => n + s.rules.items, 0);
  const machineBroken = machine.reduce((n, s) => n + s.rules.broken, 0);
  const machineItems = machine.reduce((n, s) => n + s.rules.items, 0);
  const moral = (byId["sarvam-ta"].broken_subjects || {}).moral_scenarios || 0;

  const canvas = h("canvas", { role: "img", "aria-label": "A sphere of dots, one for each question; the red ones are broken in translation" });
  const big = h("b", {});
  const what = h("span", {});
  const picker = h("select", { class: "pick", "aria-label": "Language of the translated benchmark" },
    machine.map((s) => h("option", { value: s.id, selected: s.id === worst.id }, `${spoken(s.language)} · ${native(s.language)}`)));
  const words = ["Translated.", "Tested.", "Trusted?"].map((w, i) => h("span", { class: i === 2 ? "on" : "" }, w));
  let globe = null;
  const showSet = () => {
    const set = byId[picker.value];
    big.textContent = percent(set.rules.broken, set.rules.items);
    what.textContent = `of ${spoken(set.language)} MMLU questions are broken in translation: ${number(set.rules.broken)} of ${number(set.rules.items)}`;
    if (globe) globe.set(share(set));
  };
  picker.addEventListener("change", showSet);
  requestAnimationFrame(() => { globe = sphere(canvas, share(byId[picker.value])); showSet(); });
  showSet();

  return [
    h("section", { class: "card hero wrap" },
      h("div", { class: "hero-text" },
        h("span", { class: "eyebrow" }, "Built on BharatGen's Param 2 Embedding"),
        h("h1", { class: "stack" }, words),
        h("p", { class: "lead" }, "Indian language AI is measured on tests translated from English. Dhyan checks every translated question against its original, and finds the ones that no longer test the same thing."),
        h("div", { class: "row" },
          h("a", { class: "btn", href: `#/bench/${worst.id}` }, "See the broken questions", icon(ICONS.arrow)),
          h("a", { class: "btn plain", href: "#/audit" }, "Check your own"))),
      h("figure", { class: "sphere" }, h("div", { class: "sphere-ball" }, canvas),
        h("figcaption", { class: "sphere-read" }, big, what,
          h("span", { class: "pair-pick" },
            h("span", { class: "fixed" }, h("span", { class: "flag" }, "EN"), "English"),
            h("span", { class: "round", "aria-hidden": "true" }, icon(ICONS.swap)), picker)))),

    h("section", { class: "wrap facts" },
      h("div", { class: "fact hot" }, h("b", {}, number(worst.rules.broken)),
        h("p", {}, `questions of the ${spoken(worst.language)} MMLU that Sarvam published are broken in translation: ${percent(worst.rules.broken, worst.rules.items)} of the test. A model that knows every answer still cannot get them right.`),
        h("a", { class: "btn slim plain", href: `#/bench/${worst.id}` }, "Read them")),
      h("div", { class: "fact" }, h("b", {}, number(moral)),
        h("p", {}, "moral-scenario questions, every one of them, are broken in Tamil and in Kannada. English offers four answers: Wrong, Wrong · Wrong, Not wrong · Not wrong, Wrong · Not wrong, Not wrong. Both translations collapse them into two texts, so the right answer reads exactly like a wrong one."),
        h("a", { class: "btn slim plain", href: "#/bench/sarvam-ta/key-collapsed" }, "See one")),
      h("div", { class: "fact" }, h("b", {}, `${((100 * machineBroken) / machineItems).toFixed(1)}%`, h("small", {}, ` vs ${((100 * humanBroken) / humanItems).toFixed(1)}%`)),
        h("p", {}, "of the machine-translated questions are broken, over 10 languages, against the human translation OpenAI published in Hindi and Bengali. That one has faults too: fractions that a spreadsheet turned into dates."),
        h("a", { class: "btn slim plain", href: "#/bench/openai-hi/date" }, "See the dates"))),

    h("section", { class: "card wrap" },
      h("div", { class: "card-head" },
        h("div", {}, h("h2", {}, "Two translated MMLUs, audited question by question"),
          h("p", { class: "lead" }, `${number(index.sets.reduce((n, s) => n + s.rules.items, 0))} translated questions in 10 Indian languages. Each bar is the share of questions whose translation is broken. Choose a row to read them.`)),
        h("div", { class: "legend" }, h("span", {}, h("i"), "Machine translation (Sarvam)"), h("span", {}, h("i", { class: "human" }), "Human translation (OpenAI)"))),
      chart(index)),

    h("section", { class: "card wrap" },
      h("div", { class: "card-head" }, h("div", {}, h("h2", {}, "How Dhyan checks a question"),
        h("p", { class: "lead" }, "No language model reads the questions. Rules compare what can be counted, and Param 2 Embedding compares what each option means, across languages."))),
      h("ol", { class: "steps" },
        h("li", {}, h("h3", {}, "Pair every field"), h("p", {}, "The translated question and each option are set beside their English originals, row by row.")),
        h("li", {}, h("h3", {}, "Count what must not change"), h("p", {}, "Options that became the same text, numbers that went missing, fractions turned into dates, text that repeats itself or stops half way.")),
        h("li", {}, h("h3", {}, "Compare meanings with Param 2"), h("p", {}, "Each translated option should be closest to its own English option. If not, the answer key may point to the wrong one. Two options that mean the same no longer offer a choice."))),
      h("p", { style: "margin-top:20px" }, h("a", { class: "btn plain slim", href: "#/method" }, "How well it works", icon(ICONS.arrow)))),

    h("section", { class: "card dark wrap" },
      h("div", { class: "card-head", style: "margin-bottom:0" },
        h("div", {}, h("h2", {}, "The same engine checks public notices"),
          h("p", { style: "color:#b9b9bf;max-width:62ch" }, "India publishes one notice in many languages. Dhyan compared 29 Cabinet decisions in 15 languages and found versions that leave out half the points, and 19 wrong figures.")),
        h("a", { class: "btn plain", href: "#/notices" }, "See the notices", icon(ICONS.arrow))))];
}

// ------------------------------------------------------------------ one translated benchmark

export async function benchSet(id = "sarvam-ta", kind = "") {
  const index = await load("api/bench");
  if (!index.sets.some((s) => s.id === id)) id = "sarvam-ta";
  const set = await load(`api/bench/${id}`);
  const source = index.sources[set.source];
  const kinds = Object.entries(set.rules.kinds).concat(Object.entries(set.sample.kinds).filter(([k]) => !(k in set.rules.kinds)));
  const order = ["key-collapsed", "date", "garbled", "cut", "figure", "order", "same-meaning", "collapsed", "drift", "english", "count", "empty"];
  kinds.sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]));
  const chosen = kind && set.examples[kind] ? kind : kinds.find(([k]) => set.examples[k])?.[0];
  const list = h("div", { class: "items", "aria-live": "polite" });
  const show = (k) => {
    for (const chip of chips.querySelectorAll(".chip")) chip.setAttribute("aria-pressed", String(chip.dataset.kind === k));
    list.replaceChildren(...(set.examples[k] || []).map((item) => itemCard(item)));
    history.replaceState(null, "", `#/bench/${id}/${k}`);
  };
  const fromSample = (k) => ["order", "same-meaning", "drift"].includes(k);
  const chips = h("div", { class: "chips", role: "group", "aria-label": "Kind of problem" },
    kinds.filter(([k]) => set.examples[k]).map(([k, n]) => h("button", { type: "button", class: "chip", "data-kind": k, "aria-pressed": "false", onclick: () => show(k) },
      KIND_WORDS[k] || k, h("span", { class: "n" }, fromSample(k) ? `${set.sample.kinds[k] || n} of ${set.sample.items}` : number(n)))));
  const picker = h("select", { class: "pick", "aria-label": "Translated benchmark", onchange: (e) => { location.hash = `#/bench/${e.target.value}`; } },
    index.sets.map((s) => h("option", { value: s.id, selected: s.id === id }, setName(s))));
  const download = () => {
    const rows = set.clean_rows.flatMap(([a, b]) => Array.from({ length: b - a + 1 }, (_, k) => a + k));
    save(`tulya-${id}-clean-rows.json`, JSON.stringify({ benchmark: source.link, rows, note: "Row numbers of the test split whose translation passed every rule check." }), "application/json");
  };
  requestAnimationFrame(() => chosen && show(chosen));

  return [
    h("section", { class: "card wrap" },
      h("div", { class: "page-head" },
        h("a", { class: "crumb", href: "#/audits" }, h("span", { class: "round", "aria-hidden": "true", style: "width:36px;height:36px" }, icon('<path d="M15 6l-6 6 6 6"/>')), "All benchmarks"),
        h("h1", {}, `${spoken(set.language)} MMLU, ${source.how}`),
        h("p", { class: "lead" }, `${number(set.rules.items)} questions from `, h("a", { href: source.link, target: "_blank", rel: "noopener" }, source.name),
          `, each checked against its English original. ${percent(set.rules.broken, set.rules.items)} no longer test what they should.`),
        h("div", { class: "picker" }, picker, h("button", { type: "button", class: "btn slim plain", onclick: download }, icon(ICONS.down), "Download the clean rows"))),
      h("div", { class: "levels", style: "margin-top:24px" },
        ["broken", "weakened", "check", "clean"].map((level) => h("div", { class: level },
          h("b", {}, number(set.rules[level])), h("span", {}, `${LEVEL_WORDS[level]} · ${percent(set.rules[level], set.rules.items)}`)))),
      h("p", { class: "quiet small", style: "margin-top:14px" },
        `Counts from the rule checks on all items. The Param 2 checks ran on a sample of ${set.sample.items} questions, the same in every language; their counts read "of ${set.sample.items}".`)),
    h("section", { class: "card wrap" },
      h("div", { class: "card-head", style: "margin-bottom:18px" }, h("div", {}, h("h2", {}, "What went wrong"),
        h("p", { class: "lead" }, "Choose a kind of problem. Each card shows a real item: the English on the left, the translation on the right, the right answer in black."))),
      chips, h("div", { style: "height:16px" }), list)];
}

// ------------------------------------------------------------------ audit your own item

const EXAMPLES = [
  { name: "Tamil: a moral scenario", set: "sarvam-ta", kind: "key-collapsed", subject: "moral_scenarios" },
  { name: "Hindi: two options merge", set: "sarvam-hi", kind: "collapsed" },
  { name: "Hindi, human: a fraction as a date", set: "openai-hi", kind: "date" },
  { name: "Bengali: a number lost", set: "sarvam-bn", kind: "figure", level: "broken" },
];

export function audit() {
  const form = { english: { question: "", options: ["", "", "", ""] }, translated: { question: "", options: ["", "", "", ""] }, answer: 0, language: "hi" };
  const result = h("div", { class: "items", "aria-live": "polite" });
  const status = h("p", { class: "status", role: "status" });
  const problem = h("div");
  let ownKey = "";
  const sides = h("div", { class: "sheets" });

  const draw = () => {
    const side = (which, title, language) => {
      const text = form[which];
      const question = h("textarea", { "aria-label": `${title}: question`, placeholder: "The question", lang: language, dir: "auto", rows: 4, oninput: (e) => { text.question = e.target.value; } });
      question.value = text.question;
      return h("div", { class: "sheet" },
        h("div", { class: "sheet-head" }, h("h2", {}, title),
          which === "translated" && h("select", { class: "pick", "aria-label": "Language of the translation", onchange: (e) => { form.language = e.target.value; draw(); } },
            ["hi", "bn", "mr", "ta", "te", "gu", "kn", "ml", "or", "pa", "as", "ur", "ne", "mni", "sat", "sa", "kok", "mai", "doi", "brx", "ks", "sd"].map((c) => h("option", { value: c, selected: c === form.language }, `${spoken(c)} · ${native(c)}`)))),
        h("div", { class: "sheet-body field" }, question,
          text.options.map((o, i) => h("div", { class: "opt-in" },
            which === "english"
              ? h("label", { title: "The right answer" }, LETTERS[i], h("input", { type: "radio", name: "answer", checked: form.answer === i, "aria-label": `Option ${LETTERS[i]} is the right answer`, onchange: () => { form.answer = i; } }))
              : h("label", {}, LETTERS[i]),
            h("input", { type: "text", value: o, lang: language, dir: "auto", "aria-label": `${title}: option ${LETTERS[i]}`, oninput: (e) => { text.options[i] = e.target.value; } })))));
    };
    sides.replaceChildren(side("english", "English original", "en"), side("translated", "Translation", form.language));
  };

  const fill = async (example) => {
    problem.replaceChildren();
    result.replaceChildren();
    const set = await load(`api/bench/${example.set}`).catch(() => null);
    const fits = (item) => (!example.subject || item.subject === example.subject) && (!example.level || item.level === example.level)
      && item.english.question.length < 600;
    const item = set && (set.examples[example.kind] || []).find(fits);
    if (!item) return;
    Object.assign(form, { english: { question: item.english.question, options: [...item.english.options] }, translated: { question: item.translated.question, options: [...item.translated.options] }, answer: item.answer, language: set.language });
    draw();
  };

  const run = h("button", {
    type: "button", class: "round black big", "aria-label": "Audit this item", onclick: async () => {
      const filled = (t) => t.question.trim() && t.options.filter((o) => o.trim()).length >= 2;
      if (!filled(form.english) || !filled(form.translated)) {
        problem.replaceChildren(h("div", { class: "alert", role: "alert" }, h("p", {}, "Fill in the question and at least two options, in English and in the translation.")));
        return;
      }
      const keep = form.english.options.map((o, i) => (o.trim() || form.translated.options[i].trim() ? i : -1)).filter((i) => i >= 0);
      const body = {
        items: [{
          english: { question: form.english.question, options: keep.map((i) => form.english.options[i]), answer: Math.max(0, keep.indexOf(form.answer)) },
          translated: { question: form.translated.question, options: keep.map((i) => form.translated.options[i]) },
          language: form.language,
        }],
        key: ownKey,
      };
      run.classList.add("busy");
      run.disabled = true;
      status.textContent = "Checking. Param 2 reads only the texts Dhyan has not seen before.";
      problem.replaceChildren();
      const [ok, answer] = await post("api/audit", body);
      run.classList.remove("busy");
      run.disabled = false;
      status.textContent = "";
      if (ok) {
        result.replaceChildren(itemCard(answer.items[0], { showId: false }),
          h("p", { class: "usage" }, answer.usage.calls ? `Param 2 read ${answer.usage.sent} new texts in ${answer.usage.calls} request(s), ${number(answer.usage.tokens)} tokens. ${answer.usage.known} were already known.` : `No model call was needed: all ${answer.usage.known} texts were already known.`));
        result.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
        return;
      }
      if (answer.code) {
        const box = h("input", { type: "password", autocomplete: "off", "aria-label": "Your Param 2 key", placeholder: "sk-…" });
        problem.replaceChildren(h("div", { class: "alert", role: "alert" },
          h("p", {}, h("strong", {}, "Param 2 is needed for this check. "), answer.reason),
          h("div", { class: "row" }, box, h("button", { type: "button", class: "btn slim", onclick: () => { ownKey = box.value.trim(); run.click(); } }, "Use this key")),
          h("p", { class: "small" }, "The key is sent with this check only. Dhyan does not store it.")));
        return;
      }
      problem.replaceChildren(h("div", { class: "alert", role: "alert" }, h("p", {}, typeof answer.detail === "string" ? answer.detail : "That did not work. Please try again.")));
    },
  }, icon(ICONS.check));

  draw();
  return [
    h("section", { class: "card wrap" },
      h("div", { class: "page-head" }, h("h1", {}, "Check a translated question"),
        h("p", { class: "lead" }, "Paste a multiple-choice question in English and its translation, choose the right answer, and press the round button. Rules and Param 2 Embedding tell you whether it is still the same test.")),
      h("div", { class: "field", style: "margin:22px 0 18px" },
        h("span", {}, "Start from a real example"),
        h("div", { class: "chips" }, EXAMPLES.map((e) => h("button", { type: "button", class: "chip try", onclick: (event) => {
          for (const c of event.target.parentNode.children) c.setAttribute("aria-pressed", String(c === event.target));
          fill(e);
        } }, e.name)))),
      h("div", { class: "desk-form" }, sides, problem)),
    h("div", { class: "wrap dock" },
      h("a", { class: "btn slim plain", href: "#/method" }, "How it works"), run, status),
    h("div", { class: "wrap" }, result)];
}

// ------------------------------------------------------------------ how well it works

export async function method() {
  const index = await load("api/bench");
  const evaluation = await load("api/bench/evaluation").catch(() => null);
  const rows = evaluation ? evaluation.rows : [];
  return [
    h("section", { class: "card wrap" },
      h("div", { class: "page-head" }, h("h1", {}, "How well it works"),
        h("p", { class: "lead" }, "We broke good translations on purpose, the way machine translation breaks them, and counted how often each check noticed. We also counted alarms on translations that had nothing wrong."))),
    h("section", { class: "card wrap" },
      h("div", { class: "card-head" }, h("div", {}, h("h2", {}, "Broken on purpose, found by Dhyan"),
        h("p", { class: "lead" }, evaluation ? evaluation.about : "The results are being prepared."))),
      rows.length > 0 && h("div", { class: "table-scroll" }, h("table", { class: "plain-table" },
        h("thead", {}, h("tr", {}, h("th", {}, "What we broke"), h("th", { class: "num" }, "Items"), h("th", { class: "num" }, "Rules alone"), h("th", { class: "num" }, "Param 2 alone"), h("th", { class: "num" }, "Dhyan (both)"))),
        h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, r.name), h("td", { class: "num" }, number(r.items)),
          h("td", { class: "num" }, r.rules), h("td", { class: "num" }, r.meaning), h("td", { class: "num" }, h("strong", {}, r.both)))))))),
    h("section", { class: "card wrap" },
      h("div", { class: "card-head" }, h("div", {}, h("h2", {}, "What it cannot do"))),
      h("ul", { class: "limits" },
        h("li", {}, h("h3", {}, "It does not judge style"), h("p", {}, "A clumsy but faithful translation passes. Dhyan looks for items that no longer test the same thing.")),
        h("li", {}, h("h3", {}, "Short options carry little meaning"), h("p", {}, "Options like “4” or “x²” are checked by rules only: a vector of one number says little.")),
        h("li", {}, h("h3", {}, "A negation can hide"), h("p", {}, "“Is eligible” and “is not eligible” look alike to an embedding model, so a lost “not” may pass.")),
        h("li", {}, h("h3", {}, `The Param 2 checks ran on a sample`), h("p", {}, `${index.sample.size} questions in every set, to stay within the event's credits. The rule checks ran on every question.`))))];
}
