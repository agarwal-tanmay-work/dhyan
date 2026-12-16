"""Read figures out of text in any Indian script, and compare them across languages.

Embeddings are poor at telling Rs. 4,111 crore from Rs. 4,711 crore, so figures are checked
with plain rules. These all mean the same to Tulya:

    2.5 lakh     2,50,000     ২.৫ লক্ষ     ढाई लाख     2 लाख 50 हजार     இரண்டரை லட்சம்
    4,111 crore  ৪,১১১ কোটি    4 हजार 111 कोटी
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Words that multiply the figure before them. Endings vary (लाखांहून, লক্ষেরও), so a word
# counts if it starts with one of these.
_SCALES: dict[float, str] = {
    1e3: "thousand हजार हज़ार हज़ार ہزار হাজার হাজাৰ হেজাৰ હજાર ହଜାର ਹਜ਼ਾਰ ਹਜ਼ਾਰ ਹਜਾਰ ஆயிர వేల వేలు ಸಾವಿರ ആയിര ꯂꯤꯁꯤꯡ লিশিং ᱦᱟᱡᱟᱨ",
    1e5: "lakh lac लाख لاکھ লক্ষ লাখ લાખ ଲକ୍ଷ ਲੱਖ லட்ச இலட்ச లక్ష ಲಕ್ಷ ലക്ഷ ꯂꯥꯛ ᱞᱟᱠᱷ ᱞᱟᱠ",
    1e6: "million ନିୟୁତ নিযুত मिलियन ملین মিলিয়ন মিলিয়ন મિલિયન ମିଲିୟନ ਮਿਲੀਅਨ மில்லியன் మిలియన్ ಮಿಲಿಯನ್ മില്യൺ ദശലക്ഷ",
    1e7: "crore करोड़ करोड़ करोड कोटी कोटि کروڑ কোটি કરોડ କୋଟି ਕਰੋੜ கோடி కోట్ల కోట్లు కోటి ಕೋಟಿ കോടി ꯀ꯭ꯔꯣꯔ করোর ᱠᱚᱨᱚᱲ",
    1e9: "billion बिलियन अरब ارب বিলিয়ন বিলিয়ন બિલિયન ବିଲିୟନ ਬਿਲੀਅਨ பில்லியன் బిలియన్ ಬಿಲಿಯನ್ ബില്യൺ",
    1e12: "trillion ट्रिलियन ٹریلین ট্রিলিয়ন ট্রিলিয়ন ટ્રિલિયન ଟ୍ରିଲିୟନ ਟ੍ਰਿਲੀਅਨ டிரில்லியன் ట్రిలియన్ ಟ್ರಿಲಿಯನ್ ട്രില്യൺ",
}
# Indian languages have single words for one and a half, and for two and a half.
_HALVES: dict[str, str] = {
    "1.5": "डेढ़ डेढ़ दीड ڈیڑھ দেড় দেড় ডেৰ દોઢ ଦେଢ଼ ଦେଢ଼ ਡੇਢ ஒன்றரை ఒకటిన్నర ಒಂದೂವರೆ ഒന്നര",
    "2.5": "ढाई अढ़ाई अडीच ڈھائی আড়াই আড়াই আঢ়ৈ আঢ়ৈ અઢી ଅଢ଼େଇ ଅଢ଼େଇ ଅଢେଇ ਢਾਈ இரண்டரை రెండున్నర ಎರಡೂವರೆ രണ്ടര",
}


def _plain(text: str) -> str:
    return unicodedata.normalize("NFC", text)


_STEMS = sorted(
    ((_plain(word), factor) for factor, words in _SCALES.items() for word in words.split()), key=lambda p: -len(p[0])
)
_HALF = re.compile(
    "|".join(rf"(?P<h{i}>(?<!\w)(?:{'|'.join(map(_plain, words.split()))})(?=\s|पट|गुना|গুণ|ਗੁਣਾ|ગણ))" for i, words in enumerate(_HALVES.values()))
)
_NUMBER = re.compile(r"(?<!\d)(?<!\d[.,])\d[\d,]*(?:\.\d+)*")
_ORDINAL = re.compile(r"(?<![\d.,])\d{1,3}(?:st|nd|rd|th)\b", re.I)                        # 16th is often a word
_HINDI_DIGITS = {w: str(d) for d, ws in enumerate(
    ("शून्य", "एक", "दो", "तीन", "चार", "पांच पाँच", "छह छः", "सात", "आठ", "नौ")) for w in ws.split()}
_SPOKEN_DECIMAL = re.compile(rf"(\d+)\s*दशमलव\s+((?:(?:{'|'.join(_HINDI_DIGITS)})(?:\s*-\s*|(?=\s|$)))+)")
_YEARS = re.compile(r"(?<!\d)((?:19|20)\d\d)\s*[-–—/]\s*(\d\d)(?!\d|[./-]\d)")
_YEARS_REVERSED = re.compile(r"(?<!\d)(\d\d)\s*[-–—/]\s*((?:19|20)\d\d)(?!\d)")     # Urdu: 27-2026
_DATE = re.compile(r"(?<!\d)(\d{1,2})[./-](\d{1,2})[./-]((?:19|20)\d\d)(?!\d)")


@dataclass(frozen=True)
class Figure:
    shown: str                  # as written, with digits in 0-9: "4,111"
    number: float               # 4111.0
    scaled: float               # 41110000000.0 when "crore" follows

    def same_as(self, other: "Figure") -> bool:
        mine, theirs = {self.number, self.scaled}, {other.number, other.scaled}
        return any(abs(a - b) <= 1e-6 * max(abs(a), abs(b), 1) for a in mine for b in theirs)

    @property
    def telling(self) -> bool:
        """Specific enough to identify a fact: 4,111 or 0.5 is, 5 or 10 or 2026 is not."""
        digits = self.shown.replace(",", "").replace(".", "").strip("0")
        return (len(digits) >= 2 or self.scaled >= 1e5 or not self.number.is_integer()) and not self.is_year

    @property
    def is_year(self) -> bool:
        return 1900 <= self.number <= 2100 and self.number.is_integer() and self.scaled == self.number


def ascii_digits(text: str) -> str:
    """৪,১১১ → 4,111. Works for every decimal digit in Unicode, so for every Indian script."""
    return "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)


def _scale_after(text: str, start: int) -> tuple[float, int, bool]:
    """The multiplier after a figure ("lakh", "lakh crore"), where it ends, and whether the
    last word is bare. An ending such as કરોડ-ની ("of crore") closes the number."""
    factor, end, bare = 1.0, start, True
    for _ in range(2):
        gap = re.compile(r"[\s\u00a0\-–]*").match(text, end).end()
        stem = next(((word, value) for word, value in _STEMS if text[gap : gap + len(word)].lower() == word), None)
        if stem is None:
            break
        factor *= stem[1]
        end = re.compile(r"[^\s\d;:,.।॥۔()\[\]/]*").match(text, gap).end()
        bare = end - gap <= len(stem[0]) + 1
    return factor, end, bare


def _tidy(text: str) -> str:
    """One way of writing numbers: 0-9, "2026, 2027" for 2026-27, dates as day and year."""
    plain = ascii_digits(_plain(text)).replace("٬", ",").replace("٫", ".")
    plain = re.sub(r"^\W*\d{1,2}\s*[.)۔]\s+", "", plain)                                # "3. " opens a list item
    plain = re.sub(r"(\d+)\s*(?:दशमलव|দশমিক)\s*(\d+)", r"\1.\2", plain)                # 99 दशमलव 5
    plain = re.sub(r"(?<=[^\W\d_])\s?[-–]\s?19\b", " ", plain)                           # COVID-19
    plain = _SPOKEN_DECIMAL.sub(                                                          # 10 दशमलव दो-पांच
        lambda m: f"{m[1]}." + "".join(_HINDI_DIGITS[w] for w in re.split(r"\s*-\s*", m[2].strip(" -"))) + " ", plain)
    plain = _ORDINAL.sub(" ", plain)
    plain = re.sub(r"\bFY\s*['’]?(\d\d)\b(?!\s*[-–])", r"FY 20\1", plain)                  # FY 26
    plain = _HALF.sub(lambda m: list(_HALVES)[int(m.lastgroup[1:])], plain)
    plain = re.sub(r"(\d+)\s*पूर्णांक\s*(\d+)(?:\s*(?:दशांश|शतांश))?", r"\1.\2", plain)   # Marathi decimals
    plain = re.sub(r"(?<!\d)(\d{1,2}),\s*((?:19|20)\d\d)(?![\d,])", r"\1 ; \2", plain)         # 19,2026 is a date
    plain = re.sub(r"(?<=\d)\s+,(?=\d)", ",", plain)                                    # 4 ,02,457
    # Year ranges first, so that "2026- 31.03.2027" is not taken for one.
    plain = _YEARS.sub(lambda m: f"{m[1]} - {m[1][:2]}{m[2]}", plain)
    plain = _YEARS_REVERSED.sub(
        lambda m: f"{m[2]} - {m[2][:2]}{m[1]}" if int(m[1]) == (int(m[2]) + 1) % 100 else m[0], plain)
    plain = re.sub(r"(?<![\d.,/-])(\d{1,2}[./-]\d{1,2}[./-])(\d\d)(?![\d./-])", r"\g<1>20\2", plain)   # 31-03-31
    return _DATE.sub(lambda m: f"{m[1]} ; {m[3]}", plain)                               # months are often words


def figures(text: str) -> list[Figure]:
    """Every figure in `text`, with numbers written in parts put together."""
    plain = _tidy(text)
    found: list[Figure] = []
    open_value = open_scale = 0.0                         # a number that may still go on
    open_end = -1
    for match in _NUMBER.finditer(plain):
        token = match.group().strip(",.")
        if token.count(".") > 1:
            found += [Figure(part, float(part), float(part)) for part in token.split(".") if part.isdigit()]
            open_end = -1
            continue
        number = float(token.replace(",", "") or 0)
        scale, end, bare = _scale_after(plain, match.end())
        whole = number.is_integer() and "." not in token

        if open_end >= 0 and whole and not plain[open_end : match.start()].strip():
            unit = scale
            while unit > 1 and unit * number >= open_scale * 1e5:     # "60 हजार कोटी": the crore covers it all
                unit /= 1e7 if unit >= 1e7 else unit
            outer = scale / unit if unit else 1.0
            if number * unit < open_scale:
                value = open_value + number * unit                    # 2 लाख 50 हजार, 4 हजार 111 कोटी
                found[-1] = Figure(f"{value:,.0f}", value, value * outer)
                open_value, open_scale = value * outer, outer if outer > 1 else unit
                open_end = end if bare else -1
                continue
        found.append(Figure(token, number, number * scale))
        open_value, open_scale, open_end = number * scale, scale, end if bare and whole and scale > 1 else -1
    return found


def missing_from(wanted: list[Figure], pool: list[Figure]) -> list[Figure]:
    """Figures in `wanted` that appear nowhere in `pool`."""
    return [f for f in wanted if not any(f.same_as(g) for g in pool)]


def _digits(f: Figure) -> str:
    return re.sub(r"\D", "", f.shown).strip("0")


def _same_slot(a: Figure, b: Figure) -> bool:
    """Could one be a slip of the other? 10,016.10 and 10,061.10 could; 63 and 2026 could not."""
    if max(a.number, b.number) < 10 and not (a.telling or b.telling):
        return False                                      # "3rd year": small numbers are often words
    if _digits(a) == _digits(b) and len(_digits(a)) > 1:
        return True                                       # a lost or moved decimal point: 3.41 and 341
    near = any(max(p, q) <= 30 * min(p, q) for p, q in ((a.number, b.number), (a.scaled, b.scaled)))
    both_long = min(len(re.sub(r"\D", "", f.shown)) for f in (a, b)) >= 3
    if not near or a.is_year != b.is_year or (a.telling != b.telling and not both_long):
        return False
    x, y = (re.sub(r"\D", "", f.shown) for f in (a, b))
    if abs(len(x) - len(y)) > 1:
        return False
    row = list(range(len(y) + 1))
    for i, p in enumerate(x, 1):                          # edit distance between the digits
        row, last = [i] + row[1:], row
        for j, q in enumerate(y, 1):
            row[j] = min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (p != q))
    return row[-1] <= max(1, max(len(x), len(y)) // 2)


def unpaired(mine: list[Figure], theirs: list[Figure]) -> list[Figure]:
    """Figures left over after pairing each one with an equal figure on the other side, once."""
    left, pool = [], list(theirs)
    for f in mine:
        partner = next((g for g in pool if f.same_as(g)), None)
        if partner:
            pool.remove(partner)
        else:
            left.append(f)
    return left


def compare_figures(
    source: str, target: str, spare_elsewhere: list[Figure], one_to_one: bool = True
) -> tuple[list[tuple[str, str]], list[str]]:
    """Check the figures of two matched passages.

    Returns (figures given differently, as pairs; figures left out of this passage).

    `spare_elsewhere` holds the figures of the rest of the translation that their own
    originals do not explain. A figure found there has merely moved, which is no mistake. A
    number written out in words is none either: an alert needs a wrong figure in its place, or
    a specific figure (not 5, 10 or a year) that is gone from a passage which does use digits.
    Years are compared only if one sentence matches one sentence (`one_to_one`), because
    joined sentences often bring a year of their own.
    """
    mine, theirs = figures(source), figures(target)
    left = missing_from(missing_from(unpaired(mine, theirs), theirs), spare_elsewhere)
    spare = unpaired(theirs, mine)
    differ, absent = [], []
    for a in left:
        slip = next((b for b in spare if _same_slot(a, b) and (one_to_one or not a.is_year)), None)
        if slip:
            spare.remove(slip)
            differ.append((a.shown, slip.shown))
        elif theirs and a.telling and not (a.number <= 10 and a.number.is_integer()) and a.shown not in absent:
            absent.append(a.shown)
    return differ, absent


def spare_figures(passages: list[tuple[str, str]], unmatched: list[str]) -> list[list[Figure]]:
    """For each matched (source, target) pair: the figures found elsewhere in the translation
    that nothing there explains."""
    alone = [f for text in unmatched for f in figures(text)]
    spare = [unpaired(figures(target), figures(source)) for source, target in passages]
    return [alone + [f for j, fs in enumerate(spare) if j != i for f in fs] for i in range(len(passages))]
