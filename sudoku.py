import random
import copy


class SudokuLogic:
    """Puzzle generation + solving with guaranteed unique solution."""

    DIFFICULTY_REMOVALS = {"Easy": 32, "Medium": 46, "Hard": 54}

    def __init__(self):
        self.board: list[list[int]] = []
        self.solution: list[list[int]] = []

    # ── Validation ────────────────────────────────────────────────────────────

    def is_valid(self, board: list[list[int]], r: int, c: int, n: int) -> bool:
        """Check if placing n at (r, c) is legal."""
        if n in board[r]:
            return False
        if n in (board[i][c] for i in range(9)):
            return False
        sr, sc = (r // 3) * 3, (c // 3) * 3
        for i in range(3):
            for j in range(3):
                if board[sr + i][sc + j] == n:
                    return False
        return True

    def is_board_valid(self, board: list[list[int]]) -> bool:
        """Return True if no duplicates exist in any row / col / box."""
        for i in range(9):
            row = [x for x in board[i] if x != 0]
            col = [board[r][i] for r in range(9) if board[r][i] != 0]
            if len(row) != len(set(row)) or len(col) != len(set(col)):
                return False
        for br in range(3):
            for bc in range(3):
                block = [
                    board[br * 3 + r][bc * 3 + c]
                    for r in range(3) for c in range(3)
                    if board[br * 3 + r][bc * 3 + c] != 0
                ]
                if len(block) != len(set(block)):
                    return False
        return True

    # ── Solving ───────────────────────────────────────────────────────────────

    def _solve(self, board: list[list[int]], randomize: bool = False) -> bool:
        """Backtracking solver. Randomize order for generation."""
        for r in range(9):
            for c in range(9):
                if board[r][c] == 0:
                    nums = list(range(1, 10))
                    if randomize:
                        random.shuffle(nums)
                    for n in nums:
                        if self.is_valid(board, r, c, n):
                            board[r][c] = n
                            if self._solve(board, randomize):
                                return True
                            board[r][c] = 0
                    return False
        return True

    def _count_solutions(self, board: list[list[int]], limit: int = 2) -> int:
        """Count solutions up to `limit` (stops early for efficiency)."""
        for r in range(9):
            for c in range(9):
                if board[r][c] == 0:
                    count = 0
                    for n in range(1, 10):
                        if self.is_valid(board, r, c, n):
                            board[r][c] = n
                            count += self._count_solutions(board, limit)
                            board[r][c] = 0
                            if count >= limit:
                                return count
                    return count
        return 1  # fully filled → one solution found

    # ── Generation ────────────────────────────────────────────────────────────

    def generate(self, difficulty: str = "Medium") -> list[list[int]]:
        """
        Generate a puzzle with a UNIQUE solution.
        Returns the puzzle grid (0 = empty cell).
        """
        # 1. Build a complete solved board with random ordering
        base = [[0] * 9 for _ in range(9)]
        self._solve(base, randomize=True)
        self.solution = copy.deepcopy(base)

        # 2. Remove numbers while keeping solution unique
        target_removals = self.DIFFICULTY_REMOVALS.get(difficulty, 46)
        removed = 0
        positions = [(r, c) for r in range(9) for c in range(9)]
        random.shuffle(positions)

        for r, c in positions:
            if removed >= target_removals:
                break
            backup = base[r][c]
            base[r][c] = 0

            test = copy.deepcopy(base)
            if self._count_solutions(test) != 1:
                # Removing this cell breaks uniqueness – put it back
                base[r][c] = backup
            else:
                removed += 1

        self.board = base
        return copy.deepcopy(base)

    # ── Hints ─────────────────────────────────────────────────────────────────

    def get_hint(self, board: list[list[int]]) -> tuple[int, int, int] | None:
        """
        Return (row, col, value) for one empty cell, chosen by
        'minimum remaining values' heuristic (most constrained first).
        Returns None if no empty cells remain.
        """
        best = None
        best_options = 10

        for r in range(9):
            for c in range(9):
                if board[r][c] == 0:
                    options = sum(
                        1 for n in range(1, 10)
                        if self.is_valid(board, r, c, n)
                    )
                    if options < best_options:
                        best_options = options
                        best = (r, c)

        if best:
            r, c = best
            return r, c, self.solution[r][c]
        return None

    # ── Completion Check ──────────────────────────────────────────────────────

    def is_complete(self, board: list[list[int]]) -> bool:
        """True when every cell matches the solution."""
        return all(
            board[r][c] == self.solution[r][c]
            for r in range(9) for c in range(9)
        )

    def count_empty(self, board: list[list[int]]) -> int:
        return sum(1 for r in range(9) for c in range(9) if board[r][c] == 0)