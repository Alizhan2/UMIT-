import { NavLink } from 'react-router-dom'
import { LayoutDashboard, FlaskConical, ClipboardList, LogOut, Activity, BarChart2, GitCompare } from 'lucide-react'
import clsx from 'clsx'

interface SidebarProps {
  doctorName: string
  onLogout: () => void
}

const navItems = [
  { to: '/',          label: 'Дашборд',       icon: LayoutDashboard },
  { to: '/analyze',   label: 'Новый анализ',  icon: FlaskConical },
  { to: '/history',   label: 'История',        icon: ClipboardList },
  { to: '/stats',     label: 'Статистика',     icon: BarChart2 },
  { to: '/compare',   label: 'Сравнение',      icon: GitCompare },
]

export const Sidebar: React.FC<SidebarProps> = ({ doctorName, onLogout }) => {
  return (
    <aside className="fixed inset-y-0 left-0 w-64 bg-surface-800 border-r border-surface-700 flex flex-col z-50">
      {/* Logo */}
      <div className="px-6 py-5 border-b border-surface-700">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-primary-600 flex items-center justify-center shadow-glow-blue">
            <Activity className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-white font-semibold text-sm tracking-wide">Umit AI</h1>
            <p className="text-surface-600 text-xs">Диагностика лейкемии</p>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150',
                isActive
                  ? 'bg-primary-600 text-white shadow-glow-blue'
                  : 'text-surface-600 hover:bg-surface-700 hover:text-white'
              )
            }
          >
            <Icon className="w-4.5 h-4.5" size={18} />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Doctor badge */}
      <div className="px-3 py-4 border-t border-surface-700">
        <div className="flex items-center justify-between px-3 py-2.5 rounded-lg bg-surface-700/50">
          <div className="min-w-0">
            <p className="text-white text-sm font-medium truncate">{doctorName || 'Доктор'}</p>
            <p className="text-surface-600 text-xs">Врач</p>
          </div>
          <button
            onClick={onLogout}
            title="Выйти"
            className="ml-2 p-1.5 rounded-lg text-surface-600 hover:text-risk-high hover:bg-surface-700 transition-colors"
          >
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </aside>
  )
}
