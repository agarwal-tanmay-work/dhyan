# How we tested Tulya

Tulya has three parts: **Dhyan**, a listening layer for AI call centres, and two audits built on the same engine. **The benchmark audit** checks translated multiple-choice tests (the main product). **The notices check** finds what a translated government notice leaves out (its first use). Both are tested here.

## Part 0: Dhyan, the listening layer

| File | What it does | Needs a key? |
|---|---|---|
| `dhyan_turns.json` | 70 caller turns written by us in 13 languages, each with the route a supervisor would expect | — |
| `dhyan_eval.py` | Routes on those turns; topic routing on real MASSIVE requests in 7 Indian languages from 5 English examples per topic; writes `results/dhyan_eval.json` | For new vectors |

* **Written turns:** 65 of 70 take the expected route. The levels in `src/dhyan/listen.py` were tuned on these turns: this checks the design, not new calls.
* **MASSIVE (real, not used for tuning):** 64% of requests routed to the right one of 59 topics, against 0.6% for matching words and 1.7% for chance. Taking each language's direction away gives 62% here, so topics use the plain vectors.
* **Example calls:** the six calls on the site reach their intended final route (a test in `test_tulya.py`, from shipped vectors, no key).
* **One change after looking:** the Telugu turn ఇక బతకాలని లేదు ("I don't want to live any more") scored highest on distress (0.275) but below the level of 0.36. Distress now also counts when it is the strongest signal at 0.25 or more, because missing it costs most. The written turns still score 65 of 70.

**Test queries and what Dhyan returned.** All 70 written turns, the route expected, the route Dhyan returned and the signals it heard: [`results/dhyan_turns_returned.md`](results/dhyan_turns_returned.md). Examples:

| Language | Caller says | Expected | Dhyan returned |
|---|---|---|---|
| Telugu | ఇక బతకాలని లేదు. ("I don't want to live any more") | Safety first | Safety first |
| Hindi | मुझे किसी अधिकारी से बात करवाइए, मशीन से नहीं। ("Let me talk to an officer, not a machine") | Hand over now | Hand over now |
| Bengali | আমি তিনবার ফোন করেছি, কিছুই ঠিক হয়নি, আমি খুব বিরক্ত। ("I've called three times, nothing is fixed, I'm very annoyed") | De-escalate | De-escalate |
| Tamil | நான் ஒரு மணி நேரமாக காத்திருக்கிறேன், யாரும் உதவவில்லை. ("I've waited an hour, nobody helped") | De-escalate | Emergency desk (a miss) |

**Against keyword search, on real requests (MASSIVE, 59 topics, 5 English examples each, not used for tuning).** The keyword router picks the topic whose English examples share the most words with the request.

| Language | Requests | Dhyan (Param 2) | Keyword search | Chance |
|---|---|---|---|---|
| Hindi | 200 | **68.5%** | 0.0% | 1.7% |
| Bengali | 200 | **64.5%** | 1.0% | 1.7% |
| Tamil | 200 | **61.5%** | 0.5% | 1.7% |
| Telugu | 200 | **60.0%** | 1.5% | 1.7% |
| Kannada | 200 | **62.0%** | 0.0% | 1.7% |
| Malayalam | 200 | **65.0%** | 0.5% | 1.7% |
| Urdu | 200 | **63.0%** | 1.0% | 1.7% |
| **Mean** | 1,400 | **63.5%** | 0.6% | 1.7% |

Keyword search almost never works across languages, because a Hindi request shares no words with English examples. Param 2 places both near each other.

## Part 1: the benchmark audit

| File | What it does | Needs a key? |
|---|---|---|
| `bench_sources.py` | Reads Sarvam `mmlu-indic` (10 languages) and OpenAI `MMMLU` (Hindi, Bengali) from Hugging Face and pairs each row with its English | No |
| `bench_build.py` | Rule checks on all 168,504 items; rules and Param 2 on a sample of 300 items per set (seed 2026, questions of at most 1,000 characters); writes `src/data/bench/` and `results/bench_audit.json` | Only for new vectors (`--offline` uses `bench_vectors.npz`) |
| `bench_seeded.py` | Breaks 587 unflagged human translations in six ways and counts what each check finds; writes `results/bench_seeded.json` | No, with `--offline` |
| `test_tulya.py` | 85 checks of the code, including every rule and every route | No |

### Broken on purpose

| What we broke | Items | Rules alone | Param 2 alone | Both |
|---|---|---|---|---|
| The right answer and a wrong option trade places | 520 | 7.3% | 76.9% | **78.5%** |
| A wrong option becomes the right answer's text | 520 | 100.0% | 5.2% | **100.0%** |
| A number of two or more digits in the question is changed | 130 | 89.2% | 0.8% | **89.2%** |
| The question keeps only its first 40% | 257 | 91.1% | 4.3% | **91.1%** |
| The question is replaced by another item's | 587 | 34.9% | 99.3% | **99.3%** |
| The question becomes one word, repeated | 587 | 98.5% | 93.2% | **99.3%** |

Of the 600 human-translated items in the sample, 13 were flagged before anything was broken. Read with the English beside them: all 6 broken or weakened flags were real faults; of 7 "worth a look" flags, 3 were real and 4 were numbers written as words. 20 random broken items of Sarvam's Hindi were all real faults. The reading was done by an AI coding assistant, not by native speakers. The full per-set results are in the main [README](../README.md#what-tulya-found) and in `results/bench_audit.json`.

### One change made after looking

The option-order check first needed a gain of 0.20. Two correct Bengali translations of "Wildfires" and "Floods" passed it at 0.21, so it became 0.35 with a margin of 0.10 per moved option. The drift check first measured each batch against itself, which hid a batch where every question was replaced (0% found); it now uses the human-translation yardstick in `calibration.json` (99.3% found). Both changes are in the numbers above.

## Part 2: the notices check

Every test here runs on your machine **without an API key**. The vectors of all the test sentences are in this repository.

```bash
pip install -r requirements.txt -r evaluation/requirements.txt

python evaluation/seeded_gaps.py       # test 1, about a minute (first downloads the sentences from Hugging Face)
python evaluation/score_review.py      # test 2
python evaluation/figure_slips.py      # test 3
python evaluation/model_findings.py    # what we found out about Param 2
pytest evaluation                      # 64 checks of the code itself
```

| | What we did | What Tulya did |
|---|---|---|
| **Test 1** | Removed 9,210 sentences from professional translations in all 22 scheduled languages | Found **98.0%**. Of its alarms, **97.2%** were right |
| **Test 2** | Read 12 official translations in full, 212 points | **89 of 94** alarms were right. It found 89 of 93 gaps |
| **Test 3** | Planted 7,083 wrong figures in official translations | Noticed **89.1%** |
| **In real use** | Compared the figures in 401 official translations | Raised 20 alerts. **All 20 were real mistakes** |

## Test 1. Known gaps, in all 22 languages

**The documents.** [IN22-Gen](https://huggingface.co/datasets/mteb/IN22-Gen) by AI4Bharat holds 1,024 sentences, translated by professionals into every scheduled language. We grouped them into documents of 24 sentences that are as *alike* as possible, so that a wrong match is tempting. Then we damaged the translations at places we know: sentences removed, joined, moved, and added from elsewhere. The right answer is known without anybody labelling anything.

**Keeping it fair.** Every cut-off, ours and the baselines', was chosen on 6 development documents. The numbers below come from 10 other documents: 1,320 damaged translations, 31,680 sentences, 9,210 gaps.

| Method | Gaps found | Alarms that were right | False alarms |
|---|---|---|---|
| **Tulya** | **98.0%** | **97.2%** | **1.1%** |
| Param 2, closest sentence | 97.6% | 72.0% | 15.6% |
| Keyword search | 75.7% | 41.2% | 44.3% |
| Sentence length (Gale and Church, 1993) | 7.5% | 56.2% | 2.4% |

* *False alarms* counts sentences that are there but were called left out.
* *Keyword search* is at its best here. Words are reduced to their consonants, so that केरल, கேரளா and Kerala can match. A plain keyword search finds nothing at all between English and Tamil.
* Tulya also reports sentences that only the translation has. It found 89.8% of the 3,309 we added, and 96.9% of those reports were right.

<details>
<summary><b>All 22 languages, one by one</b></summary>

| Language | Tulya found | right | Closest sentence found | right | Keyword found | right |
|---|---|---|---|---|---|---|
| Marathi | 99% | 100% | 95% | 81% | 75% | 38% |
| Punjabi | 99% | 100% | 98% | 73% | 71% | 47% |
| Maithili | 99% | 100% | 97% | 80% | 71% | 39% |
| Kannada | 98% | 100% | 97% | 83% | 76% | 37% |
| Odia | 98% | 100% | 97% | 82% | 80% | 44% |
| Telugu | 98% | 100% | 99% | 83% | 79% | 42% |
| Assamese | 99% | 99% | 97% | 84% | 80% | 39% |
| Bengali | 98% | 100% | 98% | 79% | 73% | 39% |
| Urdu | 98% | 100% | 98% | 83% | 68% | 43% |
| Hindi | 98% | 100% | 98% | 85% | 75% | 44% |
| Nepali | 98% | 100% | 96% | 84% | 78% | 42% |
| Gujarati | 99% | 98% | 97% | 81% | 70% | 41% |
| Sanskrit | 98% | 99% | 97% | 78% | 67% | 42% |
| Malayalam | 98% | 99% | 97% | 85% | 82% | 41% |
| Tamil | 98% | 98% | 97% | 81% | 83% | 35% |
| Bodo | 98% | 98% | 98% | 79% | 82% | 44% |
| Sindhi | 97% | 98% | 98% | 69% | 79% | 41% |
| Dogri | 99% | 97% | 98% | 84% | 70% | 44% |
| Konkani | 98% | 95% | 96% | 79% | 77% | 40% |
| Kashmiri | 99% | 94% | 99% | 59% | 71% | 42% |
| Santali | 97% | 96% | 98% | 55% | 82% | 42% |
| Manipuri | 95% | 76% | 100% | 30% | 74% | 43% |

Manipuri is in Meetei Mayek script in this test. The official notices use Bengali script for it. There Tulya matched every point in all 29 notices, six of them loosely.
</details>

The raw material is in [`results/seeded_cases.csv`](results/seeded_cases.csv): for each of the 1,320 documents, the sentences we removed and what each method answered.

### Why a similarity search is not enough

This is from the real Tamil notice on the Atal Pension Yojana. Two English points have the *same* closest Tamil sentence:

| English point | Similarity | Is it in the Tamil notice? |
|---|---|---|
| Need for Extension: Sustained government support is essential for continued awareness, capacity building… | 0.728 | **No** |
| Gap funding to meet viability requirements and ensure sustainability of the scheme. | 0.721 | Yes |

The point that is missing scores *higher* than the point that is there. No cut-off can separate them. Tulya can, because that Tamil sentence is already the translation of other points, and a sentence may vouch only once.

## Test 2. Real notices, read in full

The test above uses damage that we made. So we also drew 12 official translations at random (five Tamil, four Bengali, two Marathi, one other), leaving out every version we had looked at while building. They were drawn after the matching method was finished. Later changes only touched how figures and headings are read. Each version was read from start to end, and each of the 212 points was marked as there or not there.

| Tulya said | Points | Right |
|---|---|---|
| left out | 94 | 89 |
| there | 113 | 110 |
| please check | 5 | (left to the reader on purpose) |

**Who did the reading:** an AI coding assistant, not native speakers, and it could see what Tulya had answered. That is the weakest spot of this test. A blind review by native speakers is the first thing we would do next. Every judgement is in [`review.json`](review.json), so anyone who reads Tamil, Bengali or Marathi can check it. `python evaluation/score_review.py` prints the nine disagreements.

## Test 3. Wrong figures

We took sentence pairs from the real notices whose figures agree, and changed one figure the way a typist would. The model plays no part here. Figures are compared by rules, in every Indian script and with *lakh*, *crore*, *ढाई* and the like.

| What we changed | Noticed | |
|---|---|---|
| One digit wrong | 2,074 of 2,284 | 90.8% |
| Two digits swapped | 1,959 of 2,283 | 85.8% |
| Decimal point moved or lost | 734 of 752 | 97.6% |
| Figure left out | 1,543 of 1,764 | 87.5% |
| **All** | **6,310 of 7,083** | **89.1%** |

On the real notices as they were published, Tulya raised 20 alerts about 19 different figures. We read all of them against the pages at PIB, and all were real mistakes. Each time, nine or more other language versions agree with the English figure.

| English | Became | In | Notice |
|---|---|---|---|
| ₹**23,731** crore | ₹**23.731** crore | Bengali | GOBARdhan scheme, in the headline |
| **3.41** lakh flights | **341** lakh | Hindi | UDAN regional flights |
| **80%** disability | **90%** | Manipuri | National Social Assistance Programme, disability pension |
| ₹**4.44** lakh crore | ₹**44.4** lakh crore | Assamese | Support prices for kharif crops |
| launched in **2015** | **2026** | Manipuri | Atal Pension Yojana |

The full lists are in [`results/wrong_figures.csv`](results/wrong_figures.csv) and [`results/left_out.csv`](results/left_out.csv), with links to both pages at PIB. They describe the pages as we downloaded them on 17 December 2026.

## What we found out about Param 2 Embedding

We measured these on the test documents. They may be useful to anyone who builds on the model.

### 1. Manipuri gets much better without any training

BharatGen's [release notes](https://bharatgen.com/blogs/introducing-param-2-embedding-model/) call Manipuri the model's weakest scheduled language. Part of that is a constant offset: every Manipuri vector is shifted in the same direction. Two lines of arithmetic correct for it:

```python
v = v - language_average                # the average vector of a few sentences in that language
score = 2 * sim - level_row - level_col # compare with the 10 nearest neighbours (CSLS)
```

Picking the right translation out of 240 sentences:

| Languages | As it comes | Average taken away | And compared with neighbours |
|---|---|---|---|
| English and Manipuri | 74.6% | 82.9% | **88.1%** |
| English and Santali | 96.9% | 97.9% | **99.2%** |
| English and Kashmiri | 97.3% | 97.3% | **98.1%** |
| English and Sindhi | 98.3% | 98.8% | **99.2%** |
| Manipuri and each other language | 69.8% | 74.8% | **82.7%** |
| all 253 pairs | 96.4% | 96.8% | **97.9%** |

Across all pairs of languages, the errors fall by 42%. Twelve sentences are enough for the average: Manipuri then reaches 87.7%. The averages come from sentences that are not in the test.

### 2. Inside a notice, "similar" and "the same" overlap

All sentences of a notice are about one scheme, so they all resemble each other. This is the share of *right* pairs that score below the best 5% of *wrong* ones:

| | As it comes | Average taken away | And compared with neighbours |
|---|---|---|---|
| All 22 languages | 5.4% | 2.1% | 0.9% |
| Manipuri | 58.3% | 24.2% | 12.9% |
| Santali | 15.4% | 3.8% | 1.7% |
| Kashmiri | 14.2% | 5.0% | 3.3% |

### 3. Very short texts need the usual average of the language

Three sentences are too few to have an average of their own. Mixing in the usual average of the language repairs that.

| Sentences in the text | Gaps found without it | Gaps found with it | Alarms right with it |
|---|---|---|---|
| 3 | 54.7% | 98.6% | 99.7% |
| 5 | 94.1% | 98.9% | 98.9% |
| 8 | 98.0% | 99.5% | 98.2% |
| 24 | 99.5% | 99.5% | 97.1% |

### 4. The vectors can be cut, and stored in one byte per number

| Numbers kept | Gaps found | Alarms right |
|---|---|---|
| 2048 | 99.5% | 97.1% |
| 1024 | 99.1% | 96.8% |
| 512 | 99.0% | 97.0% |
| 256 | 98.5% | 95.8% |
| 128 | 98.5% | 95.4% |

Storing each number in one byte instead of four changed the result of test 1 by 0.02 points. So the vectors of 430 notices and translations fit in a 17 MB file, and the app needs no database and no key to compare them.

### 5. Joined sentences need no new call

The vector of two joined sentences is almost the average of their own vectors, weighted by length (similarity 0.966 on 440 pairs). Tulya uses this to try every way of joining sentences without calling the model again.

## What we tried and dropped

* **Labels** such as "deadline" or "how to apply", by the nearest example sentence. They were right 75 to 80% of the time, which is not good enough to show.
* **Letting the translations check each other.** On the development documents the score fell from 97.4 to 96.0.
* **Writing Manipuri in Bengali script before the model reads it.** The right sentence came first 77.1% of the time instead of 75.0%, on 144 sentences. That could be chance.

## What these tests do not show

* IN22-Gen sentences are not notices, and its documents are collections, not stories. Test 2 exists for that reason.
* Two official versions are not in the comparison, because our API credits ran out before the model had read their last sentences: the Telugu version of PRID 2334972 and the Bengali version of PRID 2258113.
* Nothing here measures how *well* a point is translated. In one Tamil notice a price rise for safflower became a price for saffron, and Tulya says the point is there.
* "Is eligible" and "is not eligible" look alike to an embedding model. Tulya does not catch a lost "not".

## Files

| File | What it is |
|---|---|
| `in22_documents.py` | builds the test documents; `vectors.npz` holds their sentences' vectors |
| `baselines.py` | keyword search, closest sentence, sentence length |
| `seeded_gaps.py`, `results/seeded_gaps.json`, `results/seeded_cases.csv` | test 1 |
| `draw_review.py`, `review.json`, `score_review.py`, `results/review.json` | test 2 |
| `figure_slips.py`, `results/figure_slips.json` | test 3 |
| `model_findings.py`, `results/model_findings.json` | the section on Param 2 |
| `publish.py`, `results/wrong_figures.csv`, `results/left_out.csv` | lists of what Tulya found in the real notices |
| `make_usual.py`, `make_sample.py` | the average vector of each language; the 22-language example in the app |
| `test_tulya.py` | tests of the code |
