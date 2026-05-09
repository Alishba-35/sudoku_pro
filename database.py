import sqlite3
import json
from datetime import datetime


class SudokuDB:
    def __init__(self, db_path="sudoku_elite.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS saved_games (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL,
                difficulty    TEXT    NOT NULL,
                board         TEXT    NOT NULL,
                solution      TEXT    NOT NULL,
                elapsed_time  INTEGER NOT NULL DEFAULT 0,
                mistakes      INTEGER NOT NULL DEFAULT 0,
                saved_at      TEXT    NOT NULL,
                UNIQUE(username, difficulty)      -- one slot per player+difficulty
            );

            CREATE TABLE IF NOT EXISTS leaderboard (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL,
                difficulty    TEXT    NOT NULL,
                elapsed_time  INTEGER NOT NULL,
                mistakes      INTEGER NOT NULL DEFAULT 0,
                completed_at  TEXT    NOT NULL
            );
        """)
        self.conn.commit()

    # ── Save / Load ──────────────────────────────────────────────────────────

    def save_game(self, username: str, board: list, solution: list,
                  difficulty: str, elapsed_time: int, mistakes: int) -> bool:
        """Upsert a game state (one slot per username+difficulty)."""
        try:
            self.conn.execute("""
                INSERT INTO saved_games
                    (username, difficulty, board, solution, elapsed_time, mistakes, saved_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(username, difficulty) DO UPDATE SET
                    board        = excluded.board,
                    solution     = excluded.solution,
                    elapsed_time = excluded.elapsed_time,
                    mistakes     = excluded.mistakes,
                    saved_at     = excluded.saved_at
            """, (username, difficulty,
                  json.dumps(board), json.dumps(solution),
                  elapsed_time, mistakes,
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"[DB] save_game error: {e}")
            return False

    def load_game(self, username: str, difficulty: str) -> dict | None:
        """Return saved game data or None if none exists."""
        row = self.conn.execute("""
            SELECT board, solution, elapsed_time, mistakes, saved_at
            FROM   saved_games
            WHERE  username = ? AND difficulty = ?
        """, (username, difficulty)).fetchone()

        if row:
            return {
                "board":        json.loads(row["board"]),
                "solution":     json.loads(row["solution"]),
                "elapsed_time": row["elapsed_time"],
                "mistakes":     row["mistakes"],
                "saved_at":     row["saved_at"],
            }
        return None

    def has_saved_game(self, username: str, difficulty: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM saved_games WHERE username=? AND difficulty=?",
            (username, difficulty)
        ).fetchone()
        return row is not None

    def delete_save(self, username: str, difficulty: str):
        self.conn.execute(
            "DELETE FROM saved_games WHERE username=? AND difficulty=?",
            (username, difficulty)
        )
        self.conn.commit()

    # ── Leaderboard ──────────────────────────────────────────────────────────

    def record_win(self, username: str, difficulty: str,
                   elapsed_time: int, mistakes: int) -> None:
        """Record a completed game on the leaderboard."""
        self.conn.execute("""
            INSERT INTO leaderboard (username, difficulty, elapsed_time, mistakes, completed_at)
            VALUES (?, ?, ?, ?, ?)
        """, (username, difficulty, elapsed_time, mistakes,
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        self.conn.commit()

    def get_leaderboard(self, difficulty: str, limit: int = 10) -> list[dict]:
        """Top scores for a difficulty, sorted by time then fewest mistakes."""
        rows = self.conn.execute("""
            SELECT   username, elapsed_time, mistakes, completed_at
            FROM     leaderboard
            WHERE    difficulty = ?
            ORDER BY elapsed_time ASC, mistakes ASC
            LIMIT    ?
        """, (difficulty, limit)).fetchall()

        return [dict(r) for r in rows]

    def get_personal_best(self, username: str, difficulty: str) -> dict | None:
        """Best time for a specific player and difficulty."""
        row = self.conn.execute("""
            SELECT elapsed_time, mistakes, completed_at
            FROM   leaderboard
            WHERE  username = ? AND difficulty = ?
            ORDER  BY elapsed_time ASC, mistakes ASC
            LIMIT  1
        """, (username, difficulty)).fetchone()

        return dict(row) if row else None

    def get_stats(self, username: str) -> dict:
        """Aggregate stats across all difficulties."""
        row = self.conn.execute("""
            SELECT COUNT(*)                      AS games_played,
                   MIN(elapsed_time)             AS best_time,
                   ROUND(AVG(elapsed_time), 0)   AS avg_time,
                   SUM(mistakes)                 AS total_mistakes
            FROM   leaderboard
            WHERE  username = ?
        """, (username,)).fetchone()

        return dict(row) if row else {}

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def close(self):
        self.conn.close()