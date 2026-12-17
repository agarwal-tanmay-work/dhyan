"""What Dhyan listens for, defined by example phrases, not by training.

Each signal is a handful of phrases, mostly English with some Hindi and Hinglish. Param 2
Embedding places a Tamil or Odia sentence near the English sentence that means the same, so these
few phrases work in all 22 scheduled languages without a single labelled example in them.
A deployment can replace or extend them.
"""

from __future__ import annotations

SIGNALS: dict[str, list[str]] = {
    # Feelings
    "anger": [
        "This is ridiculous, nothing works.", "You people never solve anything.", "I am getting really angry now.",
        "This is the third time I am calling about the same problem.", "This is a waste of my time.", "I have explained this so many times already.",
        "How dare you charge me for this?", "मुझे बहुत गुस्सा आ रहा है।", "yaar kitni baar bolun, kuch ho hi nahi raha", "bahut ho gaya ab",
    ],
    "sadness": [
        "I am really upset and disappointed.", "I feel so helpless.", "I don't know what to do anymore.", "This has made my life very difficult.",
        "I lost my job and cannot pay this bill.", "My mother passed away and I need to close her account.", "I am very sad about this.",
        "मैं बहुत दुखी हूँ।", "मेरे पास कोई रास्ता नहीं बचा।", "bahut dukh hua",
    ],
    "fear": [
        "I am scared I will lose all my money.", "I am worried something bad will happen.", "Someone is threatening me.",
        "I am afraid my account is not safe.", "Please help me, I am very scared.", "मुझे बहुत डर लग रहा है।", "mujhe dar lag raha hai",
    ],
    "distress": [
        "I don't want to live anymore.", "I want to end my life.", "I feel like hurting myself.", "There is no point in living.",
        "मैं जीना नहीं चाहता।", "मैं अपनी जान दे दूँगा।",
    ],
    "confusion": [
        "I don't understand what you mean.", "That doesn't make sense to me.", "Can you explain that again?", "I am confused.",
        "What are you asking me?", "Sorry, I didn't get that.", "मुझे समझ नहीं आया।", "samajh nahi aaya, phir se batao",
    ],
    "satisfied": [
        "Thank you so much, that solved it.", "Great, that is exactly what I needed.", "Perfect, thanks for your help.", "That was very helpful.",
        "धन्यवाद, मेरा काम हो गया।", "thank you, ho gaya",
    ],
    # Needs
    "wants_human": [
        "Let me talk to a real person.", "Connect me to your manager.", "I want to speak to a human being.", "Transfer me to an agent please.",
        "Are you a robot? Give me a person.", "I don't want to talk to a machine.",
        "किसी इंसान से मेरी बात कराइए।", "मुझे आपके मैनेजर से बात करनी है।", "manager se baat karao", "kisi insaan se baat karni hai",
    ],
    "urgency": [
        "This is an emergency.", "My account has been hacked.", "Money was deducted but the payment failed.", "My card has been stolen, block it now.",
        "Someone is in the hospital and I need help now.", "Please hurry, it is very urgent.",
        "बहुत ज़रूरी है, जल्दी कीजिए।", "mera account hack ho gaya hai", "paise kat gaye par payment fail ho gaya",
    ],
    "abuse": [
        "You are useless.", "Stupid bot.", "Shut up and listen to me.", "You are an idiot.", "What a pathetic service.",
        "बेकार सर्विस है तुम्हारी।", "bakwas band karo",
    ],
}

# Ordinary turns of a support call: what the signals must stand out from.
NEUTRAL: list[str] = [
    "I want to check my account balance.", "What are your opening hours?", "Okay, I understand.", "Can you tell me the status of my order?",
    "Yes, that is correct.", "Hello, good morning.", "My name is Ravi Kumar.", "I would like to change my address.", "My order number is 4521.",
    "Which documents do I need?", "Please send it to my email.", "How much does the plan cost per month?", "I live in Pune.",
    "मुझे अपना बैलेंस जानना है।", "हाँ, यह सही है।", "mera order kab tak aayega", "theek hai",
]

NAMES = {
    "anger": "Angry", "sadness": "Sad", "fear": "Afraid", "distress": "In distress", "confusion": "Confused", "satisfied": "Satisfied",
    "wants_human": "Wants a person", "urgency": "Urgent", "abuse": "Abusive", "repeat": "Repeating", "loop": "Bot looping",
}
FEELINGS = ("anger", "sadness", "fear", "distress", "confusion", "satisfied")
