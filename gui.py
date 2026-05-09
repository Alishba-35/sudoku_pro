import customtkinter as ctk
from tkinter import messagebox, simpledialog
import time
import copy

from sudoku import SudokuLogic
from database import SudokuDB


# ─── Colour Palette ────────────────────────────────────────────────────────────
C = {
    "bg":           "#0F111A",
    "sidebar":      "#161925",
    "card":         "#1F2335",
    "cell":         "#1F2335",
    "cell_sel":     "#2A2F45",      # selected cell
    "cell_peer":    "#1C2030",      # same row / col / box
    "cell_same":    "#243340",      # same number highlighted
    "cell_correct": "#1A2B1A",      # correct answer bg flash
    "cell_wrong":   "#2B1A1A",      # wrong answer bg flash
    "border":       "#00D4FF",
    "subgrid":      "#1A1B26",
    "txt_fixed":    "#00D4FF",
    "txt_user":     "#9ECE6A",
    "txt_wrong":    "#F7768E",
    "txt_hint":     "#E0AF68",
    "txt_muted":    "#565F89",
    "txt_notes":    "#7AA2F7",
    "accent":       "#00D4FF",
    "green":        "#9ECE6A",
    "red":          "#F7768E",
    "yellow":       "#E0AF68",
    "blue":         "#7AA2F7",
    "panel":        "#24283B",
}

FONT_TITLE  = ("Impact", 40)
FONT_TIMER  = ("Consolas", 28, "bold")
FONT_NUM    = ("Verdana", 20, "bold")
FONT_NOTE   = ("Arial", 7)
FONT_BTN    = ("Arial", 12, "bold")
FONT_PAD    = ("Verdana", 18, "bold")

USERNAME = "Player"   # change or prompt at launch


class SudokuGUI(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("SUDOKU ELITE")
        self.after(0, lambda: self.state("zoomed"))
        self.configure(fg_color=C["bg"])

        self.logic   = SudokuLogic()
        self.db      = SudokuDB()
        self.cells   = {}           # (r,c) → {"frame","main","notes","fixed","value"}
        self.selected: tuple | None = None
        self.mistakes    = 0
        self.start_time  = time.time()
        self.pencil_mode = False
        self.undo_stack: list[dict] = []    # snapshots for undo
        self.current_board: list[list[int]] = []
        self.paused = False

        self._build_ui()
        self.new_game()
        self._tick()

    # ── UI Construction ────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_board_area()

    def _build_sidebar(self):
        # Outer shell — fixed width, never shrinks
        self.side = ctk.CTkFrame(self, width=270, fg_color=C["sidebar"], corner_radius=0)
        self.side.grid(row=0, column=0, sticky="nsew")
        self.side.grid_propagate(False)
        self.side.grid_rowconfigure(0, weight=1)   # scroll area expands
        self.side.grid_rowconfigure(1, weight=0)   # exit row stays at bottom

        # ── Scrollable content area ─────────────────────────────────────────
        scroll = ctk.CTkScrollableFrame(
            self.side, fg_color="transparent",
            scrollbar_button_color=C["panel"],
            scrollbar_button_hover_color=C["accent"],
        )
        scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)

        # Title
        ctk.CTkLabel(scroll, text="SUDOKU", font=("Impact", 36),
                     text_color=C["accent"]).pack(pady=(20, 0))
        ctk.CTkLabel(scroll, text="E L I T E", font=("Arial", 9, "bold"),
                     text_color=C["txt_muted"]).pack(pady=(0, 10))

        # Stats card
        stats = ctk.CTkFrame(scroll, fg_color=C["card"], corner_radius=10)
        stats.pack(pady=6, padx=14, fill="x")
        self.timer_lbl = ctk.CTkLabel(stats, text="00:00",
                                       font=("Consolas", 26, "bold"),
                                       text_color=C["accent"])
        self.timer_lbl.pack(pady=(10, 2))
        self.mistake_lbl = ctk.CTkLabel(stats, text="MISTAKES: 0",
                                         font=("Arial", 11), text_color=C["red"])
        self.mistake_lbl.pack(pady=(0, 2))
        self.empty_lbl = ctk.CTkLabel(stats, text="CELLS LEFT: 81",
                                       font=("Arial", 10), text_color=C["txt_muted"])
        self.empty_lbl.pack(pady=(0, 8))

        # Difficulty selector
        self.diff_menu = ctk.CTkSegmentedButton(
            scroll, values=["Easy", "Medium", "Hard"],
            selected_color=C["accent"], selected_hover_color="#00AACC",
            unselected_color=C["panel"], height=30,
            command=self._on_difficulty_change
        )
        self.diff_menu.set("Medium")
        self.diff_menu.pack(pady=8, padx=14)

        # Pencil toggle
        self.pencil_btn = ctk.CTkButton(
            scroll, text="✏  PENCIL: OFF",
            fg_color=C["panel"], text_color="#fff",
            font=FONT_BTN, height=32,
            command=self.toggle_pencil
        )
        self.pencil_btn.pack(pady=3, padx=18, fill="x")

        # Action buttons
        for label, cmd, color in [
            ("💡  HINT",         self.hint,             C["yellow"]),
            ("↩  UNDO",          self.undo,             C["blue"]),
            ("💾  SAVE GAME",    self.save,             C["blue"]),
            ("📂  LOAD GAME",    self.load,             C["panel"]),
            ("🏆  LEADERBOARD", self.show_leaderboard,  C["panel"]),
            ("🔄  NEW GAME",     self.new_game,         C["green"]),
        ]:
            ctk.CTkButton(
                scroll, text=label, fg_color=color,
                text_color=C["bg"] if color not in (C["panel"],) else "#fff",
                font=FONT_BTN, height=32, command=cmd
            ).pack(pady=3, padx=18, fill="x")

        # Number pad — fills sidebar width evenly
        ctk.CTkLabel(scroll, text="─── NUMBER PAD ───",
                     font=("Arial", 9, "bold"),
                     text_color=C["txt_muted"]).pack(pady=(12, 4))
        pad_grid = ctk.CTkFrame(scroll, fg_color="transparent")
        pad_grid.pack(fill="x", padx=14, pady=(0, 14))
        for col in range(3):
            pad_grid.grid_columnconfigure(col, weight=1)
        self.pad_btns: dict[int, ctk.CTkButton] = {}
        for i, n in enumerate(range(1, 10)):
            btn = ctk.CTkButton(
                pad_grid, text=str(n), height=42,
                fg_color=C["panel"], text_color="#fff",
                font=("Verdana", 16, "bold"), corner_radius=6,
                command=lambda num=n: self._pad_input(num)
            )
            btn.grid(row=i // 3, column=i % 3, padx=3, pady=3, sticky="ew")
            self.pad_btns[n] = btn

        # ── EXIT pinned at bottom ───────────────────────────────────────────
        exit_bar = ctk.CTkFrame(self.side, fg_color=C["sidebar"], corner_radius=0)
        exit_bar.grid(row=1, column=0, sticky="ew", padx=0, pady=0)
        ctk.CTkButton(
            exit_bar, text="⏻  EXIT", fg_color=C["panel"],
            text_color=C["red"], font=FONT_BTN, height=36,
            command=self._on_quit
        ).pack(fill="x", padx=18, pady=10)

    def _build_board_area(self):
        self.board_area = ctk.CTkFrame(self, fg_color="transparent")
        self.board_area.grid(row=0, column=1, sticky="nsew")

        self.board_grid = ctk.CTkFrame(self.board_area,
                                        fg_color=C["border"], corner_radius=2)
        self.board_grid.place(relx=0.5, rely=0.5, anchor="center")

    # ── Grid Drawing ──────────────────────────────────────────────────────────

    def draw_grid(self, data: list[list[int]]):
        for w in self.board_grid.winfo_children():
            w.destroy()
        self.cells = {}
        self.current_board = copy.deepcopy(data)

        for sub_r in range(3):
            for sub_c in range(3):
                sub_f = ctk.CTkFrame(
                    self.board_grid, fg_color=C["subgrid"],
                    corner_radius=0, border_width=1, border_color=C["border"]
                )
                sub_f.grid(row=sub_r, column=sub_c, padx=1, pady=1)

                for r in range(3):
                    for c in range(3):
                        ar, ac = sub_r * 3 + r, sub_c * 3 + c
                        val    = data[ar][ac]

                        f = ctk.CTkFrame(sub_f, width=52, height=52,
                                          fg_color=C["cell"], corner_radius=0)
                        f.grid(row=r, column=c, padx=1, pady=1)
                        f.grid_propagate(False)

                        main_lbl = ctk.CTkLabel(
                            f, text=str(val) if val else "",
                            font=FONT_NUM,
                            text_color=C["txt_fixed"] if val else C["txt_muted"]
                        )
                        main_lbl.place(relx=0.5, rely=0.44, anchor="center")

                        # 3×3 pencil marks grid
                        notes_frame = ctk.CTkFrame(f, fg_color="transparent", width=48, height=18)
                        notes_frame.place(relx=0.5, rely=0.83, anchor="center")
                        note_labels: dict[int, ctk.CTkLabel] = {}
                        for i, pn in enumerate(range(1, 10)):
                            nl = ctk.CTkLabel(notes_frame, text="", width=14, height=6,
                                              font=("Arial", 6), text_color=C["txt_notes"])
                            nl.grid(row=i // 3, column=i % 3)
                            note_labels[pn] = nl

                        # click binding
                        for widget in (f, main_lbl):
                            widget.bind("<Button-1>",
                                         lambda e, row=ar, col=ac: self.select(row, col))

                        self.cells[(ar, ac)] = {
                            "frame":       f,
                            "main":        main_lbl,
                            "notes_frame": notes_frame,
                            "note_labels": note_labels,
                            "fixed":       val != 0,
                            "value":       val,
                            "wrong":       False,
                            "pencil_nums": set(),
                        }

        self.bind("<Key>",    self._on_key)
        self.bind("<Delete>", self._erase)
        self.bind("<BackSpace>", self._erase)
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Up>",    lambda e: self._move(-1,  0))
        self.bind("<Down>",  lambda e: self._move( 1,  0))
        self.bind("<Left>",  lambda e: self._move( 0, -1))
        self.bind("<Right>", lambda e: self._move( 0,  1))

        self._update_empty_count()
        self._update_pad_state()

    # ── Selection & Highlighting ──────────────────────────────────────────────

    def select(self, r: int, c: int):
        self.selected = (r, c)
        self._refresh_highlights()

    def _refresh_highlights(self):
        if not self.selected:
            return
        sr, sc = self.selected
        sel_val = self.current_board[sr][sc]

        for (r, c), item in self.cells.items():
            is_sel    = (r, c) == (sr, sc)
            is_peer   = (r == sr or c == sc or
                          (r // 3 == sr // 3 and c // 3 == sc // 3))
            is_same   = sel_val != 0 and self.current_board[r][c] == sel_val

            if is_sel:
                bg = C["cell_sel"]
            elif is_same and not is_peer:
                bg = C["cell_same"]
            elif is_peer:
                bg = C["cell_peer"]
            else:
                bg = C["cell"]

            # don't override flash colours
            if not item["wrong"]:
                item["frame"].configure(fg_color=bg)

    def _move(self, dr: int, dc: int):
        if not self.selected:
            self.select(0, 0)
            return
        r, c = self.selected
        self.select((r + dr) % 9, (c + dc) % 9)

    # ── Input Handling ────────────────────────────────────────────────────────

    def _on_key(self, event):
        if not self.selected:
            return
        if event.char.isdigit() and event.char != "0":
            self._enter_number(int(event.char))

    def _pad_input(self, num: int):
        if self.selected:
            self._enter_number(num)

    def _erase(self, event=None):
        if not self.selected:
            return
        r, c = self.selected
        item = self.cells[(r, c)]
        if item["fixed"]:
            return
        self._push_undo()
        item["pencil_nums"].clear()
        self._render_notes(r, c)
        item["main"].configure(text="")
        item["value"] = 0
        self.current_board[r][c] = 0
        item["frame"].configure(fg_color=C["cell_sel"])
        item["wrong"] = False
        self._update_empty_count()

    def _enter_number(self, num: int):
        if not self.selected:
            return
        r, c = self.selected
        item = self.cells[(r, c)]
        if item["fixed"]:
            return

        if self.pencil_mode:
            self._push_undo()
            if num in item["pencil_nums"]:
                item["pencil_nums"].discard(num)
            else:
                item["pencil_nums"].add(num)
            self._render_notes(r, c)
            return

        # Normal mode
        if item["value"] == num:
            return   # same number typed again – ignore

        self._push_undo()

        if self.logic.solution[r][c] == num:
            # ── Correct ──
            item["value"] = num
            self.current_board[r][c] = num
            item["main"].configure(text=str(num), text_color=C["txt_user"])
            item["pencil_nums"].clear()
            self._render_notes(r, c)
            item["wrong"] = False

            # Flash green background briefly
            item["frame"].configure(fg_color=C["cell_correct"])
            self.after(300, lambda it=item: it["frame"].configure(
                fg_color=C["cell_sel"]) if self.selected == (r, c) else None)

            # Auto-clear matching pencil marks in peers
            self._clear_peer_notes(r, c, num)

            self._update_empty_count()
            self._update_pad_state()

            if self.logic.is_complete(self.current_board):
                self.after(400, self._win)
        else:
            # ── Wrong ──
            self.mistakes += 1
            self.mistake_lbl.configure(text=f"MISTAKES: {self.mistakes}")
            item["main"].configure(text=str(num), text_color=C["txt_wrong"])
            item["wrong"] = True

            # Flash red background
            item["frame"].configure(fg_color=C["cell_wrong"])
            self.after(600, lambda it=item: (
                it["frame"].configure(fg_color=C["cell_sel"]),
                it["main"].configure(text=""),
                it.__setitem__("wrong", False),
            ) if True else None)

            # Reset cell after flash
            self.after(650, lambda it=item, row=r, col=c: self._reset_wrong_cell(it, row, col))


    def _reset_wrong_cell(self, item: dict, r: int, c: int):
        item["main"].configure(text="")
        item["wrong"] = False
        item["frame"].configure(
            fg_color=C["cell_sel"] if self.selected == (r, c) else C["cell"]
        )

    # ── Pencil Marks ──────────────────────────────────────────────────────────

    def _render_notes(self, r: int, c: int):
        item = self.cells[(r, c)]
        for n, lbl in item["note_labels"].items():
            lbl.configure(text=str(n) if n in item["pencil_nums"] else "")

    def _clear_peer_notes(self, r: int, c: int, num: int):
        """Remove `num` from pencil marks in the same row, col, and box."""
        for (pr, pc), item in self.cells.items():
            if (pr == r or pc == c or
                    (pr // 3 == r // 3 and pc // 3 == c // 3)):
                if num in item["pencil_nums"]:
                    item["pencil_nums"].discard(num)
                    self._render_notes(pr, pc)

    # ── Undo ─────────────────────────────────────────────────────────────────

    def _push_undo(self):
        snapshot = {
            (r, c): {
                "value":       item["value"],
                "pencil_nums": set(item["pencil_nums"]),
            }
            for (r, c), item in self.cells.items()
        }
        self.undo_stack.append(snapshot)
        if len(self.undo_stack) > 60:
            self.undo_stack.pop(0)

    def undo(self):
        if not self.undo_stack:
            return
        snap = self.undo_stack.pop()
        for (r, c), state in snap.items():
            item = self.cells[(r, c)]
            if item["fixed"]:
                continue
            item["value"] = state["value"]
            item["pencil_nums"] = state["pencil_nums"]
            self.current_board[r][c] = state["value"]

            item["main"].configure(
                text=str(state["value"]) if state["value"] else "",
                text_color=C["txt_user"]
            )
            item["wrong"] = False
            self._render_notes(r, c)

        self._refresh_highlights()
        self._update_empty_count()
        self._update_pad_state()

    # ── Hint ─────────────────────────────────────────────────────────────────

    def hint(self):
        result = self.logic.get_hint(self.current_board)
        if result is None:
            return
        r, c, val = result
        item = self.cells[(r, c)]
        self._push_undo()
        item["value"] = val
        self.current_board[r][c] = val
        item["main"].configure(text=str(val), text_color=C["txt_hint"])
        item["pencil_nums"].clear()
        self._render_notes(r, c)
        self._clear_peer_notes(r, c, val)
        self.select(r, c)
        self._update_empty_count()
        self._update_pad_state()

        if self.logic.is_complete(self.current_board):
            self.after(400, self._win)

    # ── Number Pad State ─────────────────────────────────────────────────────

    def _update_pad_state(self):
        """Dim pad buttons for fully-placed numbers."""
        counts = [0] * 10
        for item in self.cells.values():
            v = item["value"]
            if v:
                counts[v] += 1
        for n, btn in self.pad_btns.items():
            if counts[n] >= 9:
                btn.configure(fg_color="#111", text_color=C["txt_muted"],
                               state="disabled")
            else:
                btn.configure(fg_color=C["panel"], text_color="#fff",
                               state="normal")

    def _update_empty_count(self):
        empty = sum(1 for item in self.cells.values() if item["value"] == 0)
        self.empty_lbl.configure(text=f"CELLS LEFT: {empty}")

    # ── Game Flow ────────────────────────────────────────────────────────────

    def _on_difficulty_change(self, _=None):
        if messagebox.askyesno("New Game",
                                "Change difficulty? Current progress will be lost."):
            self.new_game()
        else:
            self.diff_menu.set(self.diff_menu.get())

    def new_game(self):
        self.mistakes  = 0
        self.undo_stack.clear()
        self.selected  = None
        self.mistake_lbl.configure(text="MISTAKES: 0")
        self.start_time = time.time()
        puzzle = self.logic.generate(self.diff_menu.get())
        self.draw_grid(puzzle)

    def toggle_pencil(self):
        self.pencil_mode = not self.pencil_mode
        on = self.pencil_mode
        self.pencil_btn.configure(
            text=f"✏  PENCIL: {'ON' if on else 'OFF'}",
            fg_color=C["accent"] if on else C["panel"],
            text_color=C["bg"] if on else "#fff"
        )

    # ── Save / Load ───────────────────────────────────────────────────────────

    def save(self):
        board = [[self.cells[(r, c)]["value"] for c in range(9)] for r in range(9)]
        ok = self.db.save_game(
            USERNAME, board, self.logic.solution,
            self.diff_menu.get(),
            int(time.time() - self.start_time),
            self.mistakes
        )
        if ok:
            messagebox.showinfo("SAVED", "Game saved successfully ✔")
        else:
            messagebox.showerror("ERROR", "Could not save game.")

    def load(self):
        data = self.db.load_game(USERNAME, self.diff_menu.get())
        if not data:
            messagebox.showinfo("LOAD", f"No saved game found for {self.diff_menu.get()}.")
            return
        if not messagebox.askyesno("LOAD GAME",
                                    f"Load saved game from {data['saved_at']}?\n"
                                    f"Elapsed: {data['elapsed_time']//60:02d}:{data['elapsed_time']%60:02d} | "
                                    f"Mistakes: {data['mistakes']}"):
            return
        self.logic.solution = data["solution"]
        self.mistakes = data["mistakes"]
        self.mistake_lbl.configure(text=f"MISTAKES: {self.mistakes}")
        self.start_time = time.time() - data["elapsed_time"]
        self.undo_stack.clear()
        self.draw_grid(data["board"])

        # Restore txt_user colour for cells already filled by user
        for (r, c), item in self.cells.items():
            if not item["fixed"] and item["value"] != 0:
                item["main"].configure(text_color=C["txt_user"])

    # ── Win Celebration ───────────────────────────────────────────────────────

    def _win(self):
        import random, math
        elapsed = int(time.time() - self.start_time)
        self.db.record_win(USERNAME, self.diff_menu.get(), elapsed, self.mistakes)
        pb = self.db.get_personal_best(USERNAME, self.diff_menu.get())

        # ── Overlay window ────────────────────────────────────────────────
        ov = ctk.CTkToplevel(self)
        ov.title("YOU WIN!")
        ov.geometry("560x520")
        ov.resizable(False, False)
        ov.configure(fg_color=C["bg"])
        ov.grab_set()
        ov.lift()

        # Canvas for confetti behind everything
        import tkinter as tk
        canvas = tk.Canvas(ov, width=560, height=520,
                           bg=C["bg"], highlightthickness=0)
        canvas.place(x=0, y=0)

        # Generate confetti particles
        COLOURS = ["#00D4FF","#9ECE6A","#E0AF68","#F7768E","#7AA2F7","#BB9AF7","#FF9E64"]
        particles = []
        for _ in range(90):
            x = random.randint(20, 540)
            particles.append({
                "x": x, "y": random.randint(-60, -4),
                "dx": random.uniform(-1.2, 1.2),
                "dy": random.uniform(2.5, 5.5),
                "size": random.randint(6, 14),
                "colour": random.choice(COLOURS),
                "rot": random.uniform(0, math.pi),
                "drot": random.uniform(-0.12, 0.12),
                "id": None,
            })

        def animate_confetti(step=0):
            if not ov.winfo_exists():
                return
            canvas.delete("confetti")
            for p in particles:
                p["x"] += p["dx"]
                p["y"] += p["dy"] * (1 + step * 0.003)
                p["rot"] += p["drot"]
                if p["y"] > 520:
                    p["y"] = random.randint(-30, -4)
                    p["x"] = random.randint(20, 540)
                s = p["size"]
                # draw rotated rectangle as two lines = diamond
                cx, cy = p["x"], p["y"]
                r = p["rot"]
                pts = [
                    cx + s * math.cos(r), cy + s * math.sin(r),
                    cx + s * math.cos(r + math.pi/2), cy + s * math.sin(r + math.pi/2),
                    cx + s * math.cos(r + math.pi),   cy + s * math.sin(r + math.pi),
                    cx + s * math.cos(r + 3*math.pi/2), cy + s * math.sin(r + 3*math.pi/2),
                ]
                canvas.create_polygon(pts, fill=p["colour"], outline="",
                                      tags="confetti")
            if step < 600:
                ov.after(16, lambda: animate_confetti(step + 1))

        ov.after(100, animate_confetti)

        # ── Content on top of canvas ──────────────────────────────────────
        content_frame = ctk.CTkFrame(ov, fg_color="transparent")
        content_frame.place(relx=0.5, rely=0.5, anchor="center")

        # Trophy + headline
        ctk.CTkLabel(content_frame, text="🏆", font=("Segoe UI Emoji", 56)).pack()
        ctk.CTkLabel(content_frame, text="PUZZLE SOLVED!",
                     font=("Impact", 34), text_color=C["accent"]).pack(pady=(4, 2))
        diff_colour = {"Easy": C["green"], "Medium": C["yellow"], "Hard": C["red"]}
        ctk.CTkLabel(content_frame,
                     text=self.diff_menu.get().upper() + " MODE",
                     font=("Arial", 12, "bold"),
                     text_color=diff_colour.get(self.diff_menu.get(), C["accent"])
                     ).pack(pady=(0, 14))

        # Stats row
        stats_row = ctk.CTkFrame(content_frame, fg_color="transparent")
        stats_row.pack(pady=4)

        def stat_card(parent, icon, label, value, colour):
            f = ctk.CTkFrame(parent, fg_color=C["card"], corner_radius=12, width=120, height=90)
            f.pack(side="left", padx=6)
            f.pack_propagate(False)
            ctk.CTkLabel(f, text=icon, font=("Segoe UI Emoji", 22)).pack(pady=(10,0))
            ctk.CTkLabel(f, text=value, font=("Consolas", 16, "bold"),
                         text_color=colour).pack()
            ctk.CTkLabel(f, text=label, font=("Arial", 9),
                         text_color=C["txt_muted"]).pack()

        mm, ss = elapsed // 60, elapsed % 60
        stat_card(stats_row, "⏱", "TIME",     f"{mm:02d}:{ss:02d}",     C["accent"])
        stat_card(stats_row, "❌", "MISTAKES", str(self.mistakes),       C["red"] if self.mistakes else C["green"])

        pb_val = "--:--"
        is_new_pb = False
        if pb:
            pt = pb["elapsed_time"]
            pb_val = f"{pt//60:02d}:{pt%60:02d}"
            is_new_pb = (elapsed <= pt and self.mistakes <= pb["mistakes"])
        stat_card(stats_row, "🥇", "BEST TIME", pb_val, C["yellow"])

        if is_new_pb:
            ctk.CTkLabel(content_frame, text="🌟  NEW PERSONAL BEST!",
                         font=("Arial", 13, "bold"), text_color=C["yellow"]).pack(pady=6)
        else:
            ctk.CTkLabel(content_frame, text="", font=("Arial", 4)).pack()  # spacer

        # Buttons
        btn_row = ctk.CTkFrame(content_frame, fg_color="transparent")
        btn_row.pack(pady=10)

        def play_again():
            ov.destroy()
            self.new_game()

        ctk.CTkButton(btn_row, text="🔄  PLAY AGAIN", width=150, height=40,
                      fg_color=C["green"], text_color=C["bg"],
                      font=("Arial", 13, "bold"), command=play_again).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="✖  CLOSE", width=110, height=40,
                      fg_color=C["panel"], text_color="#fff",
                      font=("Arial", 13, "bold"), command=ov.destroy).pack(side="left", padx=6)

    # ── Leaderboard ───────────────────────────────────────────────────────────

    def show_leaderboard(self):
        diff = self.diff_menu.get()
        rows = self.db.get_leaderboard(diff, limit=10)

        win = ctk.CTkToplevel(self)
        win.title(f"Leaderboard – {diff}")
        win.geometry("420x460")
        win.configure(fg_color=C["bg"])
        win.grab_set()

        ctk.CTkLabel(win, text=f"🏆  {diff.upper()} LEADERBOARD",
                      font=("Impact", 22), text_color=C["accent"]).pack(pady=(20, 10))

        frame = ctk.CTkScrollableFrame(win, fg_color=C["card"], corner_radius=8)
        frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.pack(fill="x", pady=(6, 4))
        for col, w, txt in [(0, 40, "#"), (1, 100, "Player"),
                             (2, 100, "Time"), (3, 80, "Mistakes")]:
            ctk.CTkLabel(header, text=txt, width=w, font=("Arial", 11, "bold"),
                          text_color=C["txt_muted"]).grid(row=0, column=col, padx=6)

        if not rows:
            ctk.CTkLabel(frame, text="No records yet.",
                          text_color=C["txt_muted"]).pack(pady=20)
        else:
            for i, r in enumerate(rows):
                medal = ("🥇", "🥈", "🥉")[i] if i < 3 else str(i + 1)
                color = (C["yellow"], "#C0C0C0", "#CD7F32")[i] if i < 3 else "#fff"
                row_f = ctk.CTkFrame(frame,
                                      fg_color=C["panel"] if i % 2 == 0 else "transparent",
                                      corner_radius=4)
                row_f.pack(fill="x", pady=1)
                t = r["elapsed_time"]
                for col, w, val in [
                    (0, 40,  medal),
                    (1, 100, r["username"]),
                    (2, 100, f"{t//60:02d}:{t%60:02d}"),
                    (3, 80,  str(r["mistakes"])),
                ]:
                    ctk.CTkLabel(row_f, text=val, width=w,
                                  font=("Consolas", 11), text_color=color
                                  ).grid(row=0, column=col, padx=6, pady=4)

        ctk.CTkButton(win, text="CLOSE", fg_color=C["panel"],
                       command=win.destroy).pack(pady=10)

    # ── Clock ─────────────────────────────────────────────────────────────────

    def _tick(self):
        if not self.paused:
            el = int(time.time() - self.start_time)
            self.timer_lbl.configure(text=f"{el//60:02d}:{el%60:02d}")
        self.after(1000, self._tick)

    # ── Quit ─────────────────────────────────────────────────────────────────

    def _on_quit(self):
        if messagebox.askyesno("EXIT", "Save before quitting?"):
            self.save()
        self.db.close()
        self.quit()


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    SudokuGUI().mainloop()