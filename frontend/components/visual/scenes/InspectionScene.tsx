/**
 * Sheet 4: a design-for-manufacturing scan of a molded housing section.
 *
 * The section draws, a scan line sweeps across it, and each wall gets a
 * thickness check as the line passes: four pass, one thin wall is flagged.
 * This mirrors what the app does, but the part and numbers are illustrative.
 * Animation lives in app/blueprint-anim.css.
 */
export function InspectionScene({ className }: { className?: string }) {
  return (
    <svg
      className={`bp-scene bp-s4 ${className ?? ""}`}
      viewBox="0 0 480 300"
      role="img"
      aria-label="A molded housing section scanned for wall thickness: four checks pass and one thin wall is flagged"
    >
      <g className="s4-all">
        <text x="24" y="32" className="t-sm">DFM CHECK · INJECTION MOLDING · ILLUSTRATIVE</text>

        <path className="ln ln-bold dr s4-outer" pathLength="1" d="M60 70 H420 V130 H398 V170 H420 V230 H60 Z" />
        <path className="ln dr s4-inner" pathLength="1" d="M84 94 H392 V206 H84 Z" />
        <circle className="ln dr s4-boss" pathLength="1" cx="160" cy="150" r="16" />
        <circle className="ln dr s4-boss" pathLength="1" cx="160" cy="150" r="6" />
        <path className="ln dr s4-boss" pathLength="1" d="M256 94 V206 M264 94 V206" />

        <g className="s4-m1">
          <path className="mk-ok" d="M60 150 H84 M60 145 V155 M84 145 V155" />
          <text x="72" y="140" className="ta-m t-ok">2.4</text>
        </g>
        <g className="s4-m2">
          <circle className="mk-ok ln-dash" cx="160" cy="150" r="22" />
          <text x="160" y="186" className="ta-m t-ok">BOSS OK</text>
        </g>
        <g className="s4-m3">
          <path className="mk-ok" d="M200 70 V94 M195 70 H205 M195 94 H205" />
          <text x="209" y="86" className="t-ok">2.4</text>
        </g>
        <g className="s4-m4">
          <path className="mk-ok" d="M256 124 H264" />
          <text x="270" y="127" className="t-ok">RIB 0.8</text>
        </g>
        <g className="s4-m5">
          <path className="mk-ok" d="M330 206 V230 M325 206 H335 M325 230 H335" />
          <text x="339" y="222" className="t-ok">2.4</text>
        </g>
        <g className="s4-m6">
          <path className="mk-bad" d="M392 150 H398" />
          <circle className="mk-bad" cx="395" cy="150" r="10" />
          <circle className="mk-bad ring" cx="395" cy="150" r="10" />
          <text x="402" y="146" className="t-bad">0.6</text>
        </g>

        <g className="s4-call">
          <path className="mk-bad" d="M409 160 V244" />
          <rect className="callout" x="250" y="244" width="206" height="36" rx="3" />
          <text x="258" y="258" className="t-bad">WALL 0.6 mm · MIN 1.2 mm</text>
          <text x="258" y="272" className="t-sm">Thicken locally or core out evenly</text>
          <text x="60" y="258" className="t-line">5 CHECKS</text>
          <text x="60" y="272" className="t-sm">4 PASS · 1 FLAGGED</text>
        </g>

        <g className="s4-scan" aria-hidden="true">
          <rect className="scanband" x="-14" y="56" width="14" height="188" />
          <line className="scanline" x1="0" y1="52" x2="0" y2="248" />
        </g>
      </g>
    </svg>
  );
}
