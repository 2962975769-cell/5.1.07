import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple, Dict, Any
from collections import deque
from config import Config


class GestureRecognizer:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.hands = None
        self.wave_threshold = self.config.get('gesture.wave_threshold', 0.7)
        self.ok_threshold = self.config.get('gesture.ok_threshold', 0.7)
        
        self.hand_positions: deque = deque(maxlen=10)
        self._last_gesture = None
        self._gesture_confidence = 0.0
    
    def initialize(self):
        if self.hands is None:
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )
    
    def release(self):
        if self.hands is not None:
            self.hands.close()
            self.hands = None
    
    def process_frame(self, frame: np.ndarray) -> Tuple[Optional[str], float, np.ndarray]:
        if self.hands is None:
            self.initialize()
        
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        results = self.hands.process(rgb_frame)
        rgb_frame.flags.writeable = True
        
        annotated_frame = frame.copy()
        gesture = None
        confidence = 0.0
        
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                self.mp_drawing.draw_landmarks(
                    annotated_frame,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS
                )
                
                landmarks = hand_landmarks.landmark
                
                wrist = landmarks[self.mp_hands.HandLandmark.WRIST]
                index_tip = landmarks[self.mp_hands.HandLandmark.INDEX_FINGER_TIP]
                thumb_tip = landmarks[self.mp_hands.HandLandmark.THUMB_TIP]
                middle_tip = landmarks[self.mp_hands.HandLandmark.MIDDLE_FINGER_TIP]
                ring_tip = landmarks[self.mp_hands.HandLandmark.RING_FINGER_TIP]
                pinky_tip = landmarks[self.mp_hands.HandLandmark.PINKY_TIP]
                
                index_mcp = landmarks[self.mp_hands.HandLandmark.INDEX_FINGER_MCP]
                middle_mcp = landmarks[self.mp_hands.HandLandmark.MIDDLE_FINGER_MCP]
                ring_mcp = landmarks[self.mp_hands.HandLandmark.RING_FINGER_MCP]
                pinky_mcp = landmarks[self.mp_hands.HandLandmark.PINKY_MCP]
                
                gesture, confidence = self._detect_gesture(
                    wrist, index_tip, thumb_tip, middle_tip, ring_tip, pinky_tip,
                    index_mcp, middle_mcp, ring_mcp, pinky_mcp
                )
                
                if gesture:
                    cv2.putText(
                        annotated_frame,
                        f'{gesture} ({confidence:.2f})',
                        (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (0, 255, 0),
                        2
                    )
                
                self.hand_positions.append((wrist.x, wrist.y))
        
        return gesture, confidence, annotated_frame
    
    def _detect_gesture(self, wrist, index_tip, thumb_tip, middle_tip, ring_tip, pinky_tip,
                        index_mcp, middle_mcp, ring_mcp, pinky_mcp) -> Tuple[Optional[str], float]:
        
        is_ok, ok_conf = self._is_ok_gesture(thumb_tip, index_tip, middle_tip, ring_tip, pinky_tip)
        if is_ok:
            return 'ok', ok_conf
        
        is_wave, wave_conf = self._is_wave_gesture()
        if is_wave:
            return 'wave', wave_conf
        
        return None, 0.0
    
    def _is_ok_gesture(self, thumb_tip, index_tip, middle_tip, ring_tip, pinky_tip) -> Tuple[bool, float]:
        thumb_index_dist = np.sqrt(
            (thumb_tip.x - index_tip.x) ** 2 +
            (thumb_tip.y - index_tip.y) ** 2
        )
        
        middle_extended = middle_tip.y < index_tip.y - 0.05
        ring_extended = ring_tip.y < index_tip.y - 0.05
        pinky_extended = pinky_tip.y < index_tip.y - 0.05
        
        if thumb_index_dist < 0.08 and (middle_extended or ring_extended or pinky_extended):
            confidence = max(0.7, 1.0 - thumb_index_dist * 5)
            return True, min(confidence, 0.95)
        
        return False, 0.0
    
    def _is_wave_gesture(self) -> Tuple[bool, float]:
        if len(self.hand_positions) < 5:
            return False, 0.0
        
        positions = list(self.hand_positions)
        x_coords = [p[0] for p in positions]
        
        x_diff = np.diff(x_coords)
        direction_changes = sum(1 for i in range(1, len(x_diff)) if x_diff[i] * x_diff[i-1] < 0)
        
        x_range = max(x_coords) - min(x_coords)
        
        if direction_changes >= 2 and x_range > 0.1:
            confidence = min(0.95, 0.7 + direction_changes * 0.05)
            return True, confidence
        
        return False, 0.0
