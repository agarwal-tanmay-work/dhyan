// The dotted sphere on the front page. Every dot is a question of the benchmark; the share of
// orange-red dots is the share of questions whose translation is broken in the chosen language.

const DOTS = 1400;
const GOLDEN = Math.PI * (3 - Math.sqrt(5));

export function sphere(canvas, share = 0) {
  const context = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const points = Array.from({ length: DOTS }, (_, i) => {
    const y = 1 - (i / (DOTS - 1)) * 2;
    const r = Math.sqrt(1 - y * y);
    const turn = GOLDEN * i;
    // A fixed rank per dot, so that a larger share turns more dots red without reshuffling them.
    const rank = ((Math.sin(i * 12.9898) * 43758.5453) % 1 + 1) % 1;
    return [Math.cos(turn) * r, y, Math.sin(turn) * r, rank];
  });
  let shown = share;
  let wanted = share;
  let angle = 0.6;
  let frame = 0;

  function draw() {
    const size = canvas.clientWidth;
    const ratio = Math.min(devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(size * ratio)) {
      canvas.width = canvas.height = Math.round(size * ratio);
    }
    const w = canvas.width;
    const middle = w / 2;
    const radius = w * 0.42;
    context.clearRect(0, 0, w, w);
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    for (const [x, y, z, rank] of points) {
      const front = -x * sin + z * cos;           // -1 at the back, 1 at the front
      const depth = (front + 1) / 2;
      const across = x * cos + z * sin;
      const dot = (0.35 + 2.4 * depth ** 1.6) * ratio;
      const red = rank < shown;
      context.globalAlpha = red ? 0.35 + 0.65 * depth : 0.12 + 0.78 * depth;
      context.fillStyle = red ? "#ff4a1c" : "#0b0b0c";
      context.beginPath();
      context.arc(middle + across * radius, middle - y * radius * 0.98, dot, 0, Math.PI * 2);
      context.fill();
    }
    context.globalAlpha = 1;
  }

  function tick() {
    angle += 0.0022;
    shown += (wanted - shown) * 0.06;
    draw();
    frame = requestAnimationFrame(tick);
  }

  const visible = new IntersectionObserver(([entry]) => {
    cancelAnimationFrame(frame);
    if (entry.isIntersecting && !still) frame = requestAnimationFrame(tick);
    else draw();
  });
  visible.observe(canvas);
  draw();

  return {
    set(value) {
      wanted = value;
      if (still) { shown = value; draw(); }
    },
    stop() { cancelAnimationFrame(frame); visible.disconnect(); },
  };
}
