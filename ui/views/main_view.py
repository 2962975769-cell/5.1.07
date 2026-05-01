import tkinter as tk
from tkinter import messagebox
from typing import Optional, Callable, Dict, Any, Protocol
from datetime import datetime

from config.theme import theme, ColorScheme, FontScheme, WindowConfig, VideoConfig, ButtonConfig


class MainViewCallbacks(Protocol):
    def on_emergency_clicked(self) -> None: ...
    def on_ok_clicked(self) -> None: ...
    def on_inactivity_check(self) -> None: ...


class MainView:
    def __init__(self, root: Optional[tk.Tk] = None):
        self._root = root if root is not None else tk.Tk()
        self._callbacks: Optional[MainViewCallbacks] = None
        
        self._colors: ColorScheme = theme.colors
        self._fonts: FontScheme = theme.fonts
        self._window_cfg: WindowConfig = theme.window
        self._video_cfg: VideoConfig = theme.video
        self._btn_cfg: ButtonConfig = theme.buttons
        
        self._video_label: Optional[tk.Label] = None
        self._status_label: Optional[tk.Label] = None
        self._time_label: Optional[tk.Label] = None
        self._alerts_frame: Optional[tk.Frame] = None
        self._default_alert: Optional[tk.Label] = None
        self._medicine_frame: Optional[tk.Frame] = None
        
        self._alert_messages: list = []
        self._is_initialized = False
    
    def set_callbacks(self, callbacks: MainViewCallbacks):
        self._callbacks = callbacks
    
    def initialize(self):
        if self._is_initialized:
            return
        
        self._setup_window()
        self._create_header()
        self._create_main_content()
        self._create_footer()
        self._is_initialized = True
    
    def _setup_window(self):
        self._root.title(self._window_cfg.TITLE)
        self._root.configure(bg=self._colors.BACKGROUND)
        self._root.geometry(f'{self._window_cfg.WIDTH}x{self._window_cfg.HEIGHT}')
        self._root.minsize(self._window_cfg.MIN_WIDTH, self._window_cfg.MIN_HEIGHT)
        self._root.option_add('*Font', self._fonts.medium_font)
    
    def _create_header(self):
        header_frame = tk.Frame(
            self._root, 
            bg=self._colors.PRIMARY, 
            height=self._window_cfg.HEADER_HEIGHT
        )
        header_frame.pack(fill=tk.X, padx=0, pady=0)
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(
            header_frame,
            text="智伴银龄",
            font=self._fonts.huge_font,
            fg=self._colors.WHITE,
            bg=self._colors.PRIMARY
        )
        title_label.pack(side=tk.LEFT, padx=20, pady=10)
        
        self._time_label = tk.Label(
            header_frame,
            text="",
            font=self._fonts.large_font,
            fg=self._colors.WHITE,
            bg=self._colors.PRIMARY
        )
        self._time_label.pack(side=tk.RIGHT, padx=20, pady=10)
    
    def _create_main_content(self):
        main_frame = tk.Frame(self._root, bg=self._colors.BACKGROUND)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        left_frame = tk.Frame(main_frame, bg=self._colors.BACKGROUND)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        self._create_video_panel(left_frame)
        
        right_frame = tk.Frame(main_frame, bg=self._colors.BACKGROUND)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
        self._create_alerts_panel(right_frame)
        self._create_medicine_panel(right_frame)
        self._create_actions_panel(right_frame)
    
    def _create_video_panel(self, parent: tk.Frame):
        video_card = tk.Frame(parent, bg=self._colors.CARD, relief=tk.RAISED, bd=2)
        video_card.pack(fill=tk.BOTH, expand=True)
        
        video_title = tk.Label(
            video_card,
            text="实时监控",
            font=self._fonts.large_font,
            fg=self._colors.PRIMARY,
            bg=self._colors.CARD
        )
        video_title.pack(pady=10)
        
        self._video_label = tk.Label(
            video_card,
            bg=self._colors.BLACK,
            width=self._video_cfg.DEFAULT_WIDTH,
            height=self._video_cfg.DEFAULT_HEIGHT
        )
        self._video_label.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        self._status_label = tk.Label(
            video_card,
            text="系统就绪",
            font=self._fonts.medium_font,
            fg=self._colors.SUCCESS,
            bg=self._colors.CARD
        )
        self._status_label.pack(pady=10)
    
    def _create_alerts_panel(self, parent: tk.Frame):
        alerts_card = tk.Frame(parent, bg=self._colors.CARD, relief=tk.RAISED, bd=2)
        alerts_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        alerts_title = tk.Label(
            alerts_card,
            text="通知中心",
            font=self._fonts.large_font,
            fg=self._colors.SECONDARY,
            bg=self._colors.CARD
        )
        alerts_title.pack(pady=10)
        
        self._alerts_frame = tk.Frame(alerts_card, bg=self._colors.CARD)
        self._alerts_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self._default_alert = tk.Label(
            self._alerts_frame,
            text="暂无新通知",
            font=self._fonts.medium_font,
            fg=self._colors.TEXT_SECONDARY,
            bg=self._colors.CARD
        )
        self._default_alert.pack(pady=50)
    
    def _create_medicine_panel(self, parent: tk.Frame):
        medicine_card = tk.Frame(parent, bg=self._colors.CARD, relief=tk.RAISED, bd=2)
        medicine_card.pack(fill=tk.X, pady=(10, 10))
        
        medicine_title = tk.Label(
            medicine_card,
            text="服药提醒",
            font=self._fonts.large_font,
            fg=self._colors.WARNING,
            bg=self._colors.CARD
        )
        medicine_title.pack(pady=10)
        
        self._medicine_frame = tk.Frame(medicine_card, bg=self._colors.CARD)
        self._medicine_frame.pack(fill=tk.X, padx=20, pady=5)
    
    def update_medicine_schedules(self, schedules: list):
        for widget in self._medicine_frame.winfo_children():
            widget.destroy()
        
        if schedules:
            for schedule in schedules:
                time_str = schedule.get('time', '--:--')
                name = schedule.get('name', '未知药物')
                med_label = tk.Label(
                    self._medicine_frame,
                    text=f"{time_str} - {name}",
                    font=self._fonts.medium_font,
                    bg=self._colors.CARD
                )
                med_label.pack(anchor=tk.W, pady=3)
        else:
            no_med_label = tk.Label(
                self._medicine_frame,
                text="暂无服药安排",
                font=self._fonts.medium_font,
                fg=self._colors.TEXT_SECONDARY,
                bg=self._colors.CARD
            )
            no_med_label.pack(pady=20)
    
    def _create_actions_panel(self, parent: tk.Frame):
        quick_actions_card = tk.Frame(parent, bg=self._colors.CARD, relief=tk.RAISED, bd=2)
        quick_actions_card.pack(fill=tk.X, pady=(10, 0))
        
        actions_title = tk.Label(
            quick_actions_card,
            text="快捷操作",
            font=self._fonts.large_font,
            fg=self._colors.SECONDARY,
            bg=self._colors.CARD
        )
        actions_title.pack(pady=10)
        
        btn_frame = tk.Frame(quick_actions_card, bg=self._colors.CARD)
        btn_frame.pack(pady=10)
        
        emergency_btn = tk.Button(
            btn_frame,
            text="紧急求助",
            font=self._fonts.large_font,
            bg=self._colors.DANGER,
            fg=self._colors.WHITE,
            width=self._btn_cfg.EMERGENCY_WIDTH,
            height=self._btn_cfg.EMERGENCY_HEIGHT,
            command=self._on_emergency_click
        )
        emergency_btn.pack(side=tk.LEFT, padx=10)
        
        ok_btn = tk.Button(
            btn_frame,
            text="我很好",
            font=self._fonts.large_font,
            bg=self._colors.SUCCESS,
            fg=self._colors.WHITE,
            width=self._btn_cfg.OK_WIDTH,
            height=self._btn_cfg.OK_HEIGHT,
            command=self._on_ok_click
        )
        ok_btn.pack(side=tk.LEFT, padx=10)
    
    def _create_footer(self):
        footer_frame = tk.Frame(
            self._root, 
            bg=self._colors.FOOTER_BG, 
            height=self._window_cfg.FOOTER_HEIGHT
        )
        footer_frame.pack(fill=tk.X, padx=0, pady=0)
        footer_frame.pack_propagate(False)
        
        gesture_hint = tk.Label(
            footer_frame,
            text="手势提示: 挥手=求助 | OK=安全 | 面向摄像头=签到",
            font=self._fonts.small_font,
            fg=self._colors.TEXT_SECONDARY,
            bg=self._colors.FOOTER_BG
        )
        gesture_hint.pack(pady=10)
    
    def _on_emergency_click(self):
        if messagebox.askyesno("确认", "您确定需要紧急求助吗？", parent=self._root):
            if self._callbacks:
                self._callbacks.on_emergency_clicked()
    
    def _on_ok_click(self):
        if self._callbacks:
            self._callbacks.on_ok_clicked()
    
    def update_time(self):
        now = datetime.now()
        time_str = now.strftime("%Y-%m-%d %H:%M:%S")
        if self._time_label:
            self._time_label.config(text=time_str)
    
    def update_status(self, text: str, status_type: str = 'info'):
        if self._status_label:
            color = theme.get_status_color(status_type)
            self._status_label.config(text=text, fg=color)
    
    def add_alert(self, message: str, alert_type: str = 'info'):
        if self._default_alert:
            self._default_alert.pack_forget()
        
        color = theme.get_status_color(alert_type)
        
        alert_frame = tk.Frame(self._alerts_frame, bg=self._colors.CARD)
        alert_frame.pack(fill=tk.X, pady=5)
        
        time_str = datetime.now().strftime("%H:%M")
        time_label = tk.Label(
            alert_frame,
            text=time_str,
            font=self._fonts.small_font,
            fg=self._colors.TEXT_SECONDARY,
            bg=self._colors.CARD
        )
        time_label.pack(side=tk.LEFT)
        
        alert_label = tk.Label(
            alert_frame,
            text=message,
            font=self._fonts.medium_font,
            fg=color,
            bg=self._colors.CARD,
            wraplength=self._video_cfg.TEXT_WRAP_LENGTH
        )
        alert_label.pack(side=tk.LEFT, padx=10)
        
        self._alert_messages.append({
            'message': message,
            'time': datetime.now(),
            'type': alert_type
        })
        
        if len(self._alert_messages) > self._video_cfg.MAX_ALERTS:
            self._clear_alerts()
    
    def _clear_alerts(self):
        for widget in self._alerts_frame.winfo_children():
            widget.destroy()
        
        self._default_alert = tk.Label(
            self._alerts_frame,
            text="暂无新通知",
            font=self._fonts.medium_font,
            fg=self._colors.TEXT_SECONDARY,
            bg=self._colors.CARD
        )
        self._default_alert.pack(pady=50)
        
        self._alert_messages = []
    
    def show_message(self, title: str, message: str):
        self._root.after(0, lambda: messagebox.showinfo(title, message, parent=self._root))
    
    def show_warning(self, title: str, message: str):
        self._root.after(0, lambda: messagebox.showwarning(title, message, parent=self._root))
    
    def show_error(self, title: str, message: str):
        self._root.after(0, lambda: messagebox.showerror(title, message, parent=self._root))
    
    def after(self, ms: int, callback: Callable):
        return self._root.after(ms, callback)
    
    def run(self):
        if not self._is_initialized:
            self.initialize()
        self._root.mainloop()
    
    def quit(self):
        self._root.quit()
    
    @property
    def root(self) -> tk.Tk:
        return self._root
    
    @property
    def video_label(self) -> Optional[tk.Label]:
        return self._video_label
