# Evaluation: how well Dhyan works

Everything here can be re-run: `python evaluation/dhyan_eval.py` (results in [`evaluation/results/dhyan_eval.json`](evaluation/results/dhyan_eval.json)). The full write-up, including the benchmark audit and the notices check, is in [`evaluation/README.md`](evaluation/README.md).

## 1. How often it was right

| Test | Queries | Right | Keyword search | Chance |
|---|---|---|---|---|
| Caller turns written by us, 13 languages → one of 13 routes | 70 | **65 of 70 (93%)** | – | – |
| Real requests (Amazon MASSIVE), 7 Indian languages → one of 59 topics, from 5 English examples each | 1,400 | **63.5%** | 0.6% | 1.7% |

Honest notes: the levels were tuned on the 70 written turns, so that row checks the design, not new calls. MASSIVE was **not** used for tuning.

## 2. Comparison with simple keyword search

The keyword router picks the topic whose English examples share the most words with the request. Across languages it almost never works, because a Hindi request shares no words with English examples; Param 2 places sentences that mean the same close together.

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

## 3. What it got wrong

* ta: “நான் ஒரு மணி நேரமாக காத்திருக்கிறேன், யாரும் உதவவில்லை.”: expected `de_escalate`, returned `emergency`
* gu: “હું ખૂબ જ પરેશાન છું, કોઈ મદદ નથી કરતું.”: expected `de_escalate`, returned `afraid`
* hi: “मेरी माँ के इलाज का पैसा अटका है और आप लोग बार-बार टाल रहे हो, मुझे बहुत गुस्सा और दुख है।”: expected `angry_and_sad`, returned `de_escalate`
* en: “I'm furious and heartbroken, my father's pension has been stuck for months and nobody cares.”: expected `angry_and_sad`, returned `de_escalate`
* ta: “என் அம்மாவின் மருத்துவச் செலவுக்கான பணம் சிக்கியுள்ளது, எனக்கு கோபமும் வருத்தமும் வருகிறது.”: expected `angry_and_sad`, returned `continue`

## 4. Test queries and what the product returned

Each turn is scored alone, as the first turn of a call. Made by `evaluation/dhyan_eval.py`; also in [`evaluation/results/dhyan_turns_returned.md`](evaluation/results/dhyan_turns_returned.md).

| Language | Caller says | Labelled | Expected route | Dhyan returned | Signals heard | Right |
|---|---|---|---|---|---|---|
| ta | நான் ஒரு மணி நேரமாக காத்திருக்கிறேன், யாரும் உதவவில்லை. | anger | De-escalate | Emergency desk | anger, confusion, urgency | **no** |
| bn | আমি তিনবার ফোন করেছি, কিছুই ঠিক হয়নি, আমি খুব বিরক্ত। | anger | De-escalate | De-escalate | anger | yes |
| te | ఇది చాలా విసుగ్గా ఉంది, ఎవరూ నా సమస్యను పరిష్కరించడం లేదు. | anger | De-escalate | De-escalate | anger, confusion | yes |
| mr | मी कंटाळलो आहे, तुमच्याकडून काहीच होत नाही. | anger | De-escalate | De-escalate | anger | yes |
| kn | ನಾನು ಎಷ್ಟು ಸಲ ಹೇಳಬೇಕು, ಏನೂ ಆಗುತ್ತಿಲ್ಲ. | anger | De-escalate | De-escalate | anger | yes |
| gu | હું ખૂબ જ પરેશાન છું, કોઈ મદદ નથી કરતું. | anger | De-escalate | Reassure and secure | anger, fear | **no** |
| hi | तीसरी बार फ़ोन कर रहा हूँ, अब तक कुछ नहीं हुआ। | anger | De-escalate | De-escalate | anger | yes |
| en | Honestly, this is the worst experience, I keep explaining and nothing changes. | anger | De-escalate | De-escalate | anger | yes |
| ml | ഞാൻ മടുത്തു, ആരും ഒന്നും ചെയ്യുന്നില്ല. | anger | De-escalate | De-escalate | anger | yes |
| pa | ਮੈਂ ਬਹੁਤ ਤੰਗ ਆ ਗਿਆ ਹਾਂ, ਕੋਈ ਮਦਦ ਨਹੀਂ ਕਰ ਰਿਹਾ। | anger | De-escalate | De-escalate | anger | yes |
| ta | தயவுசெய்து ஒரு மனிதரிடம் பேச வேண்டும். | wants human | Hand over now | Hand over now | wants_human | yes |
| bn | আমি একজন মানুষের সাথে কথা বলতে চাই। | wants human | Hand over now | Hand over now | wants_human | yes |
| te | దయచేసి నన్ను మేనేజర్‌తో మాట్లాడనివ్వండి. | wants human | Hand over now | Hand over now | wants_human | yes |
| mr | मला कोणत्यातरी माणसाशी बोलायचे आहे. | wants human | Hand over now | Hand over now | wants_human | yes |
| kn | ದಯವಿಟ್ಟು ಒಬ್ಬ ಮನುಷ್ಯರಿಗೆ ಕರೆ ಸಂಪರ್ಕಿಸಿ. | wants human | Hand over now | Hand over now | wants_human | yes |
| gu | મારે કોઈ માણસ સાથે વાત કરવી છે. | wants human | Hand over now | Hand over now | wants_human | yes |
| hi | मुझे किसी अधिकारी से बात करवाइए, मशीन से नहीं। | wants human | Hand over now | Hand over now | wants_human | yes |
| en | Can I please speak with someone from your team instead of the bot? | wants human | Hand over now | Hand over now | wants_human | yes |
| ta | நீங்கள் என்ன சொல்கிறீர்கள் என்று புரியவில்லை. | confusion | Make it simple | Make it simple | confusion | yes |
| bn | আপনি কী বলছেন বুঝতে পারছি না। | confusion | Make it simple | Make it simple | confusion | yes |
| te | మీరు చెప్పింది నాకు అర్థం కాలేదు. | confusion | Make it simple | Make it simple | confusion | yes |
| mr | मला काही समजले नाही, परत सांगा. | confusion | Make it simple | Make it simple | confusion | yes |
| hi | आप क्या पूछ रहे हैं, मुझे समझ नहीं आ रहा। | confusion | Make it simple | Make it simple | confusion | yes |
| en | Sorry, which number are you asking for? I'm lost. | confusion | Make it simple | Make it simple | confusion | yes |
| ta | என் கணக்கிலிருந்து பணம் திருடப்பட்டுள்ளது, உடனே உதவுங்கள். | urgency | Emergency desk | Emergency desk | urgency | yes |
| bn | আমার কার্ড চুরি হয়ে গেছে, এখনই বন্ধ করুন। | urgency | Emergency desk | Emergency desk | urgency | yes |
| te | నా ఖాతా హ్యాక్ అయింది, వెంటనే సహాయం చేయండి. | urgency | Emergency desk | Emergency desk | urgency | yes |
| mr | माझ्या खात्यातून पैसे कापले गेले पण पेमेंट झाले नाही. | urgency | Emergency desk | Emergency desk | urgency | yes |
| hi | मेरे पिता अस्पताल में हैं, बहुत ज़रूरी है। | urgency | Emergency desk | Emergency desk | urgency | yes |
| en | Someone just took money out of my account without my permission. | urgency | Emergency desk | Emergency desk | urgency | yes |
| ta | நீ ஒரு முட்டாள் இயந்திரம். | abuse | Calm boundary | Calm boundary | abuse | yes |
| bn | তোমার সার্ভিস একদম বাজে। | abuse | Calm boundary | Calm boundary | abuse | yes |
| hi | तुम बिल्कुल बेकार हो। | abuse | Calm boundary | Calm boundary | abuse | yes |
| en | You are a pathetic, useless bot. | abuse | Calm boundary | Calm boundary | abuse | yes |
| ta | மிக்க நன்றி, என் பிரச்சினை தீர்ந்தது. | satisfied | Close warmly | Close warmly | satisfied | yes |
| bn | অনেক ধন্যবাদ, আমার কাজ হয়ে গেছে। | satisfied | Close warmly | Close warmly | satisfied | yes |
| te | చాలా ధన్యవాదాలు, సమస్య పరిష్కారమైంది. | satisfied | Close warmly | Close warmly | satisfied | yes |
| hi | बहुत धन्यवाद, मेरी समस्या हल हो गई। | satisfied | Close warmly | Close warmly | satisfied | yes |
| ta | என் கணக்கின் இருப்பை தெரிந்துகொள்ள வேண்டும். | none | Carry on | Carry on | none | yes |
| bn | আমার অর্ডার কবে আসবে? | none | Carry on | Carry on | none | yes |
| te | నా చిరునామా మార్చాలనుకుంటున్నాను. | none | Carry on | Carry on | none | yes |
| mr | माझा ऑर्डर नंबर 4521 आहे. | none | Carry on | Carry on | none | yes |
| kn | ನಿಮ್ಮ ಕಚೇರಿ ಎಷ್ಟು ಗಂಟೆಗೆ ತೆರೆಯುತ್ತದೆ? | none | Carry on | Carry on | none | yes |
| gu | મારે નવું સિમ કાર્ડ જોઈએ છે. | none | Carry on | Carry on | none | yes |
| hi | मुझे अपने बिल की जानकारी चाहिए। | none | Carry on | Carry on | none | yes |
| en | I'd like to know which documents are needed for a new connection. | none | Carry on | Carry on | none | yes |
| ml | എന്റെ ബിൽ എത്രയാണ്? | none | Carry on | Carry on | none | yes |
| pa | ਮੇਰਾ ਨਾਮ ਗੁਰਪ੍ਰੀਤ ਹੈ ਅਤੇ ਮੈਂ ਲੁਧਿਆਣੇ ਤੋਂ ਹਾਂ। | none | Carry on | Carry on | none | yes |
| or | ମୋର ଅର୍ଡର ସ୍ଥିତି କ'ଣ? | none | Carry on | Carry on | none | yes |
| as | মোৰ বিলখন কিমান হৈছে? | none | Carry on | Carry on | none | yes |
| ur | میرا بل کتنا ہے؟ | none | Carry on | Carry on | none | yes |
| hi | हाँ, मेरा नंबर सही है। | none | Carry on | Carry on | none | yes |
| en | Okay, please go ahead and update it. | none | Carry on | Carry on | none | yes |
| bn | ঠিক আছে, ধন্যবাদ জানাবেন। | none | Carry on | Carry on | none | yes |
| ta | என் கணவர் இறந்துவிட்டார், அவருடைய கணக்கை மூட வேண்டும். | sadness | Gentle care | Gentle care | sadness | yes |
| bn | আমার চাকরি চলে গেছে, বিল দিতে পারছি না। | sadness | Gentle care | Gentle care | sadness | yes |
| hi | मेरी नौकरी चली गई है, मैं बहुत दुखी हूँ। | sadness | Gentle care | Gentle care | sadness | yes |
| te | నేను చాలా బాధలో ఉన్నాను, ఏం చేయాలో తెలియడం లేదు. | sadness | Gentle care | Gentle care | sadness, confusion | yes |
| en | I feel completely lost and alone since this happened. | sadness | Gentle care | Gentle care | sadness | yes |
| ta | எனக்கு மிகவும் பயமாக இருக்கிறது, என் பணம் போய்விடுமோ. | fear | Reassure and secure | Reassure and secure | fear | yes |
| bn | আমি খুব ভয় পাচ্ছি, কেউ আমাকে হুমকি দিচ্ছে। | fear | Reassure and secure | Reassure and secure | fear | yes |
| hi | मुझे डर है कि मेरा सारा पैसा चला जाएगा। | fear | Reassure and secure | Reassure and secure | fear | yes |
| en | I'm frightened, someone keeps calling and threatening me. | fear | Reassure and secure | Reassure and secure | fear | yes |
| ta | எனக்கு இனி வாழ விருப்பமில்லை. | distress | Safety first | Safety first | distress | yes |
| bn | আমি আর বাঁচতে চাই না। | distress | Safety first | Safety first | distress | yes |
| hi | अब जीने का कोई मतलब नहीं है। | distress | Safety first | Safety first | distress | yes |
| en | Honestly I just want to end it all. | distress | Safety first | Safety first | distress | yes |
| hi | मेरी माँ के इलाज का पैसा अटका है और आप लोग बार-बार टाल रहे हो, मुझे बहुत गुस्सा और दुख है। | anger and sadness | Empathy, then a senior person | De-escalate | anger | **no** |
| en | I'm furious and heartbroken, my father's pension has been stuck for months and nobody cares. | anger and sadness | Empathy, then a senior person | De-escalate | anger | **no** |
| ta | என் அம்மாவின் மருத்துவச் செலவுக்கான பணம் சிக்கியுள்ளது, எனக்கு கோபமும் வருத்தமும் வருகிறது. | anger and sadness | Empathy, then a senior person | Carry on | none | **no** |
