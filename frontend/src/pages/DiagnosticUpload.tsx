import { useState, useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AlertCircle, ChevronRight, FlaskConical, Info, Loader2 } from 'lucide-react'
import clsx from 'clsx'
import { diagnosticApi } from '../api/client'
import type { CBCInput } from '../types'

const CBC_FIELDS: {
  key: keyof CBCInput
  label: string
  unit: string
  min: number
  max: number
  normal: [number, number]
  hint: string
}[] = [
  { key: 'wbc',      label: 'Лейкоциты',  unit: '×10⁹/л',  min: 0,  max: 200,  normal: [4, 11],    hint: 'Белые кровяные клетки' },
  { key: 'rbc',      label: 'Эритроциты', unit: '×10¹²/л', min: 0,  max: 10,   normal: [3.8, 5.8], hint: 'Красные кровяные клетки' },
  { key: 'hgb',      label: 'Гемоглобин', unit: 'г/л',     min: 0,  max: 250,  normal: [115, 175], hint: 'Уровень гемоглобина' },
  { key: 'hct',      label: 'Гематокрит', unit: '%',        min: 0,  max: 100,  normal: [35, 52],   hint: 'Объём эритроцитов' },
  { key: 'plt',      label: 'Тромбоциты', unit: '×10⁹/л',  min: 0,  max: 2000, normal: [150, 400], hint: 'Тромбоциты' },
  { key: 'neut_pct', label: 'Нейтрофилы', unit: '%',       min: 0,  max: 100,  normal: [45, 75],   hint: 'Нейтрофильный дифференциал' },
  { key: 'lymph_pct',label: 'Лимфоциты',  unit: '%',       min: 0,  max: 100,  normal: [20, 45],   hint: 'Лимфоцитарный дифференциал' },
  { key: 'mono_pct', label: 'Моноциты',   unit: '%',       min: 0,  max: 100,  normal: [2, 10],    hint: 'Моноцитарный дифференциал' },
  { key: 'eos_pct',  label: 'Эозинофилы', unit: '%',       min: 0,  max: 100,  normal: [1, 6],     hint: 'Эозинофильный дифференциал' },
  { key: 'baso_pct', label: 'Базофилы',   unit: '%',       min: 0,  max: 100,  normal: [0, 1.5],   hint: 'Базофильный дифференциал' },
]

const DEMO_VALUES: CBCInput = {
  wbc: 45.2, rbc: 2.8, hgb: 88, hct: 26,
  plt: 65, neut_pct: 12, lymph_pct: 82,
  mono_pct: 4, eos_pct: 1, baso_pct: 1,
}

export const DiagnosticUpload: React.FC = () => {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [patientId, setPatientId] = useState(searchParams.get('patientId') ?? '')
  const [values, setValues] = useState<Partial<CBCInput>>({})
  const [modelType, setModelType] = useState<'auto' | 'ollama' | 'proprietary'>('auto')
  const [patientGroup, setPatientGroup] = useState<'adult' | 'pediatric' | 'pregnant' | 'elderly'>('adult')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const NORMS_BY_GROUP: Record<string, Record<string, [number, number]>> = {
    adult:     { wbc: [4, 11],   rbc: [3.8, 5.8], hgb: [115, 175], hct: [35, 52],  plt: [150, 400], neut_pct: [45, 75], lymph_pct: [20, 45], mono_pct: [2, 10], eos_pct: [1, 6],  baso_pct: [0, 1.5] },
    pediatric: { wbc: [5, 14.5], rbc: [3.5, 5.5], hgb: [110, 160], hct: [32, 48],  plt: [150, 450], neut_pct: [30, 70], lymph_pct: [25, 55], mono_pct: [2, 10], eos_pct: [1, 6],  baso_pct: [0, 1.5] },
    pregnant:  { wbc: [6, 16],   rbc: [3.2, 4.8], hgb: [110, 145], hct: [30, 44],  plt: [100, 400], neut_pct: [50, 80], lymph_pct: [15, 40], mono_pct: [2, 10], eos_pct: [1, 6],  baso_pct: [0, 1.5] },
    elderly:   { wbc: [3.5, 10.5], rbc: [3.5, 5.5], hgb: [110, 170], hct: [33, 50], plt: [130, 380], neut_pct: [45, 75], lymph_pct: [15, 40], mono_pct: [2, 10], eos_pct: [1, 7],  baso_pct: [0, 2]   },
  }

  const loadDemo = () => {
    setValues(DEMO_VALUES)
    setPatientId('550e8400-e29b-41d4-a716-446655440000')
  }

  const handleChange = (key: keyof CBCInput, raw: string) => {
    const num = parseFloat(raw)
    setValues((v) => ({ ...v, [key]: isNaN(num) ? undefined : num }))
  }

  const getFieldStatus = (key: keyof CBCInput) => {
    const v = values[key]
    const field = CBC_FIELDS.find((f) => f.key === key)
    if (v === undefined || !field) return 'empty'
    const norms = NORMS_BY_GROUP[patientGroup]
    const [lo, hi] = norms?.[key] ?? field.normal
    if (v < lo || v > hi) return 'abnormal'
    return 'normal'
  }

  const getPlaceholder = (key: string) => {
    const norms = NORMS_BY_GROUP[patientGroup]
    const [lo, hi] = norms?.[key] ?? [0, 0]
    return `${lo}–${hi}`
  }

  const isComplete = CBC_FIELDS.every((f) => values[f.key] !== undefined)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!isComplete) return
    if (!patientId.trim()) {
      setError('Введите ID пациента')
      return
    }
    setError(null)
    setLoading(true)
    try {
      const result = await diagnosticApi.analyze(patientId, values as Record<string, number>, modelType)
      navigate(`/results/${result.diagnostic_id}`, { state: result })
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        'Ошибка при анализе. Проверьте подключение к серверу.'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-white">Новый анализ крови</h2>
        <p className="text-surface-600 text-sm mt-0.5">
          Введите показатели ОАК для AI-скрининга лейкемии
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* Patient + Model */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5 space-y-4">
          <h3 className="text-white text-sm font-semibold">Параметры запроса</h3>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-surface-600 mb-1.5 font-medium">
                ID пациента <span className="text-red-400">*</span>
              </label>
              <input
                value={patientId}
                onChange={(e) => setPatientId(e.target.value)}
                placeholder="UUID пациента"
                className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600 font-mono"
              />
            </div>
            <div>
              <label className="block text-xs text-surface-600 mb-1.5 font-medium">Модель AI</label>
              <select
                value={modelType}
                onChange={(e) => setModelType(e.target.value as typeof modelType)}
                className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors"
              >
                <option value="auto">Авто (рекомендуется)</option>
                <option value="ollama">Ollama</option>
                <option value="proprietary">Proprietary</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-surface-600 mb-1.5 font-medium">Группа пациента</label>
              <select
                value={patientGroup}
                onChange={(e) => setPatientGroup(e.target.value as typeof patientGroup)}
                className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors"
              >
                <option value="adult">Взрослый</option>
                <option value="pediatric">Педиатрический</option>
                <option value="pregnant">Беременная</option>
                <option value="elderly">Пожилой</option>
              </select>
            </div>
          </div>

          {/* Demo button */}
          <button
            type="button"
            onClick={loadDemo}
            className="flex items-center gap-2 text-xs text-primary-400 hover:text-primary-300 transition-colors"
          >
            <Info size={13} />
            Загрузить демо-данные (высокий риск)
          </button>
        </div>

        {/* CBC Fields */}
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-white text-sm font-semibold">Показатели ОАК</h3>
            <span className="text-xs text-surface-600">
              {CBC_FIELDS.filter((f) => values[f.key] !== undefined).length} / {CBC_FIELDS.length}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {CBC_FIELDS.map((field) => {
              const status = getFieldStatus(field.key)
              return (
                <div key={field.key} className="space-y-1">
                  <div className="flex items-center justify-between">
                    <label className="text-xs text-surface-600 font-medium">
                      {field.label}
                      <span className="ml-1 text-surface-700">({field.hint})</span>
                    </label>
                    <span className="text-xs text-surface-700">{field.unit}</span>
                  </div>
                  <div className="relative">
                    <input
                      type="number"
                      step="0.01"
                      min={field.min}
                      max={field.max}
                      value={values[field.key] ?? ''}
                      onChange={(e) => handleChange(field.key, e.target.value)}
                      placeholder={getPlaceholder(field.key)}
                      className={clsx(
                        'w-full bg-surface-700 border text-white text-sm rounded-xl px-3 py-2 pr-8 focus:outline-none transition-colors placeholder:text-surface-700',
                        status === 'normal' && 'border-emerald-500/50 focus:border-emerald-500',
                        status === 'abnormal' && 'border-amber-500/50 focus:border-amber-500',
                        status === 'empty' && 'border-surface-600 focus:border-primary-500'
                      )}
                    />
                    {status !== 'empty' && (
                      <div
                        className={clsx(
                          'absolute right-2.5 top-1/2 -translate-y-1/2 w-1.5 h-1.5 rounded-full',
                          status === 'normal' ? 'bg-emerald-400' : 'bg-amber-400'
                        )}
                      />
                    )}
                  </div>
                </div>
              )
            })}
          </div>

          {/* Legend */}
          <div className="flex items-center gap-4 mt-3 pt-3 border-t border-surface-700">
            <span className="flex items-center gap-1.5 text-xs text-surface-600">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 inline-block" />
              Норма
            </span>
            <span className="flex items-center gap-1.5 text-xs text-surface-600">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 inline-block" />
              Отклонение
            </span>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="flex items-start gap-3 bg-red-500/10 border border-red-500/30 rounded-xl px-4 py-3">
            <AlertCircle className="text-red-400 mt-0.5 shrink-0" size={16} />
            <p className="text-red-400 text-sm">{error}</p>
          </div>
        )}

        {/* Submit */}
        <button
          type="submit"
          disabled={!isComplete || loading}
          className={clsx(
            'w-full flex items-center justify-center gap-2 py-3 rounded-xl text-sm font-semibold transition-all duration-200',
            isComplete && !loading
              ? 'bg-primary-600 hover:bg-primary-500 text-white shadow-glow-blue'
              : 'bg-surface-700 text-surface-600 cursor-not-allowed'
          )}
        >
          {loading ? (
            <>
              <Loader2 size={16} className="animate-spin" />
              Анализируем...
            </>
          ) : (
            <>
              <FlaskConical size={16} />
              Запустить диагностику
              <ChevronRight size={14} />
            </>
          )}
        </button>
      </form>
    </div>
  )
}
