import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Activity, ChevronRight, Search } from 'lucide-react'
import { format, parseISO } from 'date-fns'
import { ru } from 'date-fns/locale'
import { diagnosticApi } from '../api/client'
import type { DiagnosticListItem } from '../types'
import { RiskBadge } from '../components/RiskBadge'

export const History: React.FC = () => {
  const navigate = useNavigate()
  const [items, setItems] = useState<DiagnosticListItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const PAGE_SIZE = 20

  useEffect(() => {
    setLoading(true)
    diagnosticApi
      .getHistory(page, PAGE_SIZE)
      .then((h) => {
        setItems(h.items)
        setTotal(h.total)
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [page])

  const filtered = search
    ? items.filter(
        (i) =>
          i.patient_id.includes(search) ||
          i.diagnostic_id.includes(search) ||
          i.risk_level.toLowerCase().includes(search.toLowerCase())
      )
    : items

  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">История анализов</h2>
          <p className="text-surface-600 text-sm mt-0.5">Всего: {total} записей</p>
        </div>
        <button
          onClick={() => navigate('/analyze')}
          className="px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white text-sm font-medium rounded-xl transition-colors shadow-glow-blue"
        >
          + Новый анализ
        </button>
      </div>

      {/* Search */}
      <div className="relative">
        <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-surface-600" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Поиск по ID пациента, диагноза или уровню риска..."
          className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl pl-9 pr-4 py-2.5 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
        />
      </div>

      {/* Table */}
      <div className="bg-surface-800 border border-surface-700 rounded-2xl overflow-hidden">
        <div className="grid grid-cols-12 gap-4 px-5 py-3 border-b border-surface-700 text-xs font-medium text-surface-600 uppercase tracking-wider">
          <span className="col-span-4">Пациент</span>
          <span className="col-span-2">Риск</span>
          <span className="col-span-2">Вероятность</span>
          <span className="col-span-2">Модель</span>
          <span className="col-span-2 text-right">Дата</span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-16">
            <div className="w-6 h-6 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-center">
            <Activity className="w-10 h-10 text-surface-600 mb-3" />
            <p className="text-surface-600 text-sm">
              {search ? 'Ничего не найдено' : 'История пуста'}
            </p>
          </div>
        ) : (
          <div className="divide-y divide-surface-700">
            {filtered.map((item) => (
              <div
                key={item.diagnostic_id}
                onClick={() => navigate(`/results/${item.diagnostic_id}`)}
                className="grid grid-cols-12 gap-4 px-5 py-4 hover:bg-surface-700/50 cursor-pointer transition-colors group"
              >
                <div className="col-span-4 flex items-center gap-2.5">
                  <div className="w-7 h-7 rounded-lg bg-surface-700 flex items-center justify-center shrink-0">
                    <Activity size={13} className="text-primary-400" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-white text-sm font-medium font-mono truncate">
                      {item.patient_id.slice(0, 8)}...
                    </p>
                    <p className="text-surface-600 text-xs font-mono truncate">
                      #{item.diagnostic_id.slice(0, 8)}
                    </p>
                  </div>
                </div>
                <div className="col-span-2 flex items-center">
                  <RiskBadge risk={item.risk_level} size="sm" />
                </div>
                <div className="col-span-2 flex items-center">
                  <div className="w-full max-w-[80px]">
                    <div className="flex justify-between mb-1">
                      <span className="text-white text-xs font-medium">
                        {Math.round(item.leukemia_probability * 100)}%
                      </span>
                    </div>
                    <div className="h-1 bg-surface-700 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all"
                        style={{
                          width: `${Math.round(item.leukemia_probability * 100)}%`,
                          background:
                            item.leukemia_probability >= 0.7
                              ? '#ef4444'
                              : item.leukemia_probability >= 0.4
                              ? '#f59e0b'
                              : '#10b981',
                        }}
                      />
                    </div>
                  </div>
                </div>
                <div className="col-span-2 flex items-center">
                  <span className="text-surface-600 text-xs capitalize bg-surface-700 px-2 py-0.5 rounded-md">
                    {item.model_type}
                  </span>
                </div>
                <div className="col-span-2 flex items-center justify-end gap-1">
                  <span className="text-surface-600 text-xs">
                    {format(parseISO(item.created_at), "d MMM, HH:mm", { locale: ru })}
                  </span>
                  <ChevronRight
                    size={14}
                    className="text-surface-700 group-hover:text-surface-600 transition-colors"
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-3 py-1.5 text-xs bg-surface-700 text-white rounded-lg disabled:opacity-40 hover:bg-surface-600 transition-colors"
          >
            ← Пред.
          </button>
          <span className="text-surface-600 text-xs">
            {page} / {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="px-3 py-1.5 text-xs bg-surface-700 text-white rounded-lg disabled:opacity-40 hover:bg-surface-600 transition-colors"
          >
            След. →
          </button>
        </div>
      )}
    </div>
  )
}
