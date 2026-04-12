import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, TrendingDown, TrendingUp, Minus } from 'lucide-react'
import {
  RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer, Tooltip, Legend,
} from 'recharts'
import clsx from 'clsx'
import { diagnosticApi } from '../api/client'
import type { DiagnosticListItem, DiagnosticResponse } from '../types'
import { RiskBadge } from '../components/RiskBadge'

const FIELD_LABELS: Record<string, string> = {
  wbc: 'Лейкоциты', rbc: 'Эритроциты', hgb: 'Гемоглобин', hct: 'Гематокрит',
  plt: 'Тромбоциты', neut_pct: 'Нейтрофилы', lymph_pct: 'Лимфоциты',
  mono_pct: 'Моноциты', eos_pct: 'Эозинофилы', baso_pct: 'Базофилы',
}

const DEVIATION_SCORE: Record<string, number> = {
  CRITICAL_LOW: 0, LOW: 25, NORMAL: 100, HIGH: 70, CRITICAL_HIGH: 20, MISSING: 0,
}

type SelectionStep = 'first' | 'second' | 'result'

export const Compare: React.FC = () => {
  const navigate = useNavigate()
  const [step, setStep] = useState<SelectionStep>('first')
  const [history, setHistory] = useState<DiagnosticListItem[]>([])
  const [firstId, setFirstId] = useState<string | null>(null)
  const [secondId, setSecondId] = useState<string | null>(null)
  const [first, setFirst] = useState<DiagnosticResponse | null>(null)
  const [second, setSecond] = useState<DiagnosticResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [comparing, setComparing] = useState(false)

  useEffect(() => {
    diagnosticApi.getHistory(1, 50).then((h) => {
      setHistory(h.items)
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  const handleSelect = (id: string) => {
    if (step === 'first') {
      setFirstId(id)
      setStep('second')
    } else if (step === 'second' && id !== firstId) {
      setSecondId(id)
      runCompare(firstId!, id)
    }
  }

  const runCompare = async (id1: string, id2: string) => {
    setComparing(true)
    const [r1, r2] = await Promise.all([
      diagnosticApi.getById(id1),
      diagnosticApi.getById(id2),
    ])
    setFirst(r1)
    setSecond(r2)
    setStep('result')
    setComparing(false)
  }

  const reset = () => {
    setStep('first')
    setFirstId(null)
    setSecondId(null)
    setFirst(null)
    setSecond(null)
  }

  // ── Radar data ───────────────────────────────────────────────────────────
  const radarData = first && second
    ? Object.keys(FIELD_LABELS).map((field) => ({
        field: FIELD_LABELS[field],
        A: DEVIATION_SCORE[first.deviation_flags[field] ?? 'NORMAL'] ?? 50,
        B: DEVIATION_SCORE[second.deviation_flags[field] ?? 'NORMAL'] ?? 50,
      }))
    : []

  // ── Metric deltas ────────────────────────────────────────────────────────
  const Delta: React.FC<{ a: number; b: number; pct?: boolean }> = ({ a, b, pct }) => {
    const diff = b - a
    const abs = Math.abs(diff)
    const fmt = pct ? `${(abs * 100).toFixed(1)}%` : abs.toFixed(2)
    if (Math.abs(diff) < 0.001) return <span className="flex items-center gap-1 text-surface-600 text-xs"><Minus size={12} /> 0</span>
    if (diff > 0) return <span className="flex items-center gap-1 text-emerald-400 text-xs"><TrendingUp size={12} /> +{fmt}</span>
    return <span className="flex items-center gap-1 text-red-400 text-xs"><TrendingDown size={12} /> -{fmt}</span>
  }

  // ── Selection list ────────────────────────────────────────────────────────
  const SelectionList = ({ excludeId }: { excludeId?: string }) => (
    <div className="space-y-2">
      {history
        .filter((i) => i.diagnostic_id !== excludeId)
        .map((item) => (
          <button
            key={item.diagnostic_id}
            onClick={() => handleSelect(item.diagnostic_id)}
            className="w-full flex items-center justify-between px-4 py-3 bg-surface-700/50 hover:bg-surface-700 border border-surface-600 hover:border-primary-500 rounded-xl transition-all text-left"
          >
            <div>
              <p className="text-white text-sm font-medium font-mono">
                {item.patient_id.slice(0, 8)}...
              </p>
              <p className="text-surface-600 text-xs mt-0.5">
                #{item.diagnostic_id.slice(0, 8)} · {item.model_type}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-surface-600 text-xs">
                {Math.round(item.leukemia_probability * 100)}%
              </span>
              <RiskBadge risk={item.risk_level} size="sm" />
            </div>
          </button>
        ))}
    </div>
  )

  return (
    <div className="max-w-5xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center gap-3">
        <button
          onClick={() => navigate(-1)}
          className="text-surface-600 hover:text-white transition-colors"
        >
          <ArrowLeft size={18} />
        </button>
        <div>
          <h2 className="text-xl font-bold text-white">Сравнение анализов</h2>
          <p className="text-surface-600 text-sm mt-0.5">
            Выберите два анализа для сравнения CBC и результатов
          </p>
        </div>
      </div>

      {/* Step indicator */}
      <div className="flex items-center gap-3">
        {['Анализ A', 'Анализ B', 'Результат'].map((label, i) => (
          <div key={label} className="flex items-center gap-3">
            <div className={clsx(
              'flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors',
              (step === 'first' && i === 0) || (step === 'second' && i === 1) || (step === 'result' && i === 2)
                ? 'bg-primary-600 text-white'
                : i < ['first', 'second', 'result'].indexOf(step)
                ? 'bg-emerald-500/20 text-emerald-400'
                : 'bg-surface-700 text-surface-600'
            )}>
              <span className="w-4 h-4 rounded-full border border-current flex items-center justify-center text-[10px]">
                {i + 1}
              </span>
              {label}
            </div>
            {i < 2 && <ArrowRight size={14} className="text-surface-700" />}
          </div>
        ))}
        {step === 'result' && (
          <button
            onClick={reset}
            className="ml-auto text-xs text-primary-400 hover:text-primary-300 transition-colors"
          >
            Выбрать заново
          </button>
        )}
      </div>

      {/* Selection phase */}
      {loading && (
        <div className="flex items-center justify-center py-16">
          <div className="w-6 h-6 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
        </div>
      )}

      {!loading && step === 'first' && (
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-3">
            Выберите <span className="text-primary-400">Анализ A</span>
          </h3>
          <SelectionList />
        </div>
      )}

      {!loading && step === 'second' && (
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-3">
            Выберите <span className="text-amber-400">Анализ B</span> для сравнения
          </h3>
          <SelectionList excludeId={firstId ?? undefined} />
        </div>
      )}

      {comparing && (
        <div className="flex items-center justify-center py-16">
          <div className="flex flex-col items-center gap-3">
            <div className="w-7 h-7 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
            <p className="text-surface-600 text-sm">Сравниваем анализы...</p>
          </div>
        </div>
      )}

      {/* Results */}
      {step === 'result' && first && second && (
        <div className="space-y-5">
          {/* Side-by-side risk */}
          <div className="grid grid-cols-2 gap-4">
            {[
              { label: 'Анализ A', result: first, color: 'border-primary-500/40 from-primary-500/5' },
              { label: 'Анализ B', result: second, color: 'border-amber-500/40 from-amber-500/5' },
            ].map(({ label, result: r, color }) => (
              <div key={label} className={`bg-gradient-to-br ${color} to-transparent border rounded-2xl p-5`}>
                <div className="flex items-center justify-between mb-3">
                  <span className="text-surface-600 text-xs font-semibold uppercase tracking-wider">{label}</span>
                  <RiskBadge risk={r.risk_level} size="sm" />
                </div>
                <p className="text-2xl font-bold text-white">
                  {Math.round(r.leukemia_probability * 100)}%
                </p>
                <p className="text-surface-600 text-xs mt-0.5">вероятность лейкемии</p>
                <div className="mt-3 space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-surface-600">Тип</span>
                    <span className="text-white">{r.leukemia_type ?? 'Не определён'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-surface-600">Уверенность</span>
                    <span className="text-white">{Math.round(r.confidence_score * 100)}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-surface-600">Модель</span>
                    <span className="text-white">{r.model_type}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-surface-600">Пациент</span>
                    <span className="text-white font-mono">{r.patient_id.slice(0, 8)}…</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Radar comparison */}
          <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
            <h3 className="text-white text-sm font-semibold mb-3">Профиль ОАК — сравнение</h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={radarData} margin={{ top: 8, right: 24, bottom: 8, left: 24 }}>
                  <PolarGrid stroke="#334155" />
                  <PolarAngleAxis dataKey="field" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Radar name="Анализ A" dataKey="A" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.15} />
                  <Radar name="Анализ B" dataKey="B" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.15} />
                  <Legend wrapperStyle={{ fontSize: '12px', color: '#94a3b8' }} />
                  <Tooltip
                    contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', color: '#f1f5f9' }}
                  />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Deviation flag diff table */}
          <div className="bg-surface-800 border border-surface-700 rounded-2xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-surface-700">
              <h3 className="text-white text-sm font-semibold">Детальное сравнение отклонений</h3>
            </div>
            <div className="divide-y divide-surface-700">
              {/* Header */}
              <div className="grid grid-cols-4 gap-4 px-5 py-2.5 text-xs font-medium text-surface-600 uppercase tracking-wider">
                <span>Показатель</span>
                <span className="text-primary-400">Анализ A</span>
                <span className="text-amber-400">Анализ B</span>
                <span>Изменение</span>
              </div>
              {Object.keys(FIELD_LABELS).map((field) => {
                const fa = first.deviation_flags[field] ?? 'MISSING'
                const fb = second.deviation_flags[field] ?? 'MISSING'
                const changed = fa !== fb

                const flagColor = (f: string) =>
                  f === 'CRITICAL_HIGH' || f === 'CRITICAL_LOW' ? 'text-red-400' :
                  f === 'HIGH' || f === 'LOW' ? 'text-amber-400' :
                  f === 'NORMAL' ? 'text-emerald-400' : 'text-surface-600'

                const flagLabel = (f: string) =>
                  ({ NORMAL: 'Норма', LOW: 'Низкий', HIGH: 'Высокий',
                     CRITICAL_LOW: 'Крит. низкий', CRITICAL_HIGH: 'Крит. высокий',
                     MISSING: 'Н/Д' })[f] ?? f

                const scoreA = DEVIATION_SCORE[fa] ?? 50
                const scoreB = DEVIATION_SCORE[fb] ?? 50
                const diff = scoreB - scoreA

                return (
                  <div
                    key={field}
                    className={clsx(
                      'grid grid-cols-4 gap-4 px-5 py-3 text-sm',
                      changed ? 'bg-amber-500/5' : ''
                    )}
                  >
                    <span className="text-white font-medium">{FIELD_LABELS[field]}</span>
                    <span className={flagColor(fa)}>{flagLabel(fa)}</span>
                    <span className={flagColor(fb)}>{flagLabel(fb)}</span>
                    <span>
                      {changed ? (
                        diff > 0
                          ? <span className="flex items-center gap-1 text-emerald-400 text-xs"><TrendingUp size={12} /> Улучшение</span>
                          : <span className="flex items-center gap-1 text-red-400 text-xs"><TrendingDown size={12} /> Ухудшение</span>
                      ) : (
                        <span className="flex items-center gap-1 text-surface-600 text-xs"><Minus size={12} /> Без изменений</span>
                      )}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Probability & confidence delta */}
          <div className="grid grid-cols-2 gap-4">
            <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
              <p className="text-surface-600 text-xs font-medium mb-2">Изменение вероятности</p>
              <div className="flex items-end gap-3">
                <span className="text-3xl font-bold text-white">
                  {Math.round(first.leukemia_probability * 100)}%
                </span>
                <div className="pb-1">
                  <Delta a={first.leukemia_probability} b={second.leukemia_probability} pct />
                </div>
                <span className="text-3xl font-bold text-amber-400 pb-0">
                  {Math.round(second.leukemia_probability * 100)}%
                </span>
              </div>
              <div className="mt-3 flex gap-2">
                <div className="flex-1 h-2 bg-surface-700 rounded-full overflow-hidden">
                  <div className="h-full bg-primary-500 rounded-full" style={{ width: `${Math.round(first.leukemia_probability * 100)}%` }} />
                </div>
                <div className="flex-1 h-2 bg-surface-700 rounded-full overflow-hidden">
                  <div className="h-full bg-amber-500 rounded-full" style={{ width: `${Math.round(second.leukemia_probability * 100)}%` }} />
                </div>
              </div>
            </div>

            <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
              <p className="text-surface-600 text-xs font-medium mb-2">Изменение уверенности модели</p>
              <div className="flex items-end gap-3">
                <span className="text-3xl font-bold text-white">
                  {Math.round(first.confidence_score * 100)}%
                </span>
                <div className="pb-1">
                  <Delta a={first.confidence_score} b={second.confidence_score} pct />
                </div>
                <span className="text-3xl font-bold text-amber-400">
                  {Math.round(second.confidence_score * 100)}%
                </span>
              </div>
            </div>
          </div>

          {/* Actions */}
          <div className="flex gap-3">
            <button
              onClick={() => navigate(`/results/${first.diagnostic_id}`)}
              className="px-4 py-2.5 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors"
            >
              Открыть Анализ A
            </button>
            <button
              onClick={() => navigate(`/results/${second.diagnostic_id}`)}
              className="px-4 py-2.5 bg-amber-600 hover:bg-amber-500 text-white text-sm font-medium rounded-xl transition-colors"
            >
              Открыть Анализ B
            </button>
            <button
              onClick={reset}
              className="px-4 py-2.5 bg-surface-700 hover:bg-surface-600 text-white text-sm font-medium rounded-xl transition-colors"
            >
              Новое сравнение
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
