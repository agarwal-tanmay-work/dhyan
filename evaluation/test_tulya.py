"""Tests that need no key and no network. Run:  pytest evaluation/test_tulya.py"""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
from tulya import param2  # noqa: E402
from tulya.figures import compare_figures, figures, missing_from  # noqa: E402
from tulya.languages import LANGUAGES, detect  # noqa: E402
from tulya.readers import read_file  # noqa: E402
from tulya.segment import Point, points_from_text, split_sentences, text_of  # noqa: E402

NOTICES = sorted((ROOT / "src" / "data" / "notices").glob("*.json"))


@pytest.fixture(autouse=True)
def fresh_clone(monkeypatch):
    """Only the files in the repository: no key, no local cache, and no way out."""
    monkeypatch.setenv("BHARATGEN_API_KEY", "")
    monkeypatch.setattr(param2, "cache", param2.Cache(None))
    monkeypatch.setattr(param2.httpx, "post", lambda *a, **k: pytest.fail("a model call was attempted"))
    server._visits.clear()


@pytest.fixture
def web():
    return TestClient(server.app)


# ------------------------------------------------------------------ figures

@pytest.mark.parametrize("text", [
    "2,50,000 and 4,111 crore", "ढाई लाख और 4,111 करोड़", "2 लाख 50 हजार आणि 4 हजार 111 कोटी", "আড়াই লক্ষ ও ৪,১১১ কোটি",
    "இரண்டரை லட்சம், ரூ.4,111 கோடி", "ڈھائی لاکھ اور 4,111 کروڑ", "ଅଢ଼େଇ ଲକ୍ଷ, ୪,୧୧୧ କୋଟି", "ਢਾਈ ਲੱਖ, 4,111 ਕਰੋੜ",
])
def test_indian_ways_of_writing_a_figure(text):
    assert not missing_from(figures("2.5 lakh and Rs. 4,111 crore"), figures(text))


@pytest.mark.parametrize("source, target, differ, absent", [
    ("Rs.10,016.10 crore per annum", "লুপা করোর ১০,০৬১.১০ গী", [("10,016.10", "10,061.10")], []),      # digits swapped
    ("an outlay of Rs.23,731 crore", "২৩.৭৩১ কোটি টাকা খরচে", [("23,731", "23.731")], []),               # comma became point
    ("140 districts in 14 States", "রাজ্য ১৪দা জিলা ১৪দা", [("140", "14")], []),                          # zero lost
    ("32 lakh farmers", "୩.୨ ନିୟୁତ ଚାଷୀ", [], []),                                                        # 3.2 million is right
    ("from 01.10.2026 to 31.03.2027", "یکم اکتوبر 2026 سے 31 مارچ 2027", [], []),                        # month in words
    ("85% of the cost, at 0.50% fee", "लागत का 85 प्रतिशत", [], ["0.50"]),                                # left out
    ("Rs.2.56 lakh crore during 2004-05 to 2013-14.", "২০০৪-০৫দগী ২০১৩-১৪ ফাওবগী লাখ ২.৫৬, কোতি ১.৫", [], []),               # a year range ends a sentence
    ("w.e.f. 01.10.2026 to 31.03.2027", "(০১.১০.২০২৬- ৩১.০৩.২০২৭)", [], []),                               # dates joined by a dash
    ("in the 3rd year", "तीसरे वर्ष में, 1 बार", [], []),                                                  # small numbers are often words
])
def test_comparing_figures(source, target, differ, absent):
    assert compare_figures(source, target, []) == (differ, absent)


# ------------------------------------------------------------------ sentences and languages

@pytest.mark.parametrize("text, count", [
    ("The fee is Rs. 500. Dr. A. P. J. Rao said so. Is it 2.5 lakh?", 3),
    ("यह योजना है। इसकी लागत रु. 500 करोड़ है।", 2), ("یہ اسکیم ہے۔ اس کی لاگت 500 کروڑ ہے۔", 2),
    ("ᱱᱚᱣᱟ ᱫᱚ ᱢᱤᱫ ᱠᱟᱱᱟ ᱾ ᱟᱨ ᱢᱤᱫᱴᱟᱝ ᱾", 2), ("ꯁꯛꯐꯝ ꯍꯥꯏꯕꯁꯤ ꯊꯕꯛ꯫ ꯑꯃꯁꯨꯡ ꯑꯇꯣꯞꯄ꯫", 2), ("2 · Barley · 2286 · 1447 · 58. Next · 136", 1),
])
def test_splitting(text, count):
    assert len(split_sentences(text)) == count


def test_languages_are_recognised():
    sample = json.loads((ROOT / "src" / "web" / "sample22.json").read_text(encoding="utf-8"))
    right = sum(detect(v["text"]) == v["language"] for v in sample["versions"])
    assert right >= 20, f"{right} of 22"


def test_every_official_version_is_recognised():
    """Manipuri and Assamese share a letter that Bengali lacks. Manipuri was once called Assamese."""
    for path in (ROOT / "src" / "data" / "notices").glob("*.json"):
        for code, version in json.loads(path.read_text(encoding="utf-8"))["versions"].items():
            assert detect("\n".join(p["text"] for p in version["points"])) == code.split("-")[0], (path.stem, code)


def test_a_pdf_reads_like_the_text():
    example = ROOT / "extra" / "example"
    pages = read_file("notice.pdf", (example / "pension-english.pdf").read_bytes())
    text = (example / "pension-english.txt").read_text(encoding="utf-8")
    assert [p.text for p in points_from_text(pages, param2.is_known)] == [p.text for p in points_from_text(text, param2.is_known)]


def test_a_notice_survives_being_written_out_and_read_back():
    texts = changed = 0
    for path in NOTICES:
        page = json.loads(path.read_text(encoding="utf-8"))
        for listed in [page["points"], *(v["points"] for v in page["versions"].values())]:
            points = [Point(p["text"], p["block"], p.get("heading", False)) for p in listed]
            again = points_from_text(text_of(points), param2.is_known)
            texts += 1
            changed += [p.text for p in points] != [p.text for p in again]
    assert texts > 400 and changed == 0


# ------------------------------------------------------------------ the product, as a visitor uses it

def ask(web, original, *versions):
    return web.post("/api/check", json={"original": {"text": original}, "versions": [{"text": v} for v in versions]})


def lines_of(prid, code=None):
    page = json.loads((ROOT / "src" / "data" / "notices" / f"{prid}.json").read_text(encoding="utf-8"))
    return [p["text"] for p in (page["versions"][code] if code else page)["points"]]


def test_the_pages_and_the_data_are_served(web):
    assert "Tulya" in web.get("/").text
    index = web.get("/api/notices").json()
    assert len(index["notices"]) == len(NOTICES)
    assert web.get(f"/api/notices/{index['notices'][0]['id']}").status_code == 200
    assert web.get("/api/notices/1").status_code == 404
    assert web.get("/api/notices/..%2Findex").status_code == 404


def test_the_tamil_pension_notice_never_says_how_much_the_pension_is(web):
    found = ask(web, "\n".join(lines_of("2216718")), "\n".join(lines_of("2216718", "ta"))).json()
    left_out = [found["points"][i]["text"] for i, s in enumerate(found["versions"]["ta"]["source_status"]) if s == "missing"]
    assert any("Rs.1,000 to Rs.5,000 per month" in text for text in left_out)
    assert found["usage"]["calls"] == 0


def test_deleting_a_line_is_noticed_without_the_model(web):
    hindi = lines_of("2216718", "hi")
    gone = next(i for i, text in enumerate(hindi) if "5,000" in text)
    before = ask(web, "\n".join(lines_of("2216718")), "\n".join(hindi)).json()["versions"]["hi"]
    after = ask(web, "\n".join(lines_of("2216718")), "\n".join(hindi[:gone] + hindi[gone + 1 :])).json()["versions"]["hi"]
    assert after["carried"] == before["carried"] - 1


def test_changing_a_figure_is_noticed_without_the_model(web):
    hindi = "\n".join(lines_of("2216718", "hi")).replace("5,000", "3,000")
    found = ask(web, "\n".join(lines_of("2216718")), hindi).json()
    assert found["versions"]["hi"]["figures"][0]["source"] == "5,000"
    assert found["versions"]["hi"]["figures"][0]["target"] == "3,000"
    assert found["usage"]["calls"] == 0 and found["usage"]["borrowed"] == 1


def test_gaps_in_all_22_languages(web):
    sample = json.loads((ROOT / "src" / "web" / "sample22.json").read_text(encoding="utf-8"))
    reply = web.post("/api/check", json={"original": sample["original"], "versions": [{k: v[k] for k in ("language", "text")} for v in sample["versions"]]})
    versions = reply.json()["versions"]
    assert set(versions) == set(LANGUAGES) - {"en"}
    right = sum(
        [i for i, s in enumerate(v["source_status"]) if s == "missing"] == sample["removed"][code] for code, v in versions.items()
    )
    assert right >= 20, f"{right} of 22 exactly right"


def test_new_text_without_a_key_gets_an_honest_answer(web):
    reply = ask(web, "The camp opens on Sunday. Bring your card.", "शिविर रविवार को खुलेगा।")
    assert reply.status_code == 503
    assert reply.json()["code"] == "no_key" and reply.json()["sentences"] == 3


def test_bad_input_is_refused_politely(web):
    assert ask(web, "One line only.", "एक").status_code == 422
    assert ask(web, "First point here.\nSecond point here.", "   ").status_code == 422
    assert web.post("/api/pib", json={"link": "https://example.com"}).status_code == 422
    assert web.post("/api/read", files={"file": ("a.exe", b"MZ")}).status_code == 422
    assert web.post("/api/read", files={"file": ("a.txt", "नमस्ते दुनिया, यह एक सूचना है।".encode())}).json()["language"] == "hi"


def words(path: Path) -> dict[str, str]:
    return dict(re.findall(r'"([\w. ]+)": "((?:[^"\\]|\\.)*)"', path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("code", ["hi", "mr", "bn", "ta"])
def test_no_language_of_the_interface_leaves_anything_out(code):
    """Tulya would be a poor advertisement for itself otherwise."""
    english, other = words(ROOT / "src" / "web" / "strings.js"), words(ROOT / "src" / "web" / "words" / f"{code}.js")
    assert {k for k in english if not k.endswith(".1") or k.startswith(("how", "limit"))} <= set(other)
    assert set(other) - set(english) <= {"left.out.1", "verdict.gap.1"}
    for key, text in other.items():
        if key in english and not key.endswith(".1"):
            assert set(re.findall(r"{\w+}", text)) == set(re.findall(r"{\w+}", english[key])), key


# ------------------------------------------------------------------ the rule of the Embeddathon

def test_param2_is_the_only_model():
    others = r"openai|anthropic|transformers|torch|tensorflow|onnx|sentence_transformers|cohere|gemini|llama|rerank|fasttext|sklearn"
    for path in (ROOT / "src").rglob("*.py"):
        code = path.read_text(encoding="utf-8")
        assert not re.search(rf"^\s*(import|from)\s+({others})", code, re.M), path
        if path.name != "param2.py":
            assert "/embeddings" not in code and "Authorization" not in code, path
    assert not re.search(others, (ROOT / "requirements.txt").read_text(encoding="utf-8"), re.I)
    for path in (ROOT / "src" / "web").glob("*.js"):
        assert not re.search(r"https?://(?!pib\.gov\.in|www\.w3\.org)", path.read_text(encoding="utf-8")), path
