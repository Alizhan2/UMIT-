import clsx from 'clsx'
import type { RiskLevel } from '../types'

interface RiskBadgeProps {
  risk: RiskLevel
  size?: 'sm' | 'md' | 'lg'
}

const CONFIG: Record<RiskLevel, { label: string; classes: string; dot: string }> = {
  LOW: {
    label: 'Низкий риск',
    classes: 'bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30',
    dot: 'bg-emerald-400',
  },
  MEDIUM: {
    label: 'Средний риск',
    classes: 'bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/30',
    dot: 'bg-amber-400',
  },
  HIGH: {
    label: 'Высокий риск',
    classes: 'bg-red-500/15 text-red-400 ring-1 ring-red-500/30',
    dot: 'bg-red-400',
  },
  UNAVAILABLE: {
    label: 'Н/Д',
    classes: 'bg-surface-700/50 text-surface-600 ring-1 ring-surface-600/30',
    dot: 'bg-surface-600',
  },
}

export const RiskBadge: React.FC<RiskBadgeProps> = ({ risk, size = 'md' }) => {
  const cfg = CONFIG[risk] ?? CONFIG.UNAVAILABLE
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 rounded-full font-medium',
        cfg.classes,
        size === 'sm' && 'px-2 py-0.5 text-xs',
        size === 'md' && 'px-2.5 py-1 text-xs',
        size === 'lg' && 'px-3 py-1.5 text-sm'
      )}
    >
      <span className={clsx('rounded-full', cfg.dot, size === 'lg' ? 'w-2 h-2' : 'w-1.5 h-1.5')} />
      {cfg.label}
    </span>
  )
}
