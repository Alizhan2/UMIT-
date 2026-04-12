import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import { Dashboard } from './pages/Dashboard'
import { DiagnosticUpload } from './pages/DiagnosticUpload'
import { Results } from './pages/Results'
import { History } from './pages/History'
import { Statistics } from './pages/Statistics'
import { Compare } from './pages/Compare'
import { Patients } from './pages/Patients'
import { PatientProfile } from './pages/PatientProfile'
import { Login } from './pages/Login'
import { useAuth } from './hooks/useAuth'
import { diagnosticApi } from './api/client'

const ProtectedLayout: React.FC<{
  children: React.ReactNode
  doctorName: string
  onLogout: () => void
  unreadCount: number
}> = ({ children, doctorName, onLogout, unreadCount }) => (
  <div className="flex min-h-screen">
    <Sidebar doctorName={doctorName} onLogout={onLogout} unreadCount={unreadCount} />
    <main className="flex-1 lg:ml-64 p-4 lg:p-7 pt-16 lg:pt-7 max-w-full">
      {children}
    </main>
  </div>
)

export const App: React.FC = () => {
  const { isAuthenticated, doctorName, login, register, logout } = useAuth()
  const navigate = useNavigate()
  const [unreadCount, setUnreadCount] = useState(0)

  useEffect(() => {
    if (isAuthenticated) {
      diagnosticApi.getHistory(1, 100).then((h) => {
        setUnreadCount(h.items.filter((i) => i.risk_level === 'HIGH').length)
      }).catch(() => {})
    }
  }, [isAuthenticated])

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  if (!isAuthenticated) {
    return (
      <Routes>
        <Route path="/login" element={<Login onLogin={login} onRegister={register} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }

  return (
    <ProtectedLayout doctorName={doctorName} onLogout={handleLogout} unreadCount={unreadCount}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/analyze" element={<DiagnosticUpload />} />
        <Route path="/results/:id" element={<Results />} />
        <Route path="/history" element={<History />} />
        <Route path="/stats" element={<Statistics />} />
        <Route path="/compare" element={<Compare />} />
        <Route path="/patients" element={<Patients />} />
        <Route path="/patients/:id" element={<PatientProfile />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ProtectedLayout>
  )
}
