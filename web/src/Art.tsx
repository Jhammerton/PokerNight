import { Spade, Diamond } from "lucide-react";

export function Chips({
  color,
  count,
  x,
  y,
  scale = 1,
}: {
  color: string;
  count: number;
  x: number;
  y: number;
  scale?: number;
}) {
  return (
    <g transform={`translate(${x} ${y}) scale(${scale} ${scale * 0.62})`}>
      {Array.from({ length: count }, (_, i) => (
        <g key={i} transform={`translate(0 ${-13 * i})`}>
          <circle cy="10" r="56" fill="#092321" />
          <circle cy="7" r="56" fill={color} />
          <circle cy="7" r="56" fill="#001e1e" opacity=".35" />
          <circle
            cy="6"
            r="51"
            stroke="#e3d8bb"
            fill="none"
            strokeWidth="10"
            strokeDasharray="15 25.06"
          />
          <circle r="56" fill={color} stroke="#142b28" strokeWidth="1.4" />
          <circle
            r="50"
            fill="none"
            stroke="#fff6df"
            strokeWidth="11"
            strokeDasharray="15 24.27"
          />
          {i === count - 1 && (
            <>
              <circle r="40" stroke="#ffead0" fill="none" strokeWidth="1.6" />
              <circle
                r="35"
                stroke="#ffead0"
                fill="none"
                strokeDasharray="2 4"
              />
              <Spade x="-21" y="-21" size={42} fill="#fff5d9" stroke="none" />
            </>
          )}
        </g>
      ))}
    </g>
  );
}

export function Art() {
  return (
    <svg className="art" aria-hidden="true" viewBox="0 0 500 360">
      <defs>
        <linearGradient id="paper" x2="1" y2="1">
          <stop stopColor="#fffff8" />
          <stop offset="1" stopColor="#eee2c6" />
        </linearGradient>
        <filter id="shadow" x="-50%" y="-50%" width="200%" height="200%">
          <feDropShadow dx="3" dy="13" stdDeviation="10" floodOpacity=".38" />
        </filter>
      </defs>
      <g fill="none" stroke="#f1d091" opacity=".42">
        <circle cx="260" cy="182" r="208" />
        <circle cx="260" cy="182" r="198" strokeDasharray="2 7" />
      </g>
      <g fill="#ecc276">
        {[
          [51, 151],
          [380, 44],
          [462, 209],
          [167, 24],
        ].map(([x, y]) => (
          <path
            key={x}
            transform={`translate(${x} ${y})`}
            d="M0 -12 Q2 -2 10 0 Q2 2 0 12 Q-2 2 -10 0 Q-2 -2 0 -12"
          />
        ))}
      </g>
      {[Diamond, Spade].map((Suit, i) => (
        <g
          key={i}
          color={i ? "#123e36" : "#bf483a"}
          filter="url(#shadow)"
          transform={
            i
              ? "translate(238 39) rotate(15 80 116)"
              : "translate(118 45) rotate(-14 80 116)"
          }
        >
          <rect width="162" height="232" rx="14" fill="url(#paper)" />
          <rect
            x="8"
            y="8"
            width="146"
            height="216"
            rx="9"
            fill="none"
            stroke="#af8e4c"
          />
          <Suit x="35" y="66" size="92" strokeWidth=".7" fill="currentColor" />
          {[0, 180].map((angle) => (
            <g key={angle} transform={`rotate(${angle} 81 116)`}>
              <text
                x="16"
                y="41"
                fontFamily="Fraunces"
                fontSize="32"
                fill="currentColor"
              >
                A
              </text>
              <Suit x="18" y="45" size="19" fill="currentColor" />
            </g>
          ))}
        </g>
      ))}
      <g filter="url(#shadow)">
        <Chips x={124} y={276} count={6} color="#b44538" />
        <Chips x={216} y={311} count={4} color="#ce8a32" />
        <Chips x={394} y={290} count={2} color="#18766a" scale={0.86} />
      </g>
    </svg>
  );
}
