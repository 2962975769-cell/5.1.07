import threading
import time
import queue
from typing import Optional, Dict, Any, Tuple, Callable, List
from dataclasses import dataclass
from datetime import datetime
import cv2
import numpy as np
import logging

from config import Config
from vision import Camera, GestureRecognizer, FaceRecognizer, FallDetector, MedicineVerifier

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ProcessedFrame:
    frame: np.ndarray
    timestamp: datetime
    gesture: Optional[str] = None
    gesture_confidence: float = 0.0
    face_info: Optional[Dict[str, Any]] = None
    fall_info: Optional[Dict[str, Any]] = None
    medicine_info: Optional[Dict[str, Any]] = None


class VideoProcessor:
    def __init__(self, config: Config,
                 gesture_recognizer: GestureRecognizer,
                 face_recognizer: FaceRecognizer,
                 fall_detector: FallDetector,
                 medicine_verifier: MedicineVerifier):
        self._config = config
        self._camera = Camera(config)
        self._gesture_recognizer = gesture_recognizer
        self._face_recognizer = face_recognizer
        self._fall_detector = fall_detector
        self._medicine_verifier = medicine_verifier
        
        self._frame_queue: queue.Queue = queue.Queue(maxsize=2)
        self._result_queue: queue.Queue = queue.Queue(maxsize=2)
        
        self._is_running = False
        self._capture_thread: Optional[threading.Thread] = None
        self._process_thread: Optional[threading.Thread] = None
        
        self._frame_callbacks: List[Callable[[ProcessedFrame], None]] = []
        self._lock = threading.Lock()
        
        self._frame_skip_count = 0
        self._max_frame_skip = 2
        self._last_process_time = 0.0
        
        self._consecutive_errors = 0
        self._max_consecutive_errors = 10
    
    def add_frame_callback(self, callback: Callable[[ProcessedFrame], None]):
        with self._lock:
            if callback not in self._frame_callbacks:
                self._frame_callbacks.append(callback)
    
    def remove_frame_callback(self, callback: Callable[[ProcessedFrame], None]):
        with self._lock:
            if callback in self._frame_callbacks:
                self._frame_callbacks.remove(callback)
    
    def start(self) -> bool:
        if self._is_running:
            return True
        
        try:
            if not self._camera.open():
                logger.error("无法打开摄像头")
                return False
            
            self._gesture_recognizer.initialize()
            self._face_recognizer.initialize()
            self._fall_detector.initialize()
            self._medicine_verifier.initialize()
            
            self._is_running = True
            
            self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True, name='CaptureThread')
            self._process_thread = threading.Thread(target=self._process_loop, daemon=True, name='ProcessThread')
            
            self._capture_thread.start()
            self._process_thread.start()
            
            logger.info("视频处理器启动成功")
            return True
            
        except Exception as e:
            logger.error(f"启动视频处理器失败: {e}")
            self._cleanup()
            return False
    
    def stop(self):
        self._is_running = False
        
        if self._capture_thread is not None:
            self._capture_thread.join(timeout=2.0)
            self._capture_thread = None
        
        if self._process_thread is not None:
            self._process_thread.join(timeout=2.0)
            self._process_thread = None
        
        self._cleanup()
        logger.info("视频处理器已停止")
    
    def _cleanup(self):
        try:
            self._camera.close()
        except Exception as e:
            logger.warning(f"关闭摄像头时出错: {e}")
        
        try:
            self._gesture_recognizer.release()
            self._face_recognizer.release()
            self._fall_detector.release()
            self._medicine_verifier.release()
        except Exception as e:
            logger.warning(f"释放视觉识别器时出错: {e}")
        
        with self._lock:
            self._frame_callbacks.clear()
        
        while not self._frame_queue.empty():
            try:
                self._frame_queue.get_nowait()
            except queue.Empty:
                break
        
        while not self._result_queue.empty():
            try:
                self._result_queue.get_nowait()
            except queue.Empty:
                break
    
    def _capture_loop(self):
        logger.info("采集线程启动")
        
        while self._is_running:
            try:
                if not self._camera.is_opened():
                    time.sleep(0.1)
                    continue
                
                ret, frame = self._camera.read_frame()
                
                if not ret or frame is None:
                    self._consecutive_errors += 1
                    if self._consecutive_errors >= self._max_consecutive_errors:
                        logger.warning("连续读取帧失败，尝试重新打开摄像头")
                        try:
                            self._camera.close()
                            time.sleep(0.5)
                            if not self._camera.open():
                                logger.error("无法重新打开摄像头")
                            self._consecutive_errors = 0
                        except Exception as e:
                            logger.error(f"重新打开摄像头失败: {e}")
                    time.sleep(0.03)
                    continue
                
                self._consecutive_errors = 0
                
                try:
                    self._frame_queue.put_nowait(frame.copy())
                except queue.Full:
                    try:
                        self._frame_queue.get_nowait()
                        self._frame_queue.put_nowait(frame.copy())
                    except (queue.Empty, queue.Full):
                        pass
                
                time.sleep(0.001)
                
            except Exception as e:
                logger.error(f"采集循环异常: {e}")
                self._consecutive_errors += 1
                time.sleep(0.1)
        
        logger.info("采集线程结束")
    
    def _process_loop(self):
        logger.info("处理线程启动")
        
        while self._is_running:
            try:
                try:
                    frame = self._frame_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                
                current_time = time.time()
                if self._frame_skip_count < self._max_frame_skip:
                    elapsed = current_time - self._last_process_time
                    if elapsed < 0.03:
                        self._frame_skip_count += 1
                        continue
                
                self._frame_skip_count = 0
                self._last_process_time = current_time
                
                processed_frame = self._process_single_frame(frame)
                
                if processed_frame is not None:
                    try:
                        self._result_queue.put_nowait(processed_frame)
                    except queue.Full:
                        try:
                            self._result_queue.get_nowait()
                            self._result_queue.put_nowait(processed_frame)
                        except (queue.Empty, queue.Full):
                            pass
                    
                    with self._lock:
                        callbacks = list(self._frame_callbacks)
                    
                    for callback in callbacks:
                        try:
                            callback(processed_frame)
                        except Exception as e:
                            logger.error(f"回调执行异常: {e}")
                
            except Exception as e:
                logger.error(f"处理循环异常: {e}")
                time.sleep(0.01)
        
        logger.info("处理线程结束")
    
    def _process_single_frame(self, frame: np.ndarray) -> Optional[ProcessedFrame]:
        if frame is None:
            return None
        
        try:
            annotated_frame = frame.copy()
            gesture: Optional[str] = None
            gesture_conf: float = 0.0
            face_info: Optional[Dict[str, Any]] = None
            fall_info: Optional[Dict[str, Any]] = None
            medicine_info: Optional[Dict[str, Any]] = None
            
            try:
                gesture, gesture_conf, gesture_frame = self._gesture_recognizer.process_frame(frame)
                if gesture_frame is not None:
                    annotated_frame = gesture_frame
            except Exception as e:
                logger.warning(f"手势识别异常: {e}")
            
            try:
                face_info, face_frame = self._face_recognizer.process_frame(frame)
                if face_frame is not None:
                    annotated_frame = face_frame
            except Exception as e:
                logger.warning(f"人脸识别异常: {e}")
            
            try:
                fall_info, fall_frame = self._fall_detector.process_frame(frame)
                if fall_frame is not None:
                    annotated_frame = fall_frame
            except Exception as e:
                logger.warning(f"跌倒检测异常: {e}")
            
            try:
                medicine_info, med_frame = self._medicine_verifier.process_frame(frame)
                if med_frame is not None:
                    annotated_frame = med_frame
            except Exception as e:
                logger.warning(f"服药验证异常: {e}")
            
            return ProcessedFrame(
                frame=annotated_frame,
                timestamp=datetime.now(),
                gesture=gesture,
                gesture_confidence=gesture_conf,
                face_info=face_info,
                fall_info=fall_info,
                medicine_info=medicine_info
            )
            
        except Exception as e:
            logger.error(f"帧处理异常: {e}")
            return ProcessedFrame(
                frame=frame,
                timestamp=datetime.now()
            )
    
    def get_latest_result(self) -> Optional[ProcessedFrame]:
        try:
            return self._result_queue.get_nowait()
        except queue.Empty:
            return None
    
    def is_camera_opened(self) -> bool:
        return self._camera.is_opened()
    
    def is_running(self) -> bool:
        return self._is_running
