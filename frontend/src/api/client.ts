import type { ChatMessage, DiagnosticHistory, DiagnosticResponse, Patient, RiskLevel } from '../types'

// ─── Mock DB ────────────────────────────────────────────────────────────────
const MOCK_DB: DiagnosticResponse[] = [
  {
    diagnostic_id: 'a1b2c3d4-0001-0001-0001-000000000001',
    patient_id:    '550e8400-0000-0000-0000-000000000001',
    leukemia_probability: 0.87,
    leukemia_type: 'ALL',
    leukemia_type_label: 'Острый лимфобластный лейкоз (ОЛЛ)',
    confidence_score: 0.91,
    risk_level: 'HIGH',
    risk_description: 'Высокий риск лейкемии. Требуется срочная консультация гематолога.',
    key_findings: [
      'Критически высокий уровень лейкоцитов (WBC 45.2)',
      'Тяжёлая тромбоцитопения (PLT 65)',
      'Лимфоцитоз 82% — признак лимфобластной пролиферации',
      'Анемия: HGB 88 г/л, HCT 26%',
    ],
    recommendations: 'Немедленно направьте пациента на биопсию костного мозга и консультацию гематолога. Требуется госпитализация.',
    deviation_flags: {
      wbc: 'CRITICAL_HIGH', rbc: 'CRITICAL_LOW', hgb: 'CRITICAL_LOW',
      hct: 'CRITICAL_LOW', plt: 'CRITICAL_LOW', neut_pct: 'LOW',
      lymph_pct: 'CRITICAL_HIGH', mono_pct: 'NORMAL', eos_pct: 'NORMAL', baso_pct: 'NORMAL',
    },
    model_type: 'ollama',
    model_version: 'llama3.1:8b',
    processing_time_ms: 1243,
  },
  {
    diagnostic_id: 'a1b2c3d4-0002-0002-0002-000000000002',
    patient_id:    '550e8400-0000-0000-0000-000000000002',
    leukemia_probability: 0.42,
    leukemia_type: null,
    leukemia_type_label: null,
    confidence_score: 0.67,
    risk_level: 'MEDIUM',
    risk_description: 'Выявлены отклонения, требующие дополнительного обследования.',
    key_findings: [
      'Умеренный лейкоцитоз (WBC 14.5)',
      'Лёгкая анемия (HGB 108)',
      'Лимфоцитоз 50%',
    ],
    recommendations: 'Рекомендуется периферический мазок крови и повторный CBC через 2 недели.',
    deviation_flags: {
      wbc: 'HIGH', rbc: 'LOW', hgb: 'LOW',
      hct: 'LOW', plt: 'LOW', neut_pct: 'LOW',
      lymph_pct: 'HIGH', mono_pct: 'NORMAL', eos_pct: 'NORMAL', baso_pct: 'NORMAL',
    },
    model_type: 'ollama',
    model_version: 'llama3.1:8b',
    processing_time_ms: 987,
  },
  {
    diagnostic_id: 'a1b2c3d4-0003-0003-0003-000000000003',
    patient_id:    '550e8400-0000-0000-0000-000000000003',
    leukemia_probability: 0.06,
    leukemia_type: null,
    leukemia_type_label: null,
    confidence_score: 0.94,
    risk_level: 'LOW',
    risk_description: 'Показатели крови в норме. Признаков лейкемии не обнаружено.',
    key_findings: [],
    recommendations: 'Показатели в допустимых пределах. Плановый повторный анализ через 6 месяцев.',
    deviation_flags: {
      wbc: 'NORMAL', rbc: 'NORMAL', hgb: 'NORMAL',
      hct: 'NORMAL', plt: 'NORMAL', neut_pct: 'NORMAL',
      lymph_pct: 'NORMAL', mono_pct: 'NORMAL', eos_pct: 'NORMAL', baso_pct: 'NORMAL',
    },
    model_type: 'proprietary',
    model_version: '1.0.0',
    processing_time_ms: 54,
  },
  {
    diagnostic_id: 'a1b2c3d4-0004-0004-0004-000000000004',
    patient_id:    '550e8400-0000-0000-0000-000000000004',
    leukemia_probability: 0.78,
    leukemia_type: 'CML',
    leukemia_type_label: 'Хронический миелоидный лейкоз (ХМЛ)',
    confidence_score: 0.83,
    risk_level: 'HIGH',
    risk_description: 'Высокий риск лейкемии. Требуется срочная консультация гематолога.',
    key_findings: [
      'WBC 68 — выраженный лейкоцитоз',
      'Нейтрофилия 78% — характерна для ХМЛ',
      'Спленомегалия (данные анамнеза)',
    ],
    recommendations: 'Цитогенетический анализ для выявления Philadelphia хромосомы. Немедленная консультация гематолога.',
    deviation_flags: {
      wbc: 'CRITICAL_HIGH', rbc: 'NORMAL', hgb: 'LOW',
      hct: 'NORMAL', plt: 'HIGH', neut_pct: 'HIGH',
      lymph_pct: 'LOW', mono_pct: 'NORMAL', eos_pct: 'HIGH', baso_pct: 'HIGH',
    },
    model_type: 'ollama',
    model_version: 'llama3.1:8b',
    processing_time_ms: 1102,
  },
  {
    diagnostic_id: 'a1b2c3d4-0005-0005-0005-000000000005',
    patient_id:    '550e8400-0000-0000-0000-000000000005',
    leukemia_probability: 0.11,
    leukemia_type: null,
    leukemia_type_label: null,
    confidence_score: 0.89,
    risk_level: 'LOW',
    risk_description: 'Показатели крови в норме. Признаков лейкемии не обнаружено.',
    key_findings: [],
    recommendations: 'Показатели в допустимых пределах. Плановый повторный анализ через 6 месяцев.',
    deviation_flags: {
      wbc: 'NORMAL', rbc: 'NORMAL', hgb: 'NORMAL',
      hct: 'NORMAL', plt: 'NORMAL', neut_pct: 'NORMAL',
      lymph_pct: 'NORMAL', mono_pct: 'NORMAL', eos_pct: 'NORMAL', baso_pct: 'NORMAL',
    },
    model_type: 'proprietary',
    model_version: '1.0.0',
    processing_time_ms: 48,
  },
]

const MOCK_DATES = [
  '2026-04-12T09:14:00Z',
  '2026-04-11T14:32:00Z',
  '2026-04-11T10:05:00Z',
  '2026-04-10T16:47:00Z',
  '2026-04-09T08:21:00Z',
]

// in-memory store for newly analyzed results
const SESSION_RESULTS: DiagnosticResponse[] = []

const delay = (ms: number) => new Promise((r) => setTimeout(r, ms))

// ─── Mock API ────────────────────────────────────────────────────────────────
export const authApi = {
  login: async (_email: string, _password: string) => { await delay(400) },
  register: async (_data: object) => { await delay(400) },
}

export const diagnosticApi = {
  analyze: async (patientId: string, cbc: Record<string, number>, modelType = 'auto'): Promise<DiagnosticResponse> => {
    await delay(1800) // имитируем работу модели

    const wbc = cbc.wbc ?? 7
    const lymph = cbc.lymph_pct ?? 30
    const plt = cbc.plt ?? 250
    const hgb = cbc.hgb ?? 140

    let probability = 0.05
    if (wbc > 20) probability += 0.35
    if (wbc > 40) probability += 0.25
    if (lymph > 60) probability += 0.20
    if (plt < 100) probability += 0.15
    if (hgb < 100) probability += 0.10
    probability = Math.min(probability, 0.97)

    const risk: 'LOW' | 'MEDIUM' | 'HIGH' =
      probability >= 0.65 ? 'HIGH' : probability >= 0.35 ? 'MEDIUM' : 'LOW'

    const leukemia_type =
      probability >= 0.65
        ? lymph > 70 ? 'ALL' : wbc > 50 ? 'CML' : 'AML'
        : null

    const TYPE_LABELS: Record<string, string> = {
      ALL: 'Острый лимфобластный лейкоз (ОЛЛ)',
      AML: 'Острый миелоидный лейкоз (ОМЛ)',
      CML: 'Хронический миелоидный лейкоз (ХМЛ)',
    }

    const flagField = (key: string, val: number, lo: number, hi: number) => {
      if (val < lo * 0.5) return 'CRITICAL_LOW'
      if (val < lo) return 'LOW'
      if (val > hi * 2) return 'CRITICAL_HIGH'
      if (val > hi) return 'HIGH'
      return 'NORMAL'
    }

    const result: DiagnosticResponse = {
      diagnostic_id: `demo-${Date.now()}`,
      patient_id: patientId,
      leukemia_probability: probability,
      leukemia_type,
      leukemia_type_label: leukemia_type ? TYPE_LABELS[leukemia_type] : null,
      confidence_score: Math.min(0.99, 0.6 + Math.abs(probability - 0.5) * 0.7),
      risk_level: risk,
      risk_description:
        risk === 'HIGH'
          ? 'Высокий риск лейкемии. Требуется срочная консультация гематолога.'
          : risk === 'MEDIUM'
          ? 'Выявлены отклонения, требующие дополнительного обследования.'
          : 'Показатели крови в норме. Признаков лейкемии не обнаружено.',
      key_findings:
        risk !== 'LOW'
          ? [
              wbc > 20 ? `Лейкоцитоз: WBC ${wbc}` : '',
              lymph > 60 ? `Лимфоцитоз: ${lymph}%` : '',
              plt < 100 ? `Тромбоцитопения: PLT ${plt}` : '',
              hgb < 110 ? `Анемия: HGB ${hgb} г/л` : '',
            ].filter(Boolean)
          : [],
      recommendations:
        risk === 'HIGH'
          ? 'Немедленно направьте пациента на биопсию костного мозга и консультацию гематолога.'
          : risk === 'MEDIUM'
          ? 'Рекомендуется периферический мазок крови и повторный CBC через 2 недели.'
          : 'Показатели в допустимых пределах. Плановый повторный анализ через 6 месяцев.',
      deviation_flags: {
        wbc:       flagField('wbc',       cbc.wbc       ?? 7,   4,   11),
        rbc:       flagField('rbc',       cbc.rbc       ?? 4.5, 3.8, 5.8),
        hgb:       flagField('hgb',       cbc.hgb       ?? 140, 115, 175),
        hct:       flagField('hct',       cbc.hct       ?? 43,  35,  52),
        plt:       flagField('plt',       cbc.plt       ?? 250, 150, 400),
        neut_pct:  flagField('neut_pct',  cbc.neut_pct  ?? 60,  45,  75),
        lymph_pct: flagField('lymph_pct', cbc.lymph_pct ?? 30,  20,  45),
        mono_pct:  flagField('mono_pct',  cbc.mono_pct  ?? 5,   2,   10),
        eos_pct:   flagField('eos_pct',   cbc.eos_pct   ?? 2,   1,   6),
        baso_pct:  flagField('baso_pct',  cbc.baso_pct  ?? 0.5, 0,   1.5),
      },
      model_type: modelType === 'proprietary' ? 'proprietary' : 'ollama',
      model_version: modelType === 'proprietary' ? '1.0.0' : 'llama3.1:8b',
      processing_time_ms: 900 + Math.random() * 800,
    }

    SESSION_RESULTS.unshift(result)
    return result
  },

  getHistory: async (_page = 1, _pageSize = 20): Promise<DiagnosticHistory> => {
    await delay(300)
    const all = [
      ...SESSION_RESULTS,
      ...MOCK_DB.map((d, i) => ({ ...d, created_at: MOCK_DATES[i] ?? MOCK_DATES[0] })),
    ]
    return {
      total: all.length,
      items: all.map((d) => ({
        diagnostic_id:       d.diagnostic_id,
        patient_id:          d.patient_id,
        risk_level:          d.risk_level,
        confidence_score:    d.confidence_score,
        leukemia_probability: d.leukemia_probability,
        leukemia_type:       d.leukemia_type,
        model_type:          d.model_type,
        created_at:          (d as DiagnosticResponse & { created_at?: string }).created_at
                             ?? new Date().toISOString(),
      })),
    }
  },

  getById: async (id: string): Promise<DiagnosticResponse> => {
    await delay(200)
    const found =
      SESSION_RESULTS.find((r) => r.diagnostic_id === id) ??
      MOCK_DB.find((r) => r.diagnostic_id === id)
    if (!found) throw new Error('Not found')
    return found
  },
}

// ─── Mock Patients ────────────────────────────────────────────────────────────
const MOCK_PATIENTS: Patient[] = [
  {
    id: '550e8400-0000-0000-0000-000000000001',
    iin: '920315301234',
    full_name: 'Айгерим Бекова',
    birth_date: '1992-03-15',
    gender: 'F',
    doctor_id: 'doc-1',
    notes: 'Жалобы на усталость, бледность. Направлена гематологом.',
    is_archived: false,
    created_at: '2026-04-01T10:00:00Z',
    last_risk: 'HIGH',
    diagnostics_count: 3,
  },
  {
    id: '550e8400-0000-0000-0000-000000000002',
    iin: '851120450678',
    full_name: 'Серик Жумабеков',
    birth_date: '1985-11-20',
    gender: 'M',
    doctor_id: 'doc-1',
    notes: null,
    is_archived: false,
    created_at: '2026-04-03T09:00:00Z',
    last_risk: 'MEDIUM',
    diagnostics_count: 2,
  },
  {
    id: '550e8400-0000-0000-0000-000000000003',
    iin: '001205560012',
    full_name: 'Дамир Сейтов',
    birth_date: '2000-12-05',
    gender: 'M',
    doctor_id: 'doc-1',
    notes: 'Педиатрический пациент, плановый осмотр',
    is_archived: false,
    created_at: '2026-04-05T14:00:00Z',
    last_risk: 'LOW',
    diagnostics_count: 1,
  },
  {
    id: '550e8400-0000-0000-0000-000000000004',
    iin: '780904301122',
    full_name: 'Нурлан Касымов',
    birth_date: '1978-09-04',
    gender: 'M',
    doctor_id: 'doc-1',
    notes: null,
    is_archived: false,
    created_at: '2026-04-07T11:00:00Z',
    last_risk: 'HIGH',
    diagnostics_count: 2,
  },
  {
    id: '550e8400-0000-0000-0000-000000000005',
    iin: '950622450033',
    full_name: 'Алия Муратова',
    birth_date: '1995-06-22',
    gender: 'F',
    doctor_id: 'doc-1',
    notes: null,
    is_archived: false,
    created_at: '2026-04-09T16:00:00Z',
    last_risk: 'LOW',
    diagnostics_count: 1,
  },
]

const SESSION_PATIENTS: Patient[] = []

export const patientsApi = {
  getAll: async (): Promise<Patient[]> => {
    await delay(300)
    return [...SESSION_PATIENTS, ...MOCK_PATIENTS]
  },

  getById: async (id: string): Promise<Patient> => {
    await delay(200)
    const found = [...SESSION_PATIENTS, ...MOCK_PATIENTS].find((p) => p.id === id)
    if (!found) throw new Error('Patient not found')
    return found
  },

  create: async (data: Omit<Patient, 'id' | 'created_at' | 'doctor_id' | 'diagnostics_count' | 'last_risk'>): Promise<Patient> => {
    await delay(400)
    const patient: Patient = {
      ...data,
      id: `new-${Date.now()}`,
      doctor_id: 'doc-1',
      created_at: new Date().toISOString(),
      diagnostics_count: 0,
      last_risk: null,
    }
    SESSION_PATIENTS.unshift(patient)
    return patient
  },

  updateNotes: async (id: string, notes: string): Promise<void> => {
    await delay(200)
    const p = [...SESSION_PATIENTS, ...MOCK_PATIENTS].find((x) => x.id === id)
    if (p) p.notes = notes
  },

  getDiagnostics: async (patientId: string): Promise<(DiagnosticResponse & { created_at: string })[]> => {
    await delay(300)
    const all = [
      ...SESSION_RESULTS,
      ...MOCK_DB.map((d, i) => ({ ...d, created_at: MOCK_DATES[i] ?? MOCK_DATES[0] })),
    ]
    return all.filter((d) => d.patient_id === patientId) as (DiagnosticResponse & { created_at: string })[]
  },
}

// ─── Mock Chat ────────────────────────────────────────────────────────────────
const CHAT_SESSIONS: Record<string, ChatMessage[]> = {}

const AI_RESPONSES: Record<string, string[]> = {
  default: [
    'На основе показателей CBC вижу значительные отклонения. Рекомендую срочную консультацию гематолога.',
    'Уровень лейкоцитов указывает на активный патологический процесс. Необходима дифференциальная диагностика.',
    'Тромбоцитопения в сочетании с лимфоцитозом — характерная картина для лимфобластного лейкоза.',
  ],
  explain: [
    'WBC 45.2 — это лейкоцитоз, в 4 раза выше нормы. Такое резкое повышение может указывать на бластный криз.',
    'PLT 65 — тромбоцитопения. Тромбоциты вытесняются опухолевыми клетками из костного мозга.',
    'Lymph 82% — лимфоцитоз. При ОЛЛ костный мозг заполняется незрелыми лимфобластами.',
  ],
  next: [
    'Следующий шаг: биопсия костного мозга. Это золотой стандарт диагностики лейкемии.',
    'Рекомендую: иммунофенотипирование, цитогенетика (Philadelphia хромосома), МРТ головного мозга.',
    'Немедленно направьте пациента в онкогематологическое отделение. Время критично при ОЛЛ.',
  ],
  prognosis: [
    'При ОЛЛ у взрослых 5-летняя выживаемость 40-50% при стандартной терапии. У детей — до 90%.',
    'Прогноз зависит от цитогенетики. Philadelphia-позитивный ОЛЛ требует иматиниба.',
    'Ранняя диагностика критична. Полная ремиссия достигается в 80-90% случаев при своевременном лечении.',
  ],
}

export const chatApi = {
  getMessages: async (diagnosticId: string): Promise<ChatMessage[]> => {
    await delay(200)
    return CHAT_SESSIONS[diagnosticId] ?? []
  },

  sendMessage: async (diagnosticId: string, content: string): Promise<ChatMessage> => {
    await delay(1200 + Math.random() * 800)

    if (!CHAT_SESSIONS[diagnosticId]) CHAT_SESSIONS[diagnosticId] = []

    const userMsg: ChatMessage = {
      id: `msg-${Date.now()}-u`,
      role: 'user',
      content,
      created_at: new Date().toISOString(),
    }
    CHAT_SESSIONS[diagnosticId].push(userMsg)

    const lower = content.toLowerCase()
    let pool = AI_RESPONSES.default
    if (lower.includes('объясн') || lower.includes('что значат')) pool = AI_RESPONSES.explain
    else if (lower.includes('дальше') || lower.includes('следующ')) pool = AI_RESPONSES.next
    else if (lower.includes('прогноз') || lower.includes('выживаем')) pool = AI_RESPONSES.prognosis

    const aiContent = pool[Math.floor(Math.random() * pool.length)]
    const aiMsg: ChatMessage = {
      id: `msg-${Date.now()}-a`,
      role: 'assistant',
      content: aiContent,
      created_at: new Date().toISOString(),
    }
    CHAT_SESSIONS[diagnosticId].push(aiMsg)
    return aiMsg
  },
}
