// Small study illustrations. They use the theme colors, so they follow dark / light automatically.

export function Cap({ size = 56 }) {
  return (
    <svg className="art art-cap" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <path className="s" d="M15 31v12c0 5 8 10 17 10s17-5 17-10V31L32 40z" />
      <path className="a" d="M32 10 4 24l28 14 28-14z" />
      <path className="b" d="M57 26v17" strokeWidth="3" strokeLinecap="round" />
      <circle className="bf" cx="57" cy="46" r="3.5" />
    </svg>
  )
}

export function Books({ size = 84 }) {
  return (
    <svg className="art" width={size} height={size * 0.8} viewBox="0 0 84 68" aria-hidden="true">
      <rect className="a" x="6" y="44" width="62" height="14" rx="3" />
      <rect className="w" x="14" y="48" width="30" height="2.5" rx="1" />
      <rect className="b" x="14" y="30" width="56" height="14" rx="3" />
      <rect className="w" x="22" y="34" width="26" height="2.5" rx="1" />
      <rect className="s" x="4" y="16" width="50" height="14" rx="3" transform="rotate(-6 4 16)" />
      <rect className="a" x="62" y="8" width="10" height="36" rx="3" transform="rotate(12 62 8)" />
      <path className="ln" d="M4 60h76" strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}

export function Calendar({ size = 88 }) {
  return (
    <svg className="art" width={size} height={size} viewBox="0 0 88 88" aria-hidden="true">
      <rect className="s" x="10" y="14" width="68" height="62" rx="9" />
      <path className="a" d="M10 23a9 9 0 0 1 9-9h50a9 9 0 0 1 9 9v10H10z" />
      <rect className="w" x="24" y="6" width="5" height="14" rx="2.5" />
      <rect className="w" x="59" y="6" width="5" height="14" rx="2.5" />
      <circle className="a" cx="27" cy="48" r="4" />
      <circle className="a" cx="44" cy="48" r="4" />
      <circle className="b" cx="61" cy="48" r="4" />
      <circle className="a" cx="27" cy="63" r="4" />
      <circle className="a" cx="44" cy="63" r="4" />
    </svg>
  )
}

export function Checklist({ size = 88 }) {
  return (
    <svg className="art" width={size} height={size} viewBox="0 0 88 88" aria-hidden="true">
      <rect className="s" x="16" y="12" width="56" height="68" rx="8" />
      <rect className="a" x="32" y="6" width="24" height="14" rx="5" />
      <path className="ck" d="M26 36l4 4 8-9" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      <rect className="ln2" x="44" y="34" width="20" height="4" rx="2" />
      <path className="ck" d="M26 54l4 4 8-9" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      <rect className="ln2" x="44" y="52" width="20" height="4" rx="2" />
      <circle className="b" cx="30" cy="70" r="4" />
      <rect className="ln2" x="44" y="68" width="14" height="4" rx="2" />
    </svg>
  )
}
