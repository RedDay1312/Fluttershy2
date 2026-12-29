
# ============================================================
# FLUTTERSHY — LONG-TERM MEMORY
# SQLite Persistent Memory System
# ============================================================

import sqlite3
import json
import time

from pathlib import Path
from contextlib import contextmanager
from threading import RLock


# ============================================================
# НАСТРОЙКИ
# ============================================================

try:
    from config import DATABASE_PATH
except ImportError:
    DATABASE_PATH = "data/fluttershy.db"


DEFAULT_HISTORY_LIMIT = 30
DEFAULT_FACT_LIMIT = 50
DEFAULT_EVENT_LIMIT = 30

LOCK = RLock()


# ============================================================
# ОСНОВНОЙ КЛАСС ПАМЯТИ
# ============================================================

class Memory:

    def __init__(self, database_path=DATABASE_PATH):

        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.initialize()

    # --------------------------------------------------------
    # ПОДКЛЮЧЕНИЕ К БАЗЕ
    # --------------------------------------------------------

    @contextmanager
    def connection(self):

        with LOCK:

            connection = sqlite3.connect(
                str(self.database_path),
                timeout=15
            )

            connection.row_factory = sqlite3.Row

            try:
                connection.execute(
                    "PRAGMA foreign_keys = ON"
                )
                # WAL и synchronous=NORMAL: коммиты заметно дешевле. Данные не теряются
                # при падении процесса; при отключении питания последняя запись может пропасть.
                connection.execute("PRAGMA journal_mode = WAL")
                connection.execute("PRAGMA synchronous = NORMAL")

                yield connection

                connection.commit()

            except Exception:
                connection.rollback()
                raise

            finally:
                connection.close()

    # --------------------------------------------------------
    # СОЗДАНИЕ ТАБЛИЦ
    # --------------------------------------------------------

    def initialize(self):

        with self.connection() as db:

            db.execute("""
                CREATE TABLE IF NOT EXISTS users (

                    user_id TEXT PRIMARY KEY,

                    username TEXT DEFAULT '',

                    first_seen REAL NOT NULL,

                    last_seen REAL NOT NULL,

                    interaction_count INTEGER DEFAULT 0,

                    metadata TEXT DEFAULT '{}'
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS facts (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    user_id TEXT NOT NULL,

                    category TEXT NOT NULL,

                    fact TEXT NOT NULL,

                    importance INTEGER DEFAULT 1,

                    created_at REAL NOT NULL,

                    updated_at REAL NOT NULL,

                    UNIQUE(user_id, category, fact),

                    FOREIGN KEY(user_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS chat_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    peer_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    fact TEXT NOT NULL,
                    importance INTEGER DEFAULT 1,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    UNIQUE(user_id, peer_id, category, fact),
                    FOREIGN KEY(user_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE
                )
            """)
            
            db.execute("""
                CREATE TABLE IF NOT EXISTS events (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    user_id TEXT NOT NULL,

                    description TEXT NOT NULL,

                    importance INTEGER DEFAULT 1,

                    created_at REAL NOT NULL,

                    metadata TEXT DEFAULT '{}',

                    FOREIGN KEY(user_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS messages (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    user_id TEXT NOT NULL,

                    peer_id TEXT DEFAULT '',

                    role TEXT NOT NULL,

                    content TEXT NOT NULL,

                    intent TEXT DEFAULT '',

                    emotion TEXT DEFAULT '',

                    created_at REAL NOT NULL,

                    FOREIGN KEY(user_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS preferences (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    user_id TEXT NOT NULL,

                    preference_key TEXT NOT NULL,

                    preference_value TEXT NOT NULL,

                    updated_at REAL NOT NULL,

                    UNIQUE(user_id, preference_key),

                    FOREIGN KEY(user_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS system_state (
                    state_key TEXT PRIMARY KEY,
                    state_value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_messages_user_time
                ON messages(user_id, created_at DESC)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_chat_facts_user_peer
                ON chat_facts(user_id, peer_id, importance DESC, updated_at DESC)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_events_user_time
                ON events(user_id, created_at DESC)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_facts_user
                ON facts(user_id)
            """)

    # ========================================================
    # ПОЛЬЗОВАТЕЛИ
    # ========================================================

    def save_user(
        self,
        user_id,
        username=""
    ):

        user_id = str(user_id)
        now = time.time()

        with self.connection() as db:

            db.execute("""
                INSERT INTO users (
                    user_id,
                    username,
                    first_seen,
                    last_seen,
                    interaction_count
                )
                VALUES (?, ?, ?, ?, 0)

                ON CONFLICT(user_id)
                DO UPDATE SET

                    username = CASE
                        WHEN excluded.username != ''
                        THEN excluded.username
                        ELSE users.username
                    END,

                    last_seen = excluded.last_seen
            """, (
                user_id,
                username,
                now,
                now
            ))

    def get_user(self, user_id):

        with self.connection() as db:

            row = db.execute("""
                SELECT *
                FROM users
                WHERE user_id = ?
            """, (str(user_id),)).fetchone()

            return dict(row) if row else None

    def update_username(
        self,
        user_id,
        username
    ):

        self.save_user(user_id, username)

    def increment_interactions(self, user_id):

        self.save_user(user_id)

        with self.connection() as db:

            db.execute("""
                UPDATE users

                SET interaction_count =
                    interaction_count + 1,

                    last_seen = ?

                WHERE user_id = ?
            """, (
                time.time(),
                str(user_id)
            ))

    def get_all_users(self, limit=100):

        with self.connection() as db:

            rows = db.execute("""
                SELECT *
                FROM users
                ORDER BY last_seen DESC
                LIMIT ?
            """, (limit,)).fetchall()

            return [dict(row) for row in rows]

    # ========================================================
    # ФАКТЫ О ПОЛЬЗОВАТЕЛЯХ
    # ========================================================

    def add_fact(
        self,
        user_id,
        category,
        fact,
        importance=1
    ):

        user_id = str(user_id)

        self.save_user(user_id)

        now = time.time()

        with self.connection() as db:

            db.execute("""
                INSERT INTO facts (
                    user_id,
                    category,
                    fact,
                    importance,
                    created_at,
                    updated_at
                )

                VALUES (?, ?, ?, ?, ?, ?)

                ON CONFLICT(user_id, category, fact)
                DO UPDATE SET

                    importance = excluded.importance,
                    updated_at = excluded.updated_at
            """, (
                user_id,
                category,
                fact,
                max(1, min(5, int(importance))),
                now,
                now
            ))

    def get_facts(
        self,
        user_id,
        limit=DEFAULT_FACT_LIMIT
    ):

        with self.connection() as db:

            rows = db.execute("""
                SELECT *
                FROM facts

                WHERE user_id = ?

                ORDER BY
                    importance DESC,
                    updated_at DESC

                LIMIT ?
            """, (
                str(user_id),
                limit
            )).fetchall()

            return [dict(row) for row in rows]

    def add_chat_fact(
        self,
        user_id,
        peer_id,
        category,
        fact,
        importance=1,
    ):
        """Save a fact learned in one group chat without mixing it with other chats."""
        user_id = str(user_id)
        peer_id = str(peer_id)
        category = str(category or "").strip()[:40]
        fact = str(fact or "").strip()[:500]
        if not user_id or not peer_id or not category or not fact:
            return

        self.save_user(user_id)
        now = time.time()
        with self.connection() as db:
            db.execute("""
                INSERT INTO chat_facts (
                    user_id, peer_id, category, fact, importance, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, peer_id, category, fact)
                DO UPDATE SET
                    importance = excluded.importance,
                    updated_at = excluded.updated_at
            """, (
                user_id,
                peer_id,
                category,
                fact,
                max(1, min(5, int(importance))),
                now,
                now,
            ))

    def get_chat_facts(self, user_id, peer_id, limit=DEFAULT_FACT_LIMIT):
        """Return only the facts this participant shared in this exact chat."""
        with self.connection() as db:
            rows = db.execute("""
                SELECT *
                FROM chat_facts
                WHERE user_id = ? AND peer_id = ?
                ORDER BY importance DESC, updated_at DESC
                LIMIT ?
            """, (str(user_id), str(peer_id), max(1, int(limit)))).fetchall()
            return [dict(row) for row in rows]

    def search_facts(
        self,
        user_id,
        query,
        limit=20
    ):

        query = str(query).strip()

        if not query:
            return []

        with self.connection() as db:

            rows = db.execute("""
                SELECT *
                FROM facts

                WHERE user_id = ?

                AND (
                    fact LIKE ?
                    OR category LIKE ?
                )

                ORDER BY importance DESC

                LIMIT ?
            """, (
                str(user_id),
                f"%{query}%",
                f"%{query}%",
                limit
            )).fetchall()

            return [dict(row) for row in rows]

    def delete_fact(self, fact_id, user_id):

        with self.connection() as db:

            cursor = db.execute("""
                DELETE FROM facts

                WHERE id = ?
                AND user_id = ?
            """, (
                fact_id,
                str(user_id)
            ))

            return cursor.rowcount > 0

    # ========================================================
    # СОБЫТИЯ
    # ========================================================

    def add_event(
        self,
        user_id,
        description,
        importance=1,
        metadata=None
    ):

        user_id = str(user_id)

        self.save_user(user_id)

        with self.connection() as db:

            db.execute("""
                INSERT INTO events (
                    user_id,
                    description,
                    importance,
                    created_at,
                    metadata
                )

                VALUES (?, ?, ?, ?, ?)
            """, (
                user_id,
                description,
                max(1, min(5, int(importance))),
                time.time(),
                json.dumps(
                    metadata or {},
                    ensure_ascii=False
                )
            ))

    def get_events(
        self,
        user_id,
        limit=DEFAULT_EVENT_LIMIT
    ):

        with self.connection() as db:

            rows = db.execute("""
                SELECT *
                FROM events

                WHERE user_id = ?

                ORDER BY created_at DESC

                LIMIT ?
            """, (
                str(user_id),
                limit
            )).fetchall()

            result = []

            for row in rows:

                item = dict(row)

                try:
                    item["metadata"] = json.loads(
                        item["metadata"]
                    )
                except (TypeError, ValueError):
                    item["metadata"] = {}

                result.append(item)

            return result

    # ========================================================
    # ИСТОРИЯ СООБЩЕНИЙ
    # ========================================================

    def save_message(
        self,
        user_id,
        role,
        content,
        peer_id="",
        intent="",
        emotion=""
    ):

        user_id = str(user_id)

        self.save_user(user_id)

        with self.connection() as db:

            db.execute("""
                INSERT INTO messages (
                    user_id,
                    peer_id,
                    role,
                    content,
                    intent,
                    emotion,
                    created_at
                )

                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                str(peer_id),
                role,
                content,
                intent,
                emotion,
                time.time()
            ))

    def get_history(
        self,
        user_id,
        limit=DEFAULT_HISTORY_LIMIT,
        peer_id=None
    ):

        with self.connection() as db:

            if peer_id is None:

                rows = db.execute("""
                    SELECT *
                    FROM messages

                    WHERE user_id = ?

                    ORDER BY created_at DESC

                    LIMIT ?
                """, (
                    str(user_id),
                    limit
                )).fetchall()

            else:

                rows = db.execute("""
                    SELECT *
                    FROM messages

                    WHERE user_id = ?
                    AND peer_id = ?

                    ORDER BY created_at DESC

                    LIMIT ?
                """, (
                    str(user_id),
                    str(peer_id),
                    limit
                )).fetchall()

            result = [
                dict(row)
                for row in rows
            ]

            result.reverse()

            return result

    def clear_history(
        self,
        user_id,
        peer_id=None
    ):

        with self.connection() as db:

            if peer_id is None:

                db.execute("""
                    DELETE FROM messages
                    WHERE user_id = ?
                """, (str(user_id),))

            else:

                db.execute("""
                    DELETE FROM messages

                    WHERE user_id = ?
                    AND peer_id = ?
                """, (
                    str(user_id),
                    str(peer_id)
                ))

    # ========================================================
    # ПРЕДПОЧТЕНИЯ
    # ========================================================

    def set_preference(
        self,
        user_id,
        key,
        value
    ):

        user_id = str(user_id)

        self.save_user(user_id)

        serialized = json.dumps(
            value,
            ensure_ascii=False
        )

        with self.connection() as db:

            db.execute("""
                INSERT INTO preferences (
                    user_id,
                    preference_key,
                    preference_value,
                    updated_at
                )

                VALUES (?, ?, ?, ?)

                ON CONFLICT(user_id, preference_key)
                DO UPDATE SET

                    preference_value =
                        excluded.preference_value,

                    updated_at = excluded.updated_at
            """, (
                user_id,
                key,
                serialized,
                time.time()
            ))

    def set_system_state(self, key, value):
        """Сохраняет состояние самого бота, не создавая фиктивного пользователя."""
        serialized = json.dumps(value, ensure_ascii=False)
        with self.connection() as db:
            db.execute("""
                INSERT INTO system_state (state_key, state_value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(state_key) DO UPDATE SET
                    state_value = excluded.state_value,
                    updated_at = excluded.updated_at
            """, (str(key), serialized, time.time()))

    def get_system_state(self, key, default=None):
        """Возвращает сохранённое состояние бота."""
        with self.connection() as db:
            row = db.execute("""
                SELECT state_value
                FROM system_state
                WHERE state_key = ?
            """, (str(key),)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["state_value"])
        except (TypeError, ValueError):
            return default

    def get_preference(
        self,
        user_id,
        key,
        default=None
    ):

        with self.connection() as db:

            row = db.execute("""
                SELECT preference_value
                FROM preferences

                WHERE user_id = ?
                AND preference_key = ?
            """, (
                str(user_id),
                key
            )).fetchone()

            if not row:
                return default

            try:
                return json.loads(row["preference_value"])

            except (TypeError, ValueError):
                return default

    def get_all_preferences(self, user_id):

        with self.connection() as db:

            rows = db.execute("""
                SELECT preference_key, preference_value

                FROM preferences

                WHERE user_id = ?
            """, (str(user_id),)).fetchall()

            result = {}

            for row in rows:

                try:
                    result[row["preference_key"]] = json.loads(
                        row["preference_value"]
                    )

                except (TypeError, ValueError):
                    continue

            return result

    # ========================================================
    # СВОДКА О ПОЛЬЗОВАТЕЛЕ
    # ========================================================

    def get_user_summary(self, user_id, peer_id=None):

        user = self.get_user(user_id)

        if not user:
            return None

        return {
            "user": user,
            "facts": self.get_facts(user_id),
            "events": self.get_events(user_id, limit=10),
            "preferences": self.get_all_preferences(user_id),
            "recent_messages": self.get_history(
                user_id,
                limit=10,
                peer_id=peer_id,
            )
        }

    # ========================================================
    # УДАЛЕНИЕ ДАННЫХ ПОЛЬЗОВАТЕЛЯ
    # ========================================================

    def forget_user(self, user_id):

        with self.connection() as db:

            cursor = db.execute("""
                DELETE FROM users
                WHERE user_id = ?
            """, (str(user_id),))

            return cursor.rowcount > 0

    # ========================================================
    # ОБСЛУЖИВАНИЕ БАЗЫ
    # ========================================================

    def get_statistics(self):

        with self.connection() as db:

            users = db.execute(
                "SELECT COUNT(*) FROM users"
            ).fetchone()[0]

            facts = db.execute(
                "SELECT COUNT(*) FROM facts"
            ).fetchone()[0]

            events = db.execute(
                "SELECT COUNT(*) FROM events"
            ).fetchone()[0]

            messages = db.execute(
                "SELECT COUNT(*) FROM messages"
            ).fetchone()[0]

            return {
                "users": users,
                "facts": facts,
                "events": events,
                "messages": messages,
            }

    def optimize(self):

        with self.connection() as db:

            db.execute("PRAGMA optimize")


# ============================================================
# ГОТОВЫЙ ЭКЗЕМПЛЯР
# ============================================================

memory = Memory()


# ============================================================
# БЫСТРЫЕ ФУНКЦИИ
# ============================================================

def remember_fact(
    user_id,
    category,
    fact,
    importance=1
):
    memory.add_fact(
        user_id,
        category,
        fact,
        importance
    )


def remember_event(
    user_id,
    description,
    importance=1
):
    memory.add_event(
        user_id,
        description,
        importance
    )


def remember_message(
    user_id,
    role,
    content,
    peer_id="",
    intent="",
    emotion=""
):
    memory.save_message(
        user_id,
        role,
        content,
        peer_id,
        intent,
        emotion
    )


def recall_user(user_id):
    return memory.get_user_summary(user_id)
