import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple, List
from datetime import datetime
from config import Config
from database import Database


class FaceRecognizer:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or Config()
        self.db = db or Database()
        self.mp_face_detection = mp.solutions.face_detection
        self.mp_face_mesh = mp.solutions.face_mesh
        self.mp_drawing = mp.solutions.drawing_utils
        
        self.face_detection = None
        self.face_mesh = None
        
        self.known_encodings: List[Tuple[str, np.ndarray]] = []
        self._last_check_in_time: Optional[datetime] = None
        self._check_in_cooldown_minutes = 60
    
    def initialize(self):
        if self.face_detection is None:
            self.face_detection = self.mp_face_detection.FaceDetection(
                min_detection_confidence=0.7
            )
        
        if self.face_mesh is None:
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )
    
    def release(self):
        if self.face_detection is not None:
            self.face_detection.close()
            self.face_detection = None
        
        if self.face_mesh is not None:
            self.face_mesh.close()
            self.face_mesh = None
    
    def process_frame(self, frame: np.ndarray) -> Tuple[Optional[dict], np.ndarray]:
        if self.face_detection is None or self.face_mesh is None:
            self.initialize()
        
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        
        detection_results = self.face_detection.process(rgb_frame)
        mesh_results = self.face_mesh.process(rgb_frame)
        
        rgb_frame.flags.writeable = True
        annotated_frame = frame.copy()
        
        face_info = None
        confidence = 0.0
        is_new_check_in = False
        
        if detection_results.detections:
            for detection in detection_results.detections:
                bbox = detection.location_data.relative_bounding_box
                h, w, _ = frame.shape
                x, y = int(bbox.xmin * w), int(bbox.ymin * h)
                w_bbox, h_bbox = int(bbox.width * w), int(bbox.height * h)
                
                confidence = detection.score[0]
                
                cv2.rectangle(annotated_frame, (x, y), (x + w_bbox, y + h_bbox), (0, 255, 0), 2)
                cv2.putText(
                    annotated_frame,
                    f'Face detected: {confidence:.2f}',
                    (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )
        
        if mesh_results.multi_face_landmarks:
            for face_landmarks in mesh_results.multi_face_landmarks:
                self.mp_drawing.draw_landmarks(
                    annotated_frame,
                    face_landmarks,
                    self.mp_face_mesh.FACEMESH_CONTOURS,
                    self.mp_drawing.DrawingSpec(color=(80, 110, 10), thickness=1, circle_radius=1),
                    self.mp_drawing.DrawingSpec(color=(80, 256, 121), thickness=1, circle_radius=1)
                )
                
                if self._should_check_in(confidence):
                    user_name = self.config.get('user.name', '用户')
                    user_id = self.db.get_or_create_user(user_name)
                    
                    check_in_id = self.db.add_check_in(user_id, confidence)
                    self._last_check_in_time = datetime.now()
                    is_new_check_in = True
                    
                    status_text = f'签到成功! 时间: {self._last_check_in_time.strftime("%H:%M:%S")}'
                    cv2.putText(
                        annotated_frame,
                        status_text,
                        (10, 90),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 255),
                        2
                    )
        
        if confidence > 0:
            face_info = {
                'detected': True,
                'confidence': confidence,
                'last_check_in': self._last_check_in_time,
                'is_new_check_in': is_new_check_in
            }
        
        return face_info, annotated_frame
    
    def _should_check_in(self, confidence: float) -> bool:
        if confidence < 0.8:
            return False
        
        if self._last_check_in_time is None:
            return True
        
        time_diff = datetime.now() - self._last_check_in_time
        return time_diff.total_seconds() / 60 >= self._check_in_cooldown_minutes
    
    def get_today_check_in_count(self) -> int:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        check_ins = self.db.get_today_check_ins(user_id)
        return len(check_ins)
    
    def get_last_check_in_time(self) -> Optional[datetime]:
        return self._last_check_in_time
