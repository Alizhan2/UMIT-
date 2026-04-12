export interface CBCInput {
  wbc: number
  rbc: number
  hgb: number
  hct: number
  plt: number
  neut_pct: number
  lymph_pct: number
  mono_pct: number
  eos_pct: number
  baso_pct: number
}

export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'UNAVAILABLE'
export type DeviationStatus = 'NORMAL' | 'LOW' | 'HIGH' | 'CRITICAL_LOW' | 'CRITICAL_HIGH' | 'MISSING'

export interface DiagnosticResponse {
  diagnostic_id: string
  patient_id: string
  leukemia_probability: number
  leukemia_type: string | null
  leukemia_type_label: string | null
  confidence_score: number
  risk_level: RiskLevel
  risk_description: string
  key_findings: string[]
  recommendations: string
  deviation_flags: Record<string, DeviationStatus>
  model_type: string
  model_version: string
  processing_time_ms: number
}

export interface DiagnosticListItem {
  diagnostic_id: string
  patient_id: string
  risk_level: RiskLevel
  confidence_score: number
  leukemia_probability: number
  leukemia_type: string | null
  model_type: string
  created_at: string
}

export interface DiagnosticHistory {
  total: number
  items: DiagnosticListItem[]
}

export interface Doctor {
  id: string
  email: string
  full_name: string
  specialization: string | null
  clinic_name: string | null
  is_active: boolean
  created_at: string
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export type PatientGroup = 'adult' | 'pediatric' | 'pregnant' | 'elderly'

export interface Patient {
  id: string
  iin: string
  full_name: string
  birth_date: string | null
  gender: 'M' | 'F' | null
  doctor_id: string
  notes: string | null
  is_archived: boolean
  created_at: string
  last_risk?: RiskLevel | null
  diagnostics_count?: number
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}
