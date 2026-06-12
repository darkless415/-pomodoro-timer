"""
番茄钟桌面应用 - Pomodoro Timer
===============================
一个完整的番茄工作法计时器，基于 Python tkinter 构建
无需额外依赖，双击即可运行
"""

import tkinter as tk
import time
import json
import os
import sys
from datetime import date, datetime


class PomodoroTimer:
    """番茄钟核心类"""

    # 状态常量
    IDLE = "idle"
    WORK = "work"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"

    # 默认时长（秒）
    DEFAULT_WORK = 25 * 60
    DEFAULT_SHORT_BREAK = 5 * 60
    DEFAULT_LONG_BREAK = 15 * 60
    LONG_BREAK_INTERVAL = 4  # 每完成 4 个番茄后进入长休息

    # 颜色主题
    COLOR_BG = "#1e1e2e"
    COLOR_FRAME = "#252536"
    COLOR_WORK = "#e74c3c"
    COLOR_SHORT = "#3498db"
    COLOR_LONG = "#9b59b6"
    COLOR_TEXT = "#cdd6f4"
    COLOR_SUBTEXT = "#6c7086"
    COLOR_BTN_START = "#27ae60"
    COLOR_BTN_PAUSE = "#f39c12"
    COLOR_BTN_SKIP = "#e67e22"
    COLOR_BTN_RESET = "#7f8c8d"
    COLOR_RING_BG = "#313244"
    COLOR_RING_FG = "#e74c3c"
    COLOR_DOT_EMPTY = "#45475a"
    COLOR_DOT_FULL = "#e74c3c"

    def __init__(self, root):
        self.root = root
        self.root.title("🍅 番茄钟 - Pomodoro")
        self.root.geometry("420x580")
        self.root.resizable(False, False)
        self.root.configure(bg=self.COLOR_BG)

        # 设置窗口图标区域（Windows 任务栏不折叠）
        self.root.attributes('-topmost', True)

        # 定时器状态
        self.state = self.IDLE
        self.remaining = self.DEFAULT_WORK
        self.running = False
        self.start_time = 0.0
        self.paused_remaining = self.DEFAULT_WORK

        # 计数器
        self.pomodoros_completed = 0
        self.today_pomodoros = 0
        self.total_pomodoros = 0

        # 自定义时长（可修改）
        self.work_time = self.DEFAULT_WORK
        self.short_break_time = self.DEFAULT_SHORT_BREAK
        self.long_break_time = self.DEFAULT_LONG_BREAK

        # 加载历史数据
        self.load_stats()

        # 构建界面
        self.build_ui()

        # 初始显示
        self.set_work()
        self.update_dots()
        self.update_stats_label()

        # 窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ─── UI 构建 ───────────────────────────────────────

    def build_ui(self):
        """构建完整界面"""
        # 主容器
        main = tk.Frame(self.root, bg=self.COLOR_BG, padx=20, pady=15)
        main.pack(fill="both", expand=True)

        # 标题行
        self.title_label = tk.Label(
            main, text="🍅 番茄钟", font=("Microsoft YaHei", 18, "bold"),
            fg=self.COLOR_WORK, bg=self.COLOR_BG
        )
        self.title_label.pack(pady=(10, 0))

        self.state_label = tk.Label(
            main, text="准备开始工作", font=("Microsoft YaHei", 10),
            fg=self.COLOR_SUBTEXT, bg=self.COLOR_BG
        )
        self.state_label.pack(pady=(2, 15))

        # ── 进度环画布 ──
        canvas_frame = tk.Frame(main, bg=self.COLOR_BG)
        canvas_frame.pack()

        self.canvas = tk.Canvas(
            canvas_frame, width=260, height=260,
            bg=self.COLOR_BG, highlightthickness=0
        )
        self.canvas.pack()

        # 先画背景环和时间文字
        self.draw_ring()
        self.time_text = self.canvas.create_text(
            130, 120, text="25:00",
            font=("Consolas", 40, "bold"),
            fill=self.COLOR_TEXT, anchor="center"
        )
        self.session_text = self.canvas.create_text(
            130, 160, text="工作时间",
            font=("Microsoft YaHei", 10),
            fill=self.COLOR_SUBTEXT, anchor="center"
        )

        # ── 番茄计数点 ──
        dots_frame = tk.Frame(main, bg=self.COLOR_BG)
        dots_frame.pack(pady=(12, 5))
        self.dot_labels = []
        for i in range(self.LONG_BREAK_INTERVAL):
            dot = tk.Label(
                dots_frame, text="○", font=("Arial", 18),
                fg=self.COLOR_DOT_EMPTY, bg=self.COLOR_BG
            )
            dot.pack(side="left", padx=4)
            self.dot_labels.append(dot)

        # ── 控制按钮 ──
        btn_frame = tk.Frame(main, bg=self.COLOR_BG)
        btn_frame.pack(pady=(15, 10))

        self.start_btn = self._make_button(
            btn_frame, "▶  开 始", self.toggle_timer,
            self.COLOR_BTN_START, 11
        )
        self.start_btn.pack(side="left", padx=4)

        self._make_button(
            btn_frame, "↺  重 置", self.reset_timer,
            self.COLOR_BTN_RESET, 9
        ).pack(side="left", padx=4)

        self._make_button(
            btn_frame, "⏭  跳 过", self.skip_timer,
            self.COLOR_BTN_SKIP, 9
        ).pack(side="left", padx=4)

        # ── 模式切换 ──
        mode_label = tk.Label(
            main, text="切换模式", font=("Microsoft YaHei", 9),
            fg=self.COLOR_SUBTEXT, bg=self.COLOR_BG
        )
        mode_label.pack(pady=(15, 5))

        mode_frame = tk.Frame(main, bg=self.COLOR_BG)
        mode_frame.pack()

        self.work_btn = self._make_button(
            mode_frame, "🍅  工  作", self.set_work,
            self.COLOR_WORK, 9
        )
        self.work_btn.pack(side="left", padx=3)

        self.short_btn = self._make_button(
            mode_frame, "☕  短休息", self.set_short_break,
            self.COLOR_SHORT, 9
        )
        self.short_btn.pack(side="left", padx=3)

        self.long_btn = self._make_button(
            mode_frame, "😴  长休息", self.set_long_break,
            self.COLOR_LONG, 9
        )
        self.long_btn.pack(side="left", padx=3)

        # ── 底部选项与统计 ──
        bottom_frame = tk.Frame(main, bg=self.COLOR_BG)
        bottom_frame.pack(pady=(15, 5), fill="x")

        self.always_on_top = tk.BooleanVar(value=True)
        top_cb = tk.Checkbutton(
            bottom_frame, text="📌 始终置顶", variable=self.always_on_top,
            command=self.toggle_always_on_top,
            fg=self.COLOR_SUBTEXT, bg=self.COLOR_BG,
            selectcolor=self.COLOR_FRAME,
            font=("Microsoft YaHei", 9),
            activebackground=self.COLOR_BG,
            activeforeground=self.COLOR_TEXT,
            cursor="hand2"
        )
        top_cb.pack(side="left")

        # 静音选项
        self.mute = tk.BooleanVar(value=False)
        mute_cb = tk.Checkbutton(
            bottom_frame, text="🔇 静音", variable=self.mute,
            fg=self.COLOR_SUBTEXT, bg=self.COLOR_BG,
            selectcolor=self.COLOR_FRAME,
            font=("Microsoft YaHei", 9),
            activebackground=self.COLOR_BG,
            activeforeground=self.COLOR_TEXT,
            cursor="hand2"
        )
        mute_cb.pack(side="right")

        # 统计
        self.stats_label = tk.Label(
            main, text="", font=("Microsoft YaHei", 9),
            fg=self.COLOR_SUBTEXT, bg=self.COLOR_BG
        )
        self.stats_label.pack(pady=(8, 0))

    def _make_button(self, parent, text, command, color, font_size):
        """创建统一样式的按钮"""
        return tk.Button(
            parent, text=text, command=command,
            bg=color, fg="white",
            activebackground=self._lighten(color),
            activeforeground="white",
            border=0, cursor="hand2",
            font=("Microsoft YaHei", font_size),
            padx=12, pady=5,
            relief="flat"
        )

    @staticmethod
    def _lighten(hex_color, factor=0.15):
        """将颜色变亮"""
        hex_color = hex_color.lstrip('#')
        r, g, b = int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        r = min(255, int(r + (255 - r) * factor))
        g = min(255, int(g + (255 - g) * factor))
        b = min(255, int(b + (255 - b) * factor))
        return f'#{r:02x}{g:02x}{b:02x}'

    # ─── 绘制 ─────────────────────────────────────────

    def draw_ring(self):
        """绘制进度环"""
        self.canvas.delete("ring")
        total = self._total_for_state()
        fraction = self.remaining / total if total > 0 else 1.0

        # 背景环
        self.canvas.create_oval(
            30, 30, 230, 230,
            outline=self.COLOR_RING_BG, width=12,
            tags="ring"
        )
        # 前景进度弧（从 12 点顺时针递减）
        if fraction > 0:
            extent = -(fraction * 360)
            self.canvas.create_arc(
                30, 30, 230, 230,
                start=90, extent=extent,
                outline=self.COLOR_RING_FG, width=12,
                style="arc", tags="ring"
            )

    def _total_for_state(self):
        """获取当前状态的时长"""
        if self.state == self.WORK:
            return self.work_time
        elif self.state == self.SHORT_BREAK:
            return self.short_break_time
        elif self.state == self.LONG_BREAK:
            return self.long_break_time
        return self.work_time

    # ─── 定时器逻辑 ───────────────────────────────────

    def toggle_timer(self):
        """开始 / 暂停"""
        if not self.running:
            self.start_timer()
        else:
            self.pause_timer()

    def start_timer(self):
        """启动计时"""
        if self.state == self.IDLE:
            self.set_work()
        self.running = True
        self.start_time = time.time()
        self.paused_remaining = self.remaining
        self._update_button_state()
        self.root.after(100, self._tick)

    def pause_timer(self):
        """暂停计时"""
        self.running = False
        # 保存当前剩余
        elapsed = time.time() - self.start_time
        self.remaining = max(0, self.paused_remaining - int(elapsed))
        self.paused_remaining = self.remaining
        self._update_button_state()
        self.update_display()

    def _tick(self):
        """定时器滴答 - 基于实际时间更精确"""
        if not self.running:
            return

        elapsed = time.time() - self.start_time
        self.remaining = max(0, self.paused_remaining - int(elapsed))
        self.update_display()

        if self.remaining <= 0:
            self.timer_finished()
            return

        # 每 250ms 刷新一次，保证进度环流畅
        self.root.after(250, self._tick)

    def timer_finished(self):
        """计时结束"""
        self.running = False

        if self.state == self.WORK:
            self.pomodoros_completed += 1
            self.today_pomodoros += 1
            self.total_pomodoros += 1
            self._play_sound()
            self._show_notification(
                "🍅 番茄完成！",
                "一个番茄时间结束，该休息一下了~"
            )
            self.update_dots()
            self.update_stats_label()
            self.save_stats()
            # 自动切换到休息
            if self.pomodoros_completed % self.LONG_BREAK_INTERVAL == 0:
                self.set_long_break()
            else:
                self.set_short_break()

        elif self.state in (self.SHORT_BREAK, self.LONG_BREAK):
            self._play_sound()
            self._show_notification(
                "⏰ 休息结束！",
                "休息时间结束，开始新的番茄吧！"
            )
            self.set_work()

        self._update_button_state()
        self.update_display()

    def skip_timer(self):
        """跳过当前计时"""
        if self.running:
            self.running = False
        self.remaining = 0
        self.timer_finished()

    def reset_timer(self):
        """重置计时器"""
        self.running = False
        self.remaining = self._total_for_state()
        self.paused_remaining = self.remaining
        self._update_button_state()
        self.update_display()

    # ─── 模式切换 ─────────────────────────────────────

    def set_work(self):
        """切换到工作模式"""
        self._switch_state(self.WORK, self.work_time,
                           self.COLOR_WORK, "🍅 番茄钟", "工作时间",
                           "专注工作，保持高效！",
                           self.work_btn, self.short_btn, self.long_btn)

    def set_short_break(self):
        """切换到短休息"""
        self._switch_state(self.SHORT_BREAK, self.short_break_time,
                           self.COLOR_SHORT, "☕ 短休息", "休息时间",
                           "起来走走，喝杯水吧~",
                           self.short_btn, self.work_btn, self.long_btn)

    def set_long_break(self):
        """切换到长休息"""
        self._switch_state(self.LONG_BREAK, self.long_break_time,
                           self.COLOR_LONG, "😴 长休息", "休息时间",
                           "辛苦了，好好放松一下~",
                           self.long_btn, self.work_btn, self.short_btn)

    def _switch_state(self, state, duration, color, title, session_name,
                      state_text, active_btn, *other_btns):
        """通用状态切换"""
        self.running = False
        self.state = state
        self.remaining = duration
        self.paused_remaining = duration

        self.COLOR_RING_FG = color
        self.title_label.config(text=title, fg=color)
        self.state_label.config(text=state_text)
        self.canvas.itemconfig(self.session_text, text=session_name)

        # 高亮当前按钮
        active_btn.config(bg=self._darken(color))
        for btn in other_btns:
            if btn == self.work_btn:
                btn.config(bg=self.COLOR_WORK)
            elif btn == self.short_btn:
                btn.config(bg=self.COLOR_SHORT)
            elif btn == self.long_btn:
                btn.config(bg=self.COLOR_LONG)

        self._update_button_state()
        self.update_display()

    @staticmethod
    def _darken(hex_color, factor=0.2):
        """将颜色变暗"""
        hex_color = hex_color.lstrip('#')
        r, g, b = int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        r = max(0, int(r * (1 - factor)))
        g = max(0, int(g * (1 - factor)))
        b = max(0, int(b * (1 - factor)))
        return f'#{r:02x}{g:02x}{b:02x}'

    def _update_button_state(self):
        """更新开始按钮文字和颜色"""
        if self.running:
            self.start_btn.config(text="⏸  暂 停", bg=self.COLOR_BTN_PAUSE)
        else:
            self.start_btn.config(text="▶  开 始", bg=self.COLOR_BTN_START)

    # ─── 显示更新 ─────────────────────────────────────

    def update_display(self):
        """更新时间和进度环"""
        mins = self.remaining // 60
        secs = self.remaining % 60
        self.canvas.itemconfig(self.time_text, text=f"{mins:02d}:{secs:02d}")
        self.draw_ring()

    def update_dots(self):
        """更新番茄计数点"""
        current_round = self.pomodoros_completed % self.LONG_BREAK_INTERVAL
        for i in range(self.LONG_BREAK_INTERVAL):
            if i < current_round:
                self.dot_labels[i].config(text="●", fg=self.COLOR_DOT_FULL)
            else:
                self.dot_labels[i].config(text="○", fg=self.COLOR_DOT_EMPTY)

    def update_stats_label(self):
        """更新统计文字"""
        wm = self.work_time // 60
        self.stats_label.config(
            text=f"📊 本轮: {self.pomodoros_completed} 个番茄  |  "
                 f"今日: {self.today_pomodoros} 个  |  "
                 f"时长: {wm} 分钟"
        )

    # ─── 通知 ─────────────────────────────────────────

    def _play_sound(self):
        """播放提示音"""
        if self.mute.get():
            return
        try:
            import winsound
            # 连续三次短促提示音
            for _ in range(3):
                winsound.Beep(800, 150)
                time.sleep(0.08)
                winsound.Beep(1000, 200)
                time.sleep(0.08)
        except (ImportError, AttributeError):
            # 非 Windows 或无 winsound 时静默
            pass

    def _show_notification(self, title, message):
        """显示通知弹窗（非阻塞，自动消失）"""
        # 使用顶层弹窗，3 秒后自动关闭
        popup = tk.Toplevel(self.root)
        popup.title("")
        popup.geometry("320x120")
        popup.resizable(False, False)
        popup.configure(bg=self.COLOR_FRAME)
        popup.attributes('-topmost', True)
        popup.overrideredirect(True)  # 无边框

        # 居中定位
        popup.update_idletasks()
        rx = self.root.winfo_x()
        ry = self.root.winfo_y()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        pw = popup.winfo_width()
        ph = popup.winfo_height()
        x = rx + (rw - pw) // 2
        y = ry + (rh - ph) // 2
        popup.geometry(f"+{x}+{y}")

        # 内容
        inner = tk.Frame(popup, bg=self.COLOR_FRAME, padx=20, pady=15)
        inner.pack(fill="both", expand=True)

        tk.Label(
            inner, text=title,
            font=("Microsoft YaHei", 14, "bold"),
            fg=self.COLOR_TEXT, bg=self.COLOR_FRAME
        ).pack(pady=(5, 5))

        tk.Label(
            inner, text=message,
            font=("Microsoft YaHei", 10),
            fg=self.COLOR_SUBTEXT, bg=self.COLOR_FRAME
        ).pack()

        # 点击关闭
        popup.bind("<Button-1>", lambda e: popup.destroy())
        popup.bind("<Escape>", lambda e: popup.destroy())

        # 3 秒后自动关闭
        popup.after(3500, popup.destroy)

    # ─── 选项 ─────────────────────────────────────────

    def toggle_always_on_top(self):
        """切换置顶"""
        self.root.attributes('-topmost', self.always_on_top.get())

    # ─── 持久化 ───────────────────────────────────────

    def get_stats_file(self):
        """获取统计文件路径"""
        # 存放在脚本同目录
        return os.path.join(
            os.path.dirname(os.path.abspath(sys.argv[0])),
            "pomodoro_stats.json"
        )

    def load_stats(self):
        """加载历史统计"""
        try:
            with open(self.get_stats_file(), 'r', encoding='utf-8') as f:
                data = json.load(f)
                if data.get('date') == str(date.today()):
                    self.today_pomodoros = data.get('today', 0)
                else:
                    self.today_pomodoros = 0
                self.total_pomodoros = data.get('total', 0)
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            self.today_pomodoros = 0
            self.total_pomodoros = 0

    def save_stats(self):
        """保存统计"""
        data = {
            'date': str(date.today()),
            'today': self.today_pomodoros,
            'total': self.total_pomodoros,
            'updated': datetime.now().isoformat()
        }
        try:
            with open(self.get_stats_file(), 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass  # 文件写入失败不影响使用

    # ─── 窗口事件 ─────────────────────────────────────

    def on_close(self):
        """关闭窗口"""
        if self.running:
            self.paused_remaining = self.remaining
        self.save_stats()
        self.root.destroy()


# ─── 程序入口 ─────────────────────────────────────────

def main():
    root = tk.Tk()

    # 尝试设置 DPI 感知（Windows）
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    app = PomodoroTimer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
