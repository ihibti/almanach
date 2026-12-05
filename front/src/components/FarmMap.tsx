import { useMemo, type ReactElement } from 'react'
import { SECTORS, type Sector } from '../data/farm'
import { fr } from '../lib/forecast'
import type { MapView } from '../lib/view'
import { Sprite } from './Sprite'

// Plan schématique en basse résolution (200×120 px logiques). Le corps de ferme est à gauche ;
// à droite, chaque parcelle occupe une surface proportionnelle à la sienne, regroupée par secteur.
// La mise en page est calculée : elle suit le nombre de parcelles et de secteurs, quel qu'il soit.
const W = 200
const H = 120
const FIELDS = { x: 79, y: 2, w: 119, h: 116 }

interface Rect {
  x: number
  y: number
  w: number
  h: number
}

/** Treemap « squarified » : découpe `rect` en rectangles d'aire proportionnelle, aussi carrés que possible. */
function treemap<T>(items: { item: T; value: number }[], rect: Rect): { item: T; rect: Rect }[] {
  const total = items.reduce((s, i) => s + i.value, 0)
  if (total <= 0 || items.length === 0) return []
  const scale = (rect.w * rect.h) / total
  const queue = [...items].sort((a, b) => b.value - a.value).map((i) => ({ item: i.item, area: i.value * scale }))
  const out: { item: T; rect: Rect }[] = []
  let { x, y, w, h } = rect

  const worst = (row: number[], side: number) => {
    const sum = row.reduce((s, v) => s + v, 0)
    return Math.max((side * side * Math.max(...row)) / (sum * sum), (sum * sum) / (side * side * Math.min(...row)))
  }

  while (queue.length) {
    const side = Math.min(w, h)
    const row = [queue.shift()!]
    while (queue.length && worst([...row.map((r) => r.area), queue[0].area], side) <= worst(row.map((r) => r.area), side)) {
      row.push(queue.shift()!)
    }
    const sum = row.reduce((s, r) => s + r.area, 0)
    const thick = sum / side
    let offset = 0
    for (const r of row) {
      const len = r.area / thick
      out.push({ item: r.item, rect: w >= h ? { x, y: y + offset, w: thick, h: len } : { x: x + offset, y, w: len, h: thick } })
      offset += len
    }
    if (w >= h) {
      x += thick
      w -= thick
    } else {
      y += thick
      h -= thick
    }
  }
  return out
}

/** Aligne un rectangle sur la grille de pixels et laisse une marge de `gap` autour. */
function snap(r: Rect, gap: number): Rect {
  const x0 = Math.round(r.x) + gap
  const y0 = Math.round(r.y) + gap
  const x1 = Math.round(r.x + r.w) - gap
  const y1 = Math.round(r.y + r.h) - gap
  return { x: x0, y: y0, w: Math.max(2, x1 - x0), h: Math.max(2, y1 - y0) }
}

function layout(sectors: Sector[]) {
  return treemap(sectors.map((s) => ({ item: s, value: s.area })), FIELDS).map(({ item: sector, rect }) => {
    const box = snap(rect, 1)
    const plots = treemap(sector.plots.map((p) => ({ item: p, value: p.area })), { x: box.x + 1, y: box.y + 1, w: box.w - 2, h: box.h - 2 }).map(
      ({ item, rect: r }) => ({ plot: item, rect: snap(r, r.w > 6 && r.h > 6 ? 1 : 0) }),
    )
    return { sector, box, plots }
  })
}

const TRACTOR = ['..kkkk....', '..kllk....', '..kllkrrr.', 'rrrrrrrrrr', 'rrRRrrrrrr', 'kkkk...kk.', 'kNNk...kk.', 'kkkk......']
const REEL = ['.kkkk.', 'krrrrk', 'krkkrk', 'krkkrk', 'krrrrk', '.kkkk.', 'k....k']
const COLORS: Record<string, string> = { k: '#33241A', l: '#8CCBF0', N: '#5E3B20', r: '#D2402D', R: '#9E2A1C' }
const OAKS: [number, number][] = [[45, 43], [56, 39], [61, 49], [10, 72], [24, 70], [38, 74], [54, 71], [16, 88], [32, 90], [48, 87], [60, 96], [8, 104], [24, 108], [42, 104], [56, 111]]

function Pixels({ rows, x, y }: { rows: string[]; x: number; y: number }) {
  const out: ReactElement[] = []
  rows.forEach((row, ry) =>
    [...row].forEach((ch, rx) => {
      if (ch !== '.') out.push(<rect key={`${rx}-${ry}`} x={x + rx} y={y + ry} width={1} height={1} fill={COLORS[ch]} />)
    }),
  )
  return <>{out}</>
}

function Oak({ cx, cy }: { cx: number; cy: number }) {
  const out: ReactElement[] = []
  for (let y = -5; y <= 5; y++)
    for (let x = -5; x <= 5; x++) {
      const d = x * x + y * y
      if (d > 27) continue
      const fill = d > 18 ? '#2F6B25' : x + y < -3 ? '#5FA845' : '#3E8530'
      out.push(<rect key={`${x},${y}`} x={cx + x} y={cy + y} width={1} height={1} fill={fill} />)
    }
  return (
    <g>
      <rect x={cx - 3} y={cy + 4} width={8} height={3} fill="#000" opacity={0.15} />
      {out}
    </g>
  )
}

/** Arrosage d'une parcelle : sol assombri, gouttes, et l'enrouleur si la parcelle est assez grande. */
function Watering({ r, f }: { r: Rect; f: number }) {
  const n = Math.max(4, Math.min(26, Math.round((r.w * r.h) / 40)))
  const cy = r.y + Math.floor(r.h / 2)
  const big = r.w >= 18 && r.h >= 9
  const gx = big ? r.x + r.w - 3 - Math.round((f * 0.5) % (r.w - 12)) : 0
  return (
    <g>
      <rect x={r.x} y={r.y} width={r.w} height={r.h} fill="#1F5F3A" opacity={0.28} />
      {big && (
        <>
          <rect x={r.x + 6} y={cy} width={Math.max(0, gx - r.x - 6)} height={1} fill="#4A4A4A" />
          <Pixels rows={REEL} x={r.x + 1} y={cy - 3} />
          <rect x={gx - 1} y={cy - 1} width={3} height={3} fill="#5E6B78" />
        </>
      )}
      {Array.from({ length: n }, (_, i) => (
        <rect key={i} x={r.x + ((i * 37 + f * 3) % r.w)} y={r.y + ((i * 53 + f * 2) % r.h)} width={1} height={1} fill="#E3F4FF" />
      ))}
    </g>
  )
}

interface Props {
  frame: number
  view: MapView
  selected: string
  onSelect: (sectorId: string) => void
  reduced: boolean
}

export function FarmMap({ frame, view, selected, onSelect, reduced }: Props) {
  const f = reduced ? 0 : frame
  const sectors = useMemo(() => layout(SECTORS), [])
  const tractorX = Math.round(((f * 1.2) % 96) - 14)
  const fill = (sectorId: string) => {
    const w = view.sectors[sectorId].water
    return w === 'dry' ? 'url(#cornDry)' : w === 'near' ? 'url(#cornNear)' : 'url(#corn)'
  }

  return (
    <div className="farm">
      <svg viewBox={`0 0 ${W} ${H}`} className="farm-svg" shapeRendering="crispEdges" role="img" aria-label={`Plan schématique : ${SECTORS.length} secteurs, ${SECTORS.reduce((s, x) => s + x.plots.length, 0)} parcelles`}>
        <defs>
          <pattern id="grass" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#8DC653" />
            <rect x="0" y="0" width="1" height="1" fill="#7FBA47" />
            <rect x="2" y="2" width="1" height="1" fill="#7FBA47" />
            <rect x="3" y="0" width="1" height="1" fill="#9CD263" />
          </pattern>
          <pattern id="corn" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#4C9A30" />
            <rect x="0" y="0" width="1" height="1" fill="#6DBB45" />
            <rect x="2" y="1" width="1" height="1" fill="#3B7D25" />
            <rect x="1" y="3" width="1" height="1" fill="#E9C74A" />
            <rect x="3" y="2" width="1" height="1" fill="#6DBB45" />
          </pattern>
          <pattern id="cornNear" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#79A93A" />
            <rect x="0" y="0" width="1" height="1" fill="#97C055" />
            <rect x="2" y="1" width="1" height="1" fill="#64912F" />
            <rect x="1" y="3" width="1" height="1" fill="#E9C74A" />
            <rect x="3" y="2" width="1" height="1" fill="#97C055" />
          </pattern>
          <pattern id="cornDry" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#A3A845" />
            <rect x="0" y="0" width="1" height="1" fill="#C2BC5A" />
            <rect x="2" y="1" width="1" height="1" fill="#8C8E35" />
            <rect x="1" y="3" width="1" height="1" fill="#D8B848" />
            <rect x="3" y="2" width="1" height="1" fill="#B9B452" />
          </pattern>
          <pattern id="dirt" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#CDA86E" />
            <rect x="1" y="1" width="1" height="1" fill="#B8925A" />
            <rect x="3" y="3" width="1" height="1" fill="#DDBB85" />
          </pattern>
        </defs>

        <rect width={W} height={H} fill="url(#grass)" />
        <rect x={2} y={27} width={66} height={9} fill="url(#dirt)" />

        {/* Maison */}
        <rect x={18} y={2} width={3} height={5} fill="#8A5A33" />
        <rect x={6} y={5} width={18} height={10} fill="#C2452D" />
        {[6, 11, 13].map((y) => (
          <rect key={y} x={6} y={y} width={18} height={1} fill="#D45B3F" />
        ))}
        <rect x={6} y={9} width={18} height={1} fill="#9E2A1C" />
        <rect x={6} y={14} width={18} height={1} fill="#7E2216" />
        <rect x={7} y={15} width={16} height={11} fill="#F3E2C0" />
        <rect x={13} y={19} width={4} height={7} fill="#8A5A33" />
        <rect x={9} y={17} width={3} height={3} fill="#8CCBF0" />
        <rect x={18} y={17} width={3} height={3} fill="#8CCBF0" />

        {/* Grange */}
        <rect x={26} y={3} width={25} height={10} fill="#9E2A1C" />
        <rect x={26} y={7} width={25} height={1} fill="#B8321F" />
        <rect x={26} y={12} width={25} height={1} fill="#6E1C12" />
        <rect x={27} y={13} width={23} height={13} fill="#C2452D" />
        <rect x={33} y={16} width={11} height={10} fill="#F3E2C0" />
        <rect x={34} y={17} width={9} height={9} fill="#8A2A1A" />
        {Array.from({ length: 9 }, (_, i) => (
          <g key={i}>
            <rect x={34 + i} y={17 + i} width={1} height={1} fill="#F3E2C0" />
            <rect x={42 - i} y={17 + i} width={1} height={1} fill="#F3E2C0" />
          </g>
        ))}

        {/* Silo à grain */}
        <rect x={55} y={3} width={4} height={1} fill="#C9D1D8" />
        <rect x={54} y={4} width={6} height={2} fill="#C9D1D8" />
        <rect x={53} y={6} width={8} height={20} fill="#A7B0B8" />
        <rect x={54} y={6} width={1} height={20} fill="#C9D1D8" />
        {[11, 17, 23].map((y) => (
          <rect key={y} x={53} y={y} width={8} height={1} fill="#8A949D" />
        ))}

        {/* Bassin d'irrigation */}
        <rect x={3} y={38} width={34} height={16} fill="#B8925A" />
        <rect x={4} y={39} width={32} height={14} fill="#3F8FCF" />
        {Array.from({ length: 6 }, (_, i) => (
          <rect key={i} x={6 + ((i * 7 + Math.floor(f / 3)) % 26)} y={41 + (i % 3) * 4} width={3} height={1} fill="#A6D8F5" />
        ))}

        {OAKS.map(([x, y]) => (
          <Oak key={`${x}-${y}`} cx={x} cy={y} />
        ))}

        {/* Chemins */}
        <rect x={0} y={56} width={76} height={6} fill="#D9B47A" />
        <rect x={0} y={56} width={70} height={1} fill="#BF9558" />
        <rect x={0} y={61} width={70} height={1} fill="#BF9558" />
        <rect x={70} y={0} width={6} height={H} fill="#D9B47A" />
        <rect x={70} y={0} width={1} height={56} fill="#BF9558" />
        <rect x={70} y={62} width={1} height={H - 62} fill="#BF9558" />
        <rect x={75} y={0} width={1} height={H} fill="#BF9558" />
        {Array.from({ length: 30 }, (_, i) => (
          <rect key={i} x={72} y={i * 4 + 1} width={1} height={2} fill="#C9A066" />
        ))}
        <rect x={FIELDS.x - 1} y={FIELDS.y - 1} width={FIELDS.w + 2} height={FIELDS.h + 2} fill="#D9B47A" />
        <Pixels rows={TRACTOR} x={Math.min(62, tractorX)} y={53} />

        {/* Secteurs et parcelles */}
        {sectors.map(({ sector, box, plots }) => (
          <g key={sector.id}>
            <rect x={box.x} y={box.y} width={box.w} height={box.h} fill="#3A6B22" />
            {plots.map(({ plot, rect: r }) => {
              const state = view.plots[plot.id]
              return (
                <g key={plot.id} className="farm-hit" onClick={() => onSelect(sector.id)}>
                  <title>
                    {`Parcelle ${plot.id.replace(/^\d{4}-/, '')}, ${fr(plot.area, 2)} ha, ${sector.name.toLowerCase()}${state.watering ? ', arrosage ce jour' : state.watered ? ', arrosée' : ''}`}
                  </title>
                  <rect x={r.x} y={r.y} width={r.w} height={r.h} fill={state.watered ? 'url(#corn)' : fill(sector.id)} />
                  {state.watering && <Watering r={r} f={f} />}
                  {plot.id === view.hinge && (
                    <rect x={r.x + 0.5} y={r.y + 0.5} width={r.w - 1} height={r.h - 1} fill="none" stroke="#12161B" strokeWidth={1} strokeDasharray="2 1" />
                  )}
                </g>
              )
            })}
            {sector.id === selected && (
              <rect x={box.x - 0.5} y={box.y - 0.5} width={box.w + 1} height={box.h + 1} fill="none" stroke="#FFFFFF" strokeWidth={1} />
            )}
          </g>
        ))}
      </svg>

      {sectors.map(({ sector, box }) => {
        const sign = view.sectors[sector.id].sign
        const small = box.w < 58 || box.h < 22
        return (
          <button
            key={sector.id}
            type="button"
            className={`sign level-${sign.level} ${selected === sector.id ? 'is-selected' : ''} ${small ? 'is-small' : ''}`}
            style={{ left: `${((box.x + 2) / W) * 100}%`, top: `${((box.y + 2) / H) * 100}%` }}
            onClick={() => onSelect(sector.id)}
            aria-pressed={selected === sector.id}
            title={`${sector.name}, ${sector.plots.length} parcelle${sector.plots.length > 1 ? 's' : ''}, ${fr(sector.area, 1)} ha : ${sign.text.toLowerCase()}`}
          >
            <Sprite name="corn" size={18} />
            <span className="sign-text">
              <span className="sign-name">{sector.name.replace('Secteur ', '')}</span>
              <span className="sign-level">{sign.text}</span>
            </span>
          </button>
        )
      })}
    </div>
  )
}
