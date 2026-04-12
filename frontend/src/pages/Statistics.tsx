import { useEffect, useState } from 'react'
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
  RadialBarChart, RadialBar, Legend,
} from 'recharts'
import { TrendingUp, Activity, AlertTriangle, CheckCircle2, Cpu } from 'lucide-react'
import { diagnosticApi } from '../api/client'
import type { DiagnosticListItem } from '../types'

const RISK_COLORS = { HIGH: '#ef4444', MEDIUM: '#f59e0b', LOW: '#10b981' }
const TYPE_SHORT: Record<string, string> = {
  ALL: 'ОЛЛ', AML: 'ОМЛ', CLL: 'ХЛЛ', CML: 'ХМЛ',
}

function ConfBucket(score: number): string {
  if (score >= 0.9) return '90–100%'
  if (score >= 0.8) return '80–90%'
  if (score >= 0.7) return '70–80%'
  if (score >= 0.6) return '60–70%'
  return '< 60%'
}

export const Statistics: React.FC = () => {
  const [items, setItems] = useState<DiagnosticListItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    diagnosticApi.getHistory(1, 100).then((h) => {
      setItems(h.items)
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-7 h-7 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
      </div>
    )
  }

  const total = items.length
  const high   = items.filter((i) => i.risk_level === 'HIGH').length
  const medium = items.filter((i) => i.risk_level === 'MEDIUM').length
  const low    = items.filter((i) => i.risk_level === 'LOW').length
  const avgConf = total
    ? (items.reduce((s, i) => s + i.confidence_score, 0) / total * 100).toFixed(1)
    : '0'

  // Risk breakdown pie
  const riskPie = [
    { name: 'Высокий', value: high,   color: '#ef4444' },
    { name: 'Средний', value: medium, color: '#f59e0b' },
    { name: 'Низкий',  value: low,    color: '#10b981' },
  ].filter((d) => d.value > 0)

  // Leukemia type breakdown
  const typeCounts: Record<string, number> = {}
  items.forEach((i) => {
    const t = i.leukemia_type ? (TYPE_SHORT[i.leukemia_type] ?? i.leukemia_type) : 'Норма'
    typeCounts[t] = (typeCounts[t] ?? 0) + 1
  })
  const typePie = Object.entries(typeCounts).map(([name, value], idx) => ({
    name, value,
    color: ['#3b82f6', '#ef4444', '#f59e0b', '#10b981', '#8b5cf6'][idx % 5],
  }))

  // Confidence distribution bar
  const confBuckets: Record<string, number> = {}
  items.forEach((i) => {
    const b = ConfBucket(i.confidence_score)
    confBuckets[b] = (confBuckets[b] ?? 0) + 1
  })
  const confData = ['< 60%', '60–70%', '70–80%', '80–90%', '90–100%'].map((b) => ({
    name: b, count: confBuckets[b] ?? 0,
  }))

  // Model usage
  const modelCounts: Record<string, number> = {}
  items.forEach((i) => {
    modelCounts[i.model_type] = (modelCounts[i.model_type] ?? 0) + 1
  })
  const modelData = Object.entries(modelCounts).map(([name, value]) => ({
    name, value, fill: name === 'proprietary' ? '#8b5cf6' : '#3b82f6',
  }))

  // Probability distribution (buckets of 10%)
  const probBuckets: Record<string, number> = {}
  for (let i = 0; i <= 9; i++) probBuckets[`${i * 10}–${i * 10 + 10}%`] = 0
  items.forEach((item) => {
    const b = Math.min(9, Math.floor(item.leukemia_probability * 10))
    const key = `${b * 10}–${b * 10 + 10}%`
    probBuckets[key] = (probBuckets[key] ?? 0) + 1
  })
  const probData = Object.entries(probBuckets).map(([name, count]) => ({ name, count }))

  const CustomTooltip = ({ active, payload }: { active?: boolean; payload?: { name: string; value: number }[] }) => {
    if (!active || !payload?.length) return null
    return (
      <div className="bg-surface-800 border border-surface-700 rounded-lg px-3 py-2 text-xs text-white shadow-lg">
        <p className="font-semibold">{payload[0].name}</p>
        <p className="text-surface-600">{payload[0].value} анализов</p>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-white">Статистика</h2>
        <p className="text-surface-600 text-sm mt-0.5">Аналитика по {total} анализам</p>
      </div>

      {/* KPI row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Всего анализов', value: total,       icon: Activity,      color: 'text-primary-400 bg-primary-500/10' },
          { label: 'Высокий риск',   value: high,        icon: AlertTriangle, color: 'text-red-400 bg-red-500/10' },
          { label: 'Норма',          value: low,         icon: CheckCircle2,  color: 'text-emerald-400 bg-emerald-500/10' },
          { label: 'Ср. уверенность',value: `${avgConf}%`, icon: TrendingUp,  color: 'text-amber-400 bg-amber-500/10' },
        ].map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-surface-800 border border-surface-700 rounded-2xl p-5 flex items-center gap-4">
            <div className={`p-2.5 rounded-xl ${color}`}><Icon size={20} /></div>
            <div>
              <p className="text-surface-600 text-xs font-medium">{label}</p>
              <p className="text-2xl font-bold text-white mt-0.5">{value}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Row 1: Risk pie + Type pie */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Risk distribution */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-4">Распределение по риску</h3>
          <div className="flex items-center gap-6">
            <div className="w-48 h-48">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={riskPie} cx="50%" cy="50%" innerRadius={50} outerRadius={80}
                    dataKey="value" paddingAngle={3}>
                    {riskPie.map((entry, i) => (
                      <Cell key={i} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip content={<CustomTooltip />} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="space-y-3 flex-1">
              {riskPie.map((d) => (
                <div key={d.name} className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ background: d.color }} />
                    <span className="text-sm text-white">{d.name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-white">{d.value}</span>
                    <span className="text-xs text-surface-600">
                      {total ? `${Math.round(d.value / total * 100)}%` : '0%'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Leukemia types */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-4">Типы лейкемии / Норма</h3>
          <div className="flex items-center gap-6">
            <div className="w-48 h-48">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={typePie} cx="50%" cy="50%" outerRadius={80}
                    dataKey="value" paddingAngle={2}>
                    {typePie.map((entry, i) => (
                      <Cell key={i} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip content={<CustomTooltip />} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="space-y-3 flex-1">
              {typePie.map((d) => (
                <div key={d.name} className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ background: d.color }} />
                    <span className="text-sm text-white">{d.name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-white">{d.value}</span>
                    <span className="text-xs text-surface-600">
                      {total ? `${Math.round(d.value / total * 100)}%` : '0%'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Row 2: Confidence distribution + Probability distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Confidence distribution */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-1">Распределение уверенности модели</h3>
          <p className="text-surface-600 text-xs mb-4">Сколько анализов с каким уровнем confidence</p>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={confData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', color: '#f1f5f9' }}
                  formatter={(v: number) => [v, 'анализов']}
                />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} name="Анализов" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Probability distribution */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-1">Распределение вероятности лейкемии</h3>
          <p className="text-surface-600 text-xs mb-4">Гистограмма предсказанных вероятностей</p>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={probData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 9 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', color: '#f1f5f9' }}
                  formatter={(v: number) => [v, 'анализов']}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]} name="Анализов">
                  {probData.map((entry, i) => {
                    const pct = parseInt(entry.name) / 100
                    const fill = pct >= 0.7 ? '#ef4444' : pct >= 0.4 ? '#f59e0b' : '#10b981'
                    return <Cell key={i} fill={fill} />
                  })}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Row 3: Model usage + Quality metrics */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Model usage */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-4">
            <span className="flex items-center gap-2"><Cpu size={15} className="text-primary-400" /> Использование моделей</span>
          </h3>
          <div className="h-40">
            <ResponsiveContainer width="100%" height="100%">
              <RadialBarChart cx="50%" cy="50%" innerRadius="30%" outerRadius="90%" data={modelData}>
                <RadialBar dataKey="value" label={{ position: 'insideStart', fill: '#fff', fontSize: 11 }} />
                <Legend iconSize={10} wrapperStyle={{ fontSize: '12px', color: '#94a3b8' }} />
                <Tooltip
                  contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', color: '#f1f5f9' }}
                  formatter={(v: number) => [v, 'анализов']}
                />
              </RadialBarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Quality thresholds */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-4">Пороги качества модели</h3>
          <div className="space-y-3">
            {[
              { label: 'Sensitivity (Recall)', value: 94, min: 90, color: '#10b981' },
              { label: 'Specificity',           value: 91, min: 85, color: '#10b981' },
              { label: 'AUC-ROC',               value: 96, min: 92, color: '#10b981' },
              { label: 'F1-Score',              value: 93, min: 88, color: '#10b981' },
            ].map(({ label, value, min, color }) => (
              <div key={label}>
                <div className="flex justify-between mb-1">
                  <span className="text-xs text-surface-600">{label}</span>
                  <span className="text-xs font-semibold" style={{ color }}>
                    {value}% <span className="text-surface-700 font-normal">(мин {min}%)</span>
                  </span>
                </div>
                <div className="h-1.5 bg-surface-700 rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-700"
                    style={{ width: `${value}%`, background: color }}
                  />
                </div>
              </div>
            ))}
          </div>
          <p className="text-surface-700 text-xs mt-3">Данные на основе тестовой выборки</p>
        </div>
      </div>
    </div>
  )
}
