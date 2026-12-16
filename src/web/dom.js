// Small helpers for building the page. No framework, no build step.

export function h(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === null || value === undefined || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "style") node.style.cssText = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

const loaded = new Map();

/** GET JSON once and remember it. */
export function load(path) {
  if (!loaded.has(path)) {
    loaded.set(path, fetch(path).then((reply) => {
      if (!reply.ok) throw new Error(`${reply.status} ${path}`);
      return reply.json();
    }).catch((problem) => { loaded.delete(path); throw problem; }));
  }
  return loaded.get(path);
}

/** POST JSON. Returns [ok, body]. */
export async function post(path, body) {
  const reply = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const answer = await reply.json().catch(() => ({ detail: "The server gave no answer. Please try again." }));
  return [reply.ok, answer];
}

export function save(name, text, type = "text/plain") {
  const link = h("a", { href: URL.createObjectURL(new Blob(["﻿", text], { type: `${type};charset=utf-8` })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 4000);
}

/** The text with some passages wrapped in <mark>. `find` returns [start, end, className] or null. */
export function marked(text, ranges) {
  const parts = [];
  let from = 0;
  for (const [start, end, name] of [...ranges].sort((a, b) => a[0] - b[0])) {
    if (start < from) continue;
    parts.push(text.slice(from, start), h("mark", { class: name }, text.slice(start, end)));
    from = end;
  }
  parts.push(text.slice(from));
  return parts;
}
