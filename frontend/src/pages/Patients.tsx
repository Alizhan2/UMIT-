import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Users, Search, Plus, ChevronRight, Download,
  UserCheck, Archive, FlaskConical,
} from 'lucide-react'
import clsx from 'clsx'
import { format, parseISO, differenceInYears } from 'date-fns'
import { ru } from 'date-fns/locale'
import { patientsApi } from '../api/client'
import type { Patient } from '../types'
import { RiskBadge } from '../components/RiskBadge'

interface NewPatientForm {
  iin: string
  full_name: string
  birth_date: string
  gender: 'M' | 'F' | ''
  notes: string
}

export const Patients: React.FC = () => {
  const navigate = useNavigate()
  const [patients, setPatients] = useState<Patient[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState<NewPatientForm>({
    iin: '', full_name: '', birth_date: '', gender: '', notes: '',
  })

  useEffect(() => {
    patientsApi.getAll().then((p) => { setPatients(p); setLoading(false) }).catch(() => setLoading(false))
  }, [])

  const filtered = patients.filter((p) =>
    !p.is_archived &&
    (search === '' ||
      p.full_name.toLowerCase().includes(search.toLowerCase()) ||
      p.iin.includes(search))
  )

  const exportCSV = () => {
    const header = 'ФИО,ИИН,Пол,Дата рождения,Последний риск,Анализов\n'
    const rows = filtered.map((p) =>
      `"${p.full_name}","${p.iin}","${p.gender ?? ''}","${p.birth_date ?? ''}","${p.last_risk ?? ''}","${p.diagnostics_count ?? 0}"`
    ).join('\n')
    const blob = new Blob([header + rows], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = 'patients.csv'; a.click()
    URL.revokeObjectURL(url)
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const p = await patientsApi.create({
        iin: form.iin,
        full_name: form.full_name,
        birth_date: form.birth_date || null,
        gender: (form.gender as 'M' | 'F') || null,
        notes: form.notes || null,
        is_archived: false,
      })
      setPatients((prev) => [p, ...prev])
      setShowForm(false)
      setForm({ iin: '', full_name: '', birth_date: '', gender: '', notes: '' })
    } finally {
      setSaving(false)
    }
  }

  const getAge = (birth_date: string | null) => {
    if (!birth_date) return '—'
    return `${differenceInYears(new Date(), parseISO(birth_date))} лет`
  }

  return (
    <div className="space-y-5 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">Пациенты</h2>
          <p className="text-surface-600 text-sm mt-0.5">Всего: {patients.filter((p) => !p.is_archived).length}</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={exportCSV}
            className="flex items-center gap-2 px-3 py-2 bg-surface-700 hover:bg-surface-600 text-white text-sm font-medium rounded-xl transition-colors"
          >
            <Download size={14} /> CSV
          </button>
          <button
            onClick={() => setShowForm(true)}
            className="flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors shadow-glow-blue"
          >
            <Plus size={14} /> Добавить пациента
          </button>
        </div>
      </div>

      {/* Add Patient modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface-800 border border-surface-700 rounded-2xl p-6 w-full max-w-md animate-slide-up">
            <h3 className="text-white font-semibold mb-4">Новый пациент</h3>
            <form onSubmit={handleCreate} className="space-y-3">
              {[
                { key: 'full_name', label: 'ФИО', placeholder: 'Иванов Иван Иванович', required: true },
                { key: 'iin', label: 'ИИН', placeholder: '920315301234', required: true },
              ].map(({ key, label, placeholder, required }) => (
                <div key={key}>
                  <label className="block text-xs text-surface-600 mb-1 font-medium">{label}</label>
                  <input
                    required={required}
                    value={form[key as keyof NewPatientForm]}
                    onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
                    placeholder={placeholder}
                    className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
                  />
                </div>
              ))}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-surface-600 mb-1 font-medium">Дата рождения</label>
                  <input
                    type="date"
                    value={form.birth_date}
                    onChange={(e) => setForm((f) => ({ ...f, birth_date: e.target.value }))}
                    className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-surface-600 mb-1 font-medium">Пол</label>
                  <select
                    value={form.gender}
                    onChange={(e) => setForm((f) => ({ ...f, gender: e.target.value as 'M' | 'F' | '' }))}
                    className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors"
                  >
                    <option value="">—</option>
                    <option value="M">Мужской</option>
                    <option value="F">Женский</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs text-surface-600 mb-1 font-medium">Заметки</label>
                <textarea
                  value={form.notes}
                  onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
                  rows={2}
                  placeholder="Жалобы, анамнез..."
                  className="w-full bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600 resize-none"
                />
              </div>
              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setShowForm(false)}
                  className="flex-1 py-2 bg-surface-700 hover:bg-surface-600 text-white text-sm rounded-xl transition-colors"
                >
                  Отмена
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="flex-1 py-2 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors disabled:opacity-60"
                >
                  {saving ? 'Сохранение...' : 'Добавить'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Search */}
      <div className="relative">
        <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-surface-600" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Поиск по ФИО или ИИН..."
          className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl pl-9 pr-4 py-2.5 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
        />
      </div>

      {/* Table */}
      <div className="bg-surface-800 border border-surface-700 rounded-2xl overflow-hidden">
        <div className="grid grid-cols-12 gap-3 px-5 py-3 border-b border-surface-700 text-xs font-medium text-surface-600 uppercase tracking-wider">
          <span className="col-span-4">Пациент</span>
          <span className="col-span-2">Возраст / Пол</span>
          <span className="col-span-2">Анализов</span>
          <span className="col-span-2">Последний риск</span>
          <span className="col-span-2 text-right">Действия</span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-16">
            <div className="w-6 h-6 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16">
            <Users className="w-10 h-10 text-surface-600 mb-3" />
            <p className="text-surface-600 text-sm">{search ? 'Ничего не найдено' : 'Нет пациентов'}</p>
          </div>
        ) : (
          <div className="divide-y divide-surface-700">
            {filtered.map((p) => (
              <div
                key={p.id}
                className="grid grid-cols-12 gap-3 px-5 py-3.5 hover:bg-surface-700/40 transition-colors group"
              >
                <div
                  className="col-span-4 flex items-center gap-3 cursor-pointer"
                  onClick={() => navigate(`/patients/${p.id}`)}
                >
                  <div className={clsx(
                    'w-8 h-8 rounded-lg flex items-center justify-center text-xs font-bold shrink-0',
                    p.gender === 'F' ? 'bg-pink-500/20 text-pink-400' : 'bg-blue-500/20 text-blue-400'
                  )}>
                    {p.full_name.charAt(0)}
                  </div>
                  <div className="min-w-0">
                    <p className="text-white text-sm font-medium truncate">{p.full_name}</p>
                    <p className="text-surface-600 text-xs font-mono">{p.iin}</p>
                  </div>
                </div>
                <div className="col-span-2 flex items-center">
                  <span className="text-white text-sm">{getAge(p.birth_date)}</span>
                  <span className="ml-1.5 text-surface-600 text-xs">
                    {p.gender === 'M' ? '♂' : p.gender === 'F' ? '♀' : ''}
                  </span>
                </div>
                <div className="col-span-2 flex items-center">
                  <span className="text-white text-sm">{p.diagnostics_count ?? 0}</span>
                </div>
                <div className="col-span-2 flex items-center">
                  {p.last_risk ? <RiskBadge risk={p.last_risk} size="sm" /> : <span className="text-surface-600 text-xs">—</span>}
                </div>
                <div className="col-span-2 flex items-center justify-end gap-1.5">
                  <button
                    onClick={() => navigate(`/analyze?patientId=${p.id}`)}
                    title="Новый анализ"
                    className="p-1.5 rounded-lg text-surface-600 hover:text-primary-400 hover:bg-surface-700 transition-colors"
                  >
                    <FlaskConical size={14} />
                  </button>
                  <button
                    onClick={() => navigate(`/patients/${p.id}`)}
                    title="Профиль"
                    className="p-1.5 rounded-lg text-surface-600 hover:text-white hover:bg-surface-700 transition-colors"
                  >
                    <ChevronRight size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
