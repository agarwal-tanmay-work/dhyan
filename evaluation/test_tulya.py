"""Tests that need no key and no network. Run:  pytest evaluation/test_tulya.py"""

import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
from tulya import param2  # noqa: E402
from tulya.figures import compare_figures, figures, missing_from  # noqa: E402
from tulya.languages import LANGUAGES, detect  # noqa: E402
from tulya.bench import Item, Pair, audit_pairs  # noqa: E402
from tulya.bench import rules as bench_rules  # noqa: E402
from tulya.bench.items import Found  # noqa: E402
from tulya.pib import release_id  # noqa: E402
from tulya.readers import Unreadable, read_file  # noqa: E402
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


def test_files_as_offices_save_them():
    """Notepad's "Unicode", Word, LibreOffice and a saved web page all give the same lines."""
    lines = ["अटल पेंशन योजना 2030-31 तक जारी रहेगी।", "Year · 2026"]
    import docx

    word = docx.Document()
    word.add_paragraph(lines[0])
    row = word.add_table(rows=1, cols=2).rows[0]
    row.cells[0].text, row.cells[1].text = "Year", "2026"
    saved = io.BytesIO()
    word.save(saved)

    office = "urn:oasis:names:tc:opendocument:xmlns:"
    odt = io.BytesIO()
    with zipfile.ZipFile(odt, "w") as package:
        package.writestr("content.xml", f'<office:document-content xmlns:office="{office}office:1.0" xmlns:text="{office}text:1.0" '
                         f'xmlns:table="{office}table:1.0"><office:body><office:text><text:p>{lines[0]}</text:p><table:table>'
                         "<table:table-row><table:table-cell><text:p>Year</text:p></table:table-cell><table:table-cell>"
                         "<text:p>2026</text:p></table:table-cell></table:table-row></table:table></office:text></office:body>"
                         "</office:document-content>")
    page = f"<html><body><script>x()</script><p>{lines[0]}</p><table><tr><td>Year</td><td>2026</td></tr></table></body></html>"
    plain = "\n".join(lines)
    for name, data in [("a.txt", plain.encode("utf-16")), ("a.txt", b"\xef\xbb\xbf" + plain.encode()), ("a.docx", saved.getvalue()),
                       ("a.odt", odt.getvalue()), ("a.html", page.encode())]:
        assert read_file(name, data).split("\n") == lines, name


@pytest.mark.parametrize(("name", "data", "says"), [
    ("old.doc", b"\xd0\xcf\x11\xe0", "Save it as .docx"), ("a.txt", b"  \n ", "empty"), ("a.xlsx", b"PK", "reads .txt"),
    ("a.pdf", b"%PDF-1.4 broken", "could not be opened"), ("a.txt", b"\xff\x00\xfe" * 9, "not in UTF-8"),
])
def test_files_tulya_cannot_read_are_refused_politely(name, data, says):
    with pytest.raises(Unreadable, match=says):
        read_file(name, data)


@pytest.mark.parametrize(("link", "prid"), [
    ("https://www.pib.gov.in/PressReleasePage.aspx?PRID=2216718&reg=3&lang=1", "2216718"), (" 2216718 ", "2216718"),
    ("https://pib.gov.in/PressReleseDetailm.aspx?PRID=2216718", "2216718"), ("https://example.com/?PRID=2216718", None),
    ("https://pib.gov.in/PressReleasePage.aspx?PRID=" + "9" * 40, None), ("PRID=5", None), ("", None),
])
def test_pib_links(link, prid):
    assert release_id(link) == prid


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


def test_wrong_requests_get_a_sentence_not_a_field_list(web):
    original = {"text": "One sentence. And another one."}
    for body, says in [({"original": original, "versions": []}, "at least one translation"),
                       ({"original": original, "versions": [original] * 23}, "up to 22"),
                       ({"original": original, "versions": [original], "key": "k" * 201}, "too long to be")]:
        reply = web.post("/api/check", json=body)
        assert reply.status_code == 422 and says in reply.json()["detail"]


def test_the_sites_own_key_is_rationed(web, monkeypatch):
    """New sentences stop at the day's share. Stored sentences never cost anything, so they go on."""
    monkeypatch.setattr(server, "SHARED_TOKENS_PER_DAY", 0)
    example = ROOT / "extra" / "example"
    english, tamil = ((example / f"pension-{n}.txt").read_text(encoding="utf-8") for n in ("english", "tamil"))
    known = web.post("/api/check", json={"original": {"text": english}, "versions": [{"text": tamil}]})
    assert known.status_code == 200 and known.json()["usage"]["calls"] == 0
    new = web.post("/api/check", json={"original": {"text": english}, "versions": [{"text": tamil + "\nஇது ஒரு புதிய வாக்கியம்."}]})
    assert new.status_code == 503 and new.json()["code"] == "share"


def test_every_text_the_pages_ask_for_exists():
    """The pages name their texts by key; a missing key would show as an error to a visitor."""
    english = set(re.findall(r'"([\w. ]+)": "', (ROOT / "src" / "web" / "strings.js").read_text(encoding="utf-8")))
    for path in (ROOT / "src" / "web").glob("*.js"):
        for key in re.findall(r'\bt\("([\w.]+)"', path.read_text(encoding="utf-8")):
            assert key in english, (path.name, key)


# ------------------------------------------------------------------ translated benchmarks

def pair(question, options, answer, tr_question, tr_options, language="hi"):
    return Pair(f"test-{language}:0", Item.of(question, options, answer), Item.of(tr_question, tr_options, answer), language)


def kinds(found):
    return {(i.kind, i.level) for i in found.issues}


@pytest.mark.parametrize(("item", "expected"), [
    # Two options became one text; the right answer is one of them.
    (pair("Which is not supranational?", ["UN", "NATO", "ASEAN", "PLO"], 0, "कौन सा सुपरनेशनल नहीं है?",
          ["संयुक्त राष्ट्र", "संयुक्त राष्ट्र", "आसियान", "पीएलओ"]), {("key-collapsed", "broken")}),
    # The same, between two wrong options.
    (pair("Which is not supranational?", ["UN", "NATO", "ASEAN", "PLO"], 3, "कौन सा सुपरनेशनल नहीं है?",
          ["संयुक्त राष्ट्र", "संयुक्त राष्ट्र", "आसियान", "पीएलओ"]), {("collapsed", "weakened")}),
    # A spreadsheet turned fractions into dates.
    (pair("What is the ratio?", ["1/1", "5/4", "5/3", "10/5"], 1, "अनुपात क्या है?", ["1-Jan", "4-May", "3-May", "5-Oct"]),
     {("date", "broken"), ("date", "weakened")}),
    # A number of the question went missing; a single digit written as a word is only worth a look.
    (pair("A survey of 120 graduates found 32 unhappy.", ["88", "32", "120", "None"], 1, "स्नातकों के सर्वेक्षण में 32 नाखुश पाए गए।",
          ["88", "32", "120", "कोई नहीं"]), set()),
    (pair("A survey of 120 graduates found 32 unhappy.", ["Most", "Some", "Few", "None"], 1, "स्नातकों के सर्वेक्षण में बत्तीस नाखुश पाए गए।",
          ["अधिकांश", "कुछ", "थोड़े", "कोई नहीं"]), {("figure", "broken")}),
    (pair("It took 5 days to heal.", ["Yes", "No", "Maybe", "Never"], 0, "ठीक होने में पांच दिन लगे।",
          ["हाँ", "नहीं", "शायद", "कभी नहीं"]), {("figure", "check")}),
    # The translation went round in circles.
    (pair("What did the poet want to say about America?", ["A", "B", "C", "D"], 0,
          "कवि कवि कवि कवि कवि कवि", ["A", "B", "C", "D"]), {("garbled", "broken")}),
    # A passage question whose translation stops half way.
    (pair("This question refers to the following information. " + "A long passage about trade and empire. " * 8 + "Which trend does it show?",
          ["Trade", "War", "Faith", "Art"], 0, "यह प्रश्न निम्नलिखित जानकारी से संबंधित है।", ["व्यापार", "युद्ध", "आस्था", "कला"]), {("cut", "broken")}),
    # A different number of options.
    (pair("Which memory?", ["SRAM", "DRAM", "Both SRAM and DRAM"], 1, "कौन सी मेमोरी?", ["एसआरएएम", "डीआरएएम", "दोनों", "नान"]),
     {("count", "broken")}),
])
def test_rules_find_what_breaks_a_translated_question(item, expected):
    found = Found()
    bench_rules.check(item, found)
    assert {(k, level) for k, level in kinds(found) if k != "english"} == expected


def test_param2_sees_options_that_traded_places():
    """Real translated items with the right answer swapped for a wrong one. Built from the shipped
    vectors of the audited sample: no key, no network. On 520 such items the audit finds 78.5%."""
    param2.cache.preload(ROOT / "evaluation" / "bench_vectors.npz")
    broken = []
    for name in ("openai-hi", "openai-bn", "sarvam-hi"):
        sample = json.loads((ROOT / "src" / "data" / "bench" / "sets" / f"{name}.json").read_text(encoding="utf-8"))
        for e in (e for found in sample["examples"].values() for e in found):
            texts = [e["english"]["question"], *e["english"]["options"], e["translated"]["question"], *e["translated"]["options"]]
            options = list(e["translated"]["options"])
            wordy = all(len(o.split()) >= 2 for o in e["english"]["options"]) and len(set(options)) == len(options)
            if wordy and not param2.count_unknown(texts):
                swap = (e["answer"] + 1) % len(options)
                options[e["answer"]], options[swap] = options[swap], options[e["answer"]]
                broken.append(Pair(f"test-{name}", Item.of(e["english"]["question"], e["english"]["options"], e["answer"]),
                                   Item.of(e["translated"]["question"], options, e["answer"]), name.split("-")[1]))
    broken = broken[:20]
    assert len(broken) >= 8, "the shipped vectors cover the audited sample"
    found = [v for v in audit_pairs(broken, use_model=True) if any(i.kind == "order" for i in v.issues)]
    assert len(found) >= 0.6 * len(broken)


def test_the_audited_benchmarks_are_served(web):
    index = web.get("/api/bench").json()
    assert len(index["sets"]) == 12 and {s["source"] for s in index["sets"]} == {"sarvam", "openai"}
    tamil = web.get("/api/bench/sarvam-ta").json()
    assert tamil["broken_subjects"]["moral_scenarios"] == 895
    assert web.get("/api/bench/evaluation").status_code == 200
    for name in ["../index", "sarvam-xx", "drop table", "x" * 40]:
        assert web.get(f"/api/bench/{name}").status_code == 404


def test_an_audit_request_is_checked_before_any_model_call(web):
    item = {"english": {"question": "Q?", "options": ["a", "b"], "answer": 5}, "translated": {"question": "प्र?", "options": ["क", "ख"]}}
    for body, says in [({"items": [item]}, "right answer"), ({"items": []}, "at least one item"),
                       ({"items": [dict(item, english={**item["english"], "answer": 0})] * 51}, "up to 50"),
                       ({"items": [dict(item, english={**item["english"], "answer": 0, "options": ["a"]})]}, "two options")]:
        reply = web.post("/api/audit", json=body)
        assert reply.status_code == 422 and says in reply.json()["detail"], (says, reply.json())


def test_an_audit_without_a_key_says_so(web):
    item = {"english": {"question": "Which planet is red?", "options": ["Mars", "Venus"], "answer": 0},
            "translated": {"question": "कौन सा ग्रह लाल है?", "options": ["मंगल", "शुक्र"]}, "language": "hi"}
    reply = web.post("/api/audit", json={"items": [item]})
    assert reply.status_code == 503 and reply.json()["code"] in ("no_key", "share")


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


# ------------------------------------------------------------------ Dhyan: listening to a call

from dhyan import mcp as dhyan_mcp  # noqa: E402
from dhyan.listen import Turn as CallTurn  # noqa: E402
from dhyan.listen import listen  # noqa: E402
from dhyan.routes import choose  # noqa: E402


@pytest.mark.parametrize(("signals", "strain", "history", "route"), [
    ({"distress", "anger", "wants_human"}, 0, {}, "safety"),          # safety before everything
    ({"urgency", "fear"}, 0, {}, "emergency"),
    ({"wants_human", "anger"}, 0, {}, "human"),
    ({"anger", "sadness"}, 0, {}, "angry_and_sad"),                    # not handled like anger alone
    ({"anger"}, 0, {}, "de_escalate"),
    ({"sadness"}, 0, {}, "gentle"),
    ({"fear"}, 0, {}, "afraid"),
    ({"anger"}, 6.0, {}, "escalate"),                                  # strain over several turns
    ({"abuse"}, 0, {}, "boundary"), ({"abuse"}, 0, {"abuse": 1}, "escalate"),
    ({"confusion"}, 0, {}, "simplify"), ({"confusion"}, 0, {"confusion": 2}, "escalate"),
    ({"repeat"}, 0, {}, "simplify"), ({"loop"}, 0, {}, "change_approach"),
    ({"satisfied"}, 0, {}, "close"), (set(), 0, {}, "continue"),
])
def test_every_feeling_has_its_route(signals, strain, history, route):
    assert choose(signals, strain, history).id == route


def test_example_calls_take_their_routes_from_shipped_vectors():
    param2.cache.preload(ROOT / "src" / "data" / "dhyan" / "anchors.npz")
    js = (ROOT / "src" / "web" / "calls.js").read_text(encoding="utf-8")
    calls = {cid: [CallTurn(s, t) for s, t in re.findall(r'\["(caller|agent)", "([^"]+)"\]', body)]
             for cid, body in re.findall(r'\{ id: "(\w+)".*?turns: \[(.*?)\] \}', js, re.S)}
    final = {cid: [h for h in listen(turns) if h.speaker == "caller"][-1].route["id"] for cid, turns in calls.items()}
    assert final == {"refund": "human", "loss": "angry_and_sad", "card": "emergency", "confused": "close", "abuse": "escalate", "distress": "safety"}


def test_the_mcp_server_speaks_the_protocol():
    hello = dhyan_mcp.answer({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    assert hello["result"]["serverInfo"]["name"] == "dhyan"
    tools = dhyan_mcp.answer({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    assert {t["name"] for t in tools} == {"listen_to_call", "check_reply", "list_routes"}
    assert dhyan_mcp.answer({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert "error" in dhyan_mcp.answer({"jsonrpc": "2.0", "id": 3, "method": "no/such"})
    routes = dhyan_mcp.answer({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_routes", "arguments": {}}})
    assert "safety" in json.loads(routes["result"]["content"][0]["text"])


def test_the_listening_api_checks_its_input(web):
    assert "safety" in web.get("/api/listen/routes").json()["routes"]
    assert web.get("/api/listen/evaluation").status_code == 200
    for body in [{"turns": []}, {"turns": [{"speaker": "robot", "text": "hi"}]}, {"turns": [{"speaker": "caller", "text": "x" * 2001}]},
                 {"turns": [{"speaker": "caller", "text": "hi"}] * 61}]:
        assert web.post("/api/listen", json=body).status_code == 422
    assert web.post("/api/reply", json={"english": "", "translated": "x"}).status_code == 422


# The one-model rule: Param 2 Embedding is the only AI model the product may use.
OTHER_MODELS = ("openai", "anthropic", "transformers", "sentence_transformers", "torch", "tensorflow",
                "cohere", "google.generativeai", "google.genai", "langchain", "llama_cpp", "ollama",
                "mistralai", "vertexai", "speech_recognition", "whisper", "onnxruntime")


def test_no_other_model_library_is_imported_by_the_product():
    found = []
    for path in (ROOT / "src").rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*(?:from|import)\s+([\w.]+)", line)
            if m and any(m.group(1) == name or m.group(1).startswith(name + ".") for name in OTHER_MODELS):
                found.append(f"{path.name}: {line.strip()}")
    assert not found, found


def test_only_param2_py_calls_a_model_and_only_once():
    callers = [p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.py")
               if re.search(r"httpx\.(post|Client)|urlopen|requests\.post", p.read_text(encoding="utf-8"))]
    # pib.py fetches press-release pages from pib.gov.in, which is not a model.
    assert callers == ["src/tulya/param2.py", "src/tulya/pib.py"], callers
    pib = (ROOT / "src" / "tulya" / "pib.py").read_text(encoding="utf-8")
    assert "embeddings" not in pib and "bharatgen" not in pib.lower()
    hosts = {h for h in re.findall(r"https://([\w.-]+)", pib)}
    assert hosts <= {"pib.gov.in", "www.pib.gov.in"}, hosts
    web = [p.name for p in (ROOT / "src" / "web").rglob("*.js") if "embeddings" in p.read_text(encoding="utf-8")]
    assert not web, web
    source = (ROOT / "src" / "tulya" / "param2.py").read_text(encoding="utf-8")
    assert source.count("httpx.post(") == 1
