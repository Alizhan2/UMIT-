import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import { Dashboard } from './pages/Dashboard'
import { DiagnosticUpload } from './pages/DiagnosticUpload'
import { Results } from './pages/Results'
import { History } from './pages/History'
import { Statistics } from './pages/Statistics'
import { Compare } from './pages/Compare'
import { Login } from './pages/Login'
import { useAuth } from './hooks/useAuth'

const ProtectedLayout: React.FC<{
  children: React.ReactNode
  doctorName: string
  onLogout: () => void
}> = ({ children, doctorName, onLogout }) => (
  <div className="flex min-h-screen">
    <Sidebar doctorName={doctorName} onLogout={onLogout} />
    <main className="flex-1 ml-64 p-7 max-w-[calc(100vw-16rem)]">
      {children}
    </main>
  </div>
)

export const App: React.FC = () => {
  const { isAuthenticated, doctorName, login, register, logout } = useAuth()
  const navigate = useNavigate()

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
    <ProtectedLayout doctorName={doctorName} onLogout={handleLogout}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/analyze" element={<DiagnosticUpload />} />
        <Route path="/results/:id" element={<Results />} />
        <Route path="/history" element={<History />} />
        <Route path="/stats" element={<Statistics />} />
        <Route path="/compare" element={<Compare />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ProtectedLayout>
  )
}
