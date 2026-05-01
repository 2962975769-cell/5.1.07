import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple, Dict, Any
from collections import deque
from datetime import datetime, timedelta
from config import Config
from database import Database


class FallDetector:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or Config()
        self.db = db or Database()
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.pose = None
        
        self.fall_threshold = self.config.get('fall.fall_threshold', 0.8)
        self.notification_delay = self.config.get('fall.notification_delay', 3)
        
        self.pose_positions: deque = deque(maxlen=30)
        self._last_fall_time: Optional[datetime] = None
        self._fall_confirmed = False
        self._fall_confirmation_start: Optional[datetime] = None
    
    def initialize(self):
        if self.pose is None:
            self.pose = self.mp_pose.Pose(
                static_image_mode=False,
                model_complexity=1,
                enable_segmentation=False,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )
    
    def release(self):
        if self.pose is not None:
            self.pose.close()
            self.pose = None
    
    def process_frame(self, frame: np.ndarray) -> Tuple[Optional[Dict[str, Any]], np.ndarray]:
        if self.pose is None:
            self.initialize()
        
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        results = self.pose.process(rgb_frame)
        rgb_frame.flags.writeable = True
        
        annotated_frame = frame.copy()
        fall_info = None
        is_fall_detected = False
        confidence = 0.0
        
        if results.pose_landmarks:
            self.mp_drawing.draw_landmarks(
                annotated_frame,
                results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                self.mp_drawing.DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=2),
                self.mp_drawing.DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2)
            )
            
            landmarks = results.pose_landmarks.landmark
            is_fall_detected, confidence = self._detect_fall(landmarks, frame.shape)
            
            if is_fall_detected:
                if not self._fall_confirmation_start:
                    self._fall_confirmation_start = datetime.now()
                else:
                    elapsed = (datetime.now() - self._fall_confirmation_start).total_seconds()
                    if elapsed >= self.notification_delay and not self._fall_confirmed:
                        self._fall_confirmed = True
                        self._last_fall_time = datetime.now()
                        self._trigger_fall_alert(confidence)
            else:
                self._fall_confirmation_start = None
                self._fall_confirmed = False
            
            if is_fall_detected:
                color = (0, 0, 255)
                status = '跌倒检测中...' if not self._fall_confirmed else '跌倒确认！请立即帮助！'
                cv2.putText(
                    annotated_frame,
                    status,
                    (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    color,
                    2
                )
                cv2.putText(
                    annotated_frame,
                    f'Confidence: {confidence:.2f}',
                    (10, 80),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    color,
                    2
                )
        
        if is_fall_detected or self._fall_confirmed:
            fall_info = {
                'detected': is_fall_detected,
                'confirmed': self._fall_confirmed,
                'confidence': confidence,
                'last_fall_time': self._last_fall_time
            }
        
        return fall_info, annotated_frame
    
    def _detect_fall(self, landmarks, frame_shape: Tuple[int, int, int]) -> Tuple[bool, float]:
        h, w, _ = frame_shape
        
        nose = landmarks[self.mp_pose.PoseLandmark.NOSE]
        left_shoulder = landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER]
        right_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER]
        left_hip = landmarks[self.mp_pose.PoseLandmark.LEFT_HIP]
        right_hip = landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP]
        left_ankle = landmarks[self.mp_pose.PoseLandmark.LEFT_ANKLE]
        right_ankle = landmarks[self.mp_pose.PoseLandmark.RIGHT_ANKLE]
        
        shoulder_y = (left_shoulder.y + right_shoulder.y) / 2
        hip_y = (left_hip.y + right_hip.y) / 2
        ankle_y = (left_ankle.y + right_ankle.y) / 2
        
        body_height = abs(shoulder_y - ankle_y)
        body_width = abs(left_shoulder.x - right_shoulder.x)
        
        aspect_ratio = body_width / (body_height + 0.01)
        
        vertical_drop = 0
        if len(self.pose_positions) > 10:
            past_positions = list(self.pose_positions)[:-10]
            if past_positions:
                past_avg_y = np.mean([p['hip_y'] for p in past_positions])
                vertical_drop = hip_y - past_avg_y
        
        self.pose_positions.append({
            'nose_y': nose.y,
            'shoulder_y': shoulder_y,
            'hip_y': hip_y,
            'ankle_y': ankle_y,
            'aspect_ratio': aspect_ratio,
            'timestamp': datetime.now()
        })
        
        is_lying = aspect_ratio > 0.8
        
        sudden_drop = vertical_drop > 0.15
        
        hip_above_shoulder = hip_y < shoulder_y - 0.05
        
        confidence = 0.0
        if is_lying:
            confidence = 0.5
            if sudden_drop:
                confidence += 0.2
            if hip_above_shoulder:
                confidence += 0.1
        
        is_fall = confidence >= self.fall_threshold
        
        return is_fall, min(confidence, 1.0)
    
    def _trigger_fall_alert(self, confidence: float):
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        contact = self.db.get_user_emergency_contact(user_id)
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        alert_message = (
            f'检测到跌倒！置信度: {confidence:.2f}。'
            f'请立即联系 {contact_name} 提供帮助。'
        )
        
        self.db.add_alert(
            user_id=user_id,
            alert_type='fall',
            message=alert_message
        )
        
        self.db.add_activity_log(
            user_id=user_id,
            activity_type='fall_alert',
            details=f'跌倒检测，置信度: {confidence:.2f}'
        )
    
    def is_fall_confirmed(self) -> bool:
        return self._fall_confirmed
    
    def get_last_fall_time(self) -> Optional[datetime]:
        return self._last_fall_time
