import cv2
import threading
import time
from typing import Optional, Tuple, Callable
import numpy as np
from config import Config


class Camera:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.cap = None
        self.is_running = False
        self._frame = None
        self._lock = threading.Lock()
        self._capture_thread: Optional[threading.Thread] = None
        self._frame_callbacks: list = []
        self.device_index = self.config.get('camera.device_index', 0)
        self.width = self.config.get('camera.width', 640)
        self.height = self.config.get('camera.height', 480)
        self.fps = self.config.get('camera.fps', 30)
    
    def open(self) -> bool:
        self.cap = cv2.VideoCapture(self.device_index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            return False
        
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)
        
        return True
    
    def close(self):
        self.stop_capture()
        if self.cap is not None:
            self.cap.release()
            self.cap = None
    
    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        if self.cap is None or not self.cap.isOpened():
            return False, None
        
        ret, frame = self.cap.read()
        if ret:
            with self._lock:
                self._frame = frame.copy()
        return ret, self._frame
    
    def get_latest_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return self._frame.copy() if self._frame is not None else None
    
    def start_capture(self):
        if self.is_running:
            return
        
        self.is_running = True
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
    
    def stop_capture(self):
        self.is_running = False
        if self._capture_thread is not None:
            self._capture_thread.join(timeout=2)
            self._capture_thread = None
    
    def _capture_loop(self):
        while self.is_running:
            ret, frame = self.read_frame()
            if ret and self._frame_callbacks:
                for callback in self._frame_callbacks:
                    try:
                        callback(frame)
                    except Exception:
                        pass
            time.sleep(0.001)
    
    def add_frame_callback(self, callback: Callable[[np.ndarray], None]):
        if callback not in self._frame_callbacks:
            self._frame_callbacks.append(callback)
    
    def remove_frame_callback(self, callback: Callable[[np.ndarray], None]):
        if callback in self._frame_callbacks:
            self._frame_callbacks.remove(callback)
    
    def is_opened(self) -> bool:
        return self.cap is not None and self.cap.isOpened()
