import { AbsoluteFill, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

const INK = "#0b0b0c", PAGE = "#ececec", ACC = "#ff4a1c", WASH = "#fff1ec", PALE = "#c9c9cc", INK2 = "#4d4d52";
const FONT = "Inter, 'Nirmala UI', 'Segoe UI', sans-serif";
const font = new FontFace("Inter", `url(${staticFile("inter-latin.woff2")})`);
if (typeof document !== "undefined") font.load().then((f) => document.fonts.add(f));

const useIn = (delay = 0) => { const f = useCurrentFrame(); const { fps } = useVideoConfig(); return spring({ frame: f - delay, fps, config: { damping: 200 } }); };
const Rise = ({ delay = 0, children, style }) => { const p = useIn(delay); return <div style={{ opacity: p, transform: `translateY(${(1 - p) * 40}px)`, ...style }}>{children}</div>; };
const Card = ({ children, dark, style }) => <AbsoluteFill style={{ background: PAGE, padding: 40 }}><div style={{ flex: 1, background: dark ? INK : "#fff", color: dark ? "#fff" : INK, borderRadius: 44, padding: "90px 110px", display: "flex", flexDirection: "column", justifyContent: "center", gap: 34, fontFamily: FONT, boxShadow: "0 30px 70px -30px rgba(0,0,0,.2)", overflow: "hidden", ...style }}>{children}</div></AbsoluteFill>;
const Eyebrow = ({ children, dark }) => <div style={{ alignSelf: "flex-start", display: "inline-flex", gap: 12, alignItems: "center", padding: "10px 20px", borderRadius: 99, background: dark ? "#1e1e22" : "#f5f5f5", fontSize: 26, color: dark ? "#d9d9dc" : INK2 }}><span style={{ width: 10, height: 10, borderRadius: 5, background: ACC }} />{children}</div>;
const H = ({ children, size = 96 }) => <div style={{ fontSize: size, fontWeight: 650, letterSpacing: "-0.05em", lineHeight: 1 }}>{children}</div>;
const P = ({ children, dark }) => <div style={{ fontSize: 38, lineHeight: 1.4, color: dark ? "#b9b9bf" : INK2, maxWidth: 1400 }}>{children}</div>;

const Title = () => {
  const f = useCurrentFrame();
  const words = ["Hear.", "Understand.", "Route."];
  return <Card dark>
    <Rise><Eyebrow dark>BharatGen Embeddathon 2026 · Built on Param 2 Embedding</Eyebrow></Rise>
    <div>{words.map((w, i) => { const lit = f > 20 + i * 18; return <Rise key={w} delay={i * 8}><div style={{ fontSize: 170, fontWeight: 650, letterSpacing: "-0.06em", lineHeight: 0.92, color: lit && i === 2 ? "#fff" : lit ? "#55555c" : "#2a2a2e" }}>{w}</div></Rise>; })}</div>
    <Rise delay={40}><P dark>Dhyan (ध्यान, attention): a listening layer for AI call centres, in every Indian language.</P></Rise>
  </Card>;
};

const Problem = () => <Card>
  <Rise><Eyebrow>The problem</Eyebrow></Rise>
  <Rise delay={6}><H size={84}>India's calls are moving to AI agents.<br /><span style={{ color: ACC }}>They do not listen.</span></H></Rise>
  <Rise delay={24}><P>Callers speak Hindi, Tamil, Bengali or Hinglish. They get angry, sad, scared or confused. A bot that cannot hear it reads its script, loops, and can miss someone in crisis.</P></Rise>
</Card>;

const LINES = [
  ["caller", "नमस्ते, मेरा रिफंड अभी तक नहीं आया है।", ""],
  ["agent", "कृपया अपना ऑर्डर नंबर बताइए।", ""],
  ["caller", "तीसरी बार फ़ोन कर रहा हूँ, अब तक कुछ नहीं हुआ।", "Angry · De-escalate"],
  ["agent", "असुविधा के लिए खेद है। कृपया अपना ऑर्डर नंबर बताइए।", ""],
  ["caller", "मुझे किसी अधिकारी से बात करवाइए, मशीन से नहीं।", "Wants a person · Hand over now"],
];
const Call = () => {
  const route = useIn(150);
  return <Card style={{ flexDirection: "row", gap: 60, alignItems: "center" }}>
    <div style={{ flex: 1.25, display: "flex", flexDirection: "column", gap: 18 }}>
      {LINES.map(([who, text, tag], i) => { const p = useIn(i * 26); return <div key={i} style={{ alignSelf: who === "agent" ? "flex-end" : "flex-start", maxWidth: "90%", opacity: p, transform: `translateX(${(1 - p) * (who === "agent" ? 60 : -60)}px)`, background: who === "agent" ? INK : "#f5f5f5", color: who === "agent" ? "#fff" : INK, padding: "18px 26px", borderRadius: 26, fontSize: 34 }}>{text}{tag && <div style={{ color: ACC, fontWeight: 700, fontSize: 24, marginTop: 8 }}>{tag}</div>}</div>; })}
    </div>
    <div style={{ flex: 1, opacity: route, transform: `scale(${0.9 + route * 0.1})`, background: WASH, borderRadius: 32, padding: 40, display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ alignSelf: "flex-start", background: ACC, color: "#fff", fontWeight: 700, fontSize: 24, padding: "6px 16px", borderRadius: 99 }}>Hand over to a person</div>
      <div style={{ fontSize: 52, fontWeight: 650, letterSpacing: "-0.03em" }}>Hand over now</div>
      {["Confirm you are connecting them to a person.", "Do not keep them with the bot.", "Pass the conversation along."].map((s, i) => <div key={i} style={{ fontSize: 30, color: INK2 }}>{i + 1}. {s}</div>)}
    </div>
  </Card>;
};

const Shot = ({ src, eyebrow, title, ratio }) => {
  const f = useCurrentFrame();
  const z = interpolate(f, [0, 180], [1.0, 1.06], { extrapolateRight: "clamp" });
  return <Card style={{ gap: 26, padding: "70px 110px" }}>
    <Rise><Eyebrow>{eyebrow}</Eyebrow></Rise>
    <Rise delay={4}><H size={64}>{title}</H></Rise>
    <Rise delay={12} style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden", borderRadius: 28, background: "#f5f5f5" }}>
      <Img src={staticFile(src)} style={{ maxHeight: 640, maxWidth: "100%", transform: `scale(${z})`, borderRadius: 20, boxShadow: "0 20px 50px -20px rgba(0,0,0,.3)" }} />
    </Rise>
  </Card>;
};

const ROUTES = ["Safety first", "Emergency desk", "Hand over now", "Empathy, then a senior", "Reassure and secure", "Escalate", "Calm boundary", "De-escalate", "Gentle care", "Make it simple", "Change approach", "Close warmly", "Carry on"];
const Routes = () => <Card>
  <Rise><Eyebrow>13 routes, checked in order</Eyebrow></Rise>
  <Rise delay={4}><H size={72}>Different feelings, different routes.</H></Rise>
  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "14px 40px" }}>
    {ROUTES.map((r, i) => <Rise key={r} delay={14 + i * 5}><div style={{ fontSize: 34, padding: "12px 0", borderBottom: "2px solid #e3e3e5", display: "flex", gap: 18 }}><span style={{ color: "#9a9aa0", fontWeight: 600 }}>{String(i + 1).padStart(2, "0")}</span><b style={{ color: i < 3 ? ACC : INK }}>{r}</b></div></Rise>)}
  </div>
</Card>;

const BARS = [["Hindi", 69], ["Bengali", 65], ["Malayalam", 65], ["Urdu", 63], ["Tamil", 62], ["Kannada", 62], ["Telugu", 60], ["Keywords", 0.6]];
const Results = () => {
  const f = useCurrentFrame();
  return <Card>
    <Rise><Eyebrow>Real requests, not used for tuning (MASSIVE, Amazon)</Eyebrow></Rise>
    <Rise delay={4}><H size={68}>Five English examples route seven Indian languages.</H></Rise>
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {BARS.map(([n, v], i) => { const w = interpolate(f, [20 + i * 4, 70 + i * 4], [0, v], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }); return <div key={n} style={{ display: "grid", gridTemplateColumns: "220px 1fr 120px", gap: 20, alignItems: "center", fontSize: 32 }}><span>{n}</span><div style={{ height: 22, background: "#f5f5f5", borderRadius: 11 }}><div style={{ width: `${w}%`, height: "100%", background: n === "Keywords" ? PALE : INK, borderRadius: 11 }} /></div><b style={{ textAlign: "right" }}>{v < 1 ? `${v}%` : `${Math.round(w)}%`}</b></div>; })}
    </div>
    <Rise delay={60}><P>59 topics, 200 requests per language. Chance: 1.7%. No language model inside: Param 2 Embedding and arithmetic.</P></Rise>
  </Card>;
};

const Close = () => <Card dark>
  <Rise><H size={110}>Every caller heard,<br />in their own language.</H></Rise>
  <Rise delay={14}><P dark>The only AI model inside is Param 2 Embedding by BharatGen.</P></Rise>
  <Rise delay={26}><div style={{ fontSize: 40, fontWeight: 650 }}>dhyan-bharatgen.vercel.app · github.com/agarwal-tanmay-work/dhyan</div></Rise>
</Card>;

const SCENES = [[Title, 120], [Problem, 150], [Call, 270], [() => <Shot src="11-live-call.png" eyebrow="The live call" title="Feelings, strain and the route, every turn." />, 180],
  [Routes, 180], [() => <Shot src="13-before-speaking.png" eyebrow="Before the agent speaks" title="500 became 5000: the reply is stopped." />, 180],
  [() => <Shot src="12-supervisor-desk.png" eyebrow="The supervisor's desk" title="Who needs a person first, in six languages." />, 165],
  [Results, 180], [() => <Shot src="8-tamil-moral-scenario.png" eyebrow="The same engine audits translations" title="All 895 Tamil moral-scenario questions are broken." />, 165], [Close, 150]];
export const FRAMES = SCENES.reduce((n, [, d]) => n + d, 0);
export const Dhyan = () => { let at = 0; return <AbsoluteFill style={{ background: PAGE }}>{SCENES.map(([C, d], i) => { const from = at; at += d; return <Sequence key={i} from={from} durationInFrames={d}><C /></Sequence>; })}</AbsoluteFill>; };
