from typing import Optional, Dict, Any, List
from datetime import datetime
from database import Database


class ActivityService:
    def __init__(self, db: Database, user_service: 'UserService'):
        self._db = db
        self._user_service = user_service
    
    def record_activity(self, activity_type: str, duration: Optional[int] = None,
                        details: Optional[str] = None) -> int:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return -1
        return self._db.add_activity_log(user_id, activity_type, duration, details)
    
    def record_gesture(self, gesture_type: str, confidence: Optional[float] = None) -> int:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return -1
        return self._db.add_gesture_record(user_id, gesture_type, confidence)
    
    def record_voice_command(self, command_text: str, action_taken: Optional[str] = None) -> int:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return -1
        return self._db.add_voice_command(user_id, command_text, action_taken)
    
    def add_check_in(self, confidence: Optional[float] = None) -> int:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return -1
        return self._db.add_check_in(user_id, confidence)
    
    def get_today_check_ins(self) -> List[Dict[str, Any]]:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return []
        return self._db.get_today_check_ins(user_id)
    
    def get_today_medicine_reminders(self) -> List[Dict[str, Any]]:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return []
        return self._db.get_today_medicine_reminders(user_id)
    
    def get_recent_activities(self, hours: int = 24) -> List[Dict[str, Any]]:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return []
        return self._db.get_recent_activities(user_id, hours)
    
    def mark_medicine_taken(self, reminder_id: int, confidence: Optional[float] = None):
        self._db.mark_medicine_taken(reminder_id, confidence)
