const { base, cities } = window.MAP;
const canvas = document.getElementById("map");
const ctx = canvas.getContext("2d");
const still = matchMedia("(prefers-reduced-motion: reduce)");
const RAD = Math.PI / 180;
const merc = lat => -Math.log(Math.tan(Math.PI / 4 + lat * RAD / 2)) / RAD;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const blend = (a, b, t) => `rgb(${a.map((v, i) => Math.round(mix(v, b[i], t))).join()})`;

const COLORS = {
  canada: { sea: "#a5dcf6", land: "#f3f7ea", park: "#d4ebc3" },
  toronto: { sea: "#3f8efc", land: "#ffc7b3", park: "#8fd6a0" },
  halifax: { sea: "#2f6fde", land: "#ffe3b8", park: "#ffcd80" },
  vancouver: { sea: "#1493b8", land: "#bce8a6", park: "#6cc070" },
  winnipeg: { sea: "#17a2b5", land: "#ffdb57", park: "#f5bd30" },
};
for (const c of Object.values(COLORS)) for (const k in c) c[k] = rgb(c[k]);

const PROVINCE = { Ontario: "toronto", "Nova Scotia": "halifax", "British Columbia": "vancouver", Manitoba: "winnipeg" };

const STOPS = {
  toronto: { at: [-79.387, 43.654], label: [0, 26, "center"], places: [["Lake Ontario", -79.428, 43.6245, 1], ["Toronto Islands", -79.378, 43.6205], ["High Park", -79.4637, 43.6465], ["Don Valley", -79.3585, 43.689], ["CN Tower", -79.3871, 43.6426]] },
  halifax: { at: [-63.578, 44.651], label: [16, 26, "right"], places: [["Halifax Harbour", -63.553, 44.6385, 1], ["Bedford Basin", -63.638, 44.692, 1], ["Citadel Hill", -63.5803, 44.6475], ["Saint Mary’s University", -63.581, 44.6316], ["Dartmouth", -63.5655, 44.672]] },
  vancouver: { at: [-123.118, 49.283], label: [-14, 26, "left"], places: [["English Bay", -123.176, 49.29, 1], ["Burrard Inlet", -123.09, 49.299, 1], ["Stanley Park", -123.1425, 49.3035], ["Kitsilano", -123.163, 49.265], ["UBC", -123.246, 49.2606]] },
  winnipeg: { at: [-97.134, 49.889], label: [0, -16, "center"], places: [["The Forks", -97.1306, 49.8872], ["Red River", -97.1, 49.9065, 2], ["Assiniboine Park", -97.227, 49.8712], ["St. Boniface", -97.112, 49.889]] },
};
for (const s of Object.values(STOPS)) {
  s.x = s.at[0];
  s.y = merc(s.at[1]);
  s.places = s.places.map(([name, lon, lat, wet]) => ({ name, x: lon, y: merc(lat), wet }));
}

function decode(text) {
  let i = 0, sx = 0, sy = 0;
  const num = () => {
    let v = 0, shift = 0, c;
    do { c = text.charCodeAt(i++) - 63; v |= (c & 31) << shift; shift += 5; } while (c & 32);
    return v & 1 ? ~(v >> 1) : v >> 1;
  };
  const out = [];
  while (i < text.length) {
    let x = sx += num(), y = sy += num();
    const p = [x, y];
    while (i < text.length && text[i] !== " ") p.push(x += num(), y += num());
    i++;
    out.push(p);
  }
  return out;
}

function lines(text) {
  const path = new Path2D();
  for (const p of decode(text)) {
    path.moveTo(p[0], p[1]);
    for (let i = 2; i < p.length; i += 2) path.lineTo(p[i], p[i + 1]);
  }
  return path;
}

function shapes(text, round) {
  const path = new Path2D();
  for (const p of decode(text)) {
    const n = p.length;
    if (!round) {
      path.moveTo(p[0], p[1]);
      for (let i = 2; i < n; i += 2) path.lineTo(p[i], p[i + 1]);
    } else {
      const far = (i, j) => Math.hypot(p[i] - p[j], p[i + 1] - p[j + 1]) > 36;
      path.moveTo((p[n - 2] + p[0]) / 2, (p[n - 1] + p[1]) / 2);
      for (let i = 0; i < n; i += 2) {
        const h = (i + n - 2) % n, j = (i + 2) % n, x = (p[i] + p[j]) / 2, y = (p[i + 1] + p[j + 1]) / 2;
        if (far(h, i) || far(i, j)) { path.lineTo(p[i], p[i + 1]); path.lineTo(x, y); }
        else path.quadraticCurveTo(p[i], p[i + 1], x, y);
      }
    }
    path.closePath();
  }
  return path;
}

const world = {
  land: shapes(base.land),
  lakes: shapes(base.lakes),
  prov: Object.entries(base.prov).map(([name, text]) => ({ path: shapes(text), home: PROVINCE[name] })),
};
const ready = {};
const city = name => ready[name] ??= {
  water: shapes(cities[name].water, true),
  green: shapes(cities[name].green, true),
  major: lines(cities[name].major),
  minor: lines(cities[name].minor),
};

const sections = [...document.querySelectorAll("[data-stop]")];
const names = sections.map(s => s.dataset.stop);
let W, H, dpr, views, marks, flights;

function flight(a, b) {
  const rho = Math.abs(a.x - b.x) < 25 ? 1.75 : 1.4, r2 = rho * rho, r4 = r2 * r2;
  const dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy, d = Math.sqrt(d2);
  const f = (w0, w1, s) => { const k = (w1 * w1 - w0 * w0 + s * r4 * d2) / (2 * (s > 0 ? w0 : w1) * r2 * d); return Math.log(Math.sqrt(k * k + 1) - k); };
  const r0 = f(a.w, b.w, 1), r1 = f(a.w, b.w, -1), S = (r1 - r0) / rho;
  return t => {
    const s = t * S, c = Math.cosh(r0), u = a.w / (r2 * d) * (c * Math.tanh(rho * s + r0) - Math.sinh(r0));
    return { x: a.x + u * dx, y: a.y + u * dy, w: a.w * c / Math.cosh(rho * s + r0) };
  };
}

function layout() {
  const box = canvas.getBoundingClientRect();
  W = box.width;
  H = box.height;
  dpr = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  const phone = W <= 860;

  views = names.map(name => {
    if (name === "canada") {
      const w = phone ? 76 : Math.max(84, 60 * W / H * .82);
      return { x: phone ? -93.5 : -95, y: -52.8 - ((phone ? .8 : .845) - .5) * H * w / W, w };
    }
    const c = cities[name], s = STOPS[name];
    const scale = Math.max(H / c.h, W / c.w) * (phone ? 1.12 : 1.03);
    const w = W / scale * c.d, h = H / scale * c.d;
    const fx = phone ? .5 : .66, fy = phone ? .3 : .52;
    return {
      x: clamp(s.x + (.5 - fx) * w, c.x + w / 2, c.x + c.w * c.d - w / 2),
      y: clamp(s.y + (.5 - fy) * h, c.y + h / 2, c.y + c.h * c.d - (phone ? .12 : .5) * h),
      w,
    };
  });
  flights = views.slice(1).map((v, i) => flight(views[i], v));

  const vh = innerHeight;
  marks = sections.map(s => {
    const top = s.getBoundingClientRect().top + scrollY;
    return { from: top, to: Math.max(top, top + s.offsetHeight - vh) };
  });
  marks[0] = { from: 0, to: 0 };
  now = aim();
  draw();
}

function aim() {
  const y = scrollY;
  for (let i = 0; i < marks.length; i++) {
    const m = marks[i], next = marks[i + 1];
    if (y <= m.to || !next) return i;
    if (y < next.from) return i + (y - m.to) / (next.from - m.to);
  }
}

const curve = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 - Math.abs(a.x - b.x) * .22 });
const along = (a, c, b, t) => ({ x: mix(mix(a.x, c.x, t), mix(c.x, b.x, t), t), y: mix(mix(a.y, c.y, t), mix(c.y, b.y, t), t) });

let now, busy = false, last = 0;

function draw() {
  const i = Math.min(Math.floor(now), flights.length), t = now - i;
  const e = t * t * (3 - 2 * t);
  const v = t > 0 && i < flights.length ? flights[i](e) : views[i];

  const px = W / v.w, X = x => (x - v.x) * px + W / 2, Y = y => (y - v.y) * px + H / 2;
  const near = names[clamp(Math.round(now), t > 0 || i > 0 ? 1 : 0, names.length - 1)];
  const c = cities[near];
  const zoom = c ? c.d * px : 0;
  const tint = smooth(.02, .3, zoom), show = smooth(.1, .42, zoom), full = smooth(.7, 1, zoom);
  const A = COLORS.canada, B = COLORS[near] || A;
  const sea = blend(A.sea, B.sea, tint), land = blend(A.land, B.land, tint);

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = sea;
  ctx.fillRect(0, 0, W, H);

  if (show < 1 || W <= 860) {
    const k = px / base.k;
    ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * X(0), dpr * Y(0));
    ctx.fillStyle = blend([224, 236, 232], B.land, tint);
    ctx.fill(world.land);
    ctx.lineWidth = 1.4 / k;
    ctx.lineJoin = "round";
    ctx.strokeStyle = blend([176, 200, 208], B.land, tint);
    for (const p of world.prov) {
      ctx.fillStyle = p.home ? blend(COLORS[p.home].land, B.land, tint) : land;
      ctx.fill(p.path);
      ctx.stroke(p.path);
    }
    ctx.fillStyle = sea;
    ctx.fill(world.lakes);
  }

  if (show > 0) {
    const g = city(near), k = zoom;
    ctx.globalAlpha = show;
    ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * X(c.x), dpr * Y(c.y));
    ctx.fillStyle = land;
    ctx.fillRect(1, 1, c.w - 2.5, c.h - 2.5);
    ctx.save();
    ctx.beginPath();
    ctx.rect(1, 1, c.w - 2.5, c.h - 2.5);
    ctx.clip();
    ctx.fillStyle = blend(A.park, B.park, tint);
    ctx.fill(g.green, "evenodd");
    ctx.fillStyle = sea;
    ctx.fill(g.water, "evenodd");
    ctx.scale(.5, .5);
    ctx.lineJoin = ctx.lineCap = "round";
    ctx.strokeStyle = "#fff";
    const grow = mix(.35, 1, smooth(.3, 1.1, k));
    if (k > .3) {
      ctx.globalAlpha = show * smooth(.3, .9, k) * .8;
      ctx.lineWidth = 2.2 * grow;
      ctx.stroke(g.minor);
    }
    ctx.globalAlpha = show;
    ctx.lineWidth = 6.4 * grow;
    ctx.stroke(g.major);
    ctx.restore();
  }

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.globalAlpha = 1;
  if (full > 0) places(near, full, X, Y);
  if (show < 1) route(1 - show, i, e, X, Y);
}

function places(name, alpha, X, Y) {
  const sign = W > 860 ? W * .05 + 500 : 0;
  ctx.textAlign = "center";
  ctx.lineJoin = "round";
  for (const p of STOPS[name].places) {
    const x = X(p.x), y = Y(p.y);
    if (x < sign + 60 || x > W - 40 || y < 80 || y > H) continue;
    ctx.globalAlpha = alpha;
    ctx.font = p.wet ? "600 17px Overpass, sans-serif" : "700 15px Overpass, sans-serif";
    if (p.wet) {
      ctx.fillStyle = "#fff";
      if (p.wet === 2) {
        ctx.lineWidth = 5;
        ctx.strokeStyle = "#fff";
        ctx.strokeText(p.name, x, y);
        ctx.fillStyle = "#0b6e7c";
      }
      ctx.fillText(p.name, x, y);
      continue;
    }
    ctx.beginPath();
    ctx.arc(x, y, 5, 0, 7);
    ctx.fillStyle = "#12264a";
    ctx.fill();
    ctx.lineWidth = 5;
    ctx.strokeStyle = "#fff";
    ctx.strokeText(p.name, x, y - 12);
    ctx.fillText(p.name, x, y - 12);
  }
  ctx.globalAlpha = 1;
}

function route(alpha, i, e, X, Y) {
  const path = names.slice(1).map(n => STOPS[n]);
  ctx.globalAlpha = alpha;
  ctx.lineCap = "round";
  for (let k = 0; k < path.length - 1; k++) {
    const a = path[k], b = path[k + 1], c = curve(a, b);
    ctx.beginPath();
    ctx.moveTo(X(a.x), Y(a.y));
    ctx.quadraticCurveTo(X(c.x), Y(c.y), X(b.x), Y(b.y));
    ctx.setLineDash([1, 9]);
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = "#12264a";
    ctx.stroke();
    const done = clamp(i - 1 - k + (i > 0 ? e : 0));
    if (done > 0) {
      ctx.setLineDash([]);
      ctx.beginPath();
      for (let s = 0; s <= 40; s++) { const q = along(a, c, b, s / 40 * done); ctx.lineTo(X(q.x), Y(q.y)); }
      ctx.lineWidth = 5;
      ctx.strokeStyle = "#d6284b";
      ctx.stroke();
      if (done < 1) {
        const q = along(a, c, b, done);
        ctx.beginPath();
        ctx.arc(X(q.x), Y(q.y), 9, 0, 7);
        ctx.fillStyle = "#d6284b";
        ctx.fill();
        ctx.lineWidth = 4;
        ctx.strokeStyle = "#fff";
        ctx.stroke();
      }
    }
  }
  ctx.setLineDash([]);
  const size = W > 860 ? 20 : 15;
  ctx.font = `800 ${size}px Overpass, sans-serif`;
  ctx.lineJoin = "round";
  names.slice(1).forEach(n => {
    const s = STOPS[n], x = X(s.x), y = Y(s.y);
    ctx.beginPath();
    ctx.arc(x, y, 7, 0, 7);
    ctx.fillStyle = "#fff";
    ctx.fill();
    ctx.lineWidth = 5;
    ctx.strokeStyle = "#12264a";
    ctx.stroke();
    const word = n[0].toUpperCase() + n.slice(1);
    ctx.textAlign = s.label[2];
    ctx.lineWidth = 6;
    ctx.strokeStyle = "#fff";
    ctx.strokeText(word, x + s.label[0], y + s.label[1] + (s.label[1] > 0 ? size * .3 : 0));
    ctx.fillStyle = "#12264a";
    ctx.fillText(word, x + s.label[0], y + s.label[1] + (s.label[1] > 0 ? size * .3 : 0));
  });
  ctx.globalAlpha = 1;
}

function tick(time) {
  const goal = aim(), dt = clamp((time - last) / 1000, 0, .05);
  last = time;
  if (still.matches) now = Math.round(goal);
  else {
    now = mix(now, goal, 1 - Math.exp(-dt * 7));
    if (Math.abs(now - goal) < .0006) now = goal;
  }
  draw();
  busy = now !== goal && !still.matches;
  if (busy) requestAnimationFrame(tick);
}

function wake() {
  if (busy || aim() === now) return;
  busy = true;
  last = performance.now();
  requestAnimationFrame(tick);
}

const bands = new IntersectionObserver(seen => {
  for (const s of seen) if (s.isIntersecting) {
    document.body.style.backgroundColor = s.target.dataset.bg;
    document.body.classList.toggle("light", s.target.dataset.ink === "light");
  }
}, { rootMargin: "-45% 0px -54% 0px" });
document.querySelectorAll("[data-bg]").forEach(s => bands.observe(s));

let width = 0;
new ResizeObserver(() => { if (canvas.clientWidth !== width || Math.abs(canvas.clientHeight - H) > 120) { width = canvas.clientWidth; layout(); } }).observe(canvas);
addEventListener("scroll", wake, { passive: true });
document.fonts?.ready.then(() => layout());
