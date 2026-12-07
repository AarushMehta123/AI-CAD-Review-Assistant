/**
 * Sheet 3: a spur gear pair in mesh.
 *
 * Module 7.5, 16 and 10 teeth, so the small gear turns 1.6 times as fast in
 * the opposite direction: the two spin periods (16 s and 10 s) keep the pitch
 * circles rolling without slip. Tooth profiles are simplified trapezoids, not
 * true involutes. Animation lives in app/blueprint-anim.css.
 */
const GEAR_16 =
  "M49.7 -9.9 L50.3 -5.4 L67.4 -3.4 L67.4 3.4 L50.3 5.4 L49.7 9.9 L48.6 14.3 L63.6 22.6 L61.0 29.0 L44.5 24.2 L42.1 28.1 L39.4 31.8 L50.1 45.2 L45.2 50.1 L31.8 39.4 L28.1 42.1 L24.2 44.5 L29.0 61.0 L22.6 63.6 L14.3 48.6 L9.9 49.7 L5.4 50.3 L3.4 67.4 L-3.4 67.4 L-5.4 50.3 L-9.9 49.7 L-14.3 48.6 L-22.6 63.6 L-29.0 61.0 L-24.2 44.5 L-28.1 42.1 L-31.8 39.4 L-45.2 50.1 L-50.1 45.2 L-39.4 31.8 L-42.1 28.1 L-44.5 24.2 L-61.0 29.0 L-63.6 22.6 L-48.6 14.3 L-49.7 9.9 L-50.3 5.4 L-67.4 3.4 L-67.4 -3.4 L-50.3 -5.4 L-49.7 -9.9 L-48.6 -14.3 L-63.6 -22.6 L-61.0 -29.0 L-44.5 -24.2 L-42.1 -28.1 L-39.4 -31.8 L-50.1 -45.2 L-45.2 -50.1 L-31.8 -39.4 L-28.1 -42.1 L-24.2 -44.5 L-29.0 -61.0 L-22.6 -63.6 L-14.3 -48.6 L-9.9 -49.7 L-5.4 -50.3 L-3.4 -67.4 L3.4 -67.4 L5.4 -50.3 L9.9 -49.7 L14.3 -48.6 L22.6 -63.6 L29.0 -61.0 L24.2 -44.5 L28.1 -42.1 L31.8 -39.4 L45.2 -50.1 L50.1 -45.2 L39.4 -31.8 L42.1 -28.1 L44.5 -24.2 L61.0 -29.0 L63.6 -22.6 L48.6 -14.3 Z";
const GEAR_10 =
  "M26.7 -8.7 L27.7 -4.7 L44.8 -3.7 L44.8 3.7 L27.7 4.7 L26.7 8.7 L25.2 12.5 L38.4 23.4 L34.1 29.3 L19.6 20.1 L16.5 22.8 L13.1 24.9 L17.4 41.5 L10.4 43.8 L4.1 27.8 L0.0 28.1 L-4.1 27.8 L-10.4 43.8 L-17.4 41.5 L-13.1 24.9 L-16.5 22.8 L-19.6 20.1 L-34.1 29.3 L-38.4 23.4 L-25.2 12.5 L-26.7 8.7 L-27.7 4.7 L-44.8 3.7 L-44.8 -3.7 L-27.7 -4.7 L-26.7 -8.7 L-25.2 -12.5 L-38.4 -23.4 L-34.1 -29.3 L-19.6 -20.1 L-16.5 -22.8 L-13.1 -24.9 L-17.4 -41.5 L-10.4 -43.8 L-4.1 -27.8 L0.0 -28.1 L4.1 -27.8 L10.4 -43.8 L17.4 -41.5 L13.1 -24.9 L16.5 -22.8 L19.6 -20.1 L34.1 -29.3 L38.4 -23.4 L25.2 -12.5 Z";

/** Lightening holes in the large gear's web, at 45/135/225/315 degrees. */
const WEB_HOLES = [
  [22.6, 22.6],
  [-22.6, 22.6],
  [-22.6, -22.6],
  [22.6, -22.6],
];

export function GearScene({ className }: { className?: string }) {
  return (
    <svg
      className={`bp-scene bp-s3 ${className ?? ""}`}
      viewBox="0 0 480 300"
      role="img"
      aria-label="Two spur gears drawn on blueprint paper, turning in mesh"
    >
      <g className="s3-all">
        <rect className="ln-thin dr s3-frame" x="12" y="12" width="456" height="276" pathLength="1" />
        <text x="24" y="32" className="t-sm">GEAR PAIR · ILLUSTRATIVE</text>

        <g className="s3-cl">
          <path className="ln-center" d="M90 150 H350 M180 72 V228 M277.5 96 V204" />
        </g>

        <g transform="translate(180 150)">
          <g className="s3-g1">
            <path className="ln dr s3-gear" pathLength="1" d={GEAR_16} />
            <circle className="ln dr s3-hub" pathLength="1" r="14" />
            <path className="ln dr s3-hub" pathLength="1" d="M-4 -14 V-19 H4 V-14" />
            {WEB_HOLES.map(([cx, cy]) => (
              <circle key={`${cx},${cy}`} className="ln-thin dr s3-hub" pathLength="1" cx={cx} cy={cy} r="9" />
            ))}
          </g>
        </g>

        {/* Offset by half a tooth so a tooth of one meets a gap of the other. */}
        <g transform="translate(277.5 150) rotate(18)">
          <g className="s3-g2">
            <path className="ln dr s3-gear" pathLength="1" d={GEAR_10} />
            <circle className="ln dr s3-hub" pathLength="1" r="9" />
            <path className="ln dr s3-hub" pathLength="1" d="M-3 -9 V-13 H3 V-9" />
          </g>
        </g>

        <g className="s3-pc">
          <circle className="ln-dash" cx="180" cy="150" r="60" />
          <circle className="ln-dash" cx="277.5" cy="150" r="37.5" />
          <circle className="pp" cx="240" cy="150" r="2.6" />
          <circle className="ring" cx="240" cy="150" r="2.6" />
        </g>

        <g className="s3-lab">
          <path className="ln-thin" d="M240 118 V62 M180 236 V272 M277.5 200 V272 M180 266 H277.5" />
          <path className="arrow" d="M180 266 l7 -2.5 v5 z M277.5 266 l-7 -2.5 v5 z" />
          <text x="240" y="56" className="ta-m t-hi">PITCH POINT</text>
          <text x="228.75" y="260" className="ta-m t-line">C 97.5</text>
          <text x="120" y="250" className="ta-m t-line">Z₁ = 16</text>
          <text x="330" y="250" className="ta-m t-line">Z₂ = 10</text>
          <text x="370" y="104" className="t-line">m = 7.5</text>
          <text x="370" y="122">i = 1.6 : 1</text>
          <text x="370" y="140">ω₂ = 1.6 ω₁</text>
        </g>
      </g>
    </svg>
  );
}
