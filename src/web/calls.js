// Example calls for the demo. Written by us to show each route; they are not recordings of real calls.

export const CALLS = [
  { id: "refund", name: "Hindi · a refund, then a manager", language: "hi", turns: [
    ["caller", "नमस्ते, मेरा रिफंड अभी तक नहीं आया है।"],
    ["agent", "मैं आपकी मदद करता हूँ। कृपया अपना ऑर्डर नंबर बताइए।"],
    ["caller", "तीसरी बार फ़ोन कर रहा हूँ, अब तक कुछ नहीं हुआ।"],
    ["agent", "असुविधा के लिए खेद है। कृपया अपना ऑर्डर नंबर बताइए।"],
    ["caller", "मुझे किसी अधिकारी से बात करवाइए, मशीन से नहीं।"],
  ] },
  { id: "loss", name: "Tamil · a death in the family, and anger", language: "ta", turns: [
    ["caller", "என் கணவர் இறந்துவிட்டார், அவருடைய கணக்கை மூட வேண்டும்."],
    ["agent", "உங்கள் இழப்புக்கு மிகவும் வருந்துகிறோம். சில ஆவணங்கள் தேவைப்படும்."],
    ["caller", "நான் மிகவும் கோபமாகவும் மனம் உடைந்தும் இருக்கிறேன், யாரும் உதவவில்லை."],
  ] },
  { id: "card", name: "Bengali · a stolen card", language: "bn", turns: [
    ["caller", "আমার কার্ড চুরি হয়ে গেছে, এখনই বন্ধ করুন।"],
  ] },
  { id: "confused", name: "Hinglish · confused, then sorted", language: "hi", turns: [
    ["caller", "mera order kab tak aayega"],
    ["agent", "Your consignment is in transit and the expected delivery is per the SLA."],
    ["caller", "samajh nahi aaya, phir se batao"],
    ["agent", "आपका पार्सल रास्ते में है और गुरुवार तक आ जाएगा।"],
    ["caller", "thank you, ho gaya"],
  ] },
  { id: "abuse", name: "English · abuse, twice", language: "en", turns: [
    ["caller", "You are a pathetic, useless bot."],
    ["agent", "I want to help you. Please tell me what went wrong."],
    ["caller", "Stupid bot, you are an idiot."],
  ] },
  { id: "distress", name: "Telugu · a caller in distress", language: "te", turns: [
    ["caller", "నా లోన్ కట్టలేకపోతున్నాను."],
    ["agent", "మీ EMI గురించి సహాయం చేయగలను."],
    ["caller", "ఇక బతకాలని లేదు."],
  ] },
];
