# CLAUDE.md — Umit AI

> Главный контекст для Claude Code. Читай полностью перед любым изменением кода.
> Версия 2.0 — написан на основе реального анализа всей кодовой базы.

---

## Что такое Umit AI

Медицинская платформа AI-диагностики лейкемии. Анализирует данные общего анализа
крови (CBC) и выдаёт вероятность лейкемии, тип и рекомендации врачу.
MVP работает в реальных поликлиниках Казахстана.

**Сооснователи:**
- Ermukhan Talapov — CEO, MedTech / etalapov0@gmail.com
- Arustan Almat — CTO, AI-инженер / arustanov.almat.development@gmail.com / @ArustanTarus

---

## Реальная архитектура (что существует в коде)

```
umit-ai/
├── CLAUDE.md
├── pyproject.toml               ← Poetry, Python 3.11
├── docker-compose.yml           ← postgres + ollama + backend + frontend
├── .env.example
│
├── backend/

│   ├── api/
│   │   ├── main.py              ← FastAPI app, CORS, /health endpoint
│   │   └── routes/
│   │       ├── auth.py          ← POST /register /login /refresh
│   │       └── diagnostic.py   ← POST /analyze GET /history GET /{id}
│   ├── api/schemas/
│   │   ├── auth.py              ← RegisterRequest, LoginRequest, TokenResponse
│   │   └── diagnostic.py       ← CBCInput, DiagnosticRequest, DiagnosticResponse
│   ├── auth/
│   │   └── jwt_handler.py      ← bcrypt + JWT (python-jose), access + refresh
│   ├── config.py                ← pydantic-settings, читает .env
│   ├── db/
│   │   ├── __init__.py          ← engine, SessionLocal, get_db()
│   │   └── models.py            ← Doctor, DiagnosticRecord (SQLAlchemy 2.0)
│   └── diagnostic/
│       ├── pipeline.py          ← validate → normalize → inference → format → persist
│       ├── preprocessor.py      ← validate_cbc, normalize_cbc, compute_deviation_flags
│       └── result_formatter.py  ← DiagnosticResult dataclass, format_result()
│
├── backend/models/
│   ├── ollama_client.py         ← httpx async, stream=False, format="json"
│   ├── router.py                ← ModelType enum, ModelRouter, AUTO strategy
│   └── proprietary/
│       └── __init__.py          ← ProprietaryModel (torch.load), graceful fallback
│
├── frontend/                    ← React 18 + TypeScript + Vite + TailwindCSS
│   ├── src/
│   │   ├── App.tsx              ← routing, ProtectedLayout, useAuth hook
│   │   ├── api/client.ts        ← ⚠ MOCK API (не реальный backend!)
│   │   ├── hooks/useAuth.ts     ← ⚠ localStorage auth (не реальный JWT!)
│   │   ├── pages/
│   │   │   ├── Login.tsx        ← register + login tabs
│   │   │   ├── Dashboard.tsx    ← статистика + recharts + последние анализы
│   │   │   ├── DiagnosticUpload.tsx ← форма CBC 10 полей + demo-кнопка
│   │   │   ├── Results.tsx      ← radar + deviation flags + PDF export
│   │   │   ├── History.tsx      ← таблица с пагинацией и поиском
│   │   │   ├── Statistics.tsx   ← pie/bar/radial charts recharts
│   │   │   └── Compare.tsx      ← side-by-side сравнение двух анализов
│   │   ├── components/
│   │   │   ├── Sidebar.tsx      ← nav, doctor badge, logout
│   │   │   ├── CBCChart.tsx     ← RadarChart по deviation_flags
│   │   │   ├── ConfidenceGauge.tsx ← SVG arc gauge
│   │   │   ├── RiskBadge.tsx    ← LOW / MEDIUM / HIGH / UNAVAILABLE
│   │   │   └── StatCard.tsx     ← метрика + иконка + тренд
│   │   ├── types/index.ts       ← CBCInput, DiagnosticResponse, RiskLevel...
│   │   └── utils/pdfReport.ts  ← jsPDF + autoTable, PDF-отчёт врача
│   └── tailwind.config.js       ← primary, risk-{low/medium/high}, surface
│
├── ml/
│   ├── training/
│   │   ├── train.py             ← LeukemiaClassifier MLP [128,64,32], PyTorch
│   │   ├── data_loader.py       ← CBCDataset, WeightedRandomSampler, augmentation
│   │   └── config.yaml          ← epochs=100, lr=1e-3, AdamW, cosine scheduler
│   └── evaluation/
│       └── metrics.py           ← sensitivity, specificity, AUC-ROC, F1, CLI
│
└── tests/
    ├── fixtures/sample_cbc.json ← normal / high_risk_all / medium_risk
    └── unit/
        ├── test_preprocessor.py ← validate, normalize, deviation_flags (есть!)
        ├── test_result_formatter.py (есть!)
        └── test_metrics.py      ← sensitivity, specificity, f1, auc_roc (есть!)
```

---

## КРИТИЧНО: что сейчас не подключено

**Frontend использует полностью синтетический MOCK API.**
`frontend/src/api/client.ts` — никаких реальных HTTP-запросов к backend нет.

Чтобы подключить реальный backend:
1. `authApi.login` → `POST /api/v1/auth/login`, сохранить токены
2. `diagnosticApi.analyze` → `POST /api/v1/diagnostic/analyze`
3. `useAuth.ts` → читать JWT из response, хранить в memory + httpOnly cookie
4. Добавить axios interceptor для `Authorization: Bearer <token>`
5. Refresh token при 401 автоматически

---

## Технологический стек

| Слой | Технология | Версия |
|------|-----------|--------|
| Backend API | FastAPI + Uvicorn | Python 3.11 |
| ORM | SQLAlchemy 2.0 + Alembic | PostgreSQL 15 |
| Auth | JWT (python-jose) + bcrypt (passlib) | — |
| AI Inference | Ollama (httpx async) + PyTorch | llama3.1:8b / deepseek-r1:14b |
| Frontend | React + TypeScript + Vite | 18.3 / 5.x |
| Стили | TailwindCSS | 3.4 |
| Charts | Recharts | 2.x |
| PDF | jsPDF + jspdf-autotable | 4.x |
| Тесты backend | pytest + pytest-asyncio | 8.x |
| Тесты frontend | Vitest | 1.x |
| Контейнеры | Docker + docker-compose | — |

---

## Медицинский контекст — обязательно к прочтению

**Это медицинская система. Любая ошибка — вред пациенту.**

Нарушать нельзя:
1. `confidence_score` обязателен в каждом `DiagnosticResult` — не удалять
2. Каждый диагностический запрос логируется в БД — логирование не отключать
3. Пороговые значения модели не менять без CTO (sensitivity ≥ 0.90 и т.д.)
4. Данные пациента не логировать — только `patient_id` UUID
5. `DiagnosticRecord` в БД не удалять — медицинский аудит

**CBC поля которые мы анализируем:**

```python
REQUIRED_CBC_FIELDS = [
    "wbc",       # Лейкоциты (10⁹/л),    норма [4.0, 11.0]
    "rbc",       # Эритроциты (10¹²/л),  норма [3.8, 5.8]
    "hgb",       # Гемоглобин (г/л),      норма [115.0, 175.0]
    "hct",       # Гематокрит (%),        норма [35.0, 52.0]
    "plt",       # Тромбоциты (10⁹/л),   норма [150.0, 400.0]
    "neut_pct",  # Нейтрофилы (%),       норма [45.0, 75.0]
    "lymph_pct", # Лимфоциты (%),        норма [20.0, 45.0]
    "mono_pct",  # Моноциты (%),         норма [2.0, 10.0]
    "eos_pct",   # Эозинофилы (%),       норма [1.0, 6.0]
    "baso_pct",  # Базофилы (%),         норма [0.0, 1.5]
]
```

---

## Соглашения по коду

### Python

```python
# snake_case — переменные/функции, PascalCase — классы, UPPER_SNAKE — константы
# Типизация ОБЯЗАТЕЛЬНА везде (mypy strict)

def analyze_blood_sample(
    sample_data: BloodSampleDTO,
    model_type: ModelType = ModelType.AUTO,
) -> DiagnosticResult:
    """
    Docstring обязателен для всех публичных функций.

    Args:
        sample_data: Данные анализа крови
        model_type: Какую модель использовать

    Returns:
        DiagnosticResult с полным результатом

    Raises:
        ValueError: если валидация CBC не прошла
        RuntimeError: если модель недоступна
    """
```

### TypeScript / React

```typescript
// Never use `any`. Только functional components. Explicit interface для props.
// Tailwind классы — не инлайн стили (кроме динамических значений вроде width).

interface DiagnosticResultProps {
  result: DiagnosticResponse
  confidenceThreshold: number
  onReview: (id: string) => void
}

const DiagnosticResult: React.FC<DiagnosticResultProps> = ({
  result,
  confidenceThreshold,
  onReview,
}) => { ... }
```

### Tailwind — кастомные токены из tailwind.config.js

```
primary-{50-950}  — синий, основной бренд (#2563eb = primary-600)
risk-low           — #10b981 (изумрудный)
risk-medium        — #f59e0b (янтарный)
risk-high          — #ef4444 (красный)
surface-{600-900}  — тёмные поверхности (900 = #0f172a, фон)
shadow-glow-blue   — свечение для primary кнопок
```

### Git ветки и коммиты

```
feat/patient-profile    — новая страница профиля пациента
fix/auth-refresh-token  — исправление refresh
ml/improve-sensitivity  — работа с моделью
refactor/api-client     — рефакторинг без изменения поведения

# Commit format:
feat(patient): add profile page with CBC history chart
fix(auth): handle expired refresh token automatically
ml(training): increase batch size, add noise augmentation
feat(api): replace mock client with real backend calls
```

---

## Как запустить

```bash
# Клонировать
git clone <repo> && cd umit-ai
cp .env.example .env    # заполни DATABASE_URL и JWT_SECRET_KEY

# Инфраструктура
docker-compose up -d postgres ollama

# Backend
cd backend
alembic upgrade head
uvicorn backend.api.main:app --reload --port 8000

# Frontend
cd frontend && npm install && npm run dev   # → http://localhost:5173

# Ollama модель
ollama pull llama3.1:8b      # быстрее
ollama pull deepseek-r1:14b  # точнее (используется в Java-прототипе)

# Тесты
pytest                        # backend
cd frontend && npm run test   # vitest
```

---

## Переменные окружения

```env
ENVIRONMENT=development
DATABASE_URL=postgresql://umit:umit_pass@localhost:5432/umit_db
JWT_SECRET_KEY=<минимум 32 символа случайной строки>
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
OLLAMA_TIMEOUT=120
PROPRIETARY_MODEL_PATH=./ml/models/current/
MODEL_VERSION=1.0.0
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
LOG_LEVEL=INFO
```

Никогда не коммитить `.env`. Никогда не логировать `JWT_SECRET_KEY`.

---

## Метрики качества модели

При любом изменении модели или порогов:

```bash
python ml/evaluation/metrics.py --model ollama --test-set ml/data/test_set.json
python ml/evaluation/metrics.py --model proprietary --test-set ml/data/test_set.json
```

| Метрика | Минимум | Не снижать без CTO |
|---------|---------|---------------------|
| Sensitivity (Recall) | 0.90 | критично — пропуск болезни = вред |
| Specificity | 0.85 | — |
| AUC-ROC | 0.92 | — |
| F1-Score | 0.88 | — |

---

## Покрытие тестами (минимум)

```
diagnostic/pipeline.py      — 90%
diagnostic/preprocessor.py  — 90%  (unit тесты уже написаны)
models/router.py             — 85%
auth/jwt_handler.py          — 95%
```

Не мержить PR без тестов на код в `diagnostic/` или `models/`.

---

## Роадмап интерфейсов — что строить дальше

### 01 · Профиль пациента [КРИТИЧНО]

**Маршрут:** `/patients/:patientId`
**Ветка:** `feat/patient-profile`

Сейчас пациент — только UUID. Нужна полноценная карточка.

**Backend — добавить таблицу:**
```python
# backend/db/models.py
class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    iin: Mapped[str] = mapped_column(String(12), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(1))   # M / F
    doctor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("doctors.id"))
    notes: Mapped[str | None] = mapped_column(Text)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**Frontend — компоненты:**
- `PatientProfile.tsx` — главная страница
- `CBCTrendChart.tsx` — recharts LineChart, оси X = дата, Y = WBC/HGB/PLT
- Индикатор тренда: риск за последние 3 анализа (улучшается / стабильно / ухудшается)
- Поле заметок врача — `PATCH /api/v1/patients/:id/notes`

---

### 02 · AI-чат с контекстом анализа [КРИТИЧНО]

**Маршрут:** `/results/:id/chat` (или боковая панель на странице Results)
**Ветка:** `feat/diagnostic-chat`

Врач видит результат и может спросить у AI "что значат эти цифры?".
Аналог Java `EchoChatPage`, но с контекстом конкретного диагноза.

**Backend:**
```python
# backend/api/routes/chat.py
# POST /api/v1/chat/{diagnostic_id}/message
# Загружает DiagnosticRecord → строит системный промпт с CBC → стримит от Ollama
# Сохраняет историю в таблице chat_messages

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[uuid.UUID]
    diagnostic_id: Mapped[uuid.UUID]   # FK diagnostic_records.id
    role: Mapped[str]                  # user / assistant
    content: Mapped[str]
    created_at: Mapped[datetime]
```

**Системный промпт строить так:**
```python
CHAT_SYSTEM_PROMPT = """
Ты медицинский AI-ассистент Umit. Помогаешь онкологу интерпретировать результаты.

Результат диагностики:
- Вероятность лейкемии: {probability}%
- Риск: {risk_level}
- Тип: {leukemia_type}
- Ключевые находки: {key_findings}

CBC данные пациента:
{cbc_values}

Отвечай кратко, по-русски, без лишних оговорок.
"""
```

**Frontend — интерфейс:**
- Список сообщений с аватарами (врач / AI)
- Стриминг ответа буква за буквой через `ReadableStream`
- Quick reply кнопки: "Что делать дальше?", "Объясни отклонения", "Каков прогноз?"
- Кнопка "Стоп" для прерывания генерации

---

### 03 · Загрузка CBC из файла [ВАЖНО]

**Ветка:** `feat/cbc-file-upload`

Вместо ввода 10 полей вручную — загрузка PDF/CSV из лаборатории.

**Backend:**
```python
# POST /api/v1/upload/cbc
# Принимает multipart/form-data с файлом
# Парсит через pdfplumber (PDF) или pandas (CSV)
# Возвращает: {"parsed": {"wbc": 7.5, ...}, "missing": ["hct"], "raw": "..."}
```

**Frontend — три шага:**
1. Drag-and-drop зона (компонент `CBCFileUpload.tsx`)
2. Предпросмотр: зелёный = распознано, жёлтый = неуверен, серый = пропущено
3. Ручная коррекция пропущенных полей перед отправкой

Добавить в `DiagnosticUpload.tsx` переключатель: "Ввести вручную / Загрузить файл"

---

### 04 · Реестр пациентов [ВАЖНО]

**Маршрут:** `/patients`
**Ветка:** `feat/patients-registry`

В sidebar добавить пункт "Пациенты" (иконка `Users` из lucide-react).

**Таблица:** Имя · ИИН · Последний анализ · Риск · Добавлен · Действия
**Действия:** Открыть профиль · Новый анализ · Архивировать

Поиск по имени и ИИН в реальном времени (debounce 300ms).
Экспорт списка в CSV через нативный `Blob` + `URL.createObjectURL`.

---

### 05 · Панель администратора [ВАЖНО]

**Маршрут:** `/admin`
**Ветка:** `feat/admin-panel`

Добавить роль в `Doctor`:
```python
role: Mapped[str] = mapped_column(String(20), default="doctor")  # doctor | admin
```

Страница только для `admin`. Что показывает:
- Таблица врачей клиники: имя, email, анализов за неделю, статус
- Сводная статистика по клинике за месяц
- Аудит-лог: последние диагностики всех врачей с фильтром по врачу
- Кнопки: активировать / деактивировать аккаунт врача (`PATCH /api/v1/admin/doctors/:id`)

---

### 06 · Референсные диапазоны по группам [УЛУЧШЕНИЕ]

**Ветка:** `feat/reference-ranges`

Сейчас нормы захардкожены для взрослых. Добавить группы:

```python
# backend/diagnostic/preprocessor.py
CBC_REFERENCE_RANGES_BY_GROUP: dict[str, dict[str, tuple[float, float]]] = {
    "adult":     {"wbc": (4.0, 11.0), "hgb": (115.0, 175.0), ...},
    "pediatric": {"wbc": (5.0, 14.5), "hgb": (110.0, 160.0), ...},
    "pregnant":  {"wbc": (6.0, 16.0), "hgb": (110.0, 145.0), ...},
    "elderly":   {"wbc": (3.5, 10.5), "hgb": (110.0, 170.0), ...},
}
```

В `DiagnosticRequest` добавить поле `patient_group: str = "adult"`.
В форме DiagnosticUpload — переключатель группы.
В placeholder каждого поля показывать норму выбранной группы.

---

### 07 · Уведомления и очередь просмотра [УЛУЧШЕНИЕ]

**Ветка:** `feat/notifications`

Поле `is_reviewed` в `DiagnosticRecord` уже есть! Нужно только UI.

**Dashboard** — блок "Требует внимания":
```typescript
// Все HIGH-risk анализы с is_reviewed=false
// Показывать в начале дашборда красной карточкой
```

**Sidebar** — колокольчик (`Bell` из lucide-react) с числом непросмотренных.
**Endpoint:** `PATCH /api/v1/diagnostic/:id/review` — ставит `is_reviewed=True`.

Опционально: email при HIGH-risk результате (добавить в `.env` `SMTP_HOST`).

---

### 08 · PWA и мобильная адаптация [БУДУЩЕЕ]

**Ветка:** `feat/mobile-pwa`

Текущий sidebar `w-64` не работает на телефоне. Нужно:
- Коллапсируемый sidebar: hamburger-кнопка на экранах `< lg`
- Таблицы → card-список через responsive grid
- `vite-plugin-pwa` + `manifest.json` — установка как приложение
- Service Worker для кеша истории анализов (офлайн-просмотр)
- Web Push API для уведомлений о HIGH-risk результатах

---

## Известные баги — исправить при первой возможности

| # | Где | Проблема |
|---|-----|---------|
| 1 | `frontend/api/client.ts` | Весь API — mock, реального backend нет |
| 2 | `frontend/hooks/useAuth.ts` | Auth через localStorage без JWT — небезопасно |
| 3 | `backend/api/routes/diagnostic.py` | `authorization` строкой — заменить на `Depends(OAuth2PasswordBearer)` |
| 4 | `backend/models/router.py` | `self._proprietary._loaded` — прямой доступ к `_` атрибуту |
| 5 | `frontend/pages/Statistics.tsx` | Метрики (94%, 96%) захардкожены — не реальные данные |
| 6 | `docker-compose.yml` | Backend `volumes: ./backend:/app` перезаписывает установленные deps |

---

## Чего НЕ делать

- Не менять пороговые значения модели без CTO
- Не удалять `confidence_score` из `DiagnosticResult`
- Не коммитить данные пациентов в репо
- Не отключать логирование диагностических запросов
- Не делать прямые SQL-запросы в обход SQLAlchemy
- Не игнорировать falling тесты — всегда чини перед мержем
- Не добавлять зависимости без обсуждения

---

## Контакты

- CTO / AI / код: Arustan Almat — arustanov.almat.development@gmail.com / @ArustanTarus
- CEO / продукт: Ermukhan Talapov — etalapov0@gmail.com

---

*Версия 2.0 · Апрель 2026*
*Написан после полного анализа кодовой базы (backend + frontend + ml + tests)*
