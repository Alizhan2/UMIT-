# CLAUDE.md — Umit AI

> Этот файл — главный контекст для Claude Code при работе с репозиторием Umit AI.
> Читай его полностью перед любым изменением кода.

---

## Что такое Umit AI

Umit AI — медицинская платформа для AI-диагностики лейкемии. Система помогает онкологам
быстрее и точнее интерпретировать результаты анализов крови. MVP уже работает в реальных
поликлиниках Казахстана.

**Два сооснователя:**
- Ermukhan Talapov — CEO, MedTech-экспертиза
- Arustan Almat — CTO, AI-инженер

**Стек моделей:**
- Ollama (локальный inference, production-ready)
- Собственная proprietary-модель (активно обучается на реальных данных из поликлиник)

---

## Архитектура проекта

```
umit-ai/
├── CLAUDE.md                  ← ты здесь
├── backend/

│   ├── api/                   ← FastAPI endpoints
│   ├── models/
│   │   ├── ollama_client.py   ← обёртка над Ollama API
│   │   ├── proprietary/       ← собственная модель (обучение + inference)
│   │   └── router.py          ← маршрутизация между моделями
│   ├── diagnostic/
│   │   ├── pipeline.py        ← основной пайплайн диагностики
│   │   ├── preprocessor.py    ← нормализация данных анализа крови
│   │   └── result_formatter.py
│   ├── db/
│   │   ├── models.py          ← SQLAlchemy ORM
│   │   └── migrations/
│   └── auth/
│       └── jwt_handler.py
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx
│   │   │   ├── DiagnosticUpload.tsx
│   │   │   └── Results.tsx
│   │   └── components/
│   └── public/
├── ml/
│   ├── training/
│   │   ├── train.py
│   │   ├── data_loader.py
│   │   └── config.yaml
│   ├── evaluation/
│   │   └── metrics.py         ← sensitivity, specificity, AUC
│   └── data/
│       └── README.md          ← данные хранятся отдельно, НЕ в репо
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── docker-compose.yml
├── pyproject.toml
└── .env.example
```

---

## Технологический стек

| Слой | Технология |
|------|-----------|
| Backend API | Python 3.11, FastAPI, Uvicorn |
| AI Inference | Ollama (локальный), PyTorch (proprietary) |
| База данных | PostgreSQL 15 + SQLAlchemy + Alembic |
| Frontend | React 18, TypeScript, TailwindCSS |
| Аутентификация | JWT (access + refresh tokens) |
| Контейнеризация | Docker, docker-compose |
| Тесты | pytest, pytest-asyncio, Vitest |
| CI | GitHub Actions |

---

## Критически важный контекст — медицинская система

**Это медицинская система. Любая ошибка может навредить пациенту.**

Перед изменением кода в `diagnostic/` или `models/` обязательно:
1. Проверь, есть ли существующие тесты на этот компонент
2. Не меняй пороговые значения (threshold) без явного указания от CTO
3. Не удаляй логирование диагностических запросов — оно обязательно для аудита
4. Каждый diagnostic result должен содержать `confidence_score` и `model_version`

---

## Соглашения по коду

### Python (backend + ml)

```python
# Именование
snake_case для переменных и функций
PascalCase для классов
UPPER_SNAKE для констант

# Типизация — ОБЯЗАТЕЛЬНА везде
def analyze_blood_sample(
    sample_data: BloodSampleDTO,
    model_type: ModelType = ModelType.OLLAMA,
) -> DiagnosticResult:
    ...

# Docstrings — для всех публичных функций
def calculate_sensitivity(tp: int, fn: int) -> float:
    """
    Вычисляет sensitivity (recall) диагностической модели.

    Args:
        tp: True positives — выявленные случаи лейкемии
        fn: False negatives — пропущенные случаи

    Returns:
        Значение от 0.0 до 1.0
    """
    return tp / (tp + fn) if (tp + fn) > 0 else 0.0
```

### TypeScript (frontend)

```typescript
// Строгий TypeScript — never use `any`
// Компоненты — только functional components с React.FC
// Props — всегда с явным interface

interface DiagnosticResultProps {
  result: DiagnosticResult;
  confidenceThreshold: number;
  onReview: (id: string) => void;
}

const DiagnosticResult: React.FC<DiagnosticResultProps> = ({
  result,
  confidenceThreshold,
  onReview,
}) => { ... };
```

### Именование веток Git

```
feat/   — новая функциональность
fix/    — исправление бага
ml/     — изменения в моделях и обучении
refactor/ — рефакторинг без изменения поведения
docs/   — только документация
```

Примеры: `feat/pdf-report-export`, `ml/improve-sensitivity`, `fix/auth-token-refresh`

### Commit messages

```
feat(diagnostic): add confidence score to result output
fix(auth): handle expired refresh token gracefully
ml(training): increase batch size for blood cell classifier
test(pipeline): add edge case for empty CBC values
```

---

## Как запустить локально

```bash
# 1. Клонировать и установить зависимости
git clone <repo>
cd umit-ai
cp .env.example .env  # заполни переменные

# 2. Поднять инфраструктуру
docker-compose up -d postgres ollama

# 3. Применить миграции
cd backend
alembic upgrade head

# 4. Запустить backend
uvicorn api.main:app --reload --port 8000

# 5. Запустить frontend
cd ../frontend
npm install
npm run dev

# 6. Ollama — загрузить нужную модель
ollama pull llama3.1:8b  # или модель из .env OLLAMA_MODEL
```

---

## Переменные окружения

Смотри `.env.example`. Обязательные:

```env
DATABASE_URL=postgresql://user:pass@localhost:5432/umit
JWT_SECRET_KEY=...
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
PROPRIETARY_MODEL_PATH=./ml/models/current/
ENVIRONMENT=development  # development | staging | production
```

**Никогда не коммить `.env` с реальными значениями.**
**Никогда не логировать JWT_SECRET_KEY или любые credentials.**

---

## Работа с диагностическим пайплайном

### Основной флоу

```
Врач загружает CBC (общий анализ крови)
       ↓
preprocessor.py — нормализация, валидация полей
       ↓
router.py — выбор модели (Ollama / proprietary)
       ↓
inference — получение предсказания + confidence
       ↓
result_formatter.py — форматирование для врача
       ↓
Сохранение в БД + логирование (ВСЕГДА)
       ↓
Ответ врачу через API
```

### Поля CBC которые мы анализируем

```python
REQUIRED_CBC_FIELDS = [
    "wbc",        # Лейкоциты (10^9/л)
    "rbc",        # Эритроциты (10^12/л)
    "hgb",        # Гемоглобин (г/л)
    "hct",        # Гематокрит (%)
    "plt",        # Тромбоциты (10^9/л)
    "neut_pct",   # Нейтрофилы (%)
    "lymph_pct",  # Лимфоциты (%)
    "mono_pct",   # Моноциты (%)
    "eos_pct",    # Эозинофилы (%)
    "baso_pct",   # Базофилы (%)
]
```

---

## Тесты

```bash
# Запуск всех тестов
pytest

# Только unit-тесты (быстро)
pytest tests/unit/ -v

# С покрытием
pytest --cov=backend --cov-report=html

# Frontend
cd frontend && npm run test
```

### Требования к покрытию

- `diagnostic/pipeline.py` — минимум 90% coverage
- `models/router.py` — минимум 85% coverage
- `auth/` — минимум 95% coverage

**Не делай PR без тестов на новый код в `diagnostic/` или `models/`.**

---

## Метрики качества моделей

При изменении модели или порогов — обязательно запусти evaluation:

```bash
cd ml/evaluation
python metrics.py --model ollama --test-set data/test_set.json
python metrics.py --model proprietary --test-set data/test_set.json
```

**Минимально допустимые пороги (НЕ снижать без согласования с CTO):**

| Метрика | Минимум |
|---------|---------|
| Sensitivity (Recall) | 0.90 |
| Specificity | 0.85 |
| AUC-ROC | 0.92 |
| F1-Score | 0.88 |

Если новая версия модели даёт результат ниже — не мержи, сообщи CTO.

---

## Безопасность и приватность данных

- Данные пациентов **никогда** не логируются в plaintext
- В логах допустим только `patient_id` (UUID), но не имя, дата рождения, результаты
- Все запросы к диагностике логируются с: `timestamp`, `doctor_id`, `patient_id`, `model_version`, `confidence_score`
- HTTPS обязателен в staging и production
- Данные хранятся только в Казахстане (требование регулятора)

---

## Частые задачи

### Добавить новый API endpoint

1. Создай схему в `backend/api/schemas/`
2. Добавь endpoint в соответствующий router в `backend/api/routes/`
3. Напиши интеграционный тест в `tests/integration/`
4. Обнови OpenAPI-описание если нужно

### Обновить версию модели

1. Положи новые веса в `ml/models/<version>/`
2. Обнови `PROPRIETARY_MODEL_PATH` в `.env`
3. Запусти `python ml/evaluation/metrics.py` — убедись что метрики выше порогов
4. Обнови `MODEL_VERSION` константу в `backend/models/proprietary/`
5. Сделай PR с результатами метрик в описании

### Добавить новый тип анализа крови

1. Добавь поля в `REQUIRED_CBC_FIELDS` (или `OPTIONAL_CBC_FIELDS`)
2. Обнови `preprocessor.py` — добавь нормализацию для новых полей
3. Обнови валидацию в `backend/api/schemas/diagnostic.py`
4. Напиши unit-тесты для новых полей

---

## Чего НЕ делать

- **Не меняй пороговые значения моделей** без явного указания
- **Не удаляй поле `confidence_score`** из DiagnosticResult
- **Не добавляй зависимости** без обсуждения (медицинский продакшн — минимум deps)
- **Не коммить данные пациентов** даже в anonymized форме в репо
- **Не отключай логирование** диагностических запросов
- **Не делай прямые запросы к БД** в обход ORM-слоя
- **Не игнорируй failing тесты** — всегда чини перед мержем

---

## Контакты

- **CTO / AI вопросы:** Arustan Almat — arustanov.almat.development@gmail.com
- **CEO / бизнес-вопросы:** Ermukhan Talapov — etalapov0@gmail.com
- **Telegram CTO:** @ArustanTarus

---

*Последнее обновление: апрель 2026*
*Версия: 1.0*
