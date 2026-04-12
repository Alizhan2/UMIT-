import { useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { generateDiagnosticPDF } from '../utils/pdfReport'
import { DiagnosticChat } from '../components/DiagnosticChat'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronRight,
  ClipboardCheck,
  Clock,
  Cpu,
  Download,
  XCircle,
} from 'lucide-react'
import clsx from 'clsx'
import { diagnosticApi } from '../api/client'
import type { DeviationStatus, DiagnosticResponse, RiskLevel } from '../types'
import { RiskBadge } from '../components/RiskBadge'
import { ConfidenceGauge } from '../components/ConfidenceGauge'
import { CBCChart } from '../components/CBCChart'

const DEVIATION_ICON: Record<DeviationStatus, { icon: React.FC<{ size: number; className?: string }>; color: string; label: string }> = {
  NORMAL:        { icon: CheckCircle2, color: 'text-emerald-400', label: 'Норма' },
  LOW:           { icon: AlertTriangle, color: 'text-amber-400', label: 'Низкий' },
  HIGH:          { icon: AlertTriangle, color: 'text-amber-400', label: 'Высокий' },
  CRITICAL_LOW:  { icon: XCircle, color: 'text-red-400', label: 'Критически низкий' },
  CRITICAL_HIGH: { icon: XCircle, color: 'text-red-400', label: 'Критически высокий' },
  MISSING:       { icon: XCircle, color: 'text-surface-600', label: 'Отсутствует' },
}

const FIELD_LABELS: Record<string, string> = {
  wbc: 'Лейкоциты', rbc: 'Эритроциты', hgb: 'Гемоглобин', hct: 'Гематокрит',
  plt: 'Тромбоциты', neut_pct: 'Нейтрофилы', lymph_pct: 'Лимфоциты',
  mono_pct: 'Моноциты', eos_pct: 'Эозинофилы', baso_pct: 'Базофилы',
}

const RISK_GRADIENT: Record<RiskLevel, string> = {
  LOW:         'from-emerald-500/10 to-transparent border-emerald-500/20',
  MEDIUM:      'from-amber-500/10 to-transparent border-amber-500/20',
  HIGH:        'from-red-500/10 to-transparent border-red-500/20',
  UNAVAILABLE: 'from-surface-700/50 to-transparent border-surface-700',
}

export const Results: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const [result, setResult] = useState<DiagnosticResponse | null>(
    (location.state as DiagnosticResponse | null) ?? null
  )
  const [loading, setLoading] = useState(!result)

  useEffect(() => {
    if (!result && id) {
      diagnosticApi
        .getById(id)
        .then(setResult)
        .catch(() => navigate('/'))
        .finally(() => setLoading(false))
    }
  }, [id, result, navigate])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
          <p className="text-surface-600 text-sm">Загрузка результатов...</p>
        </div>
      </div>
    )
  }

  if (!result) return null

  const risk = result.risk_level as RiskLevel

  return (
    <div className="max-w-4xl mx-auto space-y-5 animate-slide-up">
      {/* Back */}
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-2 text-surface-600 hover:text-white text-sm transition-colors"
      >
        <ArrowLeft size={15} />
        Назад
      </button>

      {/* Hero card */}
      <div
        className={clsx(
          'rounded-2xl border bg-gradient-to-br p-6',
          RISK_GRADIENT[risk]
        )}
      >
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-5">
          <div className="space-y-2">
            <RiskBadge risk={risk} size="lg" />
            <h2 className="text-2xl font-bold text-white mt-2">{result.risk_description}</h2>
            {result.leukemia_type_label && (
              <p className="text-white/70 text-sm">
                Возможный тип: <span className="font-semibold text-white">{result.leukemia_type_label}</span>
              </p>
            )}
            <div className="flex flex-wrap items-center gap-4 text-xs text-white/50 pt-1">
              <span className="flex items-center gap-1.5">
                <Cpu size={12} /> {result.model_type} v{result.model_version}
              </span>
              <span className="flex items-center gap-1.5">
                <Clock size={12} /> {result.processing_time_ms.toFixed(0)} мс
              </span>
              <span className="flex items-center gap-1.5">
                <ClipboardCheck size={12} />
                {result.diagnostic_id.slice(0, 8)}...
              </span>
            </div>
          </div>
          <ConfidenceGauge
            value={result.confidence_score}
            probability={result.leukemia_probability}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* CBC Radar */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-3">Профиль ОАК</h3>
          <CBCChart deviationFlags={result.deviation_flags} />
        </div>

        {/* Deviation flags */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-3">Отклонения показателей</h3>
          <div className="space-y-1.5">
            {Object.entries(result.deviation_flags).map(([field, status]) => {
              const cfg = DEVIATION_ICON[status as DeviationStatus] ?? DEVIATION_ICON.MISSING
              const Icon = cfg.icon
              return (
                <div
                  key={field}
                  className="flex items-center justify-between py-1.5 px-3 rounded-lg hover:bg-surface-700/50 transition-colors"
                >
                  <span className="text-surface-600 text-xs font-medium">
                    {FIELD_LABELS[field] ?? field}
                  </span>
                  <span className={clsx('flex items-center gap-1.5 text-xs font-medium', cfg.color)}>
                    <Icon size={13} />
                    {cfg.label}
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Key findings */}
      {result.key_findings.length > 0 && (
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <h3 className="text-white text-sm font-semibold mb-3">Ключевые находки</h3>
          <ul className="space-y-2">
            {result.key_findings.map((f, i) => (
              <li key={i} className="flex items-start gap-2.5 text-sm text-white/80">
                <ChevronRight size={14} className="text-primary-400 mt-0.5 shrink-0" />
                {f}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Recommendations */}
      {result.recommendations && (
        <div
          className={clsx(
            'rounded-2xl border p-5',
            risk === 'HIGH'
              ? 'bg-red-500/10 border-red-500/30'
              : risk === 'MEDIUM'
              ? 'bg-amber-500/10 border-amber-500/30'
              : 'bg-emerald-500/10 border-emerald-500/30'
          )}
        >
          <h3
            className={clsx(
              'text-sm font-semibold mb-2',
              risk === 'HIGH' ? 'text-red-400' : risk === 'MEDIUM' ? 'text-amber-400' : 'text-emerald-400'
            )}
          >
            Рекомендации врачу
          </h3>
          <p className="text-white/80 text-sm leading-relaxed">{result.recommendations}</p>
        </div>
      )}

      {/* Actions */}
      {result && <DiagnosticChat diagnosticId={result.diagnostic_id} riskLevel={result.risk_level} />}

      <div className="flex gap-3">
        <button
          onClick={() => navigate('/analyze')}
          className="flex items-center gap-2 px-4 py-2.5 bg-surface-700 hover:bg-surface-600 text-white text-sm font-medium rounded-xl transition-colors"
        >
          Новый анализ
        </button>
        <button
          onClick={() => navigate('/compare')}
          className="flex items-center gap-2 px-4 py-2.5 bg-surface-700 hover:bg-surface-600 text-white text-sm font-medium rounded-xl transition-colors"
        >
          <ClipboardCheck size={15} />
          Сравнить анализы
        </button>
        <button
          onClick={() => generateDiagnosticPDF(result, localStorage.getItem('doctor_name') ?? 'Врач')}
          className="flex items-center gap-2 px-4 py-2.5 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors shadow-glow-blue"
        >
          <Download size={15} />
          Скачать PDF
        </button>
      </div>
    </div>
  )
}
