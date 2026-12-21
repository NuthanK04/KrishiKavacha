import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { kgPrice, shortDate } from '@/utils/format'

const LEAF = '#216B42'
const TURMERIC = '#EAB308'
const RULE = '#D6DFD8'
const MUTED = '#4B5A50'

export function PriceLineChart({
  points,
  lang,
  label,
}: {
  points: {
    price_date: string
    modal_price_per_kg: number
    minimum_price_per_kg?: number | null
    maximum_price_per_kg?: number | null
  }[]
  lang: string
  label: string
}) {
  return (
    <figure>
      <figcaption className="sr-only">{label}</figcaption>
      <div className="h-72 w-full sm:h-80">
        <ResponsiveContainer>
          <LineChart data={points} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
            <CartesianGrid stroke={RULE} vertical={false} />
            <XAxis
              dataKey="price_date"
              tickFormatter={(d: string) => shortDate(d, lang).replace(/,? \d{4}$/, '')}
              tick={{ fill: MUTED, fontSize: 13 }}
              minTickGap={24}
              tickLine={false}
              axisLine={{ stroke: RULE }}
            />
            <YAxis
              tickFormatter={(v: number) => `₹${Number.isInteger(v) ? v : v.toFixed(1)}`}
              tick={{ fill: MUTED, fontSize: 13 }}
              width={56}
              tickLine={false}
              axisLine={false}
              domain={['auto', 'auto']}
            />
            <Tooltip
              formatter={(v) => [`₹${kgPrice(Number(v))}/kg`]}
              labelFormatter={(d) => shortDate(String(d), lang)}
              contentStyle={{ borderRadius: 6, borderColor: RULE }}
            />
            <Line
              type="linear"
              dataKey="modal_price_per_kg"
              stroke={LEAF}
              strokeWidth={2.5}
              dot={points.length < 40 ? { r: 3, fill: LEAF } : false}
              activeDot={{ r: 5, fill: TURMERIC, stroke: LEAF }}
              connectNulls={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  )
}

export function MarketBarChart({
  rows,
  label,
}: {
  rows: { market: string; price: number; demo: boolean }[]
  label: string
}) {
  const max = Math.max(...rows.map((r) => r.price))
  return (
    <figure>
      <figcaption className="mb-2 text-sm text-ink-muted">{label}</figcaption>
      <div style={{ height: Math.max(180, rows.length * 44) }}>
        <ResponsiveContainer>
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ top: 0, right: 48, bottom: 0, left: 0 }}
          >
            <XAxis type="number" hide domain={[0, 'dataMax']} />
            <YAxis
              type="category"
              dataKey="market"
              width={150}
              tick={{ fill: '#17231B', fontSize: 14 }}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              formatter={(v) => [`₹${kgPrice(Number(v))}/kg`]}
              cursor={{ fill: '#DCFCE7' }}
            />
            <Bar
              dataKey="price"
              radius={[0, 3, 3, 0]}
              barSize={24}
              isAnimationActive={false}
              label={{
                position: 'right',
                formatter: (v: unknown) => `₹${kgPrice(Number(v))}`,
                fill: '#17231B',
                fontSize: 14,
                fontWeight: 700,
              }}
            >
              {rows.map((r) => (
                <Cell key={r.market} fill={r.price === max ? TURMERIC : LEAF} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </figure>
  )
}
