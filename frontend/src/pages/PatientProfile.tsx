import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft, FlaskConical, Edit3, Check, Activity,
  Calendar, User, FileText,
} from 'lucide-react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Legend, ReferenceLine,
} from 'recharts'
import { format, parseISO, differenceInYears } from 'date-fns'
import { ru } from 'date-fns/locale'
import { patientsApi } from '../api/client'
import type { DiagnosticResponse, Patient } from '../types'
import { RiskBadge } from '../components/RiskBadge'

const CBC_TREND_FIELDS = [
  { key: 'wbc',  label: 'WBC', color: '#3b82f6', normal: [4, 11] },
  { key: 'hgb',  label: 'HGB', color: '#10b981', normal: [115, 175] },
  { key: 'plt',  label: 'PLT', color: '#f59e0b', normal: [150, 400] },
]

export const PatientProfile: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [patient, setPatient] = useState<Patient | null>(null)
  const [diagnostics, setDiagnostics] = useState<(DiagnosticResponse & { created_at: string })[]>([])
  const [loading, setLoading] = useState(true)
  const [editingNotes, setEditingNotes] = useState(false)
  const [notes, setNotes] = useState('')
  const [activeField, setActiveField] = useState<string>('wbc')

  useEffect(() => {
    if (!id) return
    Promise.all([
      patientsApi.getById(id),
      patientsApi.getDiagnostics(id),
    ]).then(([p, d]) => {
      setPatient(p)
      setNotes(p.notes ?? '')
      setDiagnostics(d.sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime()))
      setLoading(false)
    }).catch(() => { setLoading(false); navigate('/patients') })
  }, [id])

  const saveNotes = async () => {
    if (!id) return
    await patientsApi.updateNotes(id, notes)
    setEditingNotes(false)
    if (patient) setPatient({ ...patient, notes })
  }

  // Build trend chart data
  const trendData = diagnostics.map((d) => ({
    date: format(parseISO(d.created_at), 'd MMM', { locale: ru }),
    wbc:  (d as DiagnosticResponse & { raw_cbc?: Record<string, number> }).raw_cbc?.wbc  ?? null,
    hgb:  (d as DiagnosticResponse & { raw_cbc?: Record<string, number> }).raw_cbc?.hgb  ?? null,
    plt:  (d as DiagnosticResponse & { raw_cbc?: Record<string, number> }).raw_cbc?.plt  ?? null,
    risk: d.risk_level,
    probability: Math.round(d.leukemia_probability * 100),
  }))

  // Risk trend
  const lastThree = diagnostics.slice(-3).map((d) => d.risk_level)
  const riskTrend = lastThree.length < 2 ? 'stable' :
    lastThree[lastThree.length - 1] === 'HIGH' ? 'worsening' :
    lastThree[lastThree.length - 1] === 'LOW' && lastThree[0] !== 'LOW' ? 'improving' : 'stable'

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-7 h-7 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
      </div>
    )
  }

  if (!patient) return null

  const age = patient.birth_date
    ? differenceInYears(new Date(), parseISO(patient.birth_date))
    : null

  const activeFieldCfg = CBC_TREND_FIELDS.find((f) => f.key === activeField)!

  return (
    <div className="max-w-4xl mx-auto space-y-5 animate-fade-in">
      {/* Back */}
      <button onClick={() => navigate('/patients')} className="flex items-center gap-2 text-surface-600 hover:text-white text-sm transition-colors">
        <ArrowLeft size={15} /> Пациенты
      </button>

      {/* Header card */}
      <div className="bg-surface-800 border border-surface-700 rounded-2xl p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className={`w-14 h-14 rounded-2xl flex items-center justify-center text-xl font-bold shrink-0 ${
              patient.gender === 'F' ? 'bg-pink-500/20 text-pink-400' : 'bg-blue-500/20 text-blue-400'
            }`}>
              {patient.full_name.charAt(0)}
            </div>
            <div>
              <h2 className="text-xl font-bold text-white">{patient.full_name}</h2>
              <p className="text-surface-600 text-sm font-mono mt-0.5">ИИН: {patient.iin}</p>
              <div className="flex items-center gap-3 mt-2 text-xs text-surface-600">
                {age !== null && (
                  <span className="flex items-center gap-1"><Calendar size={12} /> {age} лет</span>
                )}
                {patient.birth_date && (
                  <span>{format(parseISO(patient.birth_date), 'd MMMM yyyy', { locale: ru })}</span>
                )}
                <span className="flex items-center gap-1">
                  <User size={12} />
                  {patient.gender === 'M' ? 'Мужской' : patient.gender === 'F' ? 'Женский' : 'Не указан'}
                </span>
              </div>
            </div>
          </div>
          <div className="flex flex-col items-end gap-2">
            {patient.last_risk && <RiskBadge risk={patient.last_risk} size="lg" />}
            <div className={`text-xs px-2 py-1 rounded-lg ${
              riskTrend === 'improving' ? 'bg-emerald-500/10 text-emerald-400' :
              riskTrend === 'worsening' ? 'bg-red-500/10 text-red-400' :
              'bg-surface-700 text-surface-600'
            }`}>
              {riskTrend === 'improving' ? '↗ Улучшается' :
               riskTrend === 'worsening' ? '↘ Ухудшается' : '→ Стабильно'}
            </div>
          </div>
        </div>

        {/* Notes */}
        <div className="mt-4 pt-4 border-t border-surface-700">
          <div className="flex items-center justify-between mb-2">
            <span className="flex items-center gap-1.5 text-xs text-surface-600 font-medium">
              <FileText size={12} /> Заметки врача
            </span>
            {editingNotes ? (
              <button onClick={saveNotes} className="flex items-center gap-1 text-xs text-emerald-400 hover:text-emerald-300 transition-colors">
                <Check size={13} /> Сохранить
              </button>
            ) : (
              <button onClick={() => setEditingNotes(true)} className="flex items-center gap-1 text-xs text-primary-400 hover:text-primary-300 transition-colors">
                <Edit3 size={12} /> Редактировать
              </button>
            )}
          </div>
          {editingNotes ? (
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={3}
              autoFocus
              className="w-full bg-surface-700 border border-primary-500/50 text-white text-sm rounded-xl px-3 py-2 focus:outline-none resize-none"
            />
          ) : (
            <p className="text-white/70 text-sm leading-relaxed">
              {patient.notes || <span className="text-surface-600 italic">Нет заметок</span>}
            </p>
          )}
        </div>
      </div>

      {/* CBC Trend Chart */}
      {diagnostics.length > 0 && (
        <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-white text-sm font-semibold">Динамика CBC</h3>
            <div className="flex gap-1.5">
              {CBC_TREND_FIELDS.map((f) => (
                <button
                  key={f.key}
                  onClick={() => setActiveField(f.key)}
                  className={`px-3 py-1 text-xs font-medium rounded-lg transition-colors ${
                    activeField === f.key
                      ? 'text-white'
                      : 'bg-surface-700 text-surface-600 hover:text-white'
                  }`}
                  style={activeField === f.key ? { background: f.color + '33', color: f.color } : {}}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px', color: '#f1f5f9' }}
                />
                {/* Normal range references */}
                <ReferenceLine y={activeFieldCfg.normal[0]} stroke={activeFieldCfg.color} strokeDasharray="4 4" strokeOpacity={0.4} />
                <ReferenceLine y={activeFieldCfg.normal[1]} stroke={activeFieldCfg.color} strokeDasharray="4 4" strokeOpacity={0.4} />
                <Line
                  type="monotone"
                  dataKey={activeField}
                  stroke={activeFieldCfg.color}
                  strokeWidth={2.5}
                  dot={{ fill: activeFieldCfg.color, r: 4 }}
                  activeDot={{ r: 6 }}
                  name={activeFieldCfg.label}
                  connectNulls
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-surface-600 mt-2 text-center">
            Пунктирные линии — нормальный диапазон
          </p>
        </div>
      )}

      {/* Diagnostics history */}
      <div className="bg-surface-800 border border-surface-700 rounded-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-surface-700">
          <h3 className="text-white text-sm font-semibold">История анализов ({diagnostics.length})</h3>
          <button
            onClick={() => navigate(`/analyze?patientId=${patient.id}`)}
            className="flex items-center gap-2 px-3 py-1.5 bg-primary-600 hover:bg-primary-500 text-white text-xs font-medium rounded-lg transition-colors"
          >
            <FlaskConical size={13} /> Новый анализ
          </button>
        </div>
        {diagnostics.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12">
            <Activity className="w-8 h-8 text-surface-600 mb-2" />
            <p className="text-surface-600 text-sm">Нет анализов</p>
          </div>
        ) : (
          <div className="divide-y divide-surface-700">
            {[...diagnostics].reverse().map((d) => (
              <div
                key={d.diagnostic_id}
                onClick={() => navigate(`/results/${d.diagnostic_id}`)}
                className="flex items-center justify-between px-5 py-3.5 hover:bg-surface-700/40 cursor-pointer transition-colors"
              >
                <div className="flex items-center gap-3">
                  <Activity size={14} className="text-primary-400 shrink-0" />
                  <div>
                    <p className="text-white text-sm font-mono">
                      #{d.diagnostic_id.slice(0, 8)}
                    </p>
                    <p className="text-surface-600 text-xs">
                      {format(parseISO(d.created_at), "d MMM yyyy, HH:mm", { locale: ru })}
                      {' · '}{d.model_type}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-surface-600 text-xs">{Math.round(d.leukemia_probability * 100)}%</span>
                  <RiskBadge risk={d.risk_level} size="sm" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="flex gap-3">
        <button
          onClick={() => navigate(`/analyze?patientId=${patient.id}`)}
          className="flex items-center gap-2 px-4 py-2.5 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors shadow-glow-blue"
        >
          <FlaskConical size={15} /> Новый анализ
        </button>
      </div>
    </div>
  )
}
