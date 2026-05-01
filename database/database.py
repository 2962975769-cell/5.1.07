import sqlite3
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any


class Database:
    _instance = None
    
    def __new__(cls, db_path: Optional[str] = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_path: Optional[str] = None):
        if self._initialized:
            return
        
        if db_path is None:
            db_path = str(Path(__file__).parent.parent / "data" / "health.db")
        
        self.db_path = db_path
        self._ensure_data_directory()
        self._initialize_database()
        self._initialized = True
    
    def _ensure_data_directory(self):
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _initialize_database(self):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                age INTEGER,
                emergency_contact_name TEXT,
                emergency_contact_phone TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS check_ins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                check_in_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'present',
                confidence REAL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS medicine_reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                medicine_name TEXT NOT NULL,
                scheduled_time TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                taken_time TIMESTAMP,
                confidence REAL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                alert_type TEXT NOT NULL,
                alert_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                message TEXT,
                is_read INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                activity_type TEXT NOT NULL,
                activity_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                duration_seconds INTEGER,
                details TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gesture_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                gesture_type TEXT NOT NULL,
                detected_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                confidence REAL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS voice_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                command_text TEXT,
                command_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                action_taken TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_check_ins_time ON check_ins(check_in_time)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_time ON alerts(alert_time)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_activity_logs_time ON activity_logs(activity_time)')
        
        conn.commit()
        conn.close()
    
    def get_or_create_user(self, name: str, age: Optional[int] = None,
                           emergency_name: Optional[str] = None,
                           emergency_phone: Optional[str] = None) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT id FROM users WHERE name = ?', (name,))
        row = cursor.fetchone()
        
        if row:
            user_id = row['id']
            if age or emergency_name or emergency_phone:
                cursor.execute('''
                    UPDATE users SET 
                        age = COALESCE(?, age),
                        emergency_contact_name = COALESCE(?, emergency_contact_name),
                        emergency_contact_phone = COALESCE(?, emergency_contact_phone)
                    WHERE id = ?
                ''', (age, emergency_name, emergency_phone, user_id))
                conn.commit()
        else:
            cursor.execute('''
                INSERT INTO users (name, age, emergency_contact_name, emergency_contact_phone)
                VALUES (?, ?, ?, ?)
            ''', (name, age, emergency_name, emergency_phone))
            user_id = cursor.lastrowid
            conn.commit()
        
        conn.close()
        return user_id
    
    def add_check_in(self, user_id: int, confidence: Optional[float] = None,
                     status: str = 'present') -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO check_ins (user_id, status, confidence)
            VALUES (?, ?, ?)
        ''', (user_id, status, confidence))
        
        check_in_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return check_in_id
    
    def get_today_check_ins(self, user_id: int) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT * FROM check_ins 
            WHERE user_id = ? AND date(check_in_time) = ?
            ORDER BY check_in_time DESC
        ''', (user_id, today))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def add_medicine_reminder(self, user_id: int, medicine_name: str,
                               scheduled_time: str) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO medicine_reminders (user_id, medicine_name, scheduled_time)
            VALUES (?, ?, ?)
        ''', (user_id, medicine_name, scheduled_time))
        
        reminder_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return reminder_id
    
    def mark_medicine_taken(self, reminder_id: int, confidence: Optional[float] = None):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE medicine_reminders 
            SET status = 'taken', taken_time = CURRENT_TIMESTAMP, confidence = ?
            WHERE id = ?
        ''', (confidence, reminder_id))
        
        conn.commit()
        conn.close()
    
    def get_today_medicine_reminders(self, user_id: int) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT * FROM medicine_reminders 
            WHERE user_id = ? AND date(created_at) = ?
            ORDER BY scheduled_time
        ''', (user_id, today))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def add_alert(self, user_id: int, alert_type: str, message: str) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO alerts (user_id, alert_type, message)
            VALUES (?, ?, ?)
        ''', (user_id, alert_type, message))
        
        alert_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return alert_id
    
    def get_unread_alerts(self, user_id: int) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM alerts 
            WHERE user_id = ? AND is_read = 0
            ORDER BY alert_time DESC
        ''', (user_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def mark_alert_read(self, alert_id: int):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('UPDATE alerts SET is_read = 1 WHERE id = ?', (alert_id,))
        conn.commit()
        conn.close()
    
    def add_activity_log(self, user_id: int, activity_type: str,
                         duration_seconds: Optional[int] = None,
                         details: Optional[str] = None) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO activity_logs (user_id, activity_type, duration_seconds, details)
            VALUES (?, ?, ?, ?)
        ''', (user_id, activity_type, duration_seconds, details))
        
        log_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return log_id
    
    def get_recent_activities(self, user_id: int, hours: int = 24) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        time_threshold = datetime.now() - timedelta(hours=hours)
        cursor.execute('''
            SELECT * FROM activity_logs 
            WHERE user_id = ? AND activity_time >= ?
            ORDER BY activity_time DESC
        ''', (user_id, time_threshold))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def add_gesture_record(self, user_id: int, gesture_type: str,
                            confidence: Optional[float] = None) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO gesture_records (user_id, gesture_type, confidence)
            VALUES (?, ?, ?)
        ''', (user_id, gesture_type, confidence))
        
        record_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return record_id
    
    def add_voice_command(self, user_id: int, command_text: str,
                          action_taken: Optional[str] = None) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO voice_commands (user_id, command_text, action_taken)
            VALUES (?, ?, ?)
        ''', (user_id, command_text, action_taken))
        
        command_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return command_id
    
    def get_user_emergency_contact(self, user_id: int) -> Optional[Dict[str, str]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT emergency_contact_name, emergency_contact_phone 
            FROM users WHERE id = ?
        ''', (user_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'name': row['emergency_contact_name'],
                'phone': row['emergency_contact_phone']
            }
        return None
