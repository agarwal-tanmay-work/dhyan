# Tulya तुल्य

**Does every language get the whole story?**

India publishes one public notice in many languages. Tulya compares the versions point by point and marks what each one leaves out. It works in English and all 22 scheduled languages. The only AI model inside is BharatGen's Param 2 Embedding.

![The Atal Pension Yojana notice in 14 languages. The Tamil row has four red marks.](extra/screenshots/1-front-page.png)

Each bar is one point of the notice. A red mark is a point that this version does not have.

**[Try it online](https://tulya-gamma.vercel.app)** · **[Demo video, 84 seconds](extra/tulya-demo.mp4)** · **[Slides](extra/tulya-slides.pdf)** · **[All test results](evaluation/README.md)**

## What it found in real notices

We gave Tulya 29 Cabinet decisions of 2026 and 401 official translations of them, from the Press Information Bureau.

* **A pension notice without the pension.** The Tamil notice about the Atal Pension Yojana never says that the pension is ₹1,000 to ₹5,000 a month. All 13 other versions do.
* **Some languages get half the story.** Eleven of the 15 versions carry practically every point. Bengali carries 64 of every 100, and Tamil 46.
* **19 wrong figures.** A scheme of ₹23,731 crore became ₹23.731 crore in a Bengali headline. 3.41 lakh flights became 341 lakh in Hindi. Each time, nine or more other versions agree with the English, and one does not.
* **A release it had never seen.** On 17 December we gave Tulya the PIB link of Sagarmala 2.0, a Cabinet decision from December that is not among the 29. It fetched all 15 versions and read their 347 sentences in 15 seconds, for 13,428 tokens. The Tamil version leaves out 10 of its 20 points, among them the Centre's share of up to 50% of a project's cost, 160 MTPA of new port capacity and the 35,000 to 50,000 fishermen who gain. The Odia version leaves out one, the part on road and rail links to the ports. We checked both against the texts: the Tamil version has none of those figures, and the Odia one goes from modernising ports straight to how projects are chosen.

A shorter version can be a deliberate choice by the desk that wrote it. Tulya shows what the choice costs the reader.

## Why this is needed

In 2020 the Delhi High Court ordered the draft environment rules to be published [in all 22 languages](https://www.livelaw.in/environment/delhi-hc-directs-centre-to-publish-draft-eia-2020-in-22-official-languages-within-10-days-read-order-159308). The Centre objected that this would lead to ["translation and interpretation issues"](https://www.thenewsminute.com/article/translating-draft-eia-local-languages-will-lead-translation-issues-centre-132424). It had a point: who could check 22 versions?

Today AI makes the translating cheap. By November 2024 the Supreme Court had [36,316 judgments in Hindi and 42,457 in 17 other languages](https://pib.gov.in/PressReleasePage.aspx?PRID=2078399). Checking is now the bottleneck, and no single person reads all these languages.

A search box cannot help here. It finds what is there. Tulya finds what is not.

## Try it in two minutes, without a key

**Online:** [tulya-gamma.vercel.app](https://tulya-gamma.vercel.app) runs the same code. It checks new text with the event key while the key's credits last. The notices and the examples never need it.

**On your computer:** you need Python 3.12 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/server.py
```

On Windows:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python src\server.py
```

Open http://localhost:8000 and try these:

1. **Read a gap.** On the front page, choose *Read both versions*. Each missing point can be read in the other languages that have it.
2. **See all 22 languages.** Under *Check a translation*, start from the example *One passage in all 22 languages* and press *Check*. We removed sentences from 16 of the versions. Tulya finds them.
3. **Break something yourself.** Open the example *Crop support prices*, delete a line or change a figure, and check again.

All of this works without a key, because the vectors of these sentences are in the repository. To check your own text, copy `.env.example` to `.env` and put your Param 2 key in it. Visitors can also enter their own key on the page.

It works from the command line too, for example as a last check before publishing:

```bash
cd src
python -m tulya --strict ../extra/example/pension-english.txt ../extra/example/pension-tamil.txt
```

It lists the missing points and, with `--strict`, ends with an error code if there are any.

## Who it is for

| Who | What they do with it |
|---|---|
| **Government language desks and translators** | Check a translation before it goes out, the way you run a spell-check |
| **Newsrooms and citizens' groups** | See what a version leaves out, with the exact sentence to quote |
| **Readers** | Read a missing point in another language they know, from the official version of that language |
| **Teams that build AI for Indian languages** | Save the matched sentences as a TMX file, and see which translated pages are complete before training on them |

## What it does

* Compares an original with up to 22 translations at once. Paste text, upload a .txt, .docx, .odt or .pdf file or a saved web page, or give a PIB link and Tulya collects every language version itself.
* Marks every point as *said*, *left out*, or *said loosely, please check*. It also shows points that only the translation has.
* Compares the figures. It reads digits in every Indian script, and words like *lakh*, *crore* and *ढाई*.
* Shows how earlier official notices in that language put something close to the missing point. These are sentences that people wrote. Tulya never writes a translation.
* Speaks English, Hindi, Marathi, Bengali and Tamil itself.

## How it works

```mermaid
flowchart LR
  A[Original and<br/>translations] --> B[Cut into points<br/>by rules]
  B --> C[One vector per point<br/>Param 2 Embedding]
  C --> D[Take the average<br/>vector away]
  D --> E[Align: every sentence<br/>may vouch only once]
  B --> F[Compare figures<br/>by rules]
  E --> G[Said, left out,<br/>please check]
  F --> H[Wrong figures]
```

**Why not simply look for the closest sentence?** In the Tamil pension notice, one English point that is *missing* has a similarity of 0.728 with its closest Tamil sentence. Another point that is *there* has 0.721, with the same sentence. No cut-off can separate the two. Tulya can: that Tamil sentence is already the translation of other points, so it cannot vouch for one more.

The steps, all of them plain arithmetic on Param 2's vectors:

1. **Points.** Rules cut every version into sentences, list items and table rows.
2. **Vectors.** Param 2 turns each point into 2,048 numbers. This is the only step with AI.
3. **Cleaning.** All sentences of one notice resemble each other, and every language shifts its vectors a little. Tulya takes the average away and compares each pair with its neighbours.
4. **Aligning.** Tulya walks through both versions and picks the best set of matches. One sentence may match two or three, because translators split and join. Points that moved or were folded into another sentence are found in a second pass.
5. **Figures.** Rules compare the numbers inside each matched pair.

**Why Param 2?** BharatGen reports that matching translations is where Param 2 leads most clearly: [87.7, against 81.2 for the next best model](https://bharatgen.com/blogs/introducing-param-2-embedding-model/). Most products use an embedding model for search. Tulya is built on the thing this model does best.

## Every call to a model

There is **one** model call in this repository: the function `_call()` in [`src/tulya/param2.py`](src/tulya/param2.py). It sends `POST /v1/embeddings` to Param 2 Embedding with up to 96 sentences and no instruction. There is no language model, no re-ranker and no other embedding model, neither in the product nor in the evaluation.

These are all the places that can reach it:

| Where | When | What is sent |
|---|---|---|
| `POST /api/check` in [`src/server.py`](src/server.py) | Someone presses *Check* | Only sentences that Tulya has not seen before |
| [`src/tulya/__main__.py`](src/tulya/__main__.py) | Someone uses the command line | The same |
| [`src/build_notices.py`](src/build_notices.py) | We ran it once to prepare the 29 notices | Every sentence of their 430 versions. The vectors are in `src/data/vectors.npz` |
| [`evaluation/in22_documents.py`](evaluation/in22_documents.py) | We ran it once to prepare the tests | The test sentences. The vectors are in `evaluation/vectors.npz` |

The front page, the notices, the figures, the results page, the examples, uploads, PIB links and the TMX file make **no** model call. After every check the page says how many requests it made. Up to three requests go out at once, so a long release in 15 languages takes seconds.

**The live site** runs the same code. The event key is a secret of the server: it is in neither the repository nor the page. So that the credits last for everyone, new text read with that key is limited to 150,000 tokens a day for one visitor and 400,000 a day for all of them, on each server. Sentences seen before cost nothing. A visitor can also give their own key, which is used for that one check and not stored.

With the first event key we sent 213 requests, 19,777 sentences and 990,984 tokens for everything in this repository: 402,307 tokens for the notices, 576,758 for the tests and 11,919 for experiments. A few trial calls before we kept a log are not counted. The second key, from 17 December, serves the live site. Before submitting we used about 14,000 of its tokens to test the finished app.

## Does it work?

We removed 9,210 sentences from professional translations in all 22 languages and asked four methods what was gone. All cut-offs were chosen on other documents.

| Method | Gaps found | Alarms that were right |
|---|---|---|
| **Tulya** | **98.0%** | **97.2%** |
| Param 2, closest sentence | 97.6% | 72.0% |
| Keyword search | 75.7% | 41.2% |
| Sentence length | 7.5% | 56.2% |

* **On real notices:** 12 official translations were read in full. 89 of Tulya's 94 alarms were right, and it found 89 of 93 gaps. An AI assistant did the reading, not native speakers.
* **On figures:** Tulya noticed 89.1% of 7,083 figures that we falsified. In the 401 official translations it raised 20 alerts, and all 20 were real mistakes.

You can repeat every test without a key. The 54 automatic checks take seconds: `pytest evaluation/test_tulya.py`. The details, the sample outputs and the weak spots are in [`evaluation/README.md`](evaluation/README.md).

## What we found out about Param 2

These may help anyone who builds on the model. [The measurements are here.](evaluation/README.md#what-we-found-out-about-param-2-embedding)

* **Manipuri, its weakest language, gets much better without training.** Take the average vector of the language away, then compare with the nearest neighbours. Picking the right English–Manipuri pair out of 240 goes from 74.6% to 88.1%. Over all 253 pairs of languages, the errors fall by 42%. Twelve sentences are enough to know the average.
* **One byte per number is enough,** and so are the first 512 numbers. The vectors of 430 notices and translations fit in a 17 MB file.
* **Two joined sentences have almost the average of their two vectors** (similarity 0.966). Tulya tries thousands of ways to join sentences without one more call.

## Languages tested

All 22 scheduled languages and English: Assamese, Bengali, Bodo, Dogri, Gujarati, Hindi, Kannada, Kashmiri, Konkani, Maithili, Malayalam, Manipuri, Marathi, Nepali, Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu and Urdu.

In 21 of them Tulya finds at least 96% of the gaps, and at least 94% of its alarms are right. Manipuri in Meetei Mayek script is the exception, with 95% and 76%.

## What it cannot do

* **It does not judge how well a point is translated.** In one Tamil notice, a price rise for safflower became a price for saffron. Tulya says that point is there. "Is eligible" and "is not eligible" also look alike to an embedding model.
* **It does not read scans.** A photographed page has to go through OCR first. PDFs in Indian scripts can come out with a few wrong letters, so Word files or pasted text are safer.
* **It does not say why a point is missing.** That is for a person to ask.
* **The live site checks new text only while the event key has credits.** After that, the notices and the examples still work, and anyone can use their own key or their own server.

## What comes next

1. **A review by native speakers,** one for each language, starting with Tamil, Bengali and Manipuri.
2. **A check inside the publishing tool** of one language desk, so that a gap is seen before the notice goes out and not after.
3. **Other texts that must be equal in every language:** court judgments, exam papers, draft rules under consultation, insurance and loan terms.
4. **Lost meaning, not only lost sentences.** Tulya's matched pairs could teach Param 2 the difference between "eligible" and "not eligible".
5. **Clean parallel text for BharatGen.** Run over the PIB archive, Tulya would sort out which of its translations are complete, and pair their sentences in 14 languages.

## Run it on your own model server

The event API closes after the Embeddathon. Param 2 Embedding has open weights, and Tulya works with any server that offers `/v1/embeddings`. This is the command from [the model card](https://huggingface.co/bharatgenai/Param2-Embedding-1.4B), on another port:

```bash
docker run --gpus all -p 8001:8000 bharatgenai/vllm-openai-param2-embedding:v0.35.0 \
  bharatgenai/Param2-Embedding-1.4B --runner pooling --max-model-len 2048 --trust-remote-code
```

Then set these in `.env`. We have not been able to test this ourselves, because it needs a GPU.

```
PARAM2_BASE_URL=http://localhost:8001/v1
PARAM2_MODEL=bharatgenai/Param2-Embedding-1.4B
```

## What is in the folders

```
src/
  server.py            the web server
  build_notices.py     collects and compares the official notices
  tulya/               the engine: param2.py (the model call), segment.py (points),
                       align.py (matching), check.py, figures.py, memory.py, pib.py, readers.py
  web/                 the pages, in plain HTML, CSS and JavaScript
  data/                29 notices with their results and vectors
evaluation/            tests, baselines, results
extra/                 slides, demo video, screenshots, example files
```

To put it online, `vercel deploy` works as it is. Add `BHARATGEN_API_KEY` as a secret environment variable so that it can check new text.

## Credits

* **Model:** [Param 2 Embedding](https://huggingface.co/bharatgenai/Param2-Embedding-1.4B) by BharatGen, Apache 2.0.
* **Notices:** Press Information Bureau, Government of India, [pib.gov.in](https://pib.gov.in), as downloaded on 17 December 2026. Tulya is not connected with PIB.
* **Test sentences:** [IN22-Gen](https://huggingface.co/datasets/mteb/IN22-Gen) by AI4Bharat, CC BY 4.0.
* **Ideas:** CSLS by Conneau and others (2018) for comparing with neighbours, and Gale and Church (1993) for aligning sentences.
* **Type:** Anek by Ek Type and Noto by Google, SIL Open Font License.
* **Libraries:** FastAPI, Uvicorn, NumPy, HTTPX, Beautiful Soup, lxml, pypdfium2, python-docx. For the tests also pandas, PyArrow and pytest.
* **Help:** We built Tulya with an AI coding assistant (Claude Code). It also wrote the Hindi, Marathi, Bengali and Tamil of the interface, which no native speaker has reviewed yet. It is not part of the product.

*Tulya* means "equal". The red mark is the kākapada, the crow's foot that scribes drew in Indian manuscripts where a word had been left out.

The code is under the MIT License.
