// Decorative folded silk. Only geometry is generated here, never account data.
function folds(from, to, count) {
  return Array.from({ length: count }, (_, i) => {
    const t = i / (count - 1);
    const points = from.map((value, n) => (value + (to[n] - value) * t).toFixed(1));
    return `<path d="M${points.slice(0, 2).join(" ")} C${points.slice(2).join(" ")}"/>`;
  }).join("");
}
export function aurora() {
  const back = [0, 288, 164, 324, 152, -56, 323, 68, 470, 175, 452, 90, 640, -120];
  const mid = [0, 284, 172, 150, 263, 332, 366, 128, 418, 25, 510, -70, 647, 39];
  const front = [0, 258, 212, 251, 227, 81, 380, 150, 498, 203, 517, 92, 647, 26];
  const edge = [0, 318, 121, 243, 202, 332, 384, 199, 518, 101, 550, 337, 647, 164];
  const curve = (a) => `M${a[0]} ${a[1]} C${a.slice(2).join(" ")} L680 370 H0 Z`;
  return `<svg class="silk" viewBox="0 0 600 250" preserveAspectRatio="none" aria-hidden="true">
  <defs>
    <linearGradient id="mist" x1="0" y1="0" x2="1" y2=".3">
      <stop stop-color="#eeeaff"/><stop offset=".32" stop-color="#cfb8ff"/><stop offset=".55" stop-color="#a69dff"/>
      <stop offset=".78" stop-color="#6761ee"/><stop offset="1" stop-color="#808afe"/>
    </linearGradient>
    <linearGradient id="light" x1=".3" y1="1" x2=".85" y2=".1">
      <stop stop-color="#ffe1d6"/><stop offset=".29" stop-color="#e6bfff"/><stop offset=".56" stop-color="#6551e7"/>
      <stop offset=".77" stop-color="#9296ff"/><stop offset=".93" stop-color="#d7faff"/><stop offset="1" stop-color="#9bcbff"/>
    </linearGradient>
    <linearGradient id="iris" x1=".1" y1=".25" x2="1" y2=".65">
      <stop stop-color="#dad7ff"/><stop offset=".26" stop-color="#a392ff"/><stop offset=".51" stop-color="#7660ee"/>
      <stop offset=".7" stop-color="#4944ce"/><stop offset=".87" stop-color="#8484fb"/><stop offset="1" stop-color="#b4ebff"/>
    </linearGradient>
    <linearGradient id="shine"><stop stop-color="#f1f4ff" stop-opacity=".1"/><stop offset=".41" stop-color="#fff"/><stop offset=".68" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#fff"/></linearGradient>
  </defs>
  <path d="${curve(back)}" fill="url(#mist)"/>
  <path d="${curve(mid)}" fill="url(#light)"/>
  <g fill="none" stroke="url(#shine)" stroke-width=".8" opacity=".74">${folds(back, mid, 52)}</g>
  <path d="${curve(front)}" fill="url(#iris)"/>
  <g fill="none" stroke="url(#shine)" stroke-width=".9" opacity=".7">${folds(front, edge, 42)}</g>
  <path d="${curve(edge)}" fill="url(#light)" opacity=".32"/>
  </svg>`;
}
