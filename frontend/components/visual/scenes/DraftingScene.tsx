/**
 * Sheet 1: a bracket drafted by hand on blueprint paper.
 *
 * Frame, construction lines, then the outline traced by a pencil, holes,
 * dimensions and the title block. Animation lives in app/blueprint-anim.css.
 */
export function DraftingScene({ className }: { className?: string }) {
  return (
    <svg
      className={`bp-scene bp-s1 ${className ?? ""}`}
      viewBox="0 0 480 300"
      role="img"
      aria-label="A bracket being drafted on blueprint paper: outline, holes, dimensions and title block"
    >
      <g className="s1-all">
        <rect className="ln-thin dr s1-frame" x="12" y="12" width="456" height="276" pathLength="1" />
        <text x="24" y="32" className="t-sm">DRAWING A-101 · ILLUSTRATIVE</text>

        <g className="s1-cons">
          <line className="ln-cons" x1="24" y1="80" x2="456" y2="80" />
          <line className="ln-cons" x1="24" y1="140" x2="456" y2="140" />
          <line className="ln-cons" x1="24" y1="200" x2="456" y2="200" />
          <line className="ln-cons" x1="80" y1="40" x2="80" y2="236" />
          <line className="ln-cons" x1="220" y1="40" x2="220" y2="236" />
          <line className="ln-cons" x1="360" y1="40" x2="360" y2="236" />
        </g>

        <path className="ln ln-bold dr s1-outline" d="M80 80 H220 V140 H360 V200 H80 Z" pathLength="1" />

        <circle className="ln dr s1-hole" cx="130" cy="140" r="22" pathLength="1" />
        <circle className="ln dr s1-hole" cx="130" cy="140" r="8" pathLength="1" />
        <circle className="ln dr s1-hole" cx="300" cy="170" r="12" pathLength="1" />
        <g className="s1-cm">
          <path className="ln-center" d="M98 140 H162 M130 108 V172 M280 170 H320 M300 150 V190" />
        </g>

        <path
          className="ln-thin dr s1-dim"
          pathLength="1"
          d="M80 74 V50 M220 74 V50 M80 56 H220 M80 206 V232 M360 206 V232 M80 226 H360 M366 140 H390 M366 200 H390 M384 140 V200 M146 124 L176 100 H222"
        />
        <g className="s1-dimt">
          <path className="arrow" d="M80 56 l7 -2.5 v5 z M220 56 l-7 -2.5 v5 z M80 226 l7 -2.5 v5 z M360 226 l-7 -2.5 v5 z M384 140 l-2.5 7 h5 z M384 200 l-2.5 -7 h5 z M146 124 l3 -6.5 l3 4 z" />
          <text x="150" y="50" className="ta-m t-line">140</text>
          <text x="220" y="240" className="ta-m t-line">280</text>
          <text x="392" y="174" className="t-line">60</text>
          <text x="180" y="96" className="t-hi">Ø44 THRU</text>
        </g>

        <path
          className="ln-thin dr s1-tb"
          pathLength="1"
          d="M300 244 H456 V280 H300 Z M380 244 V280 M300 262 H456"
        />
        <g className="s1-tbt">
          <text x="306" y="256" className="t-line">BRACKET</text>
          <text x="386" y="256">A-101</text>
          <text x="306" y="274">SCALE 1:2</text>
          <text x="386" y="274">SHEET 1/4</text>
        </g>

        <g className="s1-pencil" aria-hidden="true">
          <polygon className="pencil" points="0,0 3,-11 33,-41 41,-33 11,-3" />
          <line className="ln-hi" x1="3" y1="-11" x2="11" y2="-3" />
          <circle className="pencil-tip" r="1.6" />
        </g>
      </g>
    </svg>
  );
}
