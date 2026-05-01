import threading
import time
from typing import Optional, Dict, Any, Callable, Protocol, List
from datetime import datetime
from dataclasses import dataclass
import logging

import cv2
from PIL import Image, ImageTk
import numpy as np

from config import Config
from config.theme import theme
from services import UserService, AlertService, ActivityService, VideoProcessor, ProcessedFrame
from ui.views.main_view import MainView, MainViewCallbacks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VideoFrameHandler(Protocol):
    def on_frame_processed(self, processed_frame: ProcessedFrame) -> None: ...


class GestureHandler(Protocol):
    def on_gesture_detected(self, gesture: str, confidence: float) -> None: ...


class FaceDetectHandler(Protocol):
    def on_face_check_in(self, face_info: Dict[str, Any]) -> None: ...


class FallDetectHandler(Protocol):
    def on_fall_detected(self, fall_info: Dict[str, Any]) -> None: ...


class MedicineHandler(Protocol):
    def on_medicine_taken(self, medicine_info: Dict[str, Any]) -> None: ...


@dataclass
class ViewModelState:
    status_text: str = "系统就绪"
    status_type: str = "success"
    is_camera_active: bool = False
    is_speech_active: bool = False
    last_check_in_time: Optional[datetime] = None
    inactivity_minutes: float = 0.0


class MainViewModel(MainViewCallbacks):
    def __init__(self,
                 config: Config,
                 user_service: UserService,
                 alert_service: AlertService,
                 activity_service: ActivityService,
                 video_processor: VideoProcessor):
        self._config = config
        self._user_service = user_service
        self._alert_service = alert_service
        self._activity_service = activity_service
        self._video_processor = video_processor
        
        self._state = ViewModelState()
        self._view: Optional[MainView] = None
        
        self._gesture_handler: Optional[GestureHandler] = None
        self._face_handler: Optional[FaceDetectHandler] = None
        self._fall_handler: Optional[FallDetectHandler] = None
        self._medicine_handler: Optional[MedicineHandler] = None
        
        self._last_gesture_time: Dict[str, float] = {}
        self._gesture_cooldown_seconds = theme.time.GESTURE_COOLDOWN_SECONDS
        
        self._current_image: Optional[ImageTk.PhotoImage] = None
        self._is_running = False
        
        self._update_lock = threading.Lock()
    
    def set_view(self, view: MainView):
        self._view = view
        self._view.set_callbacks(self)
    
    def set_gesture_handler(self, handler: GestureHandler):
        self._gesture_handler = handler
    
    def set_face_handler(self, handler: FaceDetectHandler):
        self._face_handler = handler
    
    def set_fall_handler(self, handler: FallDetectHandler):
        self._fall_handler = handler
    
    def set_medicine_handler(self, handler: MedicineHandler):
        self._medicine_handler = handler
    
    def initialize(self):
        if self._view is None:
            raise RuntimeError("View not set. Call set_view() first.")
        
        self._view.initialize()
        
        schedules = self._config.get('medicine.schedules', [])
        self._view.update_medicine_schedules(schedules)
        
        self._start_time_update()
    
    def start_video_processing(self) -> bool:
        if not self._video_processor.start():
            self.update_status("摄像头不可用", 'warning')
            return False
        
        self._video_processor.add_frame_callback(self._on_frame_processed)
        self._state.is_camera_active = True
        self.update_status("系统就绪", 'success')
        return True
    
    def _start_time_update(self):
        if self._view:
            self._view.update_time()
            self._view.after(theme.time.TIME_UPDATE_INTERVAL_MS, self._start_time_update)
    
    def _on_frame_processed(self, processed_frame: ProcessedFrame):
        if not self._is_running:
            return
        
        try:
            if processed_frame.gesture:
                self._handle_gesture(processed_frame.gesture, processed_frame.gesture_confidence)
            
            if processed_frame.face_info and processed_frame.face_info.get('is_new_check_in'):
                self._handle_face_check_in(processed_frame.face_info)
            
            if processed_frame.fall_info and processed_frame.fall_info.get('confirmed'):
                self._handle_fall_detected(processed_frame.fall_info)
            
            if processed_frame.medicine_info and processed_frame.medicine_info.get('medicine_taken'):
                self._handle_medicine_taken(processed_frame.medicine_info)
            
            self._update_video_display(processed_frame.frame)
            
        except Exception as e:
            logger.error(f"处理帧回调异常: {e}")
    
    def _update_video_display(self, frame: np.ndarray):
        if self._view is None or self._view.video_label is None:
            return
        
        try:
            with self._update_lock:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                label_width = self._view.video_label.winfo_width()
                label_height = self._view.video_label.winfo_height()
                
                if label_width > 1 and label_height > 1:
                    frame_rgb = cv2.resize(frame_rgb, (label_width, label_height))
                
                img = Image.fromarray(frame_rgb)
                self._current_image = ImageTk.PhotoImage(image=img)
                
                if self._view and self._view.video_label:
                    self._view.video_label.imgtk = self._current_image
                    self._view.video_label.configure(image=self._current_image)
                    
        except cv2.error as e:
            logger.warning(f"OpenCV图像处理错误: {e}")
        except Exception as e:
            logger.error(f"视频显示更新异常: {e}")
    
    def _handle_gesture(self, gesture: str, confidence: float):
        current_time = time.time()
        last_time = self._last_gesture_time.get(gesture, 0)
        
        if current_time - last_time < self._gesture_cooldown_seconds:
            return
        
        self._last_gesture_time[gesture] = current_time
        self._activity_service.record_gesture(gesture, confidence)
        
        if self._gesture_handler:
            self._gesture_handler.on_gesture_detected(gesture, confidence)
    
    def _handle_face_check_in(self, face_info: Dict[str, Any]):
        last_check_in = face_info.get('last_check_in')
        if last_check_in:
            self._state.last_check_in_time = last_check_in
        
        confidence = face_info.get('confidence')
        self._activity_service.add_check_in(confidence)
        
        if self._face_handler:
            self._face_handler.on_face_check_in(face_info)
    
    def _handle_fall_detected(self, fall_info: Dict[str, Any]):
        if self._fall_handler:
            self._fall_handler.on_fall_detected(fall_info)
    
    def _handle_medicine_taken(self, medicine_info: Dict[str, Any]):
        if self._medicine_handler:
            self._medicine_handler.on_medicine_taken(medicine_info)
    
    def update_status(self, text: str, status_type: str = 'info'):
        self._state.status_text = text
        self._state.status_type = status_type
        
        if self._view:
            self._view.update_status(text, status_type)
    
    def add_alert(self, message: str, alert_type: str = 'info'):
        if self._view:
            self._view.add_alert(message, alert_type)
    
    def show_message(self, title: str, message: str):
        if self._view:
            self._view.show_message(title, message)
    
    def on_emergency_clicked(self):
        self._alert_service.add_emergency_alert('button')
        self.add_alert("已发送紧急求助通知!", 'danger')
        self.update_status("紧急求助已发送", 'danger')
        
        self._activity_service.record_activity(
            'emergency_button',
            details='紧急求助按钮'
        )
    
    def on_ok_clicked(self):
        self._activity_service.record_activity(
            'confirm_ok_button',
            details='用户确认安全'
        )
        self._activity_service.record_gesture('button_ok', 1.0)
        self.add_alert("已确认您安全，家人会放心的。", 'success')
    
    def on_inactivity_check(self):
        pass
    
    def start(self):
        self._is_running = True
        if self._view:
            self._view.run()
    
    def stop(self):
        self._is_running = False
        self._video_processor.stop()
        
        if self._view:
            self._view.quit()
    
    @property
    def state(self) -> ViewModelState:
        return self._state
