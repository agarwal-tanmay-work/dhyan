// Every word the interface says. Plain language, one entry per sentence.

import { setNaming } from "./languages.js";
import bn from "./words/bn.js";
import hi from "./words/hi.js";
import mr from "./words/mr.js";
import ta from "./words/ta.js";

export const INTERFACE = { en: "English", hi: "हिन्दी", mr: "मराठी", bn: "বাংলা", ta: "தமிழ்" };

const EN = {
  "title": "Tulya: does every language get the whole story?",
  "skip": "Skip to the content",
  "nav.label": "Main", "nav.home": "Notices", "nav.check": "Check a translation", "nav.results": "How well it works",
  "nav.language": "Language of this page",
  "back": "All notices",
  "broken": "This page did not load", "broken.text": "Please check the connection and try again.",

  "points": "{n} points", "all": "all", "left.out": "{n} left out", "figure.count": "{n} figures differ", "figure.count.1": "1 figure differs",
  "row.gap": "{language}: {n} of {all} points left out", "row.all": "{language}: every point is there",
  "gap.in": "Left out in {language}",
  "key.there": "said", "key.missing": "left out", "key.check": "said loosely, please check", "key.figure": "a figure differs",

  "home.title": "Does every language get the whole story?",
  "home.lead": "India publishes one public notice in many languages. Tulya compares the versions point by point and marks what each one leaves out.",
  "home.check": "Check a translation", "home.see": "See {n} real notices",
  "home.specimen": "Cabinet extends the Atal Pension Yojana, 21 January 2026",
  "home.note": "The Tamil notice about this pension never says how much the pension is. All {n} other versions do.",
  "home.read": "Read both versions",

  "grid.title": "{n} Cabinet decisions, {m} official translations",
  "grid.lead": "Each number is how many points a version leaves out. {full} of the 15 versions carry almost everything. Bengali carries {bengali} points in every 100, and Tamil {tamil}.",
  "grid.fair": "A shorter version can be a deliberate choice by the desk that wrote it. Tulya shows what the choice costs the reader.",
  "grid.decision": "Decision", "grid.share": "Points carried", "grid.none": "Not compared",

  "slips.title": "{n} wrong figures in official translations",
  "slips.lead": "Tulya found these in the same notices. Each time, nine or more other versions agree with the English figure and one does not.",
  "slips.all": "Show all {n}",
  "slip.became": "became", "slip.votes": "{language} version. {n} other versions agree with the English.",

  "how.title": "How Tulya works",
  "how.1": "Cut every version into points", "how.1.text": "A point is a sentence, a list item or a table row. Plain rules do this, for all the scripts of the 22 scheduled languages.",
  "how.2": "Compare meaning, not words", "how.2.text": "Param 2 Embedding, BharatGen’s model, turns each point into numbers that capture what it means. The same point lands in the same place in every language.",
  "how.3": "Let each sentence vouch only once", "how.3.text": "A sentence that already translates one point cannot stand in for another. A point with no partner was left out. Figures are compared by rules: ৪,১১১ is 4,111, and ढाई लाख is 2,50,000.",

  "source.original": "English original at PIB", "source.version": "{language} version at PIB",
  "points.back": "This version ends by sending readers to the English page for the details.",
  "verdict.gap": "The {language} version leaves out {n} of {all} points",
  "verdict.all": "The {language} version carries all {all} points",
  "verdict.figure": "The {language} version carries all {all} points, but {n} figures differ",
  "verdict.figure.1": "The {language} version carries all {all} points, but one figure differs",
  "verdict.figures": "{n} of them give an amount, a date or another figure.", "verdict.figures.1": "One of them gives an amount, a date or another figure.",
  "verdict.check": "{n} more are said loosely. Please read those yourself.", "verdict.check.1": "One more is said loosely. Please read it yourself.",
  "clash": "The original says {source}. The {language} version says {target}.",
  "clash.votes": "The original says {source}. The {language} version says {target}. {n} other versions agree with the original.",

  "absent": "This sentence leaves out {figures}.", "and.more": "and {n} more",
  "verdict.absent": "{n} sentences are there but leave out a figure.", "verdict.absent.1": "One sentence is there but leaves out a figure.",

  "tabs": "What to show", "tab.all": "Everything", "tab.gaps": "Left out ({n})", "tab.look": "To check ({n})",
  "read.in": "Read it in", "more": "{n} more", "before": "How official {language} notices have said something close to this:", "before.source": "from this notice",
  "only.in": "Only in the {language} version", "repeat": "Said elsewhere in this version", "check.note": "Said loosely. Please check.",
  "copy": "Copy the list", "copied": "Copied", "copy.head": "{language} version: {n} of {all} points left out.",
  "edit": "Edit and check again", "tmx": "Save sentence pairs", "tmx.hint": "The matched sentences as a TMX file, for a translation memory or for training",

  "check.title": "Check a translation before you publish it",
  "check.lead": "Paste the original and a translation, in any of the 22 scheduled languages or English.",
  "check.clear": "Clear the texts", "check.busy": "Checking. Param 2 reads only the sentences Tulya has not seen before.", "check.getting": "Asking PIB for every language version.",
  "check.example": "Start from an example",
  "example.pension": "Atal Pension Yojana: English and Tamil", "example.epfo": "EPFO wage ceiling: English, Bengali and Tamil",
  "example.msp": "Crop support prices: English and Assamese", "example.all22": "One passage in all 22 languages",
  "check.link": "Or give a PIB press release link", "check.fetch": "Get all versions",
  "check.original": "Original", "check.version": "Translation", "check.version.n": "Translation {n}",
  "check.paste.original": "Paste the original notice here", "check.paste.version": "Paste its translation here",
  "check.language": "Language", "check.auto": "Recognise the language", "check.upload": "Upload", "check.remove": "Remove",
  "check.run": "Check", "check.add": "Add another language",
  "check.known": "Tulya already knows these sentences, so this check needs no model call. Try deleting a line, moving one or changing a figure, then check again.",
  "check.empty": "Tulya needs an original and at least one translation.", "check.failed": "That did not work. Please try again.",
  "need.model": "{n} sentences here are new to Tulya, so Param 2 has to read them.", "need.model.1": "One sentence here is new to Tulya, so Param 2 has to read it.",
  "need.known": "The examples work without the model. You can also use your own Param 2 key for this check.",
  "key.label": "Your Param 2 key", "key.use": "Use this key", "key.note": "The key is sent with this check only. Tulya does not store it.",
  "usage.calls": "Param 2 read {sent} new sentences in {calls} requests ({tokens} tokens). {known} were already known. {seconds} seconds.",
  "usage.none": "No model call was needed: all {known} sentences were already known. {seconds} seconds.",
  "usage.borrowed": "{n} differ from a known sentence only in a figure.", "usage.borrowed.1": "One differs from a known sentence only in a figure.",

  "results.title": "How well Tulya works",
  "results.lead": "We took professional translations in all 22 scheduled languages, removed sentences at places we know, and asked Tulya what was gone.",
  "fact.found": "of the {gaps} removed sentences were found",
  "fact.right": "of the sentences Tulya called left out really were",
  "fact.real": "alarms were right in {versions} real government notices, read in full to check. Tulya found {found} of the {gaps} gaps in them. An AI assistant did the reading, not native speakers.",
  "plot.title": "Every scheduled language, one by one",
  "plot.lead": "The score combines how many gaps were found and how many alarms were right. All settings were chosen on other documents.",
  "plot.label": "Score of three methods in 22 languages", "plot.nearest": "Param 2, closest sentence", "plot.keyword": "Keyword search",
  "table.title": "Compared with simpler ways", "table.lead": "The same removed sentences, the same documents, four methods.",
  "table.method": "Method", "table.found": "Gaps found", "table.right": "Alarms that were right", "table.what": "What it does",
  "method.tulya": "Param 2 plus the alignment described on the front page",
  "method.nearest": "Takes the closest sentence and calls the point left out if it is not close enough",
  "method.keyword": "Matches names, loan words and figures across scripts",
  "method.length.name": "Sentence length", "method.length": "Lines sentences up by how long they are, without reading them",
  "figures.title": "Wrong figures", "figures.lead": "We also changed figures in the real translations the way a typist would: a wrong digit, two digits swapped, a decimal point lost. Tulya noticed {caught} of {tried}.",
  "figures.kind": "What was changed", "figures.noticed": "Noticed",
  "slip.one digit wrong": "One digit wrong", "slip.two digits swapped": "Two digits swapped", "slip.point moved or lost": "Decimal point moved or lost", "slip.figure left out": "Figure left out",
  "model.title": "What we learned about Param 2", "model.lead": "Each language shifts its vectors a little. Take that shift away, compare with the nearest neighbours, and Param 2 picks far fewer wrong translations. It needs no training, and the average of twelve sentences is enough.",
  "model.pair": "Wrong translations picked, out of 100", "model.raw": "As it comes", "model.fixed": "Corrected", "model.with": "English and {language}", "model.all": "All {n} language pairs",
  "limits.title": "What Tulya cannot do",
  "limit.1": "It does not judge how well a point is translated", "limit.1.text": "In one Tamil notice, a price rise for safflower became a price for saffron. Tulya says that point is there. “Is eligible” and “is not eligible” also look alike to an embedding model.",
  "limit.2": "It does not write", "limit.2.text": "There is no language model inside. Tulya shows sentences that people wrote, in versions that already exist.",
  "limit.3": "It is less sure in some languages", "limit.3.text": "Manipuri in Meetei Mayek script scores lowest, as it does for Param 2 itself. Loose matches are marked so that a person can look.",
  "limit.4": "It cannot read scans", "limit.4.text": "Text, Word and text-based PDF files work. A photographed page has to be typed or run through OCR first.",

  "foot.title": "Tulya (तुल्य) means “equal”. The red mark is the kākapada, the crow’s foot that scribes drew in Indian manuscripts where a word had been left out.",
  "foot.model": "The only AI model inside is Param 2 Embedding by BharatGen. Built for the BharatGen Embeddathon 2026.",
  "foot.credit": "Notices: Press Information Bureau, Government of India. Test set: IN22-Gen by AI4Bharat, CC BY 4.0. Type: Anek by Ek Type, and Noto, SIL Open Font License.",
};

const WORDS = { en: EN, bn, hi, mr, ta };
let now = "en";

export const language = () => now;

/** Switch the interface, and remember the choice on this device. */
export function setLanguage(code) {
  now = WORDS[code] ? code : "en";
  setNaming(now);
  try { localStorage.setItem("tulya.language", now); } catch { /* private window */ }
}

try { setLanguage(localStorage.getItem("tulya.language") || "en"); } catch { setLanguage("en"); }

/** A sentence of the interface, with {names} filled in. */
export function t(key, values = {}) {
  const pick = (words) => (values.n === 1 && words[`${key}.1`]) || words[key];
  const text = pick(WORDS[now]) || pick(EN);
  if (text === undefined) throw new Error(`No text for ${key}`);
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
}
