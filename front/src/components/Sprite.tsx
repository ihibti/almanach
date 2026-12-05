import type { ReactElement } from 'react'
export type Weather = 'sun' | 'partly' | 'rain'

// Petites illustrations pixel, dessinées caractère par caractère.
// Chaque lettre correspond à une couleur de la palette ci-dessous.
export const PALETTE: Record<string, string> = {
  y: '#F7C531',
  o: '#E58A1F',
  w: '#FFFFFF',
  c: '#E4ECF2',
  s: '#A9B9C7',
  b: '#2F7FC1',
  l: '#8CCBF0',
  g: '#3C8D2F',
  G: '#276B22',
  L: '#7DC24B',
  n: '#8A5A33',
  N: '#5E3B20',
  k: '#33241A',
  t: '#E9B730',
  T: '#C48F1E',
}

type Rows = readonly string[]

export const SPRITES = {
  sun: [
    '.....y.....',
    '.y...y...y.',
    '..y.....y..',
    '....ooo....',
    '...oyyyo...',
    'yy.oyyyo.yy',
    '...oyyyo...',
    '....ooo....',
    '..y.....y..',
    '.y...y...y.',
    '.....y.....',
  ],
  cloud: ['....ccc......', '...ccccc.cc..', '.cccccccccccc', 'ccccccccccccc', 'ccccccccccccc', '.sssssssssss.'],
  drop: ['...b...', '...b...', '..bbb..', '.bbbbb.', 'bblbbbb', 'bblbbbb', '.bbbbb.', '..bbb..'],
  corn: [
    '......t.....',
    '.....ttt....',
    '.....tTt....',
    '.....ttt....',
    '.....tTt....',
    '...g.ttt.g..',
    '....gtTtg...',
    '.....ggg....',
    '..G...g...G.',
    '...G..g..G..',
    '....GGgGG...',
    '......g.....',
  ],
} satisfies Record<string, Rows>

export type SpriteName = keyof typeof SPRITES

/** Rectangles regroupés par segments horizontaux de même couleur. */
export function SpriteRects({ rows, x = 0, y = 0 }: { rows: Rows; x?: number; y?: number }) {
  const out: ReactElement[] = []
  rows.forEach((row, ry) => {
    let i = 0
    while (i < row.length) {
      const ch = row[i]
      if (ch === '.') {
        i++
        continue
      }
      let w = 1
      while (row[i + w] === ch) w++
      out.push(<rect key={`${ry}-${i}`} x={x + i} y={y + ry} width={w} height={1} fill={PALETTE[ch]} />)
      i += w
    }
  })
  return <>{out}</>
}

export function Sprite({ name, size = 24, className }: { name: SpriteName; size?: number; className?: string }) {
  const rows = SPRITES[name]
  const w = Math.max(...rows.map((r) => r.length))
  const h = rows.length
  const scale = size / Math.max(w, h)
  return (
    <svg
      width={Math.round(w * scale)}
      height={Math.round(h * scale)}
      viewBox={`0 0 ${w} ${h}`}
      shapeRendering="crispEdges"
      className={className}
      aria-hidden="true"
    >
      <SpriteRects rows={rows} />
    </svg>
  )
}

const DROPS: [number, number][] = [
  [3, 10], [7, 11], [11, 10], [5, 13], [9, 14], [13, 13],
]

/** Icône météo composée sur une grille de 16×16. */
export function WeatherIcon({ kind, size = 48, title }: { kind: Weather; size?: number; title?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      shapeRendering="crispEdges"
      role={title ? 'img' : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      {kind === 'sun' && <SpriteRects rows={SPRITES.sun} x={2} y={2} />}
      {kind === 'partly' && (
        <>
          <SpriteRects rows={SPRITES.sun} x={0} y={0} />
          <SpriteRects rows={SPRITES.cloud} x={3} y={9} />
        </>
      )}
      {kind === 'rain' && (
        <>
          <SpriteRects rows={SPRITES.cloud} x={1} y={2} />
          {DROPS.map(([x, y]) => (
            <rect key={`${x}-${y}`} x={x} y={y} width={1} height={2} fill={PALETTE.b} />
          ))}
        </>
      )}
    </svg>
  )
}

// Icônes d'interface : trait régulier de 2 px sur une grille de 16.
const UI = {
  left: 'M10 3 5 8l5 5',
  right: 'M6 3l5 5-5 5',
  check: 'M3 8.5 6.5 12 13 4.5',
  cross: 'M4 4l8 8M12 4l-8 8',
  warn: 'M8 3v6M8 12.2v.3',
  chat: 'M2.5 3.5h11v7.5H7L4 13.5V11H2.5z',
  attach: 'M8 3v7M5 6l3-3 3 3M3 10.5V13h10v-2.5',
  external: 'M9 3h4v4M13 3 7.5 8.5M11 9.5V13H3V5h3.5',
  expand: 'M3 6V3h3M13 10v3h-3M3 3l4 4M13 13l-4-4',
  collapse: 'M3 3l4 4M4 7h3V4M13 13 9 9M12 9H9v3',
  copy: 'M5.5 5.5V3h7.5v7.5h-2.5M3 5.5h7.5V13H3z',
  plus: 'M8 3v10M3 8h10',
  send: 'M3 8h9M8.5 4 12.5 8l-4 4',
  sun: 'M8 5.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6zM8 1.5v1.2M8 13.3v1.2M1.5 8h1.2M13.3 8h1.2M3.4 3.4l.9.9M11.7 11.7l.9.9M3.4 12.6l.9-.9M11.7 4.3l.9-.9',
  moon: 'M13 9.6A5.6 5.6 0 0 1 6.4 3a5.6 5.6 0 1 0 6.6 6.6z',
} as const

export function UiIcon({ name, size = 14 }: { name: keyof typeof UI; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      style={{ flex: 'none' }}
    >
      <path d={UI[name]} />
    </svg>
  )
}
