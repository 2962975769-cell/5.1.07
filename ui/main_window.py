import tkinter as tk
from tkinter import ttk, messagebox
import cv2
from PIL import Image, ImageTk
from typing import Optional, Callable, Dict, Any
from datetime import datetime
from config import Config
from database import Database


class MainWindow:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or Config()
        self.db = db or Database()
        
        self.root = tk.Tk()
        self.root.title("智伴银龄 - 智能陪伴系统")
        self.root.configure(bg='#F0F4F8')
        self.root.geometry('1000x700')
        self.root.minsize(900, 600)
        
        self._current_frame = None
        self._video_label = None
        self._status_label = None
        self._time_label = None
        self._alerts_frame = None
        self._callbacks: Dict[str, Callable] = {}
        self._alert_messages = []
        
        self._setup_styles()
        self._create_header()
        self._create_main_content()
        self._create_footer()
        self._update_time()
        self._start_inactivity_check()
    
    def _setup_styles(self):
        self._large_font = ('SimHei', 18, 'bold')
        self._medium_font = ('SimHei', 14)
        self._small_font = ('SimHei', 12)
        self._huge_font = ('SimHei', 24, 'bold')
        
        self._primary_color = '#2E7D32'
        self._secondary_color = '#1976D2'
        self._danger_color = '#C62828'
        self._warning_color = '#EF6C00'
        self._success_color = '#2E7D32'
        self._bg_color = '#F0F4F8'
        self._card_color = '#FFFFFF'
        
        self.root.option_add('*Font', self._medium_font)
    
    def _create_header(self):
        header_frame = tk.Frame(self.root, bg=self._primary_color, height=80)
        header_frame.pack(fill=tk.X, padx=0, pady=0)
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(
            header_frame,
            text="智伴银龄",
            font=self._huge_font,
            fg='#FFFFFF',
            bg=self._primary_color
        )
        title_label.pack(side=tk.LEFT, padx=20, pady=10)
        
        self._time_label = tk.Label(
            header_frame,
            text="",
            font=self._large_font,
            fg='#FFFFFF',
            bg=self._primary_color
        )
        self._time_label.pack(side=tk.RIGHT, padx=20, pady=10)
    
    def _create_main_content(self):
        main_frame = tk.Frame(self.root, bg=self._bg_color)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        left_frame = tk.Frame(main_frame, bg=self._bg_color)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        video_card = tk.Frame(left_frame, bg=self._card_color, relief=tk.RAISED, bd=2)
        video_card.pack(fill=tk.BOTH, expand=True)
        
        video_title = tk.Label(
            video_card,
            text="实时监控",
            font=self._large_font,
            fg=self._primary_color,
            bg=self._card_color
        )
        video_title.pack(pady=10)
        
        self._video_label = tk.Label(
            video_card,
            bg='#000000',
            width=60,
            height=20
        )
        self._video_label.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        self._status_label = tk.Label(
            video_card,
            text="系统就绪",
            font=self._medium_font,
            fg=self._success_color,
            bg=self._card_color
        )
        self._status_label.pack(pady=10)
        
        right_frame = tk.Frame(main_frame, bg=self._bg_color)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
        alerts_card = tk.Frame(right_frame, bg=self._card_color, relief=tk.RAISED, bd=2)
        alerts_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        alerts_title = tk.Label(
            alerts_card,
            text="通知中心",
            font=self._large_font,
            fg=self._secondary_color,
            bg=self._card_color
        )
        alerts_title.pack(pady=10)
        
        self._alerts_frame = tk.Frame(alerts_card, bg=self._card_color)
        self._alerts_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self._default_alert = tk.Label(
            self._alerts_frame,
            text="暂无新通知",
            font=self._medium_font,
            fg='#666666',
            bg=self._card_color
        )
        self._default_alert.pack(pady=50)
        
        medicine_card = tk.Frame(right_frame, bg=self._card_color, relief=tk.RAISED, bd=2)
        medicine_card.pack(fill=tk.X, pady=(10, 10))
        
        medicine_title = tk.Label(
            medicine_card,
            text="服药提醒",
            font=self._large_font,
            fg=self._warning_color,
            bg=self._card_color
        )
        medicine_title.pack(pady=10)
        
        schedules = self.config.get('medicine.schedules', [])
        if schedules:
            for schedule in schedules:
                time_str = schedule.get('time', '--:--')
                name = schedule.get('name', '未知药物')
                med_label = tk.Label(
                    medicine_card,
                    text=f"{time_str} - {name}",
                    font=self._medium_font,
                    bg=self._card_color
                )
                med_label.pack(anchor=tk.W, padx=20, pady=5)
        else:
            no_med_label = tk.Label(
                medicine_card,
                text="暂无服药安排",
                font=self._medium_font,
                fg='#666666',
                bg=self._card_color
            )
            no_med_label.pack(pady=20)
        
        quick_actions_card = tk.Frame(right_frame, bg=self._card_color, relief=tk.RAISED, bd=2)
        quick_actions_card.pack(fill=tk.X, pady=(10, 0))
        
        actions_title = tk.Label(
            quick_actions_card,
            text="快捷操作",
            font=self._large_font,
            fg=self._secondary_color,
            bg=self._card_color
        )
        actions_title.pack(pady=10)
        
        btn_frame = tk.Frame(quick_actions_card, bg=self._card_color)
        btn_frame.pack(pady=10)
        
        emergency_btn = tk.Button(
            btn_frame,
            text="紧急求助",
            font=self._large_font,
            bg=self._danger_color,
            fg='#FFFFFF',
            width=12,
            height=2,
            command=self._on_emergency_click
        )
        emergency_btn.pack(side=tk.LEFT, padx=10)
        
        ok_btn = tk.Button(
            btn_frame,
            text="我很好",
            font=self._large_font,
            bg=self._success_color,
            fg='#FFFFFF',
            width=12,
            height=2,
            command=self._on_ok_click
        )
        ok_btn.pack(side=tk.LEFT, padx=10)
    
    def _create_footer(self):
        footer_frame = tk.Frame(self.root, bg='#E0E0E0', height=50)
        footer_frame.pack(fill=tk.X, padx=0, pady=0)
        footer_frame.pack_propagate(False)
        
        gesture_hint = tk.Label(
            footer_frame,
            text="手势提示: 挥手=求助 | OK=安全 | 面向摄像头=签到",
            font=self._small_font,
            fg='#666666',
            bg='#E0E0E0'
        )
        gesture_hint.pack(pady=10)
    
    def _update_time(self):
        now = datetime.now()
        time_str = now.strftime("%Y-%m-%d %H:%M:%S")
        self._time_label.config(text=time_str)
        self.root.after(1000, self._update_time)
    
    def _start_inactivity_check(self):
        self.root.after(60000, self._check_inactivity)
    
    def _check_inactivity(self):
        if self._callbacks.get('check_inactivity'):
            self._callbacks['check_inactivity']()
        self.root.after(60000, self._check_inactivity)
    
    def _on_emergency_click(self):
        if messagebox.askyesno("确认", "您确定需要紧急求助吗？", parent=self.root):
            if self._callbacks.get('emergency'):
                self._callbacks['emergency']()
    
    def _on_ok_click(self):
        if self._callbacks.get('confirm_ok'):
            self._callbacks['confirm_ok']()
        self.add_alert("已确认您安全，家人会放心的。", 'success')
    
    def update_video_frame(self, frame):
        if frame is None or self._video_label is None:
            return
        
        try:
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            label_width = self._video_label.winfo_width()
            label_height = self._video_label.winfo_height()
            
            if label_width > 1 and label_height > 1:
                frame_rgb = cv2.resize(frame_rgb, (label_width, label_height))
            
            img = Image.fromarray(frame_rgb)
            imgtk = ImageTk.PhotoImage(image=img)
            
            self._video_label.imgtk = imgtk
            self._video_label.configure(image=imgtk)
            
        except Exception:
            pass
    
    def update_status(self, text: str, status_type: str = 'info'):
        color_map = {
            'success': self._success_color,
            'warning': self._warning_color,
            'danger': self._danger_color,
            'info': self._secondary_color
        }
        color = color_map.get(status_type, self._secondary_color)
        
        if self._status_label:
            self._status_label.config(text=text, fg=color)
    
    def add_alert(self, message: str, alert_type: str = 'info'):
        if self._default_alert:
            self._default_alert.pack_forget()
        
        color_map = {
            'success': self._success_color,
            'warning': self._warning_color,
            'danger': self._danger_color,
            'info': self._secondary_color
        }
        color = color_map.get(alert_type, self._secondary_color)
        
        alert_frame = tk.Frame(self._alerts_frame, bg=self._card_color)
        alert_frame.pack(fill=tk.X, pady=5)
        
        time_str = datetime.now().strftime("%H:%M")
        time_label = tk.Label(
            alert_frame,
            text=time_str,
            font=self._small_font,
            fg='#666666',
            bg=self._card_color
        )
        time_label.pack(side=tk.LEFT)
        
        alert_label = tk.Label(
            alert_frame,
            text=message,
            font=self._medium_font,
            fg=color,
            bg=self._card_color,
            wraplength=250
        )
        alert_label.pack(side=tk.LEFT, padx=10)
        
        self._alert_messages.append({
            'message': message,
            'time': datetime.now(),
            'type': alert_type
        })
        
        if len(self._alert_messages) > 10:
            self._clear_alerts()
    
    def _clear_alerts(self):
        for widget in self._alerts_frame.winfo_children():
            widget.destroy()
        
        self._default_alert = tk.Label(
            self._alerts_frame,
            text="暂无新通知",
            font=self._medium_font,
            fg='#666666',
            bg=self._card_color
        )
        self._default_alert.pack(pady=50)
        
        self._alert_messages = []
    
    def register_callback(self, event_name: str, callback: Callable):
        self._callbacks[event_name] = callback
    
    def show_message(self, title: str, message: str):
        self.root.after(0, lambda: messagebox.showinfo(title, message, parent=self.root))
    
    def show_warning(self, title: str, message: str):
        self.root.after(0, lambda: messagebox.showwarning(title, message, parent=self.root))
    
    def show_error(self, title: str, message: str):
        self.root.after(0, lambda: messagebox.showerror(title, message, parent=self.root))
    
    def run(self):
        self.root.mainloop()
    
    def quit(self):
        self.root.quit()
    
    def after(self, ms: int, callback: Callable):
        return self.root.after(ms, callback)
