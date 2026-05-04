# CLAUDE.md — Umit AI

> Главный контекст для Claude Code. Читай полностью перед любым изменением кода.
> Версия 3.0 — обновлено после стратегического анализа архитектуры.

---

## Что такое Umit AI

Медицинская платформа AI-диагностики лейкемии для онкологов в Казахстане.
Анализирует микроскопические изображения мазков крови и CBC-параметры,
выдаёт вероятность лейкемии, тип и рекомендации. MVP работает в реальных
поликлиниках. Цель — 40,000 скринингов/месяц.

**Сооснователи:**
- Ermukhan Talapov — CEO / etalapov0@gmail.com
- Arustan Almat — CTO / arustanov.almat.development@gmail.com / @ArustanTarus

---

## Архитектура AI-моделей — КРИТИЧНО ПОНЯТЬ

Система использует **двухмодельную архитектуру**. Это не одна модель, это два
разных слоя с разными задачами. Путать их нельзя.

```
ВХОДНЫЕ ДАННЫЕ
     │
     ├── Изображение мазка крови (PBS — периферический мазок)
     │        ↓
     │   [СЛОЙ 1: ВИЗИОННАЯ CNN]
     │   EfficientNetB3 (основная) / MobileNetV4 (если нужна скорость)
     │   Задача: детекция клеток → классификация бластов → тип лейкемии
     │   Точность: >96% на C-NMC-19, ALL-IDB1/2
     │   Инференс: <2 секунды даже на CPU (16GB RAM)
     │   Выход: структурированный JSON {тип, вероятность, координаты клеток}
     │        ↓
     ├── CBC параметры из анализатора (Sysmex, Beckman Coulter)
     │        ↓
     │   [ОБЪЕДИНЕНИЕ РЕЗУЛЬТАТОВ]
     │   Мультимодальный подход: AUC 0.82–0.96 vs 0.65–0.78 одномодальный
     │        ↓
     │   [СЛОЙ 2: LLM ЧЕРЕЗ OLLAMA]
     │   MedGemma 4B (модель Google, обучена на медданных + гистопатологии)
     │   Задача: генерация текстового отчёта для онколога
     │   Выход: объяснение + дифференциальная диагностика + рекомендации
     │        ↓
ВРАЧ-ОНКОЛОГ: отчёт + Grad-CAM тепловая карта + кнопка "согласен/не согласен"
```

### Что изменилось vs старой архитектуры

| Было (v1-v2) | Стало (v3) |
|-------------|-----------|
| Ollama = ядро диагностики | Ollama = только объяснительный слой (LLM) |
| Вход: только CBC числа | Вход: изображение мазка + CBC числа |
| Собственная MLP на 10 признаках | EfficientNetB3 CNN для изображений |
| Ollama model: llama3.1:8b | Ollama model: **MedGemma 4B** |
| Одна модель | Две модели: CNN + LLM |

### Почему именно так

Ollama — движок для запуска LLM локально. LLM плохо умеет классифицировать
клетки крови по изображениям — это задача для специализированной CNN.
Зато LLM отлично объясняет результаты на русском/казахском языке.
MedGemma 4B — модель Google, обученная на деидентифицированных медданных
включая гистопатологию, доступна в Ollama.

---

## Реальная структура проекта (что существует в коде)

```
umit-ai/
├── CLAUDE.md
├── pyproject.toml               ← Poetry, Python 3.11
├── docker-compose.yml           ← postgres + ollama + backend + frontend
├── .env.example
│
├── backend/
│   ├── api/
│   │   ├── main.py              ← FastAPI app, CORS, /health
│   │   └── routes/
│   │       ├── auth.py          ← POST /register /login /refresh
│   │       └── diagnostic.py   ← POST /analyze GET /history GET /{id}
│   ├── api/schemas/
│   │   ├── auth.py              ← RegisterRequest, LoginRequest, TokenResponse
│   │   └── diagnostic.py       ← CBCInput, DiagnosticRequest, DiagnosticResponse
│   ├── auth/jwt_handler.py      ← bcrypt + JWT (python-jose)
│   ├── config.py                ← pydantic-settings, читает .env
│   ├── db/
│   │   ├── __init__.py          ← engine, SessionLocal, get_db()
│   │   └── models.py            ← Doctor, DiagnosticRecord
│   └── diagnostic/
│       ├── pipeline.py          ← validate → normalize → inference → format → persist
│       ├── preprocessor.py      ← validate_cbc, normalize_cbc, compute_deviation_flags
│       └── result_formatter.py  ← DiagnosticResult dataclass
│
├── backend/models/
│   ├── ollama_client.py         ← ⚠ НУЖНО ОБНОВИТЬ: сменить модель на MedGemma
│   ├── router.py                ← ModelType enum, ModelRouter
│   └── proprietary/
│       └── __init__.py          ← ⚠ НУЖНО ПЕРЕПИСАТЬ: MLP → EfficientNetB3
│
├── frontend/                    ← React 18 + TypeScript + Vite + TailwindCSS
│   ├── src/
│   │   ├── App.tsx
│   │   ├── api/client.ts        ← ⚠ MOCK API — backend не подключён
│   │   ├── hooks/useAuth.ts     ← ⚠ localStorage auth — заменить на JWT
│   │   ├── pages/
│   │   │   ├── Login.tsx
│   │   │   ├── Dashboard.tsx    ← recharts AreaChart + статистика
│   │   │   ├── DiagnosticUpload.tsx ← ⚠ только CBC числа, нет загрузки изображений
│   │   │   ├── Results.tsx      ← radar + deviation flags + PDF
│   │   │   ├── History.tsx
│   │   │   ├── Statistics.tsx
│   │   │   └── Compare.tsx
│   │   ├── components/
│   │   │   ├── Sidebar.tsx
│   │   │   ├── CBCChart.tsx     ← RadarChart deviation_flags
│   │   │   ├── ConfidenceGauge.tsx
│   │   │   ├── RiskBadge.tsx
│   │   │   └── StatCard.tsx
│   │   ├── types/index.ts
│   │   └── utils/pdfReport.ts  ← jsPDF + autoTable
│
├── ml/
│   ├── training/
│   │   ├── train.py             ← ⚠ MLP — нужно переписать на EfficientNetB3
│   │   ├── data_loader.py       ← CBCDataset, WeightedRandomSampler
│   │   └── config.yaml          ← ⚠ нужно обновить архитектуру
│   └── evaluation/
│       └── metrics.py           ← sensitivity, specificity, AUC-ROC, F1
│
└── tests/
    ├── fixtures/sample_cbc.json
    └── unit/
        ├── test_preprocessor.py ← есть, актуальны
        ├── test_result_formatter.py ← есть
        └── test_metrics.py      ← есть
```

---

## Что нужно изменить в коде (приоритет)

### Приоритет 1 — Смена модели Ollama

**Файл:** `backend/models/ollama_client.py`

Изменить только одно:
```python
# Было
MODEL_NAME = "deepseek-r1:14b"   # или llama3.1:8b

# Стало
MODEL_NAME = "medgemma:4b"       # Google MedGemma, обучена на медданных
```

Обновить системный промпт — MedGemma понимает медицинский контекст лучше,
промпт можно упростить, убрать лишние инструкции:

```python
_LEUKEMIA_SYSTEM_PROMPT = """You are a clinical AI assistant for leukemia diagnosis.
Given CBC analysis results and blood smear classification, provide:
{
  "leukemia_probability": float (0.0-1.0),
  "leukemia_type": "ALL" | "AML" | "CLL" | "CML" | null,
  "risk_level": "LOW" | "MEDIUM" | "HIGH",
  "key_findings": [list of clinical observations],
  "differential_diagnosis": [alternative considerations],
  "recommendations": string with next clinical steps
}
Be conservative. Always recommend confirmatory bone marrow biopsy for HIGH risk.
Return only valid JSON."""
```

Установить MedGemma:
```bash
ollama pull medgemma:4b
# или более точная версия:
ollama pull medgemma:27b  # если есть GPU >= RTX 4090
```

### Приоритет 2 — Добавить загрузку изображений мазка

**Новые файлы:**
- `backend/models/vision/efficientnet.py` — CNN модель
- `backend/api/routes/image_upload.py` — endpoint загрузки
- `frontend/src/components/BloodSmearUpload.tsx` — UI

**Схема endpoint:**
```python
# POST /api/v1/diagnostic/analyze-image
# Принимает: multipart/form-data с изображением мазка (JPEG/PNG/TIFF)
# Возвращает: классификация клеток + вероятности типов лейкемии + Grad-CAM карта
```

**Модель:**
```python
# backend/models/vision/efficientnet.py
import torch
import torchvision.models as models

class BloodSmearClassifier(nn.Module):
    """
    EfficientNetB3 для классификации клеток крови.
    Обучена на C-NMC-19 и ALL-IDB1/2.
    Входные данные: изображение мазка 300x300 px, окрашенное Wright-Giemsa.
    Выход: вероятности для каждого класса лейкемии + локализация бластов.
    """
    def __init__(self, num_classes: int = 5) -> None:
        super().__init__()
        # Классы: нормальный / ALL / AML / CLL / CML
        self.backbone = models.efficientnet_b3(weights="IMAGENET1K_V1")
        self.backbone.classifier = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(1536, num_classes),
        )
```

**Обновить `DiagnosticRequest` схему:**
```python
class DiagnosticRequest(BaseModel):
    patient_id: str
    cbc: CBCInput | None = None           # CBC теперь опциональный
    image_id: str | None = None           # ID загруженного изображения мазка
    model_type: str = "auto"
    notes: str | None = None
    patient_group: str = "adult"          # adult / pediatric / pregnant / elderly

    @model_validator(mode="after")
    def require_at_least_one_input(self) -> "DiagnosticRequest":
        if self.cbc is None and self.image_id is None:
            raise ValueError("Нужно предоставить CBC или изображение мазка")
        return self
```

### Приоритет 3 — Grad-CAM тепловая карта

Обязательная функция по стратегии — показывает врачу на каких клетках модель
сфокусировалась. Доказано повышает доверие клиницистов.

```python
# backend/models/vision/gradcam.py
import cv2
import numpy as np
import torch

def generate_gradcam(model: nn.Module, image_tensor: torch.Tensor,
                     target_class: int) -> np.ndarray:
    """
    Генерирует Grad-CAM тепловую карту для объяснения решения модели.

    Returns:
        heatmap: numpy array (H, W, 3), наложенный на оригинальное изображение
    """
```

Карта возвращается в API как base64 PNG и отображается в `Results.tsx` рядом
с исходным изображением.

### Приоритет 4 — Кнопка "согласен / не согласен"

По стратегии это обязательная функция — одновременно строит доверие врача
и собирает данные для дообучения модели.

**Backend:**
```python
# PATCH /api/v1/diagnostic/{id}/feedback
class FeedbackRequest(BaseModel):
    doctor_agrees: bool          # True = согласен с AI, False = не согласен
    doctor_diagnosis: str | None # если не согласен — какой реальный диагноз
    notes: str | None

# Сохранять в DiagnosticRecord:
# doctor_agrees: bool | None
# doctor_diagnosis: str | None
# feedback_at: datetime | None
```

**Frontend:** две кнопки в `Results.tsx` под результатом:
```typescript
// ✓ Подтверждаю диагноз    ✗ Не согласен (+ поле для своего диагноза)
```

---

## Протокол сбора данных для обучения

Из документа — чёткие требования к данным изображений:

```
Микроскопия:
- Увеличение: 100× иммерсия (фиксировано)
- Краситель: Wright-Giemsa (единый)
- Камера: калиброванные параметры (задокументировать модель)

Разметка:
- Минимум 2 гематолога на каждый образец
- Третий арбитр при расхождении
- Целевой объём: ≥3,000–5,000 изображений на класс

Редкие подтипы (AML-M6, AML-M7, ALL-L3):
- Использовать conditional GAN для генерации синтетических данных
- Обязательная валидация патологом перед добавлением в датасет

Между поликлиниками:
- Федеративное обучение: Flower или NVIDIA FLARE
- Данные не передаются между учреждениями
- Решает требование локализации по казахстанскому законодательству
```

---

## Входные модальности — что поддерживаем сейчас и планируем

| Модальность | Статус | Примечание |
|------------|--------|-----------|
| CBC числа (10 полей) | Работает | MLP модель в proprietary/ |
| Изображение мазка (PBS) | Нужно добавить | EfficientNetB3, приоритет |
| CBC из анализатора Sysmex/Beckman | Планируется | HL7 v2 интеграция |
| Проточная цитометрия | Будущее | После PBS |

---

## Инфраструктура развёртывания

По стратегии — **edge-инференс** в каждой поликлинике, не облако:

```
В каждой поликлинике:
- Минимум: i7 + 32GB RAM + RTX 3060
- Рекомендуется: i9 + 64GB RAM + RTX 4090
- Ollama (MedGemma) + EfficientNetB3 локально
- Данные хранятся только локально (требование закона РК)
- Работает без интернета

Центральный сервер (Казахстан):
- Мониторинг моделей
- Федеративное обучение (агрегация градиентов, не данных)
- Аналитика по скринингам (обезличенная)
```

Ollama edge-совместима — работает без интернета, что критично для
поликлиник в регионах с нестабильным соединением.

---

## Медицинский контекст — нельзя нарушать

1. `confidence_score` обязателен в каждом `DiagnosticResult`
2. Каждый запрос логируется в БД — аудит обязателен
3. Пороговые значения (sensitivity ≥ 0.90) не менять без CTO
4. Данные пациента не логировать — только `patient_id` UUID
5. `DiagnosticRecord` не удалять
6. AI позиционируется как **ассистент**, не замена врача
7. Данные хранятся только в Казахстане (Закон РК №94-V)
8. Маркировка AI-контента обязательна (Закон РК №230-VIII от ноября 2025)

**CBC референсные диапазоны (WHO, взрослые):**
```python
CBC_REFERENCE_RANGES = {
    "wbc": (4.0, 11.0),      # Лейкоциты, 10⁹/л
    "rbc": (3.8, 5.8),       # Эритроциты, 10¹²/л
    "hgb": (115.0, 175.0),   # Гемоглобин, г/л
    "hct": (35.0, 52.0),     # Гематокрит, %
    "plt": (150.0, 400.0),   # Тромбоциты, 10⁹/л
    "neut_pct": (45.0, 75.0),
    "lymph_pct": (20.0, 45.0),
    "mono_pct": (2.0, 10.0),
    "eos_pct": (1.0, 6.0),
    "baso_pct": (0.0, 1.5),
}
```

---

## Соглашения по коду

### Python
```python
# snake_case переменные/функции, PascalCase классы, UPPER_SNAKE константы
# Типизация обязательна везде (mypy strict)
# Docstring для всех публичных функций

def classify_blood_smear(
    image_path: Path,
    patient_group: PatientGroup = PatientGroup.ADULT,
) -> SmearClassificationResult:
    """
    Классифицирует клетки крови на изображении мазка.

    Args:
        image_path: Путь к изображению PBS (Wright-Giemsa, 100x)
        patient_group: Группа пациента для выбора референсных диапазонов

    Returns:
        SmearClassificationResult с типом лейкемии и Grad-CAM картой

    Raises:
        ValueError: если формат изображения не поддерживается
        RuntimeError: если модель не загружена
    """
```

### TypeScript / React
```typescript
// Never use `any`. Functional components. Explicit interface для props.
// Tailwind классы — не инлайн стили (кроме динамических width/height)
```

### Git ветки
```
feat/vision-model       — добавление EfficientNetB3
feat/gradcam            — тепловые карты
feat/medgemma           — смена Ollama модели на MedGemma
feat/image-upload       — загрузка изображений мазка в UI
feat/feedback-button    — кнопка согласен/не согласен
feat/patient-profile    — профиль пациента
feat/diagnostic-chat    — AI-чат с контекстом анализа
fix/api-mock-replace    — подключение реального backend
```

### Commit format
```
feat(vision): add EfficientNetB3 blood smear classifier
feat(ollama): switch to MedGemma 4B model
feat(gradcam): add heatmap overlay on smear image
feat(ui): add blood smear upload with preview
fix(feedback): save doctor agreement to diagnostic record
```

---

## Как запустить

```bash
# Клонировать
git clone <repo> && cd umit-ai
cp .env.example .env

# Инфраструктура
docker-compose up -d postgres ollama

# Загрузить MedGemma (вместо llama3.1:8b!)
ollama pull medgemma:4b

# Backend
cd backend
alembic upgrade head
uvicorn backend.api.main:app --reload --port 8000

# Frontend
cd frontend && npm install && npm run dev

# Тесты
pytest
cd frontend && npm run test
```

---

## Переменные окружения

```env
ENVIRONMENT=development
DATABASE_URL=postgresql://umit:umit_pass@localhost:5432/umit_db
JWT_SECRET_KEY=<минимум 32 символа>
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# Ollama — ОБНОВЛЕНО: MedGemma вместо llama/deepseek
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=medgemma:4b
OLLAMA_TIMEOUT=120

# Vision модель
VISION_MODEL_PATH=./ml/models/vision/efficientnet_b3.pt
VISION_MODEL_VERSION=1.0.0

# Старая MLP модель (временно, до замены)
PROPRIETARY_MODEL_PATH=./ml/models/current/
MODEL_VERSION=1.0.0

ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
LOG_LEVEL=INFO
```

---

## Метрики качества

```bash
# CBC модель (старая MLP)
python ml/evaluation/metrics.py --model proprietary --test-set ml/data/test_set.json

# Vision модель (новая CNN) — когда появится
python ml/evaluation/metrics.py --model vision --test-set ml/data/images/test/
```

| Метрика | Минимум | Цель (EfficientNetB3) |
|---------|---------|----------------------|
| Sensitivity | 0.90 | >0.96 |
| Specificity | 0.85 | >0.94 |
| AUC-ROC | 0.92 | >0.96 |
| F1-Score | 0.88 | >0.92 |

---

## Роадмап — что строить в первую очередь

### Срочно (сейчас)

**1. Сменить Ollama модель на MedGemma**
Файл: `backend/models/ollama_client.py` — одна строка + обновить промпт.
Команда: `ollama pull medgemma:4b`

**2. Добавить загрузку изображения мазка в UI**
`DiagnosticUpload.tsx` — добавить drag-and-drop для изображения рядом с CBC формой.
Новый endpoint: `POST /api/v1/diagnostic/analyze-image`

**3. Кнопка "согласен/не согласен" в Results.tsx**
Две кнопки под результатом. `PATCH /api/v1/diagnostic/{id}/feedback`.
Это и UX, и данные для дообучения.

### Важно (следующий спринт)

**4. EfficientNetB3 vision модель**
Переписать `backend/models/proprietary/__init__.py`.
Обучить на публичных датасетах (C-NMC-19, ALL-IDB1/2) пока нет своих данных.

**5. Grad-CAM тепловые карты**
`backend/models/vision/gradcam.py` + отображение в `Results.tsx`.

**6. Профиль пациента**
Новая страница `/patients/:id` — история CBC + тренд риска + заметки врача.

**7. AI-чат с контекстом анализа**
Чат прямо на странице результата. MedGemma через Ollama стриминг.

**8. Подключить реальный backend**
Заменить mock в `frontend/src/api/client.ts` на реальные HTTP-запросы.

### Будущее

**9. HL7 v2 интеграция** — автоимпорт из МИС (Damumed, 1С:Медицина)
**10. Федеративное обучение** — Flower/NVIDIA FLARE между поликлиниками
**11. PWA** — мобильная адаптация + установка на телефон

---

## Известные проблемы в текущем коде

| # | Файл | Проблема |
|---|------|---------|
| 1 | `ollama_client.py` | Модель llama3.1:8b — заменить на medgemma:4b |
| 2 | `models/proprietary/__init__.py` | MLP на 10 признаках — заменить на EfficientNetB3 |
| 3 | `ml/training/train.py` | MLP архитектура — переписать под CNN |
| 4 | `frontend/api/client.ts` | Весь API — mock, backend не подключён |
| 5 | `frontend/hooks/useAuth.ts` | localStorage auth — заменить на JWT |
| 6 | `DiagnosticUpload.tsx` | Нет загрузки изображений мазка — только CBC числа |
| 7 | `Results.tsx` | Нет Grad-CAM карты — нет кнопки "согласен/не согласен" |
| 8 | `Statistics.tsx` | Метрики 94%/96% захардкожены — не реальные |

---

## Чего НЕ делать

- Не использовать Ollama для классификации клеток — это задача CNN, не LLM
- Не менять пороговые значения модели без CTO
- Не удалять `confidence_score` из `DiagnosticResult`
- Не передавать данные пациентов за пределы казахстанских серверов
- Не отключать логирование диагностических запросов
- Не позиционировать AI как замену врача — только ассистент

---

## Контакты

- CTO / AI / код: Bizhan Alizhan— alizhan695@gmail.com 
- CEO / продукт: Ermukhan Talapov — etalapov0@gmail.com

---

*Версия 3.0 · Апрель 2026*
*Обновлено после стратегического анализа архитектуры AI-моделей*
*Ключевое изменение: двухмодельная архитектура CNN (EfficientNetB3) + LLM (MedGemma)*
