import os

# ==========================================
# FLUTTERSHY AI — CONFIGURATION
# ==========================================

def _token() -> str:
    return os.getenv("VK_TOKEN", "").strip()


def _peer_ids() -> list[int]:
    raw = os.getenv("VK_PEER_IDS", "").strip()

    if not raw:
        return []

    peers = []

    for part in raw.split(","):
        part = part.strip()

        if part:
            peers.append(int(part))

    return peers


# Токен сообщества. Предпочтительно через переменную VK_TOKEN,
# чтобы секрет не попал в репозиторий.
VK_TOKEN = _token() or "YOUR_VK_GROUP_TOKEN"

# Пустой список — отвечать во всех беседах и в личке.
# Ограничить: VK_PEER_IDS="2000000003,2000000007"
ALLOWED_PEER_IDS = _peer_ids()

# Имя персонажа
BOT_NAME = "Флаттершай"

BOT_ALIASES = [
    "флаттершай",
    "флатти",
    "fluttershy"
]

# ==========================================
# ПОВЕДЕНИЕ
# ==========================================

# Флаттершай может сама начать разговор в общей беседе,
# если там долго тихо. Личные сообщения сама не инициирует.
ACTIVE_MODE = True

# Пауза перед самостоятельным сообщением (минуты).
# После любой новой реплики участника таймер начинается заново.
PROACTIVE_MIN_IDLE = 20
PROACTIVE_MAX_IDLE = 45
PROACTIVE_CHECK_INTERVAL = 60
PROACTIVE_DAILY_LIMIT = 6

# Вероятность ответа без прямого обращения
PASSIVE_REPLY_CHANCE = 0.24

# Вероятность ответа при прямом обращении
DIRECT_REPLY_CHANCE = 0.95

# Не реагировать на собственные сообщения
IGNORE_OWN_MESSAGES = True

# ==========================================
# ХАРАКТЕР
# ==========================================

PERSONALITY = {
    "shyness": 0.75,
    "kindness": 0.95,
    "confidence": 0.35,
    "curiosity": 0.80,
    "sociability": 0.75,
    "sensitivity": 0.90,
    "playfulness": 0.45
}

# ==========================================
# ПАМЯТЬ
# ==========================================

DATABASE_PATH = "data/fluttershy.db"

CONTEXT_SIZE = 25

# ==========================================
# АНТИСПАМ
# ==========================================

# Пауза перед ответом (сек). Меньше — быстрее ответ. Переменные окружения переопределяют.
MIN_REPLY_DELAY = float(os.getenv("FLUTTERSHY_MIN_DELAY", "0.4"))
MAX_REPLY_DELAY = float(os.getenv("FLUTTERSHY_MAX_DELAY", "1.5"))

DUPLICATE_PROTECTION = True

# Тихие часы (с 02:00 до 09:00)
QUIET_HOURS = (2, 9)

# ==========================================
# NLP
# ==========================================

USE_MORPHOLOGY = True

FUZZY_MATCH_THRESHOLD = 0.84

# Максимальная длина сообщения
MAX_MESSAGE_LENGTH = 3500

# ==========================================
# ЛОКАЛЬНАЯ МОДЕЛЬ OLLAMA
# ==========================================
# Ollama должна быть запущена на этой машине. Модель можно заменить
# переменными окружения OLLAMA_MODEL и OLLAMA_HOST.
OLLAMA_ENABLED = os.getenv("OLLAMA_ENABLED", "true").strip().lower() not in {
    "0", "false", "no", "off"
}
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip().rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b").strip()
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "90"))
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.72"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "100"))
