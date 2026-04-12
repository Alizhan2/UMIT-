import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  FlaskConical,
  TrendingUp,
} from 'lucide-react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { format, parseISO } from 'date-fns'
import { ru } from 'date-fns/locale'
import { diagnosticApi } from '../api/client'
import type { DiagnosticListItem } from '../types'
import { StatCard } from '../components/StatCard'
import { RiskBadge } from '../components/RiskBadge'

// Mock trend data for the chart (replace with real API endpoint later)
const generateTrendData = () =>
  Array.from({ length: 14 }, (_, i) => ({
    day: format(new Date(Date.now() - (13 - i) * 86400000), 'd MMM', { locale: ru }),
    analyses: Math.floor(Math.random() * 12) + 1,
    highRisk: Math.floor(Math.random() * 3),
  }))

export const Dashboard: React.FC = () => {
  const navigate = useNavigate()
  const [history, setHistory] = useState<DiagnosticListItem[]>([])
  const [loading, setLoading] = useState(true)
  const trendData = generateTrendData()

  useEffect(() => {
    diagnosticApi
      .getHistory(1, 10)
      .then((h) => setHistory(h.items))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const total = history.length
  const highRisk = history.filter((d) => d.risk_level === 'HIGH').length
  const lowRisk = history.filter((d) => d.risk_level === 'LOW').length
  const avgConf = history.length
    ? Math.round((history.reduce((s, d) => s + d.confidence_score, 0) / history.length) * 100)
    : 0

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">Дашборд</h2>
          <p className="text-surface-600 text-sm mt-0.5">
            {format(new Date(), "EEEE, d MMMM yyyy", { locale: ru })}
          </p>
        </div>
        <button
          onClick={() => navigate('/analyze')}
          className="flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors shadow-glow-blue"
        >
          <FlaskConical size={15} />
          Новый анализ
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Всего анализов" value={total} icon={ClipboardList} accent="blue" />
        <StatCard label="Высокий риск" value={highRisk} icon={AlertTriangle} accent="red"
          trend={total ? { value: -5, label: 'vs пр. неделя' } : undefined} />
        <StatCard label="Норма" value={lowRisk} icon={CheckCircle2} accent="green" />
        <StatCard label="Ср. уверенность" value={`${avgConf}%`} icon={TrendingUp} accent="amber" />
      </div>

      {/* Chart */}
      <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-white font-semibold text-sm">Активность за 14 дней</h3>
          <div className="flex items-center gap-4 text-xs text-surface-600">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-primary-500 inline-block" />
              Анализов
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-red-500 inline-block" />
              Высокий риск
            </span>
          </div>
        </div>
        <div className="h-48">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trendData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
              <defs>
                <linearGradient id="grad-blue" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="grad-red" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="day" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', color: '#f1f5f9' }}
              />
              <Area type="monotone" dataKey="analyses" stroke="#3b82f6" fill="url(#grad-blue)" strokeWidth={2} name="Анализов" />
              <Area type="monotone" dataKey="highRisk" stroke="#ef4444" fill="url(#grad-red)" strokeWidth={2} name="Высокий риск" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Attention required */}
      {history.filter((d) => d.risk_level === 'HIGH').length > 0 && (
        <div className="bg-red-500/10 border border-red-500/30 rounded-2xl p-4">
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle size={16} className="text-red-400" />
            <h3 className="text-red-400 text-sm font-semibold">
              Требует внимания — {history.filter((d) => d.risk_level === 'HIGH').length} анализ(а) с высоким риском
            </h3>
          </div>
          <div className="space-y-2">
            {history.filter((d) => d.risk_level === 'HIGH').slice(0, 3).map((item) => (
              <div
                key={item.diagnostic_id}
                onClick={() => navigate(`/results/${item.diagnostic_id}`)}
                className="flex items-center justify-between px-3 py-2.5 bg-red-500/10 hover:bg-red-500/20 rounded-xl cursor-pointer transition-colors"
              >
                <div className="flex items-center gap-2">
                  <Activity size={13} className="text-red-400" />
                  <span className="text-white text-sm font-mono">
                    Пациент {item.patient_id.slice(0, 8)}...
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-red-400 text-xs font-semibold">
                    {Math.round(item.leukemia_probability * 100)}% вероятность
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent */}
      <div className="bg-surface-800 border border-surface-700 rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-surface-700 flex items-center justify-between">
          <h3 className="text-white font-semibold text-sm">Последние анализы</h3>
          <button
            onClick={() => navigate('/history')}
            className="text-primary-400 hover:text-primary-300 text-xs font-medium transition-colors"
          >
            Все →
          </button>
        </div>
        {loading ? (
          <div className="flex items-center justify-center py-12">
            <Activity className="w-6 h-6 text-primary-400 animate-spin" />
          </div>
        ) : history.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <FlaskConical className="w-10 h-10 text-surface-600 mb-3" />
            <p className="text-surface-600 text-sm">Нет анализов</p>
            <button
              onClick={() => navigate('/analyze')}
              className="mt-3 text-primary-400 hover:text-primary-300 text-xs font-medium transition-colors"
            >
              Создать первый анализ →
            </button>
          </div>
        ) : (
          <div className="divide-y divide-surface-700">
            {history.map((item) => (
              <div
                key={item.diagnostic_id}
                onClick={() => navigate(`/results/${item.diagnostic_id}`)}
                className="flex items-center justify-between px-5 py-3.5 hover:bg-surface-700/50 cursor-pointer transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-surface-700 flex items-center justify-center">
                    <Activity size={14} className="text-primary-400" />
                  </div>
                  <div>
                    <p className="text-white text-sm font-medium">
                      Пациент {item.patient_id.slice(0, 8)}...
                    </p>
                    <p className="text-surface-600 text-xs">
                      {format(parseISO(item.created_at), "d MMM, HH:mm", { locale: ru })}
                      {' · '}
                      {item.model_type}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-surface-600 text-xs">
                    {Math.round(item.leukemia_probability * 100)}%
                  </span>
                  <RiskBadge risk={item.risk_level} size="sm" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
