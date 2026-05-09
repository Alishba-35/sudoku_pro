import unittest
import copy
import os
import json
import time

from sudoku import SudokuLogic
from database import SudokuDB


# ─────────────────────────────────────────────────────────────────────────────
#  SUDOKU LOGIC TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestSudokuValidation(unittest.TestCase):
    """Tests for is_valid() and is_board_valid()"""

    def setUp(self):
        self.logic = SudokuLogic()
        # A clean empty board
        self.empty = [[0] * 9 for _ in range(9)]

    def test_valid_placement_in_empty_board(self):
        self.assertTrue(self.logic.is_valid(self.empty, 0, 0, 5))

    def test_row_conflict(self):
        self.empty[0][3] = 5
        self.assertFalse(self.logic.is_valid(self.empty, 0, 0, 5))

    def test_column_conflict(self):
        self.empty[4][0] = 7
        self.assertFalse(self.logic.is_valid(self.empty, 0, 0, 7))

    def test_box_conflict(self):
        self.empty[1][1] = 3
        self.assertFalse(self.logic.is_valid(self.empty, 0, 0, 3))

    def test_no_conflict_different_box(self):
        self.empty[0][3] = 5   # different box
        self.assertTrue(self.logic.is_valid(self.empty, 0, 0, 5))

    def test_all_digits_valid_on_empty(self):
        for n in range(1, 10):
            self.assertTrue(self.logic.is_valid(self.empty, 4, 4, n))

    def test_board_valid_on_empty(self):
        self.assertTrue(self.logic.is_board_valid(self.empty))

    def test_board_invalid_row_duplicate(self):
        self.empty[0][0] = 5
        self.empty[0][5] = 5
        self.assertFalse(self.logic.is_board_valid(self.empty))

    def test_board_invalid_col_duplicate(self):
        self.empty[0][0] = 3
        self.empty[7][0] = 3
        self.assertFalse(self.logic.is_board_valid(self.empty))

    def test_board_invalid_box_duplicate(self):
        self.empty[0][0] = 9
        self.empty[2][2] = 9
        self.assertFalse(self.logic.is_board_valid(self.empty))


class TestSudokuSolver(unittest.TestCase):
    """Tests for the backtracking solver."""

    def setUp(self):
        self.logic = SudokuLogic()

    def test_solver_fills_empty_board(self):
        board = [[0] * 9 for _ in range(9)]
        result = self.logic._solve(board)
        self.assertTrue(result)
        for r in range(9):
            for c in range(9):
                self.assertNotEqual(board[r][c], 0)

    def test_solved_board_is_valid(self):
        board = [[0] * 9 for _ in range(9)]
        self.logic._solve(board)
        self.assertTrue(self.logic.is_board_valid(board))

    def test_solver_solves_known_puzzle(self):
        # A well-known solvable puzzle
        puzzle = [
            [5,3,0, 0,7,0, 0,0,0],
            [6,0,0, 1,9,5, 0,0,0],
            [0,9,8, 0,0,0, 0,6,0],
            [8,0,0, 0,6,0, 0,0,3],
            [4,0,0, 8,0,3, 0,0,1],
            [7,0,0, 0,2,0, 0,0,6],
            [0,6,0, 0,0,0, 2,8,0],
            [0,0,0, 4,1,9, 0,0,5],
            [0,0,0, 0,8,0, 0,7,9],
        ]
        result = self.logic._solve(puzzle)
        self.assertTrue(result)
        self.assertTrue(self.logic.is_board_valid(puzzle))

    def test_solver_returns_false_on_unsolvable(self):
        # Two 5s in the same row — impossible
        board = [[0] * 9 for _ in range(9)]
        board[0][0] = 5
        board[0][1] = 5
        result = self.logic._solve(board)
        self.assertFalse(result)

    def test_count_solutions_unique(self):
        board = [[0] * 9 for _ in range(9)]
        self.logic._solve(board, randomize=False)
        # A fully solved board has exactly 1 solution
        count = self.logic._count_solutions(copy.deepcopy(board))
        self.assertEqual(count, 1)


class TestSudokuGeneration(unittest.TestCase):
    """Tests for puzzle generation across difficulties."""

    def setUp(self):
        self.logic = SudokuLogic()

    def _count_filled(self, board):
        return sum(1 for r in range(9) for c in range(9) if board[r][c] != 0)

    def test_generate_returns_9x9(self):
        board = self.logic.generate("Easy")
        self.assertEqual(len(board), 9)
        self.assertTrue(all(len(row) == 9 for row in board))

    def test_generate_easy_has_more_clues(self):
        board = self.logic.generate("Easy")
        filled = self._count_filled(board)
        self.assertGreaterEqual(filled, 81 - 36)   # at most 36 removed

    def test_generate_hard_has_fewer_clues(self):
        board = self.logic.generate("Hard")
        filled = self._count_filled(board)
        self.assertLessEqual(filled, 81 - 50)      # at least 50 removed

    def test_solution_stored_after_generate(self):
        self.logic.generate("Medium")
        self.assertEqual(len(self.logic.solution), 9)
        # Solution must be fully filled
        self.assertEqual(
            sum(self.logic.solution[r][c] for r in range(9) for c in range(9)) > 0,
            True
        )

    def test_solution_is_valid(self):
        self.logic.generate("Medium")
        self.assertTrue(self.logic.is_board_valid(self.logic.solution))

    def test_puzzle_cells_match_solution(self):
        """Every pre-filled cell must match the solution."""
        board = self.logic.generate("Easy")
        for r in range(9):
            for c in range(9):
                if board[r][c] != 0:
                    self.assertEqual(board[r][c], self.logic.solution[r][c])

    def test_default_difficulty_is_medium(self):
        board = self.logic.generate()   # no argument
        self.assertIsNotNone(board)

    def test_generate_returns_independent_copy(self):
        """Mutating the returned board must not affect the solution."""
        board = self.logic.generate("Easy")
        for r in range(9):
            for c in range(9):
                board[r][c] = 0
        self.assertNotEqual(self.logic.solution, board)


class TestSudokuHint(unittest.TestCase):
    """Tests for the MRV hint system."""

    def setUp(self):
        self.logic = SudokuLogic()
        self.logic.generate("Easy")

    def test_hint_returns_tuple(self):
        board = copy.deepcopy(self.logic.board)
        result = self.logic.get_hint(board)
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 3)

    def test_hint_targets_empty_cell(self):
        board = copy.deepcopy(self.logic.board)
        r, c, val = self.logic.get_hint(board)
        self.assertEqual(board[r][c], 0)

    def test_hint_value_matches_solution(self):
        board = copy.deepcopy(self.logic.board)
        r, c, val = self.logic.get_hint(board)
        self.assertEqual(val, self.logic.solution[r][c])

    def test_hint_returns_none_on_full_board(self):
        result = self.logic.get_hint(self.logic.solution)
        self.assertIsNone(result)

    def test_hint_within_bounds(self):
        board = copy.deepcopy(self.logic.board)
        r, c, val = self.logic.get_hint(board)
        self.assertIn(r, range(9))
        self.assertIn(c, range(9))
        self.assertIn(val, range(1, 10))


class TestSudokuCompletion(unittest.TestCase):
    """Tests for is_complete() and count_empty()."""

    def setUp(self):
        self.logic = SudokuLogic()
        self.logic.generate("Easy")

    def test_solution_is_complete(self):
        self.assertTrue(self.logic.is_complete(self.logic.solution))

    def test_partial_board_is_not_complete(self):
        self.assertFalse(self.logic.is_complete(self.logic.board))

    def test_count_empty_on_solution(self):
        self.assertEqual(self.logic.count_empty(self.logic.solution), 0)

    def test_count_empty_on_blank_board(self):
        blank = [[0] * 9 for _ in range(9)]
        self.assertEqual(self.logic.count_empty(blank), 81)

    def test_count_empty_after_generate(self):
        empty = self.logic.count_empty(self.logic.board)
        self.assertGreater(empty, 0)
        self.assertLess(empty, 81)


# ─────────────────────────────────────────────────────────────────────────────
#  DATABASE TESTS
# ─────────────────────────────────────────────────────────────────────────────

class TestSudokuDB(unittest.TestCase):
    """Tests for save/load and leaderboard operations."""

    TEST_DB = "test_sudoku_elite.db"

    def setUp(self):
        self.db = SudokuDB(self.TEST_DB)
        self.logic = SudokuLogic()
        self.logic.generate("Medium")
        self.board    = copy.deepcopy(self.logic.board)
        self.solution = copy.deepcopy(self.logic.solution)

    def tearDown(self):
        self.db.close()
        if os.path.exists(self.TEST_DB):
            os.remove(self.TEST_DB)

    # ── Save / Load ──────────────────────────────────────────────────────────

    def test_save_returns_true(self):
        ok = self.db.save_game("Alice", self.board, self.solution,
                               "Medium", 120, 2)
        self.assertTrue(ok)

    def test_load_returns_none_when_no_save(self):
        result = self.db.load_game("NoOne", "Easy")
        self.assertIsNone(result)

    def test_save_and_load_roundtrip(self):
        self.db.save_game("Alice", self.board, self.solution,
                          "Medium", 120, 2)
        data = self.db.load_game("Alice", "Medium")
        self.assertIsNotNone(data)
        self.assertEqual(data["board"],    self.board)
        self.assertEqual(data["solution"], self.solution)
        self.assertEqual(data["elapsed_time"], 120)
        self.assertEqual(data["mistakes"],     2)

    def test_save_overwrites_previous(self):
        self.db.save_game("Alice", self.board, self.solution, "Medium", 100, 1)
        self.db.save_game("Alice", self.board, self.solution, "Medium", 200, 3)
        data = self.db.load_game("Alice", "Medium")
        self.assertEqual(data["elapsed_time"], 200)
        self.assertEqual(data["mistakes"],     3)

    def test_has_saved_game_true(self):
        self.db.save_game("Alice", self.board, self.solution, "Medium", 60, 0)
        self.assertTrue(self.db.has_saved_game("Alice", "Medium"))

    def test_has_saved_game_false(self):
        self.assertFalse(self.db.has_saved_game("Ghost", "Hard"))

    def test_delete_save(self):
        self.db.save_game("Alice", self.board, self.solution, "Easy", 90, 1)
        self.db.delete_save("Alice", "Easy")
        self.assertFalse(self.db.has_saved_game("Alice", "Easy"))

    def test_different_difficulties_are_independent(self):
        self.db.save_game("Alice", self.board, self.solution, "Easy",   60, 0)
        self.db.save_game("Alice", self.board, self.solution, "Medium", 90, 1)
        easy_data   = self.db.load_game("Alice", "Easy")
        medium_data = self.db.load_game("Alice", "Medium")
        self.assertEqual(easy_data["elapsed_time"],   60)
        self.assertEqual(medium_data["elapsed_time"], 90)

    # ── Leaderboard ──────────────────────────────────────────────────────────

    def test_record_win_and_retrieve(self):
        self.db.record_win("Alice", "Medium", 180, 1)
        rows = self.db.get_leaderboard("Medium")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["username"],     "Alice")
        self.assertEqual(rows[0]["elapsed_time"], 180)

    def test_leaderboard_sorted_by_time(self):
        self.db.record_win("Alice", "Easy", 300, 0)
        self.db.record_win("Bob",   "Easy", 150, 0)
        self.db.record_win("Carol", "Easy", 200, 0)
        rows = self.db.get_leaderboard("Easy")
        times = [r["elapsed_time"] for r in rows]
        self.assertEqual(times, sorted(times))

    def test_leaderboard_empty_for_new_difficulty(self):
        rows = self.db.get_leaderboard("Hard")
        self.assertEqual(rows, [])

    def test_leaderboard_limit_respected(self):
        for i in range(15):
            self.db.record_win(f"User{i}", "Medium", 100 + i, 0)
        rows = self.db.get_leaderboard("Medium", limit=10)
        self.assertEqual(len(rows), 10)

    def test_personal_best_returns_none_if_no_wins(self):
        pb = self.db.get_personal_best("Alice", "Easy")
        self.assertIsNone(pb)

    def test_personal_best_returns_fastest(self):
        self.db.record_win("Alice", "Hard", 500, 2)
        self.db.record_win("Alice", "Hard", 300, 1)
        self.db.record_win("Alice", "Hard", 400, 0)
        pb = self.db.get_personal_best("Alice", "Hard")
        self.assertEqual(pb["elapsed_time"], 300)

    def test_personal_best_is_per_difficulty(self):
        self.db.record_win("Alice", "Easy",   100, 0)
        self.db.record_win("Alice", "Medium", 200, 0)
        easy_pb   = self.db.get_personal_best("Alice", "Easy")
        medium_pb = self.db.get_personal_best("Alice", "Medium")
        self.assertEqual(easy_pb["elapsed_time"],   100)
        self.assertEqual(medium_pb["elapsed_time"], 200)

    def test_get_stats_returns_correct_counts(self):
        self.db.record_win("Alice", "Easy",   120, 1)
        self.db.record_win("Alice", "Medium", 200, 2)
        stats = self.db.get_stats("Alice")
        self.assertEqual(stats["games_played"],   2)
        self.assertEqual(stats["total_mistakes"],  3)

    def test_get_stats_empty_for_new_user(self):
        stats = self.db.get_stats("Nobody")
        self.assertEqual(stats.get("games_played"), 0)

    def test_multiple_users_dont_interfere(self):
        self.db.record_win("Alice", "Easy", 100, 0)
        self.db.record_win("Bob",   "Easy", 200, 0)
        alice_pb = self.db.get_personal_best("Alice", "Easy")
        bob_pb   = self.db.get_personal_best("Bob",   "Easy")
        self.assertEqual(alice_pb["elapsed_time"], 100)
        self.assertEqual(bob_pb["elapsed_time"],   200)


# ─────────────────────────────────────────────────────────────────────────────
#  INTEGRATION TESTS  (logic + db working together)
# ─────────────────────────────────────────────────────────────────────────────

class TestIntegration(unittest.TestCase):

    TEST_DB = "test_integration.db"

    def setUp(self):
        self.logic = SudokuLogic()
        self.db    = SudokuDB(self.TEST_DB)

    def tearDown(self):
        self.db.close()
        if os.path.exists(self.TEST_DB):
            os.remove(self.TEST_DB)

    def test_full_game_save_load_complete(self):
        """Generate → save mid-game → load → finish → record win."""
        board = self.logic.generate("Easy")
        self.db.save_game("Tester", board, self.logic.solution,
                          "Easy", 60, 1)

        data = self.db.load_game("Tester", "Easy")
        restored_board = data["board"]
        self.logic.solution = data["solution"]

        # Fill all empty cells with correct answers
        for r in range(9):
            for c in range(9):
                if restored_board[r][c] == 0:
                    restored_board[r][c] = self.logic.solution[r][c]

        self.assertTrue(self.logic.is_complete(restored_board))
        self.db.record_win("Tester", "Easy", 180, 1)

        pb = self.db.get_personal_best("Tester", "Easy")
        self.assertEqual(pb["elapsed_time"], 180)

    def test_hint_fills_cell_then_checks_complete(self):
        """Use hints to solve the whole puzzle and verify completion."""
        board = self.logic.generate("Easy")
        board = copy.deepcopy(board)

        for _ in range(81):   # safety cap
            hint = self.logic.get_hint(board)
            if hint is None:
                break
            r, c, val = hint
            board[r][c] = val

        self.assertTrue(self.logic.is_complete(board))

    def test_generate_multiple_difficulties_all_valid(self):
        for diff in ("Easy", "Medium", "Hard"):
            with self.subTest(difficulty=diff):
                self.logic.generate(diff)
                self.assertTrue(self.logic.is_board_valid(self.logic.solution))

    def test_save_multiple_users_same_difficulty(self):
        for user in ("Alice", "Bob", "Carol"):
            board = self.logic.generate("Medium")
            self.db.save_game(user, board, self.logic.solution,
                              "Medium", 100, 0)
        for user in ("Alice", "Bob", "Carol"):
            data = self.db.load_game(user, "Medium")
            self.assertIsNotNone(data)


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    unittest.main(verbosity=2)