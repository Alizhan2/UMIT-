import { useState } from 'react'

interface AuthState {
  isAuthenticated: boolean
  isLoading: boolean
  doctorName: string
}

export function useAuth() {
  const [state, setState] = useState<AuthState>({
    isAuthenticated: !!localStorage.getItem('demo_auth'),
    isLoading: false,
    doctorName: localStorage.getItem('doctor_name') ?? '',
  })

  const login = async (email: string, _password: string) => {
    setState((s) => ({ ...s, isLoading: true }))
    await new Promise((r) => setTimeout(r, 600)) // имитация запроса
    localStorage.setItem('demo_auth', '1')
    localStorage.setItem('doctor_name', email)
    setState({ isAuthenticated: true, isLoading: false, doctorName: email })
  }

  const register = async (data: {
    email: string
    password: string
    full_name: string
    specialization?: string
    clinic_name?: string
  }) => {
    setState((s) => ({ ...s, isLoading: true }))
    await new Promise((r) => setTimeout(r, 600))
    localStorage.setItem('demo_auth', '1')
    localStorage.setItem('doctor_name', data.full_name)
    setState({ isAuthenticated: true, isLoading: false, doctorName: data.full_name })
  }

  const logout = () => {
    localStorage.clear()
    setState({ isAuthenticated: false, isLoading: false, doctorName: '' })
  }

  return { ...state, login, register, logout }
}
