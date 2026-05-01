import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple, Dict, Any
from collections import deque
from datetime import datetime, timedelta
from config import Config
from database import Database


class MedicineVerifier:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or Config()
        self.db = db or Database()
        self.mp_hands = mp.solutions.hands
        self.mp_face_mesh = mp.solutions.face_mesh
        self.mp_drawing = mp.solutions.drawing_utils
        
        self.hands = None
        self.face_mesh = None
        
        self._hand_positions: deque = deque(maxlen=20)
        self._mouth_open_frames: int = 0
        self._required_mouth_frames: int = 5
        self._medicine_taken = False
        self._verification_confidence = 0.0
        self._last_verification_time: Optional[datetime] = None
    
    def initialize(self):
        if self.hands is None:
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )
        
        if self.face_mesh is None:
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )
    
    def release(self):
        if self.hands is not None:
            self.hands.close()
            self.hands = None
        
        if self.face_mesh is not None:
            self.face_mesh.close()
            self.face_mesh = None
    
    def process_frame(self, frame: np.ndarray) -> Tuple[Optional[Dict[str, Any]], np.ndarray]:
        if self.hands is None or self.face_mesh is None:
            self.initialize()
        
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        
        hand_results = self.hands.process(rgb_frame)
        face_results = self.face_mesh.process(rgb_frame)
        
        rgb_frame.flags.writeable = True
        annotated_frame = frame.copy()
        
        verification_info = None
        hand_near_mouth = False
        mouth_open = False
        confidence = 0.0
        
        if face_results.multi_face_landmarks:
            for face_landmarks in face_results.multi_face_landmarks:
                self.mp_drawing.draw_landmarks(
                    annotated_frame,
                    face_landmarks,
                    self.mp_face_mesh.FACEMESH_CONTOURS,
                    self.mp_drawing.DrawingSpec(color=(80, 110, 10), thickness=1, circle_radius=1),
                    self.mp_drawing.DrawingSpec(color=(80, 256, 121), thickness=1, circle_radius=1)
                )
                
                mouth_open = self._is_mouth_open(face_landmarks)
                
                if mouth_open:
                    self._mouth_open_frames += 1
                    cv2.putText(
                        annotated_frame,
                        '嘴巴张开检测中...',
                        (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 255),
                        2
                    )
        
        if hand_results.multi_hand_landmarks:
            for hand_landmarks in hand_results.multi_hand_landmarks:
                self.mp_drawing.draw_landmarks(
                    annotated_frame,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS
                )
                
                wrist = hand_landmarks.landmark[self.mp_hands.HandLandmark.WRIST]
                self._hand_positions.append((wrist.x, wrist.y))
                
                if face_results.multi_face_landmarks:
                    hand_near_mouth = self._is_hand_near_mouth(
                        hand_landmarks,
                        face_results.multi_face_landmarks[0]
                    )
                    
                    if hand_near_mouth:
                        cv2.putText(
                            annotated_frame,
                            '手靠近嘴巴',
                            (10, 80),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.8,
                            (255, 165, 0),
                            2
                        )
        
        if hand_near_mouth and mouth_open:
            confidence = min(0.95, 0.7 + self._mouth_open_frames * 0.02)
            
            if self._mouth_open_frames >= self._required_mouth_frames and not self._medicine_taken:
                self._medicine_taken = True
                self._verification_confidence = confidence
                self._last_verification_time = datetime.now()
                self._record_medicine_taken(confidence)
                
                cv2.putText(
                    annotated_frame,
                    '服药确认成功！',
                    (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 255, 0),
                    2
                )
        
        if self._medicine_taken and self._last_verification_time:
            time_since = (datetime.now() - self._last_verification_time).total_seconds()
            if time_since < 5:
                cv2.putText(
                    annotated_frame,
                    f'已确认服药 置信度: {self._verification_confidence:.2f}',
                    (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )
            else:
                self._reset_verification()
        
        verification_info = {
            'hand_near_mouth': hand_near_mouth,
            'mouth_open': mouth_open,
            'medicine_taken': self._medicine_taken,
            'confidence': confidence,
            'last_verification': self._last_verification_time
        }
        
        return verification_info, annotated_frame
    
    def _is_mouth_open(self, face_landmarks) -> bool:
        upper_lip = face_landmarks.landmark[13]
        lower_lip = face_landmarks.landmark[14]
        
        mouth_distance = abs(upper_lip.y - lower_lip.y)
        
        nose_tip = face_landmarks.landmark[1]
        chin = face_landmarks.landmark[152]
        face_height = abs(nose_tip.y - chin.y)
        
        relative_distance = mouth_distance / face_height if face_height > 0 else 0
        
        return relative_distance > 0.08
    
    def _is_hand_near_mouth(self, hand_landmarks, face_landmarks) -> bool:
        index_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.INDEX_FINGER_TIP]
        wrist = hand_landmarks.landmark[self.mp_hands.HandLandmark.WRIST]
        
        mouth_center_x = (face_landmarks.landmark[13].x + face_landmarks.landmark[14].x) / 2
        mouth_center_y = (face_landmarks.landmark[13].y + face_landmarks.landmark[14].y) / 2
        
        index_dist = np.sqrt(
            (index_tip.x - mouth_center_x) ** 2 +
            (index_tip.y - mouth_center_y) ** 2
        )
        
        wrist_dist = np.sqrt(
            (wrist.x - mouth_center_x) ** 2 +
            (wrist.y - mouth_center_y) ** 2
        )
        
        return index_dist < 0.15 or wrist_dist < 0.2
    
    def _record_medicine_taken(self, confidence: float):
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        self.db.add_activity_log(
            user_id=user_id,
            activity_type='medicine_taken',
            details=f'服药确认，置信度: {confidence:.2f}'
        )
    
    def _reset_verification(self):
        self._medicine_taken = False
        self._mouth_open_frames = 0
        self._verification_confidence = 0.0
        self._last_verification_time = None
    
    def is_medicine_taken(self) -> bool:
        return self._medicine_taken
    
    def get_verification_confidence(self) -> float:
        return self._verification_confidence
