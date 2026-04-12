import clsx from 'clsx'
import type { LucideIcon } from 'lucide-react'

interface StatCardProps {
  label: string
  value: string | number
  icon: LucideIcon
  trend?: { value: number; label: string }
  accent?: 'blue' | 'green' | 'amber' | 'red'
}

const ACCENT_CLASSES = {
  blue:  { icon: 'text-primary-400 bg-primary-500/10', glow: '' },
  green: { icon: 'text-emerald-400 bg-emerald-500/10', glow: '' },
  amber: { icon: 'text-amber-400 bg-amber-500/10', glow: '' },
  red:   { icon: 'text-red-400 bg-red-500/10', glow: '' },
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  icon: Icon,
  trend,
  accent = 'blue',
}) => {
  const ac = ACCENT_CLASSES[accent]
  return (
    <div className="bg-surface-800 border border-surface-700 rounded-2xl p-5 hover:border-surface-600 transition-colors duration-200">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-surface-600 text-xs font-medium uppercase tracking-wider">{label}</p>
          <p className="mt-2 text-2xl font-bold text-white">{value}</p>
          {trend && (
            <p
              className={clsx(
                'mt-1 text-xs font-medium',
                trend.value >= 0 ? 'text-emerald-400' : 'text-red-400'
              )}
            >
              {trend.value >= 0 ? '+' : ''}
              {trend.value}% {trend.label}
            </p>
          )}
        </div>
        <div className={clsx('p-2.5 rounded-xl', ac.icon)}>
          <Icon size={20} />
        </div>
      </div>
    </div>
  )
}
