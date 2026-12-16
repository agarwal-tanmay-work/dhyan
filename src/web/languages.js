// Names of the 23 languages Param 2 Embedding understands, in their own scripts.
const NAMES = {
  en: ["English", "English"], as: ["Assamese", "অসমীয়া"], bn: ["Bengali", "বাংলা"], brx: ["Bodo", "बर'"],
  doi: ["Dogri", "डोगरी"], gu: ["Gujarati", "ગુજરાતી"], hi: ["Hindi", "हिन्दी"], kn: ["Kannada", "ಕನ್ನಡ"],
  ks: ["Kashmiri", "کٲشُر"], kok: ["Konkani", "कोंकणी"], mai: ["Maithili", "मैथिली"], ml: ["Malayalam", "മലയാളം"],
  mni: ["Manipuri", "মৈতৈলোন্"], mr: ["Marathi", "मराठी"], ne: ["Nepali", "नेपाली"], or: ["Odia", "ଓଡ଼ିଆ"],
  pa: ["Punjabi", "ਪੰਜਾਬੀ"], sa: ["Sanskrit", "संस्कृतम्"], sat: ["Santali", "ᱥᱟᱱᱛᱟᱲᱤ"], sd: ["Sindhi", "सिन्धी"],
  ta: ["Tamil", "தமிழ்"], te: ["Telugu", "తెలుగు"], ur: ["Urdu", "اردو"],
};

export const CODES = Object.keys(NAMES);
const RIGHT_TO_LEFT = new Set(["ur", "ks"]);

/** "bn-TR" is the second Bengali version, written for Tripura. "ta-2" is a second Tamil text. */
const split = (code) => { const [base, extra] = code.split("-"); return [base, extra]; };

let inWords = null;
/** From now on, name languages in this language: setNaming("hi") makes Tamil "तमिल". */
export function setNaming(locale) {
  inWords = locale === "en" ? null : new Intl.DisplayNames([locale, "en"], { type: "language" });
}

/** The name of a language, in the language of the interface. */
export function spoken(code) {
  const [base, extra] = split(code);
  const name = inWords ? inWords.of(base) : (NAMES[base] || [code])[0];
  return name + (extra === "TR" ? " (Tripura)" : extra ? ` (${extra})` : "");
}
export function native(code) {
  const [base, extra] = split(code);
  return (NAMES[base] || [code, code])[1] + (extra === "TR" ? " (TR)" : extra ? ` (${extra})` : "");
}
export const base = (code) => split(code)[0];
export const direction = (code) => (RIGHT_TO_LEFT.has(base(code)) ? "rtl" : "ltr");
