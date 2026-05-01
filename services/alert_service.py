from typing import Optional, List, Dict, Any
from database import Database


class AlertService:
    def __init__(self, db: Database, user_service: 'UserService'):
        self._db = db
        self._user_service = user_service
    
    def add_alert(self, alert_type: str, message: str) -> int:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return -1
        return self._db.add_alert(user_id, alert_type, message)
    
    def get_unread_alerts(self) -> List[Dict[str, Any]]:
        user_id = self._user_service.current_user_id
        if user_id is None:
            return []
        return self._db.get_unread_alerts(user_id)
    
    def mark_alert_read(self, alert_id: int):
        self._db.mark_alert_read(alert_id)
    
    def add_emergency_alert(self, source: str = 'manual'):
        contact = self._user_service.get_emergency_contact()
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        alert_message = f"用户触发紧急求助（{source}）。请立即联系 {contact_name}。"
        return self.add_alert('emergency', alert_message)
    
    def add_fall_alert(self, confidence: float):
        contact = self._user_service.get_emergency_contact()
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        alert_message = (
            f"检测到跌倒！置信度: {confidence:.2f}。"
            f"请立即联系 {contact_name} 提供帮助。"
        )
        return self.add_alert('fall', alert_message)
    
    def add_gesture_alert(self, gesture: str, confidence: float):
        if gesture == 'wave':
            return self.add_emergency_alert('gesture_wave')
        return -1
    
    def add_inactivity_alert(self, inactivity_minutes: float, last_activity_time_str: str):
        contact = self._user_service.get_emergency_contact()
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        alert_message = (
            f'检测到长时间未活动。最后活动时间: {last_activity_time_str}'
            f'，已 {int(inactivity_minutes)} 分钟。'
            f'请联系 {contact_name} 确认用户状态。'
        )
        return self.add_alert('inactivity', alert_message)
