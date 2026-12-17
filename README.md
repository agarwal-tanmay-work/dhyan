# Dhyan ध्यान, built on Tulya तुल्य

**A listening layer for AI call centres and chat agents, in every Indian language.**

India's support calls are moving to AI agents. Callers speak Hindi, Tamil, Bengali or Hinglish; they get angry, sad, scared, confused, or ask for a person, and a bot that does not notice keeps reading its script. Dhyan sits between the caller and any AI agent. On every turn it hears how the caller feels, notices a call going round in circles, chooses one of 13 routes (from "carry on" to "safety first, hand over now"), and checks every translated reply before the agent speaks it. Other agents plug in through an API or as MCP tools.

The only AI model inside is BharatGen's **Param 2 Embedding**. There is no language model: one set of example phrases, mostly English, works across Indian languages because Param 2 places sentences that mean the same close together, whatever the language. The same engine, Tulya, also audits translated AI benchmarks and government notices (below).

![Dhyan's live call: the caller's turns, the strain, the route and its steps](extra/screenshots/11-live-call.png)

| | |
|---|---|
| **Live product** | [tulya-gamma.vercel.app](https://tulya-gamma.vercel.app) · [Supervisor's desk](https://tulya-gamma.vercel.app/#/desk) · [Every route](https://tulya-gamma.vercel.app/#/routes) |
| **Pitch deck** | [Animated, in the browser](https://tulya-gamma.vercel.app/pitch.html) (arrow keys) · [PDF](extra/dhyan-pitch.pdf) · [PowerPoint with speaker notes](extra/dhyan-pitch.pptx) · [editable PowerPoint](extra/dhyan-slides.pptx) |
| **Demo video** | [58 seconds, made with Remotion](extra/dhyan-demo.mp4) ([source](extra/video/)) · [41-second walkthrough of the real app](extra/dhyan-app-walkthrough.mp4) |
| **Evaluation** | [How well it listens](#how-well-it-listens) · [All test results](evaluation/README.md) |
| **For agents** | [HTTP API](#plug-it-into-an-agent) · [MCP server](src/dhyan/mcp.py) |

---

## Contents

1. [What Dhyan does](#what-dhyan-does)
2. [Every route](#every-route)
3. [How it listens](#how-it-listens)
4. [Plug it into an agent](#plug-it-into-an-agent)
5. [How well it listens](#how-well-it-listens), [the limits and what we do about them](#the-limits-and-what-we-do-about-them)
6. [The rules, and how Dhyan keeps them](#the-rules-and-how-dhyan-keeps-them)
7. [Tulya: auditing translated benchmarks](#what-tulya-found)
8. [Every call to a model](#every-call-to-a-model)
9. [The same engine on public notices](#the-same-engine-on-public-notices)
10. [Folders, running your own server, credits](#folders)

## What Dhyan does

| Layer | What it gives the agent |
|---|---|
| **Feelings, per turn** | Anger, sadness, fear, distress, confusion, satisfaction, in 22 languages and Hinglish, with a score for each |
| **Needs, per turn** | Wants a person, urgency (fraud, theft, an emergency), abuse |
| **The call as a whole** | A caller repeating an earlier request; the agent giving the same answer again; strain that builds up turn by turn and fades when things go well |
| **A route** | What to do next, who takes over (bot, agent, senior agent, emergency desk, trained person) and the steps, in plain words |
| **Topics** | A company gives a few example phrases per topic, in any language, and callers in every language are routed to them |
| **Before speaking** | The agent's English reply and its translation are compared point by point and figure by figure: a dropped "within 7 working days" or ₹500 turned into ₹5,000 stops the reply |
| **The supervisor's desk** | All live calls, sorted by who needs a person first |

![The supervisor's desk: six calls in six languages, sorted by who needs a person first](extra/screenshots/12-supervisor-desk.png)

![Before the agent speaks: a translated reply that dropped a condition and turned 500 into 5000](extra/screenshots/13-before-speaking.png)

## Every route

Routes are checked from the top; the first that fits wins.

| Route | When | Action |
|---|---|---|
| Safety first | The caller speaks of ending their life or harming themselves | Stop the script, give the Tele-MANAS helpline (14416), transfer at once to a trained person |
| Emergency desk | Fraud, theft, a hacked account, a medical emergency | Take the first protective step, transfer ahead of the queue |
| Hand over now | The caller asks for a person | Transfer without retention offers, pass the history |
| Empathy, then a senior person | Angry **and** sad | Acknowledge both, apologise once, transfer to someone who can decide exceptions |
| Reassure and secure | Afraid, without an emergency | Calm, one concrete protective step, offer a person |
| Escalate | Strain built up, abuse twice, confusion three times, or the bot looping twice | Apologise and transfer with the history |
| Calm boundary | Abusive, the first time | No reply to insults, one polite boundary |
| De-escalate | Angry | Acknowledge in the caller's words, apologise once, a concrete next step with a time |
| Gentle care | Sad | Slow down, warm short sentences, offer a person |
| Make it simple | Confused, or repeating an earlier request | Shorter sentences, one step at a time, repeat back, offer the caller's language |
| Change approach | The bot gave the same answer again | Stop repeating; ask what is missing or hand over |
| Close warmly | Satisfied | Confirm what was done and close |
| Carry on | Nothing worrying | Continue |

The steps of each route are in [`src/dhyan/routes.py`](src/dhyan/routes.py) and on the [Routes page](https://tulya-gamma.vercel.app/#/routes).

## How it listens

1. **Example phrases, not training.** Each signal is defined by 6 to 10 phrases, mostly English with some Hindi and Hinglish ([`src/dhyan/signals.py`](src/dhyan/signals.py)), plus 17 ordinary support-call turns. Their vectors ship with the app.
2. **One vector per turn.** Param 2 turns each turn into 2,048 numbers. The usual direction of the turn's language is taken away, so that what the turn says counts, not which language it is in.
3. **Scores.** For each signal: how close the turn is to its nearest example phrase, minus how close it is to the nearest ordinary turn. A signal counts if its score passes its level **and** is within 0.10 of the strongest signal of that turn, because feelings come mixed and the strongest ones lead. Distress also counts when it is the strongest signal at 0.25 or more: missing it costs most.
4. **The call as a whole.** A caller turn within 0.80 of an earlier one repeats it; an agent turn within 0.93 of its previous one is the agent going round. Strain adds 2 for anger, 3 for abuse, 2 for a repeat, 1 for sadness, fear or confusion, takes 2 away for satisfaction, and keeps 60% from turn to turn. At 5 the call goes to a person.
5. **Route.** The first route in the table that fits.
6. **Topics** are matched to the average vector of each topic's examples, on the plain vectors: on MASSIVE (below) they route better that way.

## Plug it into an agent

**HTTP** (any language, any framework):

```bash
curl -X POST https://tulya-gamma.vercel.app/api/listen -H "content-type: application/json" \
  -d '{"turns": [{"speaker": "caller", "text": "मुझे किसी अधिकारी से बात करवाइए"}]}'
# -> {"now": {"signals": ["wants_human"], "strain": 0.0, "route": {"id": "human", "action": "hand_over", "steps": [...]}}, ...}

curl -X POST https://tulya-gamma.vercel.app/api/reply -H "content-type: application/json" \
  -d '{"english": "Your refund of Rs 500 ...", "translated": "आपका 5000 रुपये का रिफंड ..."}'
# -> {"safe": false, "missing": [...], "figures": [{"english": "500", "translated": "5000"}]}
```

`GET /api/listen/routes` lists every signal and route. A conversation is sent whole each time, so the API keeps no state and scales like any web page.

**MCP** (Claude, agent SDKs, your own agent): `cd src && python -m dhyan.mcp` is a stdio MCP server with three tools, `listen_to_call`, `check_reply` and `list_routes`. The agent that calls them is yours; Dhyan only adds Param 2's ears.

## How well it listens

**Routes on written turns.** We wrote 70 caller turns in 13 languages (Tamil, Bengali, Telugu, Marathi, Kannada, Gujarati, Hindi, Malayalam, Punjabi, Odia, Assamese, Urdu and English), each with the route a support supervisor would expect ([`evaluation/dhyan_turns.json`](evaluation/dhyan_turns.json)). **65 of 70** get it. The levels were tuned on these same turns, so this shows the routes work as designed, not how they do on new calls. The misses are listed in [`evaluation/results/dhyan_eval.json`](evaluation/results/dhyan_eval.json): two angry turns (Tamil, Gujarati) read as urgent or afraid, and three angry-and-sad turns (Hindi, English, Tamil) read as anger alone or as nothing.

**Topics on real requests.** MASSIVE (Amazon) holds real requests to a voice assistant, localised by professional translators. We gave Dhyan five English examples for each of 59 topics and routed 200 requests in each of seven Indian languages. Nothing of MASSIVE was used to tune Dhyan.

| Language | Dhyan | Dhyan, language direction taken away | Matching words |
|---|---|---|---|
| Hindi | 68% | 67% | 0.0% |
| Bengali | 64% | 65% | 1.0% |
| Tamil | 62% | 60% | 0.5% |
| Telugu | 60% | 56% | 1.5% |
| Kannada | 62% | 61% | 0.0% |
| Malayalam | 65% | 64% | 0.5% |
| Urdu | 63% | 59% | 1.0% |
| **Mean** | **64%** | 62% | 0.6% |

Chance is 1.7%. A keyword router cannot cross from English examples to Tamil requests at all; Param 2 does, with no example in the caller's language.

**Before speaking.** The reply check is Tulya's comparison of versions, tested on 9,210 sentences removed from translations in 22 languages: it finds 98.0% of them ([below](#the-same-engine-on-public-notices)).

### The limits, and what we do about them

| Limit | Within the rules, what is possible | Status |
|---|---|---|
| **Voice.** Dhyan reads text. | A speech-to-text model inside Dhyan would be a second AI model, which the rules forbid. Call platforms already turn speech into text for their own agents. Dhyan takes that transcript as it is, turn by turn, through `POST /api/listen` or the MCP tool. The platform's speech model, BharatGen's own included, runs in the platform; Dhyan stays Param 2 only. | Works today with any transcript |
| **Levels set on our own turns.** | The levels are numbers at the top of `src/dhyan/listen.py`, and the example phrases are a list in `src/dhyan/signals.py`. A company tunes both on its own consented calls without touching the method. Topics are already per request. | Ready to tune |
| **No native-speaker review yet.** | The written turns are in `evaluation/dhyan_turns.json`, one line each, ready for a reviewer per language. | Next step |
| **Mixed feelings in one sentence.** | Feelings within 0.10 of the strongest count together, so "angry and sad" is heard as both. Three of 70 written turns still lose one of the two. | Measured, listed |
| **Sarcasm, and calm words said angrily.** | Text alone cannot carry tone. Strain over several turns (repeats, loops) catches many of these calls even when single turns read calm. | Partly covered |
| **Event API access ends.** | The example calls, example phrases and both audits ship with their vectors, so the demo works without the API. New text needs Param 2: any server with the open weights works (see below). | Ready |

## The rules, and how Dhyan keeps them

| Rule (from the problem statement) | How |
|---|---|
| Param 2 Embedding is the only AI model; no LLM, other embedding model or re-ranker | One function calls a model: `_call()` in `src/tulya/param2.py`. A test fails if any other model library is imported, or if any other file calls an embeddings endpoint |
| A hidden model call disqualifies | Every place that can reach `_call()` is listed in [Every call to a model](#every-call-to-a-model). Each call is logged with its reason and token count |
| "Your product finds and shows the right content. It does not write new text." | Dhyan only measures and chooses. Every step it shows was written in advance in `routes.py`; the reply check compares two texts and writes neither |
| Work in at least two languages | Tested in 13 languages on written turns, 7 on real MASSIVE requests, 10 for the benchmark audit, 22 for the notices check |
| API access only for the registered team, never shared | The key lives in `.env` (ignored by git) and as a hidden server secret. It is never in the code or the page |
| Open-source libraries and public datasets with credit | See [Credits](#credits) |
| A short evaluation of how well it works | [How well it listens](#how-well-it-listens), [evaluation/README.md](evaluation/README.md), 85 automatic checks |

---

## What Tulya found

*Tulya is the engine under Dhyan. Its first product audits AI benchmarks translated into Indian languages.*

We audited two public translations of MMLU, the most used test of what a language model knows:

* **[Sarvam's `mmlu-indic`](https://huggingface.co/datasets/sarvamai/mmlu-indic)**: MMLU machine-translated into 10 Indian languages, 14,042 questions each.
* **[OpenAI's `MMMLU`](https://huggingface.co/datasets/openai/MMMLU)**: the same 14,042 questions translated by professional human translators. We used its Hindi and Bengali.

That is **168,504 translated questions**. Every one was checked by rules, and a sample of 300 questions (the same in all 12 sets) was also checked with Param 2 Embedding.

### Broken questions per language

"Broken" means a model that knows the right answer can still fail the question: the right answer reads the same as a wrong one, a number the question depends on is gone, the question itself is missing, or the translation loops.

| Translation | Broken | Weakened | Worth a look | Broken in the Param 2 sample |
|---|---|---|---|---|
| Kannada, machine (Sarvam) | **1,915 (13.6%)** | 77 | 103 | 31 of 300 |
| Tamil, machine (Sarvam) | **1,880 (13.4%)** | 43 | 138 | 30 of 300 |
| Odia, machine (Sarvam) | 1,283 (9.1%) | 58 | 143 | 14 of 300 |
| Malayalam, machine (Sarvam) | 1,248 (8.9%) | 27 | 217 | 10 of 300 |
| Bengali, machine (Sarvam) | 1,023 (7.3%) | 70 | 166 | 10 of 300 |
| Punjabi, machine (Sarvam) | 922 (6.6%) | 22 | 120 | 13 of 300 |
| Marathi, machine (Sarvam) | 916 (6.5%) | 52 | 125 | 9 of 300 |
| Gujarati, machine (Sarvam) | 912 (6.5%) | 26 | 127 | 6 of 300 |
| Telugu, machine (Sarvam) | 912 (6.5%) | 24 | 110 | 10 of 300 |
| Hindi, machine (Sarvam) | 759 (5.4%) | 33 | 108 | 9 of 300 |
| Bengali, human (OpenAI) | 77 (0.5%) | 22 | 105 | 2 of 300 |
| Hindi, human (OpenAI) | 49 (0.3%) | 31 | 143 | 3 of 300 |

![Share of broken questions per language, machine translation against human](extra/screenshots/7-broken-per-language.png)

Over the ten machine-translated sets, **11,770 of 140,420 questions (8.4%) are broken**. In the two human translations, 126 of 28,084 (0.4%). The full numbers for every kind of fault are in [`evaluation/results/bench_audit.json`](evaluation/results/bench_audit.json).

### Five findings, each one checked by reading the items

1. **All 895 moral-scenario questions are broken in Tamil and in Kannada.** MMLU's moral-scenarios subject offers four answers: *Wrong, Wrong · Wrong, Not wrong · Not wrong, Wrong · Not wrong, Not wrong*. Tamil translates them as two texts, each twice (தவறானது, தவறானது and தவறில்லை, தவறில்லை). Kannada drops the "not" from two of them (ತಪ್ಪು, ತಪ್ಪು twice and ತಪ್ಪು, ತಪ್ಪು ಅಲ್ಲ twice). Either way, the right answer always reads exactly like a wrong one. That is 6.4% of the whole test that no model can answer reliably.
2. **Passage questions lost the question.** We read 20 broken Hindi items picked at random. All 20 were real faults. In 14 of them the translation stops inside the reading passage, or keeps only its source line, so the question itself is missing. Four lost the passage or the figures needed to answer, one loops ("To Roosevelt" by Ruben Dario, 1904, again and again) and one gained a fifth option, नान (NaN).
3. **Translations that loop.** From 14 questions in Hindi to 235 in Malayalam, the translation repeats one word or line instead of translating, for example ஏற்கனவே ஏற்கனவே ஏற்கனவே … ("already already already") in Tamil.
4. **Two options become one word.** Hindi translates both "Epidemic" and "Pandemic" as महामारी, both "accuracy" and "precision" as सटीकता, and both "foot" and "legs" as पैर. Marathi turns "Vitamin K" into क जीवनसत्व, which is vitamin C.
5. **Even the human translation has faults.** In OpenAI's Hindi, 22 questions have fractions that a spreadsheet turned into dates: *5/4* became *4-May* and *1/64* became *Jan-64*. In its Bengali there are 25 such questions. In Hindi, "UN" and "NATO" are both संयुक्त राष्ट्र. In Bengali, one question was replaced by a fragment of an option, which Param 2 found and no rule could.

![A Tamil moral-scenario question: four different English answers, two different Tamil texts](extra/screenshots/8-tamil-moral-scenario.png)

![OpenAI's human Hindi translation: fractions turned into dates](extra/screenshots/9-human-hindi-dates.png)

All the examples above can be read in the app: choose a language on the front page, then a kind of fault.

## Why this matters to BharatGen

* **BharatGen reports results on translated tests.** PARAM-1 was evaluated on MMLU-Hi and a Hindi HellaSwag ([PARAM-1 paper](https://arxiv.org/abs/2507.13390)). Comparisons of Indian foundation models rely on such sets ([survey](https://arxiv.org/pdf/2608.11891)). When 5–14% of a test is broken, the ceiling is no longer 100%, differences between models of a few points mean little, and a model can be blamed for a translator's mistake.
* **Manual audits do not scale.** A manual audit of MILU, a native Indian benchmark, logged 156 duplicate-option cases and hundreds of translation defects. Checking 168,504 items by hand is not possible. Automated audits we found use machine-translation metrics or a language-model judge, and only for European languages ([EU20 study](https://arxiv.org/pdf/2604.01957)). We found no tool that checks Indian-language benchmarks item by item with an embedding model alone.
* **It plays to Param 2's strength.** BharatGen reports that matching a sentence to its translation is where Param 2 leads most clearly: 87.7 against 81.2 for the next best model ([blog](https://bharatgen.com/blogs/introducing-param-2-embedding-model/)). Tulya's hardest check, whether each translated option still matches its own English option, is exactly that task.
* **It gives back clean data.** For every audited set, Tulya offers the row numbers that passed every rule check, ready to download. A team can evaluate on the clean rows the same day.

## Try it

**Online:** [tulya-gamma.vercel.app](https://tulya-gamma.vercel.app). The site can check a question of your own with the event key until its credits run out. The audited sets never need a key.

1. **Read the broken questions.** On the front page, choose a language, then *See the broken questions*. Choose a kind of fault. Each card shows the English beside the translation, with the right answer in black and the faulty options in red.
2. **Download the clean rows** of a set: the button is on every set's page.
3. **Check your own question.** Under *Check a question*, start from a real example or paste an English question, its options, the right answer and the translation, then press the round button.

**On your computer** (Python 3.12 or newer):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/server.py          # then open http://localhost:8000
```

On Windows:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python src\server.py
```

**Audit a whole benchmark from the command line.** One JSON object per line, with `question`, `options`, `answer` (an index or a letter), `translated_question`, `translated_options` and `language`:

```bash
cd src
python -m tulya.bench ../extra/example/benchmark-items.jsonl            # rules only: free, no key
python -m tulya.bench ../extra/example/benchmark-items.jsonl --model    # also Param 2 (needs a key)
python -m tulya.bench my-items.jsonl --strict                           # status 1 if any item is broken
```

It prints one verdict per item as JSON, and counts at the end. On the five example items it reports four broken and one weakened.

To use Param 2, copy `.env.example` to `.env` and put your key in it.

## How it works

```mermaid
flowchart LR
  A[English item and<br/>its translation] --> B[Pair every field:<br/>question, option A, B, ...]
  B --> R[Rules: equal options,<br/>lost numbers, dates,<br/>loops, cut text]
  B --> E[Param 2 Embedding:<br/>one vector per field]
  E --> C[Take each language's<br/>usual direction away]
  C --> O[Match options one to one]
  C --> S[Options that mean the same]
  C --> D[Question drift]
  R --> V[Verdict: broken, weakened,<br/>worth a look, clean]
  O --> V
  S --> V
  D --> V
```

### 1. Pairing

Each translated item is set beside its English original: the question with the question, option A with option A, and so on. Sarvam's sets carry the English in the same row order. OpenAI's sets follow `cais/mmlu` row for row: we checked that the subject and the answer key agree on all 14,042 rows. Sarvam's English matches `cais/mmlu` word for word on 14,032 of 14,042 rows, which also gives each Sarvam row its subject.

### 2. Rule checks, on every item

| Check | What it looks for | Level |
|---|---|---|
| Right answer reads like a wrong one | Two options identical in the translation (same text after Unicode normalisation, spacing and the final full stop or danda) although different in English, one of them the right answer | broken |
| Two wrong options read the same | The same, between two wrong options | weakened |
| Fraction turned into a date | An English option like `5/4` and a translation with a month name like `4-May` | broken for the right answer, else weakened |
| Number lost or changed | A number of the English question missing from the whole translated item, or a number of an option missing from its translation. Numbers are compared in any Indian script, with `1,00,000` read as `100000`. A lost single digit may only have been written as a word ("$1" as एक डॉलर), so it is only worth a look | broken (question, or the right answer), weakened (a wrong option), worth a look (single digits) |
| Translation repeats itself | A word repeated four times in a row, or one word or short phrase making up more than 35% of a long text, where the English does not do so | broken |
| Part of the question missing | A question of 120 characters or more whose translation is shorter than 45% of the usual length. The usual length is measured per language over whole benchmarks: Hindi translations, for instance, are 0.97 times as long as the English | broken |
| Different number of options | The translation has more or fewer options | broken |
| Left in English | An option of two or more English words left as it was | worth a look |

These run on all 168,504 items in about a minute, with no model call.

### 3. Param 2 checks, where vectors exist

Every question and option, English and translated, becomes one Param 2 vector (2,048 numbers, no instruction). All the vectors of one language share a common direction that says "this is Hindi" more than what the text means. Tulya takes that direction away first (the usual vector of each language, measured on IN22, mixed with the average of the batch). This is the same correction that lifts Param 2's matching of English and Manipuri from 74.6% to 88.1% ([measured here](evaluation/README.md)).

* **Options out of order.** For an item with up to six options that contain words, Tulya scores every one-to-one matching of translated to English options and keeps the best. If a different matching beats the given order by more than 0.35 in total similarity, and every moved option is at least 0.10 closer to its new partner than to its own, the options were translated from different English options. If the right answer moved, the answer key points to the wrong text: broken. Options like "4" or "x²" are left to the rules, since a vector of a single number says little.
* **Two options mean the same.** Two translated options with a similarity of 0.86 or more, while their English originals are at least 0.25 less similar, no longer offer a choice.
* **Question drift.** A translated question whose similarity to its English is below 0.45, and more than four spreads below the usual similarity in that language, is worth a look. The usual similarity is measured once on the human translations (Hindi 0.89, spread 0.05) and stored in [`src/data/bench/calibration.json`](src/data/bench/calibration.json), so a single item can be judged on its own.

All cut-offs are written at the top of [`src/tulya/bench/meaning.py`](src/tulya/bench/meaning.py) and [`src/tulya/bench/rules.py`](src/tulya/bench/rules.py). One was changed after we read the results. The option-order gain started at 0.20, but two correct Bengali translations of "Wildfires" and "Floods" (দাবানল, বন্যা) were flagged at 0.21, so we raised it to 0.35 and added the per-option margin. We report that change here rather than hide it.

### 4. Verdict

Each item gets its worst level: **broken** (a model that knows the answer can fail it), **weakened** (still answerable, but a distractor is lost or changed), **worth a look**, or **clean**. The app and the command line show every issue with its evidence, for example "B and C both read: पैर".

## Every call to a model

There is **one** model call in this repository: the function `_call()` in [`src/tulya/param2.py`](src/tulya/param2.py). It sends `POST /v1/embeddings` to Param 2 Embedding with up to 96 texts and no instruction. Up to three requests go out at once. There is no language model, no re-ranker and no other embedding model, in the product or in the evaluation. Texts already seen are never sent again: vectors are cached per text.

These are all the places that can reach it:

| Where | When | What is sent |
|---|---|---|
| `POST /api/listen` in [`src/server.py`](src/server.py) | An agent or the live-call page sends a conversation | The turns, and topic examples, not seen before |
| `POST /api/reply` in [`src/server.py`](src/server.py) | An agent checks a translated reply | The sentences of both replies, if not seen before |
| [`src/dhyan/mcp.py`](src/dhyan/mcp.py) | An MCP client calls `listen_to_call` or `check_reply` | The same |
| [`evaluation/dhyan_eval.py`](evaluation/dhyan_eval.py) | We ran it for the tests above | 70 written turns, 300 English topic examples and 1,400 MASSIVE requests |
| `POST /api/audit` in [`src/server.py`](src/server.py) | Someone presses the round button on *Check a question* | The question and options of the item, English and translated, if not seen before |
| [`src/tulya/bench/__main__.py`](src/tulya/bench/__main__.py) | Someone runs `python -m tulya.bench --model` | The same, for every item of the file |
| `POST /api/check` in [`src/server.py`](src/server.py) | Someone checks a notice under *Notices* | Sentences of the notice not seen before |
| [`src/tulya/__main__.py`](src/tulya/__main__.py) | The notices command line | The same |
| [`evaluation/bench_build.py`](evaluation/bench_build.py) | We ran it to audit the sample | 300 English items and their 12 translations: 16,427 texts. The vectors ship in `evaluation/bench_vectors.npz` |
| [`evaluation/bench_seeded.py`](evaluation/bench_seeded.py) | We ran it for the seeded test | The cut questions only (everything else was cached) |
| [`src/build_notices.py`](src/build_notices.py), [`evaluation/in22_documents.py`](evaluation/in22_documents.py) | We ran them once for the notices part | Notices and test sentences; their vectors ship in `src/data/vectors.npz` and `evaluation/vectors.npz` |

Pages that show the audited sets, the downloads and the rule checks make **no** model call. After every check, the page says how many requests it made and how many tokens they cost.

**Keys and credits.** The first event key's 100 credits went into the notices part (213 requests, 990,984 tokens). The second key built the rest: 380,463 tokens for the benchmark sample, 52,639 for the seeded test and Dhyan's tests, 2,342 for Dhyan's example phrases and calls, 3,286 for two probes of the token cost and 14,052 for testing the apps: 452,782 tokens, about 45 of its 100 credits. It serves the live site, which rations it: new text read with the site's key is limited to 150,000 tokens a day per visitor and 400,000 a day in all, on each server. A teammate's key is stored as a backup secret on the server. A visitor can also give their own key, which is used for that one check and not stored.

## Does it work?

### Breaking good translations on purpose

We took the human translations (OpenAI MMMLU, Hindi and Bengali) of the 300 sampled questions: 600 items. 587 of them had no flag of any kind and were used. We broke each one in six ways that machine translation breaks items, and counted how often the audit noticed ([`evaluation/bench_seeded.py`](evaluation/bench_seeded.py)):

| What we broke | Items | Rules alone | Param 2 alone | Tulya (both) |
|---|---|---|---|---|
| The right answer and a wrong option trade places | 520 | 7.3% | 76.9% | **78.5%** |
| A wrong option becomes the right answer's text | 520 | 100.0% | 5.2% | **100.0%** |
| A number of two or more digits in the question is changed | 130 | 89.2% | 0.8% | **89.2%** |
| The question keeps only its first 40% | 257 | 91.1% | 4.3% | **91.1%** |
| The question is replaced by another item's | 587 | 34.9% | 99.3% | **99.3%** |
| The question becomes one word, repeated | 587 | 98.5% | 93.2% | **99.3%** |

Rules and Param 2 see different faults. A swapped answer key is invisible to rules: the words are all still there. A changed number is invisible to an embedding model: "15" and "22" sit in the same place. Together they catch what neither catches alone.

Two limits of this test. The breakages are made by us, like real faults but not the same as them. And the cut-offs were set on the same human translations, so the test measures how much each check sees, not how it would do on a new benchmark. That is why we also read real flags.

### Reading the alarms

* **On human translations** (the 600 items above, unbroken): 13 were flagged as they are. An AI coding assistant read all 13 with the English beside them. All 6 broken or weakened flags were real faults (four fraction-to-date items, UN/NATO, a right answer overwritten by another option). Of the 7 "worth a look" flags, 3 were real (the replaced Bengali question, "year 1" dropped from a tax question, "2 over 3" turned into "2 over 5") and 4 were numbers written as words.
* **On machine translation:** 20 broken Hindi items picked at random (seed 99) were read the same way. All 20 were real faults, as described [above](#five-findings-each-one-checked-by-reading-the-items).
* **Param 2 flags in the sample:** we read each drift and same-meaning flag in four sets. Five drifts were real ("meiosis" became a word for haemorrhoids in Bengali, "straw person fallacy" became "snowfall fallacy", a question on attribution theory became one on the definition of health in Marathi). The one Marathi same-meaning flag pointed at "Vitamin K" turned into vitamin C.

The reading was done by an AI coding assistant, not by native speakers, and it could see Tulya's verdicts. A review by native speakers is the first item under [What comes next](#what-comes-next).

### Tests

`pytest evaluation/test_tulya.py` runs 85 checks in a few seconds, with no key and no network. They cover every rule check on hand-made items, the Param 2 order check on real items from the shipped vectors, the API (including every way a request is refused), the notices part and the rule that Param 2 is the only model.

To repeat the audit: `python evaluation/bench_build.py` downloads the sets from Hugging Face. It reruns the rules on all items, and with a key, the Param 2 sample. Add `--offline` to use the shipped vectors. `python evaluation/bench_seeded.py --offline` repeats the seeded test without a key.

## Ideas we weighed before building

We looked for what BharatGen and the Indian-language AI community need, then for what already exists. The comparison that led here:

| Idea | Does it exist already? | Use to BharatGen | Fit for an embedding-only product | Could be shown with real data in a day |
|---|---|---|---|---|
| **Audit translated benchmarks item by item** (chosen) | Manual audits (MILU); automated ones with metrics or LLM judges for European languages only | Direct: cleaner evaluation of its own models | Strong: the key check is translation matching, Param 2's best task | Yes: two public translations, 168,504 items |
| Find benchmark items hidden in pretraining corpora in another language | Studied in research, as a model behaviour, not as a corpus search for Indian languages | High | Good | No: finding a needle in billions of sentences needs far more than 100 credits |
| Find what a translated government notice leaves out | Research on "semantic divergence" exists; no product for Indian notices | Indirect | Strong | Yes, and we built it first (below) |
| Search for government schemes, laws or farm advice | Many products and hackathon entries | Low | Good | Yes, but not new |
| Group public comments on a draft rule across 22 languages | Opinion tools exist (such as Pol.is); none across Indian languages | Indirect | Good | No: public comments in Indian languages are rarely published |
| Detect plagiarism by translation in theses | Some commercial tools; little for Indian languages | Low | Good | Risky: it would accuse real people |

## Languages tested

* **The benchmark audit:** Hindi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil and Telugu (Sarvam), and Hindi and Bengali (OpenAI). These are all the Indian languages these two translations cover. The rules and the command line work for any language, and *Check a question* accepts all 22 scheduled languages.
* **The notices part:** all 22 scheduled languages and English (see below).

## What it cannot do

* **It does not judge style.** A clumsy but faithful translation passes. Tulya looks for items that no longer test the same thing.
* **Short options carry little meaning.** "4", "x²" or a single word like "Floods" are left to the rules. The order check misses about one swap in five, mostly between such short options.
* **A lost "not" can hide.** "Is eligible" and "is not eligible" look alike to an embedding model. Kannada's moral scenarios were caught because the options became identical text, not because their meaning changed.
* **Numbers written as words.** A number written as a word ("five" for 5) is not read as a number. A lost single digit is therefore only "worth a look", never "broken".
* **The Param 2 checks ran on a sample** of 300 questions per set, to stay within the event's credits. The rule checks ran on every question.
* **Our reading is not a native speaker's.** See [Does it work?](#does-it-work).

## What comes next

1. **A review by native speakers**, starting with Tamil, Kannada and Odia, the sets with the most faults.
2. **Every translated benchmark BharatGen uses**: ARC, HellaSwag, IndicXNLI, Global-MMLU, and BharatGen's own sets before they are published.
3. **Param 2 on every item**, not a sample: about 3.2 million tokens (320 credits) for one language of MMLU with its English, measured at 0.25 tokens per English character and 0.29 per Hindi one.
4. **Fixes, not only flags:** for a broken item, show the human translation of the same question where one exists. OpenAI's Hindi and Sarvam's Hindi cover the same 14,042 questions.
5. **A check before a benchmark is released:** `python -m tulya.bench --strict` fails a build if any item is broken.

## The same engine on public notices

Tulya began as a check of public notices: India publishes one notice in many languages, and nobody checks that every version says the same. That part is still in the app under **Notices**, and its results stand:

* We compared 29 Cabinet decisions of 2026 and their 401 official translations from the Press Information Bureau.
* The Tamil notice on the Atal Pension Yojana never says that the pension is ₹1,000 to ₹5,000 a month. All 13 other versions do.
* Eleven of 15 versions carry practically every point. Bengali carries 64 of every 100 and Tamil 46.
* 19 wrong figures, such as ₹23,731 crore printed as ₹23.731 crore in a Bengali headline.
* On 9,210 sentences removed from professional translations in all 22 languages, it finds 98.0% and 97.2% of its alarms are right. Keyword search manages 75.7% and 41.2%.

How that part works and how it was tested is in [`evaluation/README.md`](evaluation/README.md). It has its own [slides](extra/notices-slides.pdf) and [demo video](extra/notices-demo.mp4).

<a name="folders"></a>
## What is in the folders

```
src/
  server.py              the web server (FastAPI)
  dhyan/                 the listening layer: signals.py (example phrases), listen.py, routes.py,
                         reply.py (check before speaking), mcp.py (tools for agents)
  tulya/bench/           the benchmark audit: items.py, rules.py (no model), meaning.py (Param 2),
                         audit.py (verdicts), __main__.py (command line)
  tulya/                 the shared engine: param2.py (the one model call), align.py, figures.py, ...
  web/                   the pages: plain HTML, CSS and JavaScript, no build step
  data/bench/            the audited sets: totals, examples, clean rows, calibration
  data/                  the 29 notices with their results and vectors
evaluation/
  bench_sources.py       reads the benchmarks from Hugging Face, pairs every row
  bench_build.py         the audit of all 12 sets, and the Param 2 sample
  bench_seeded.py        the test with translations broken on purpose
  bench_vectors.npz      Param 2 vectors of the sample, to repeat it without a key
  test_tulya.py          85 checks
  results/               every number in this README
extra/                   slides and demo videos: dhyan-*, audit-* (benchmarks), notices-*; video/ is the
                         Remotion source of dhyan-demo.mp4;
                         screenshots, example files
```

To put it online, `vercel deploy` works as it is. Add `BHARATGEN_API_KEY` as a secret environment variable so that it can check new text.

## Run it on your own model server

The event API closes after the Embeddathon. Param 2 Embedding has open weights, and Tulya works with any server that offers `/v1/embeddings`. This is the command from [the model card](https://huggingface.co/bharatgenai/Param2-Embedding-1.4B):

```bash
docker run --gpus all -p 8001:8000 bharatgenai/vllm-openai-param2-embedding:v0.35.0 \
  bharatgenai/Param2-Embedding-1.4B --runner pooling --max-model-len 2048 --trust-remote-code
```

Then set `PARAM2_BASE_URL=http://localhost:8001/v1` and `PARAM2_MODEL=bharatgenai/Param2-Embedding-1.4B` in `.env`. We have not tested this ourselves, because it needs a GPU.

## Credits

* **Model:** [Param 2 Embedding](https://huggingface.co/bharatgenai/Param2-Embedding-1.4B) by BharatGen, Apache 2.0.
* **Benchmarks:** [sarvamai/mmlu-indic](https://huggingface.co/datasets/sarvamai/mmlu-indic) by Sarvam AI; [openai/MMMLU](https://huggingface.co/datasets/openai/MMMLU) by OpenAI, MIT; [cais/mmlu](https://huggingface.co/datasets/cais/mmlu) by Hendrycks and others, MIT. We show their items to point at faults; the faults are in the translations, not in the original questions, and we are grateful these sets are public at all.
* **Notices:** Press Information Bureau, Government of India, [pib.gov.in](https://pib.gov.in). Tulya is not connected with PIB, Sarvam or OpenAI.
* **Call-centre topic test:** [MASSIVE](https://huggingface.co/datasets/mteb/MassiveIntentClassification) by Amazon (FitzGerald and others, 2022), CC BY 4.0.
* **Video:** made with [Remotion](https://www.remotion.dev) (its source is in `extra/video/`); slides with PptxGenJS.
* **Test sentences:** [IN22-Gen](https://huggingface.co/datasets/mteb/IN22-Gen) by AI4Bharat, CC BY 4.0.
* **Ideas:** CSLS by Conneau and others (2018); Gale and Church (1993) for aligning sentences.
* **Type:** Inter by Rasmus Andersson, Anek by Ek Type and Noto by Google, all SIL Open Font License.
* **Libraries:** FastAPI, Uvicorn, NumPy, HTTPX, Beautiful Soup, lxml, pypdfium2, python-docx. For the evaluation also pandas, PyArrow and pytest.
* **Help:** we built Tulya with an AI coding assistant (Claude Code). It also did the reading described under [Does it work?](#does-it-work). It is not part of the product.

*Tulya* means "equal". The red mark is the kākapada, the crow's foot that scribes drew in Indian manuscripts where a word had been left out.

The code is under the MIT License.
