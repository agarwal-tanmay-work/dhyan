// Dhyan's pages: a live call, the supervisor's desk and the routes.

import { CALLS } from "./calls.js";
import { h, load, post } from "./dom.js";
import { native, spoken } from "./languages.js";

const FEELINGS = [["anger", "Angry"], ["sadness", "Sad"], ["fear", "Afraid"], ["distress", "In distress"], ["confusion", "Confused"],
  ["wants_human", "Wants a person"], ["urgency", "Urgent"], ["abuse", "Abusive"], ["satisfied", "Satisfied"]];
const ACTION_WORDS = { continue: "Bot carries on", adapt: "Bot adapts", hand_over: "Hand over to a person", priority_hand_over: "Hand over now, ahead of the queue" };
const LEVELS = { anger: 0.15, sadness: 0.33, fear: 0.27, distress: 0.36, confusion: 0.17, satisfied: 0.2, wants_human: 0.28, urgency: 0.11, abuse: 0.25 };
const svg = (path) => { const b = h("span", { "aria-hidden": "true" }); b.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`; return b.firstChild; };
const SEND = '<path d="M5 12h14M13 6l6 6-6 6"/>';
const PLAY = '<path d="M8 5v14l11-7z"/>';
const severity = (route) => ({ priority_hand_over: 3, hand_over: 2, adapt: 1, continue: 0 }[route?.action] ?? 0);

function routeCard(now) {
  if (!now) return h("div", { class: "route-card idle" }, h("span", { class: "quiet" }, "The route appears after the caller's first turn."));
  const r = now.route;
  return h("div", { class: `route-card a-${r.action}` },
    h("div", { class: "route-top" }, h("span", { class: "route-badge" }, ACTION_WORDS[r.action]), h("span", { class: "quiet small" }, `Next: ${r.to}`)),
    h("h3", {}, r.name),
    h("ol", { class: "route-steps" }, r.steps.map((s) => h("li", {}, s))),
    now.names.length > 0 && h("p", { class: "small quiet" }, `Heard: ${now.names.join(", ")} · strain ${now.strain}`));
}

function meters(now) {
  const scores = now ? now.scores : {};
  return h("div", { class: "meters" }, FEELINGS.map(([k, name]) => {
    const value = Math.max(0, scores[k] || 0);
    const on = now && now.signals.includes(k);
    return h("div", { class: `meter${on ? " on" : ""}` },
      h("span", {}, name),
      h("span", { class: "meter-track" }, h("span", { class: "meter-fill", style: `width:${Math.min(100, (value / 0.6) * 100)}%` }),
        h("span", { class: "meter-level", style: `left:${(LEVELS[k] / 0.6) * 100}%` })),
      h("b", { class: "num" }, value.toFixed(2)));
  }));
}

// ------------------------------------------------------------------ the live call

export function live() {
  let turns = [];
  let heard = [];
  let speaker = "caller";
  let playing = 0;
  const log = h("div", { class: "chat", "aria-live": "polite" });
  const side = h("div", { class: "call-side" });
  const status = h("p", { class: "status small quiet", role: "status" });
  const box = h("textarea", { rows: 2, placeholder: "Type what the caller says, in any Indian language or Hinglish", "aria-label": "Next line of the call", dir: "auto" });

  const draw = () => {
    log.replaceChildren(...turns.map((t, i) => {
      const hd = heard[i];
      return h("div", { class: `bubble ${t.speaker}` },
        h("p", { dir: "auto", lang: hd ? hd.language : "" }, t.text),
        hd && hd.names.length > 0 && h("span", { class: "tags" }, hd.names.map((n) => h("i", {}, n))),
        hd && t.speaker === "caller" && h("span", { class: "small quiet" }, `${spoken(hd.language)} · ${hd.route.name}`));
    }));
    if (!turns.length) log.append(h("p", { class: "quiet empty" }, "Start a call below, or play an example."));
    const now = [...heard].reverse().find((x) => x.speaker === "caller");
    side.replaceChildren(
      h("div", { class: "strain" }, h("span", { class: "quiet small" }, "Strain"), h("b", { class: "num" }, now ? now.strain.toFixed(1) : "0.0"),
        h("span", { class: "strain-track" }, h("span", { style: `width:${Math.min(100, ((now ? now.strain : 0) / 5) * 100)}%` }))),
      routeCard(now), h("h4", {}, "What the last caller turn says"), meters(now));
    log.scrollTop = log.scrollHeight;
  };

  const ask = async () => {
    status.textContent = "Listening…";
    const [ok, body] = await post("api/listen", { turns });
    status.textContent = "";
    if (!ok) { status.textContent = typeof body.detail === "string" ? body.detail : (body.reason || "That did not work. Please try again."); return false; }
    heard = body.turns;
    status.textContent = body.usage.calls ? `Param 2 read ${body.usage.sent} new texts (${body.usage.tokens} tokens).` : "No model call was needed: every text was known.";
    draw();
    return true;
  };

  const send = async () => {
    const text = box.value.trim();
    if (!text) return box.focus();
    turns.push({ speaker, text });
    box.value = "";
    draw();
    await ask();
  };

  const play = async (call) => {
    const mine = ++playing;
    turns = []; heard = []; draw();
    for (const [who, text] of call.turns) {
      if (mine !== playing) return;
      turns.push({ speaker: who, text });
      draw();
      if (!(await ask())) return;
      await new Promise((r) => setTimeout(r, 650));
    }
  };

  const who = h("div", { class: "tabs", role: "group", "aria-label": "Who speaks next" },
    ["caller", "agent"].map((s) => h("button", { type: "button", "aria-pressed": String(s === speaker), onclick: (e) => {
      speaker = s; for (const b of e.target.parentNode.children) b.setAttribute("aria-pressed", String(b === e.target));
    } }, s === "caller" ? "Caller" : "Agent")));
  box.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
  draw();

  return [
    h("section", { class: "card wrap hero-call" },
      h("div", { class: "hero-text" },
        h("span", { class: "eyebrow" }, "Built on BharatGen's Param 2 Embedding"),
        h("h1", { class: "stack" }, h("span", {}, "Hear."), h("span", {}, "Understand."), h("span", { class: "on" }, "Route")),
        h("p", { class: "lead" }, "Dhyan is a listening layer for AI call centres and chat agents. In 22 Indian languages and Hinglish it hears how the caller feels, notices a call going round in circles, chooses what the agent should do next, and checks every translated reply before it is spoken."),
        h("div", { class: "row" }, h("a", { class: "btn", href: "#/desk" }, "Open the supervisor's desk", svg(SEND)), h("a", { class: "btn plain", href: "#/routes" }, "See every route")))),
    h("section", { class: "card wrap" },
      h("div", { class: "card-head" }, h("div", {}, h("h2", {}, "A live call"),
        h("p", { class: "lead" }, "Play an example call, or type as the caller and the agent. Every caller turn gets feelings, strain and a route."))),
      h("div", { class: "chips", style: "margin-bottom:18px" }, CALLS.map((c) => h("button", { type: "button", class: "chip try", onclick: () => play(c) }, svg(PLAY), c.name))),
      h("div", { class: "call" },
        h("div", { class: "call-main" }, log,
          h("div", { class: "composer" }, who, box, h("button", { type: "button", class: "round black", "aria-label": "Send this line", onclick: send }, svg(SEND))),
          status),
        side),
      h("p", { class: "small quiet", style: "margin-top:14px" }, "The example calls were written by us to show each route; they are not recordings of real calls.")),
    replyCard()];
}

// ------------------------------------------------------------------ before the agent speaks

function replyCard() {
  const english = h("textarea", { rows: 4, "aria-label": "The agent's reply in English" });
  const translated = h("textarea", { rows: 4, "aria-label": "The same reply, translated for the caller", dir: "auto" });
  english.value = "Your refund of Rs 500 has been approved. It will reach your bank account within 7 working days. You will get an SMS when it is sent.";
  translated.value = "आपका 5000 रुपये का रिफंड मंज़ूर हो गया है। भेजे जाने पर आपको एक एसएमएस मिलेगा।";
  const out = h("div", { "aria-live": "polite" });
  const run = h("button", { type: "button", class: "btn", onclick: async () => {
    run.classList.add("busy");
    const [ok, body] = await post("api/reply", { english: english.value, translated: translated.value });
    run.classList.remove("busy");
    if (!ok) return out.replaceChildren(h("div", { class: "alert" }, h("p", {}, typeof body.detail === "string" ? body.detail : (body.reason || "That did not work."))));
    out.replaceChildren(h("div", { class: `verdict-box ${body.safe ? "safe" : "unsafe"}` },
      h("h3", {}, body.safe ? "Safe to speak: every point and figure is there." : "Do not speak this reply yet."),
      body.missing.length > 0 && h("div", {}, h("p", { class: "small" }, "Left out of the translation:"), h("ul", {}, body.missing.map((m) => h("li", {}, m)))),
      body.figures.length > 0 && h("div", {}, h("p", { class: "small" }, "Figures that differ:"), h("ul", {}, body.figures.map((f) => h("li", {}, `${f.english} became ${f.translated}`)))),
      h("p", { class: "small quiet" }, `${body.points} points compared${body.usage.calls ? `, ${body.usage.tokens} tokens` : ", no model call needed"}.`)));
  } }, "Check before speaking");
  return h("section", { class: "card wrap" },
    h("div", { class: "card-head" }, h("div", {}, h("h2", {}, "Before the agent speaks"),
      h("p", { class: "lead" }, "Agents often answer in English and translate for the caller. A dropped condition or a wrong figure misinforms the caller. Dhyan checks the translated reply against the English one, point by point and number by number."))),
    h("div", { class: "sheets" },
      h("label", { class: "field" }, h("span", {}, "The agent's reply, in English"), english),
      h("label", { class: "field" }, h("span", {}, "The translation the caller would hear"), translated)),
    h("div", { class: "row", style: "margin-top:14px" }, run), out);
}

// ------------------------------------------------------------------ the supervisor's desk

export function desk() {
  const grid = h("div", { class: "desk" });
  const cards = new Map();
  const order = () => {
    const sorted = [...cards.values()].sort((a, b) => b.rank - a.rank);
    grid.replaceChildren(...sorted.map((c) => c.node));
  };
  for (const call of CALLS) {
    const node = h("article", { class: "desk-card" });
    const entry = { node, rank: 0 };
    cards.set(call.id, entry);
    const show = (heard, upto) => {
      const now = [...heard].reverse().find((x) => x.speaker === "caller");
      entry.rank = severity(now?.route) * 10 + (now ? now.strain : 0);
      const last = call.turns[upto - 1];
      node.className = `desk-card a-${now ? now.route.action : "continue"}`;
      node.replaceChildren(
        h("div", { class: "route-top" }, h("span", { class: "quiet small" }, `${native(call.language)} · ${spoken(call.language)}`), h("span", { class: "route-badge" }, now ? ACTION_WORDS[now.route.action] : "Waiting")),
        h("h3", {}, call.name.split("·")[1].trim()),
        h("p", { class: "desk-line", dir: "auto", lang: call.language }, last ? `“${last[1]}”` : ""),
        h("div", { class: "strain" }, h("span", { class: "quiet small" }, "Strain"), h("b", { class: "num" }, now ? now.strain.toFixed(1) : "0.0"),
          h("span", { class: "strain-track" }, h("span", { style: `width:${Math.min(100, ((now ? now.strain : 0) / 5) * 100)}%` }))),
        now && h("p", { class: "small" }, h("strong", {}, now.route.name), ` · ${now.names.join(", ") || "calm"}`));
      order();
    };
    show([], 0);
    (async () => {
      for (let k = 1; k <= call.turns.length; k++) {
        await new Promise((r) => setTimeout(r, 700 + Math.random() * 900));
        const [ok, body] = await post("api/listen", { turns: call.turns.slice(0, k).map(([speaker, text]) => ({ speaker, text })) });
        if (!ok) return;
        show(body.turns, k);
      }
    })();
  }
  return [
    h("section", { class: "card wrap" },
      h("div", { class: "page-head" }, h("h1", {}, "The supervisor's desk"),
        h("p", { class: "lead" }, "Six calls in six languages, sorted by who needs a person first. A supervisor sees which call to take without listening to any of them. These calls were written by us to show the routes.")),
      h("div", { style: "height:20px" }), grid)];
}

// ------------------------------------------------------------------ every route

export async function routes() {
  const all = await load("api/listen/routes");
  const evaluation = await load("api/listen/evaluation").catch(() => null);
  const when = {
    safety: "The caller speaks of ending their life or harming themselves.", emergency: "Fraud, theft, a hacked account, a medical emergency.",
    human: "The caller asks for a person.", angry_and_sad: "Angry and sad at once.", afraid: "Afraid, without an emergency.",
    escalate: "Strain built up over turns, abuse twice, confusion three times, or the bot looping twice.",
    boundary: "Abusive, the first time.", de_escalate: "Angry.", gentle: "Sad.", simplify: "Confused, or repeating an earlier request.",
    change_approach: "The bot gave the same answer again.", close: "Satisfied.", continue: "Nothing worrying.",
  };
  const m = evaluation && evaluation.massive;
  return [
    h("section", { class: "card wrap" },
      h("div", { class: "page-head" }, h("h1", {}, "Every route, in order"),
        h("p", { class: "lead" }, "Routes are checked from the top; the first that fits wins. Safety comes before everything, a caller who asks for a person gets one, and anger with sadness is not handled like anger alone.")),
      h("div", { class: "table-scroll", style: "margin-top:22px" }, h("table", { class: "plain-table" },
        h("thead", {}, h("tr", {}, h("th", {}, "Route"), h("th", {}, "When"), h("th", {}, "Action"), h("th", {}, "What the agent does"))),
        h("tbody", {}, Object.entries(all.routes).map(([id, r]) => h("tr", {}, h("td", {}, h("strong", {}, r.name)), h("td", {}, when[id] || ""),
          h("td", {}, ACTION_WORDS[r.action]), h("td", {}, h("ol", { class: "route-steps" }, r.steps.map((s) => h("li", {}, s)))))))))),
    evaluation && h("section", { class: "card wrap" },
      h("div", { class: "card-head" }, h("div", {}, h("h2", {}, "How well it listens"),
        h("p", { class: "lead" }, `On ${evaluation.written_turns.turns} caller turns written by us in 12 languages, ${evaluation.written_turns.right} get the expected route; the levels were tuned on these turns. On real requests from MASSIVE (Amazon), routed to ${m.topics} topics from five English examples each, Dhyan is right ${Math.round(m.mean.raw * 100)}% of the time across ${Object.keys(m.languages).length} Indian languages, where matching words manages ${(m.mean.keywords * 100).toFixed(1)}% and chance ${(m.chance * 100).toFixed(1)}%.`))),
      h("div", { class: "table-scroll" }, h("table", { class: "plain-table" },
        h("thead", {}, h("tr", {}, h("th", {}, "Language"), h("th", { class: "num" }, "Dhyan"), h("th", { class: "num" }, "Matching words"))),
        h("tbody", {}, Object.entries(m.languages).map(([code, v]) => h("tr", {}, h("td", {}, `${spoken(code)} · ${native(code)}`),
          h("td", { class: "num" }, `${Math.round(v.raw * 100)}%`), h("td", { class: "num" }, `${(v.keywords * 100).toFixed(1)}%`)))))))];
}
