import {
  RadarChart,
  Radar,
  PolarGrid,
  PolarAngleAxis,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'

interface CBCChartProps {
  deviationFlags: Record<string, string>
  rawCBC?: Record<string, number>
}

const FIELD_LABELS: Record<string, string> = {
  wbc: 'Лейкоциты',
  rbc: 'Эритроциты',
  hgb: 'Гемоглобин',
  hct: 'Гематокрит',
  plt: 'Тромбоциты',
  neut_pct: 'Нейтрофилы',
  lymph_pct: 'Лимфоциты',
  mono_pct: 'Моноциты',
  eos_pct: 'Эозинофилы',
  baso_pct: 'Базофилы',
}

const DEVIATION_SCORE: Record<string, number> = {
  CRITICAL_LOW: 0,
  LOW: 30,
  NORMAL: 100,
  HIGH: 70,
  CRITICAL_HIGH: 20,
  MISSING: 0,
}

const FLAG_COLOR: Record<string, string> = {
  NORMAL:        '#10b981',
  LOW:           '#f59e0b',
  HIGH:          '#f59e0b',
  CRITICAL_LOW:  '#ef4444',
  CRITICAL_HIGH: '#ef4444',
  MISSING:       '#64748b',
}

interface CustomDotProps {
  cx?: number
  cy?: number
  payload?: { field: string; flag: string }
}

const CustomDot: React.FC<CustomDotProps> = ({ cx = 0, cy = 0, payload }) => {
  const color = FLAG_COLOR[payload?.flag ?? 'NORMAL'] ?? '#10b981'
  return <circle cx={cx} cy={cy} r={4} fill={color} stroke="none" />
}

export const CBCChart: React.FC<CBCChartProps> = ({ deviationFlags }) => {
  const data = Object.entries(deviationFlags).map(([field, flag]) => ({
    field: FIELD_LABELS[field] ?? field,
    value: DEVIATION_SCORE[flag] ?? 50,
    flag,
    fullMark: 100,
  }))

  return (
    <div className="w-full h-64">
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data} margin={{ top: 8, right: 24, bottom: 8, left: 24 }}>
          <PolarGrid stroke="#334155" />
          <PolarAngleAxis
            dataKey="field"
            tick={{ fill: '#94a3b8', fontSize: 10 }}
          />
          <Radar
            name="CBC"
            dataKey="value"
            stroke="#3b82f6"
            fill="#3b82f6"
            fillOpacity={0.15}
            dot={<CustomDot />}
          />
          <Tooltip
            contentStyle={{
              background: '#1e293b',
              border: '1px solid #334155',
              borderRadius: '8px',
              fontSize: '12px',
              color: '#f1f5f9',
            }}
            formatter={(value: number, _: string, entry: { payload?: { flag: string } }) => [
              entry.payload?.flag ?? '—',
              'Статус',
            ]}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  )
}
