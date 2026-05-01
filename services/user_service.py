from typing import Optional, Dict, Any
from database import Database


class UserService:
    def __init__(self, db: Database):
        self._db = db
        self._current_user_id: Optional[int] = None
    
    def get_or_create_user(self, name: str, age: Optional[int] = None,
                           emergency_name: Optional[str] = None,
                           emergency_phone: Optional[str] = None) -> int:
        self._current_user_id = self._db.get_or_create_user(
            name, age, emergency_name, emergency_phone
        )
        return self._current_user_id
    
    @property
    def current_user_id(self) -> Optional[int]:
        return self._current_user_id
    
    def get_emergency_contact(self) -> Optional[Dict[str, str]]:
        if self._current_user_id is None:
            return None
        return self._db.get_user_emergency_contact(self._current_user_id)
