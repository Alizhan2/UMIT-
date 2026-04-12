import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, FlaskConical, ClipboardList, LogOut,
  Activity, BarChart2, GitCompare, Users, Menu, X, Bell,
} from 'lucide-react'
import clsx from 'clsx'

interface SidebarProps {
  doctorName: string
  onLogout: () => void
  unreadCount?: number
}

const navItems = [
  { to: '/',          label: 'Дашборд',       icon: LayoutDashboard },
  { to: '/analyze',   label: 'Новый анализ',  icon: FlaskConical },
  { to: '/patients',  label: 'Пациенты',       icon: Users },
  { to: '/history',   label: 'История',        icon: ClipboardList },
  { to: '/stats',     label: 'Статистика',     icon: BarChart2 },
  { to: '/compare',   label: 'Сравнение',      icon: GitCompare },
]

export const Sidebar: React.FC<SidebarProps> = ({ doctorName, onLogout, unreadCount = 0 }) => {
  const [open, setOpen] = useState(false)

  const NavContent = () => (
    <>
      {/* Logo */}
      <div className="px-6 py-5 border-b border-surface-700">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-primary-600 flex items-center justify-center shadow-glow-blue shrink-0">
            <Activity className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-white font-semibold text-sm tracking-wide">Umit AI</h1>
            <p className="text-surface-600 text-xs">Диагностика лейкемии</p>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150',
                isActive
                  ? 'bg-primary-600 text-white shadow-glow-blue'
                  : 'text-surface-600 hover:bg-surface-700 hover:text-white'
              )
            }
          >
            <Icon size={18} />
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
          <div className="flex items-center gap-1 ml-2 shrink-0">
            {unreadCount > 0 && (
              <NavLink to="/history" className="relative p-1.5 rounded-lg text-amber-400 hover:bg-surface-700 transition-colors">
                <Bell size={16} />
                <span className="absolute -top-0.5 -right-0.5 w-4 h-4 bg-red-500 text-white text-[9px] font-bold rounded-full flex items-center justify-center">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              </NavLink>
            )}
            <button
              onClick={onLogout}
              title="Выйти"
              className="p-1.5 rounded-lg text-surface-600 hover:text-red-400 hover:bg-surface-700 transition-colors"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </div>
    </>
  )

  return (
    <>
      {/* Mobile hamburger */}
      <button
        onClick={() => setOpen(true)}
        className="lg:hidden fixed top-4 left-4 z-50 p-2 bg-surface-800 border border-surface-700 rounded-xl text-white shadow-lg"
      >
        <Menu size={20} />
      </button>

      {/* Mobile overlay */}
      {open && (
        <div
          className="lg:hidden fixed inset-0 bg-black/60 z-40 backdrop-blur-sm"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Mobile drawer */}
      <aside
        className={clsx(
          'lg:hidden fixed inset-y-0 left-0 w-64 bg-surface-800 border-r border-surface-700 flex flex-col z-50 transition-transform duration-300',
          open ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <button
          onClick={() => setOpen(false)}
          className="absolute top-4 right-4 p-1.5 text-surface-600 hover:text-white"
        >
          <X size={18} />
        </button>
        <NavContent />
      </aside>

      {/* Desktop sidebar */}
      <aside className="hidden lg:flex fixed inset-y-0 left-0 w-64 bg-surface-800 border-r border-surface-700 flex-col z-50">
        <NavContent />
      </aside>
    </>
  )
}
