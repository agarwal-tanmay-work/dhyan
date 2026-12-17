"""The 23 languages Param 2 Embedding understands, and how to recognise them."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str        # short code used everywhere in Dhyan
    name: str        # English name
    native: str      # name in the language's own script
    in22: str        # column name in the IN22 test set
    rtl: bool = False


LANGUAGES: dict[str, Language] = {
    lang.code: lang
    for lang in [
        Language("en", "English", "English", "eng_Latn"),
        Language("as", "Assamese", "অসমীয়া", "asm_Beng"),
        Language("bn", "Bengali", "বাংলা", "ben_Beng"),
        Language("brx", "Bodo", "बर'", "brx_Deva"),
        Language("doi", "Dogri", "डोगरी", "doi_Deva"),
        Language("gu", "Gujarati", "ગુજરાતી", "guj_Gujr"),
        Language("hi", "Hindi", "हिन्दी", "hin_Deva"),
        Language("kn", "Kannada", "ಕನ್ನಡ", "kan_Knda"),
        Language("ks", "Kashmiri", "کٲشُر", "kas_Arab", rtl=True),
        Language("kok", "Konkani", "कोंकणी", "gom_Deva"),
        Language("mai", "Maithili", "मैथिली", "mai_Deva"),
        Language("ml", "Malayalam", "മലയാളം", "mal_Mlym"),
        Language("mni", "Manipuri", "ꯃꯩꯇꯩꯂꯣꯟ", "mni_Mtei"),
        Language("mr", "Marathi", "मराठी", "mar_Deva"),
        Language("ne", "Nepali", "नेपाली", "npi_Deva"),
        Language("or", "Odia", "ଓଡ଼ିଆ", "ory_Orya"),
        Language("pa", "Punjabi", "ਪੰਜਾਬੀ", "pan_Guru"),
        Language("sa", "Sanskrit", "संस्कृतम्", "san_Deva"),
        Language("sat", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "sat_Olck"),
        Language("sd", "Sindhi", "सिन्धी", "snd_Deva"),
        Language("ta", "Tamil", "தமிழ்", "tam_Taml"),
        Language("te", "Telugu", "తెలుగు", "tel_Telu"),
        Language("ur", "Urdu", "اردو", "urd_Arab", rtl=True),
    ]
}

# Scripts that belong to one language only, so the script alone names the language.
_ONE_LANGUAGE_SCRIPTS = {
    "GUJARATI": "gu", "KANNADA": "kn", "MALAYALAM": "ml", "MEETEI": "mni", "ORIYA": "or",
    "GURMUKHI": "pa", "OL": "sat", "TAMIL": "ta", "TELUGU": "te", "LATIN": "en",
}

# Scripts shared by several languages are told apart by very common little words.
_MARKERS = {
    "DEVANAGARI": {
        "hi": "है हैं के का की में और से को ने यह था लिए पर",
        "mr": "आहे आहेत आणि च्या या ही हे केले केली असून मध्ये साठी होते",
        "ne": "छ छन् र को मा ले गर्न भएको पनि लागि हुने गरेको यो",
        "kok": "आसा आनी हें तें खातीर जावन केल्लें म्हण ह्या चें",
        "mai": "अछि छल आ केर सँ मे जे एहि अछिः छथि लेल",
        "brx": "आरो नि आव जों मोन थाखाय बे खौ दं मोननि",
        "doi": "ऐ दे दा दी च ते कन्नै गी न आस्तै इस",
        "sa": "अस्ति च इति सन्ति भवति एव तु अपि अस्य तथा",
        "sd": "आहे जो जी ऐं में खे सां जा आहिनि लाइ",
    },
    "BENGALI": {
        "bn": "এবং এই করা হয় থেকে জন্য একটি হয়েছে করে রয়েছে",
        "as": "আৰু এই কৰা হয় পৰা বাবে এটা হৈছে কৰে যে",
        "mni": "অমসুং অসি মসি মসিগী অদু অমা গী দা না তৌবা ওইবা ওইরে লৈ লৈরে হায়না",
    },
    "ARABIC": {
        "ur": "ہے کے کی میں اور سے کو نے یہ ہیں کا",
        "ks": "چھ چھُ تہٕ ہٕنٛد منٛز کرنہٕ یِم أکھ",
        "sd": "آهي جي ۾ ۽ کي جو آهن سان",
    },
}


def script_of(text: str) -> str:
    """Name of the script most letters of `text` are written in, e.g. 'TAMIL'."""
    counts: dict[str, int] = {}
    for ch in text:
        if ch.isalpha():
            script = unicodedata.name(ch, "UNKNOWN").split(" ")[0]
            counts[script] = counts.get(script, 0) + 1
    return max(counts, key=counts.get) if counts else "UNKNOWN"


def detect(text: str) -> str | None:
    """Best guess at the language of `text`. Rules only: no model is involved."""
    script = script_of(text)
    if script in _ONE_LANGUAGE_SCRIPTS:
        return _ONE_LANGUAGE_SCRIPTS[script]
    if script not in _MARKERS:
        return None
    words = re.findall(r"[^\s।॥۔،,.!?()\[\]\"'“”‘’|:;\-–—]+", text)
    score = {
        code: sum(w in markers for w in words)
        for code, markers in ((c, set(m.split())) for c, m in _MARKERS[script].items())
    }
    if script == "BENGALI" and text.count("ৰ") > text.count("র"):
        return "as"       # Assamese writes ra with a letter of its own
    if script == "BENGALI" and "ৱ" in text:
        return "mni"      # wa: Assamese and Manipuri have this letter, Bengali does not
    return max(score, key=score.get) if any(score.values()) else next(iter(score))
