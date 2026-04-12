import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Activity, AlertCircle, Eye, EyeOff, Loader2 } from 'lucide-react'
import clsx from 'clsx'

interface LoginProps {
  onLogin: (email: string, password: string) => Promise<void>
  onRegister: (data: {
    email: string
    password: string
    full_name: string
    specialization?: string
    clinic_name?: string
  }) => Promise<void>
}

export const Login: React.FC<LoginProps> = ({ onLogin, onRegister }) => {
  const navigate = useNavigate()
  const [tab, setTab] = useState<'login' | 'register'>('login')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Form fields
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [specialization, setSpecialization] = useState('')
  const [clinicName, setClinicName] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      if (tab === 'login') {
        await onLogin(email, password)
      } else {
        await onRegister({ email, password, full_name: fullName, specialization, clinic_name: clinicName })
      }
      navigate('/')
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        'Ошибка. Проверьте данные и попробуйте снова.'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface-900 flex">
      {/* Left panel */}
      <div className="hidden lg:flex lg:w-1/2 bg-surface-800 border-r border-surface-700 flex-col justify-between p-10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary-600 flex items-center justify-center shadow-glow-blue">
            <Activity className="w-5 h-5 text-white" />
          </div>
          <span className="text-white font-bold text-lg">Umit AI</span>
        </div>

        <div className="space-y-6">
          <div className="space-y-3">
            {[
              { pct: '94%', label: 'Sensitivity' },
              { pct: '91%', label: 'Specificity' },
              { pct: '96%', label: 'AUC-ROC' },
            ].map(({ pct, label }) => (
              <div key={label} className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-2xl bg-primary-600/20 border border-primary-500/30 flex items-center justify-center">
                  <span className="text-primary-400 font-bold text-xs">{pct}</span>
                </div>
                <span className="text-white/60 text-sm">{label} диагностической модели</span>
              </div>
            ))}
          </div>
          <blockquote className="text-white/40 text-sm leading-relaxed border-l-2 border-primary-500/30 pl-4">
            "Умит АИ помогает нам быстрее выявлять пациентов с высоким риском и направлять их к гематологу."
            <br />
            <span className="text-white/25 text-xs mt-1 inline-block">— Врач-онколог, Алматы</span>
          </blockquote>
        </div>

        <p className="text-surface-600 text-xs">
          Медицинская платформа для AI-диагностики лейкемии.<br />
          MVP работает в реальных поликлиниках Казахстана.
        </p>
      </div>

      {/* Right panel */}
      <div className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-sm space-y-6 animate-slide-up">
          {/* Logo mobile */}
          <div className="flex lg:hidden items-center gap-3 justify-center mb-2">
            <div className="w-9 h-9 rounded-xl bg-primary-600 flex items-center justify-center">
              <Activity className="w-5 h-5 text-white" />
            </div>
            <span className="text-white font-bold">Umit AI</span>
          </div>

          <div className="text-center">
            <h1 className="text-2xl font-bold text-white">
              {tab === 'login' ? 'Вход в систему' : 'Регистрация'}
            </h1>
            <p className="text-surface-600 text-sm mt-1">
              {tab === 'login'
                ? 'Введите данные вашего аккаунта'
                : 'Создайте медицинский аккаунт'}
            </p>
          </div>

          {/* Tabs */}
          <div className="flex bg-surface-800 border border-surface-700 rounded-xl p-1">
            {(['login', 'register'] as const).map((t) => (
              <button
                key={t}
                onClick={() => { setTab(t); setError(null) }}
                className={clsx(
                  'flex-1 py-2 text-sm font-medium rounded-lg transition-all',
                  tab === t ? 'bg-primary-600 text-white shadow-glow-blue' : 'text-surface-600 hover:text-white'
                )}
              >
                {t === 'login' ? 'Войти' : 'Регистрация'}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {tab === 'register' && (
              <div>
                <label className="block text-xs text-surface-600 mb-1.5 font-medium">ФИО врача</label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Иванов Иван Иванович"
                  className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
                />
              </div>
            )}

            <div>
              <label className="block text-xs text-surface-600 mb-1.5 font-medium">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="doctor@hospital.kz"
                className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
              />
            </div>

            <div>
              <label className="block text-xs text-surface-600 mb-1.5 font-medium">Пароль</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Минимум 8 символов"
                  className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl px-3.5 py-2.5 pr-10 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-surface-600 hover:text-white transition-colors"
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {tab === 'register' && (
              <>
                <div>
                  <label className="block text-xs text-surface-600 mb-1.5 font-medium">
                    Специализация
                  </label>
                  <input
                    value={specialization}
                    onChange={(e) => setSpecialization(e.target.value)}
                    placeholder="Онколог / Гематолог"
                    className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
                  />
                </div>
                <div>
                  <label className="block text-xs text-surface-600 mb-1.5 font-medium">
                    Клиника / Больница
                  </label>
                  <input
                    value={clinicName}
                    onChange={(e) => setClinicName(e.target.value)}
                    placeholder="Городская больница №1"
                    className="w-full bg-surface-800 border border-surface-700 text-white text-sm rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600"
                  />
                </div>
              </>
            )}

            {error && (
              <div className="flex items-start gap-2.5 bg-red-500/10 border border-red-500/30 rounded-xl px-3.5 py-3">
                <AlertCircle size={15} className="text-red-400 mt-0.5 shrink-0" />
                <p className="text-red-400 text-xs">{error}</p>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 py-2.5 bg-primary-600 hover:bg-primary-500 disabled:opacity-60 text-white text-sm font-semibold rounded-xl transition-all shadow-glow-blue"
            >
              {loading ? <Loader2 size={15} className="animate-spin" /> : null}
              {tab === 'login' ? 'Войти' : 'Создать аккаунт'}
            </button>
          </form>

          <p className="text-center text-xs text-surface-600">
            Umit AI — только для авторизованного медицинского персонала
          </p>
        </div>
      </div>
    </div>
  )
}
