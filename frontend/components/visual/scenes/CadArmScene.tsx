/**
 * Sheet 2: a robotic arm designed in CAD software.
 *
 * A CAD window with a feature tree. The arm is sketched part by part as each
 * tree item lights up, then a motion study swings the shoulder and elbow and
 * opens the gripper. Animation lives in app/blueprint-anim.css.
 */
const TREE = [
  "Base plate",
  "Shoulder joint",
  "Link 1",
  "Elbow joint",
  "Link 2",
  "Wrist",
  "Gripper",
  "Motion study",
];

const GROUND_HATCH = Array.from({ length: 14 }, (_, i) => `M${312 + i * 14} 348 l-7 9`).join(" ");

export function CadArmScene({ className }: { className?: string }) {
  return (
    <svg
      className={`bp-scene bp-s2 ${className ?? ""}`}
      viewBox="0 0 640 400"
      role="img"
      aria-label="A robotic arm being sketched in CAD software, then moved through a motion study"
    >
      <defs>
        <pattern id="bp-s2-grid" width="20" height="20" patternUnits="userSpaceOnUse">
          <path className="grid-ln" d="M20 0 H0 V20" />
        </pattern>
      </defs>

      {/* Window chrome */}
      <rect className="win" x="6" y="6" width="628" height="388" rx="8" />
      <rect x="142" y="34" width="492" height="330" fill="url(#bp-s2-grid)" />
      <rect className="panel" x="6" y="34" width="136" height="330" />
      <path className="ln-thin" d="M6 34 H634 M142 34 V364 M6 364 H634" />
      <circle className="dot" cx="22" cy="20" r="4" />
      <circle className="dot" cx="36" cy="20" r="4" />
      <circle className="dot" cx="50" cy="20" r="4" />
      <text x="70" y="24" className="t-line">ARM_ASSEMBLY.cad</text>

      {/* Toolbar: line, circle, rectangle, arc, dimension, rotate */}
      {[486, 508, 530, 552, 574, 596].map((x) => (
        <rect key={x} className="tool" x={x} y="12" width="16" height="16" rx="3" />
      ))}
      <path
        className="ico"
        d="M490 24 L498 16 M517 20 m-4 0 a4 4 0 1 0 8 0 a4 4 0 1 0 -8 0 M534 16 h8 v8 h-8 z M556 24 a6 6 0 0 1 8 -7 M578 20 h8 M578 17 v6 M586 17 v6 M600 21 a4 4 0 1 0 2 -4 l1 -2"
      />
      <rect className="toolhi" x="486" y="12" width="16" height="16" rx="3" />

      {/* Feature tree */}
      <text x="16" y="54" className="t-sm">FEATURE TREE</text>
      {TREE.map((label, i) => (
        <g key={label}>
          <rect className={`ti ti${i + 1}`} x="12" y={62 + i * 22} width="124" height="19" rx="3" />
          <text x="22" y={75 + i * 22} className="t-line">{label}</text>
        </g>
      ))}

      {/* Status bar */}
      <text x="154" y="383" className="s2-st1">SKETCH · FULLY DEFINED</text>
      <text x="154" y="383" className="s2-st2 t-hi">MOTION STUDY · 3 JOINTS</text>
      <text x="620" y="383" className="ta-e">mm · 1:1</text>

      {/* Axis triad and ground */}
      <path className="ln-thin" d="M166 344 H196 M166 344 V314" />
      <text x="200" y="347" className="t-sm">X</text>
      <text x="162" y="309" className="t-sm">Y</text>
      <path className="ln-thin" d={`M300 348 H500 ${GROUND_HATCH}`} />

      <g className="s2-all">
        {/* Range of motion for the shoulder: +/-40 degrees */}
        <g className="s2-arc">
          <path className="ln-dash" d="M329.3 215.7 A110 110 0 0 1 470.7 215.7" />
          <text x="476" y="214" className="t-hi">θ1 ±40°</text>
        </g>

        <path className="ln dr s2-base" pathLength="1" d="M352 348 H448 V340 H352 Z M372 340 L380 318 H420 L428 340 M390 318 V314 M410 318 V314" />
        <circle className="ln dr s2-sh" pathLength="1" cx="400" cy="300" r="14" />
        <circle className="ln dr s2-sh" pathLength="1" cx="400" cy="300" r="5" />

        <g className="s2-j1">
          <path className="ln dr s2-l1" pathLength="1" d="M391 289 V200 M409 289 V200" />
          <g className="s2-dim">
            <path className="ln-thin" d="M372 300 V190 M366 300 H378 M366 190 H378" />
            <text x="364" y="250" className="ta-m t-hi" transform="rotate(-90 364 250)">L1 110</text>
          </g>
          <circle className="ln dr s2-el" pathLength="1" cx="400" cy="190" r="12" />
          <circle className="ln dr s2-el" pathLength="1" cx="400" cy="190" r="4" />

          <g className="s2-j2">
            <path className="ln dr s2-l2" pathLength="1" d="M411 182 H482 M411 198 H482" />
            <g className="s2-dim">
              <path className="ln-thin" d="M400 166 H490 M400 160 V172 M490 160 V172" />
              <text x="445" y="160" className="ta-m t-hi">L2 90</text>
            </g>
            <circle className="ln dr s2-gr" pathLength="1" cx="490" cy="190" r="9" />
            <circle className="ln dr s2-gr" pathLength="1" cx="490" cy="190" r="3" />
            <path className="ln dr s2-gr" pathLength="1" d="M499 176 V204" />
            <g className="s2-jaw1">
              <path className="ln dr s2-gr" pathLength="1" d="M499 178 H522 L528 185" />
            </g>
            <g className="s2-jaw2">
              <path className="ln dr s2-gr" pathLength="1" d="M499 202 H522 L528 195" />
            </g>
          </g>
        </g>
      </g>

      <polygon className="cursor" points="0,0 0,14 4,10 7,17 10,16 7,9 12,9" aria-hidden="true" />
    </svg>
  );
}
