import numpy as np
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from collections import defaultdict
from config import Config
from database import Database

try:
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


class BehaviorAnalyzer:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or Config()
        self.db = db or Database()
        
        self.inactivity_threshold_minutes = self.config.get(
            'behavior.inactivity_threshold_minutes', 60
        )
        self.normal_activity_hours = self.config.get(
            'behavior.normal_activity_hours', [6, 22]
        )
        
        self._activity_history: List[Dict[str, Any]] = []
        self._last_activity_time: Optional[datetime] = None
        self._isolation_forest = None
        self._scaler = None
        self._initialized = False
    
    def initialize(self):
        if self._initialized:
            return
        
        if SKLEARN_AVAILABLE:
            self._isolation_forest = IsolationForest(
                n_estimators=100,
                contamination=0.1,
                random_state=42
            )
            self._scaler = StandardScaler()
        
        self._initialized = True
    
    def record_activity(self, activity_type: str, duration: Optional[int] = None,
                        details: Optional[str] = None):
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        activity_record = {
            'user_id': user_id,
            'activity_type': activity_type,
            'activity_time': datetime.now(),
            'duration_seconds': duration,
            'details': details
        }
        
        self._activity_history.append(activity_record)
        self._last_activity_time = datetime.now()
        
        self.db.add_activity_log(user_id, activity_type, duration, details)
    
    def check_inactivity(self) -> Optional[Dict[str, Any]]:
        if self._last_activity_time is None:
            return None
        
        current_time = datetime.now()
        time_since_activity = current_time - self._last_activity_time
        inactivity_minutes = time_since_activity.total_seconds() / 60
        
        current_hour = current_time.hour
        is_normal_hours = (
            self.normal_activity_hours[0] <= current_hour < self.normal_activity_hours[1]
        )
        
        if not is_normal_hours:
            return None
        
        if inactivity_minutes >= self.inactivity_threshold_minutes:
            return {
                'alert_type': 'inactivity',
                'inactivity_minutes': inactivity_minutes,
                'last_activity_time': self._last_activity_time,
                'message': (
                    f'检测到长时间未活动。'
                    f'最后活动时间: {self._last_activity_time.strftime("%H:%M")}'
                    f'，已 {int(inactivity_minutes)} 分钟。'
                )
            }
        
        return None
    
    def analyze_daily_pattern(self, days: int = 7) -> Dict[str, Any]:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        activities = self.db.get_recent_activities(user_id, hours=days * 24)
        
        if not activities:
            return {
                'status': 'no_data',
                'message': '没有足够的历史数据进行分析'
            }
        
        hourly_activity = defaultdict(int)
        activity_types = defaultdict(int)
        
        for activity in activities:
            activity_time = activity.get('activity_time')
            if isinstance(activity_time, str):
                try:
                    activity_time = datetime.fromisoformat(activity_time)
                except:
                    continue
            
            if activity_time:
                hour = activity_time.hour
                hourly_activity[hour] += 1
            
            activity_type = activity.get('activity_type', 'unknown')
            activity_types[activity_type] += 1
        
        peak_hours = sorted(
            hourly_activity.items(),
            key=lambda x: x[1],
            reverse=True
        )[:3]
        
        total_activities = len(activities)
        
        pattern = {
            'status': 'analyzed',
            'total_activities': total_activities,
            'peak_hours': peak_hours,
            'activity_distribution': dict(activity_types),
            'normal_activity_hours': self.normal_activity_hours
        }
        
        return pattern
    
    def detect_anomalies(self) -> List[Dict[str, Any]]:
        anomalies = []
        
        inactivity_alert = self.check_inactivity()
        if inactivity_alert:
            anomalies.append(inactivity_alert)
        
        if SKLEARN_AVAILABLE and len(self._activity_history) >= 10:
            ml_anomalies = self._detect_ml_anomalies()
            anomalies.extend(ml_anomalies)
        
        return anomalies
    
    def _detect_ml_anomalies(self) -> List[Dict[str, Any]]:
        if not self._isolation_forest or not self._scaler:
            return []
        
        if len(self._activity_history) < 10:
            return []
        
        features = self._extract_features()
        if features.size == 0:
            return []
        
        try:
            X = self._scaler.fit_transform(features)
            predictions = self._isolation_forest.fit_predict(X)
            
            anomalies = []
            for i, pred in enumerate(predictions):
                if pred == -1:
                    activity = self._activity_history[i]
                    anomalies.append({
                        'alert_type': 'behavior_anomaly',
                        'activity_time': activity.get('activity_time'),
                        'activity_type': activity.get('activity_type'),
                        'message': (
                            f'检测到异常行为模式。'
                            f'活动类型: {activity.get("activity_type")}，'
                            f'时间: {activity.get("activity_time").strftime("%H:%M")}'
                        )
                    })
            
            return anomalies
        
        except Exception:
            return []
    
    def _extract_features(self) -> np.ndarray:
        if not self._activity_history:
            return np.array([])
        
        features = []
        for i, activity in enumerate(self._activity_history):
            activity_time = activity.get('activity_time')
            if not activity_time:
                continue
            
            hour = activity_time.hour
            minute = activity_time.minute
            
            time_of_day = hour + minute / 60.0
            
            activity_type = activity.get('activity_type', 'unknown')
            type_code = hash(activity_type) % 100
            
            duration = activity.get('duration_seconds', 0) or 0
            
            time_since_prev = 0
            if i > 0:
                prev_time = self._activity_history[i - 1].get('activity_time')
                if prev_time:
                    time_since_prev = (activity_time - prev_time).total_seconds()
            
            features.append([
                time_of_day,
                type_code,
                duration,
                time_since_prev
            ])
        
        return np.array(features)
    
    def get_activity_summary(self) -> Dict[str, Any]:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        today_activities = self.db.get_recent_activities(user_id, hours=24)
        
        activity_count = len(today_activities)
        activity_types = defaultdict(int)
        
        for activity in today_activities:
            activity_types[activity.get('activity_type', 'unknown')] += 1
        
        last_activity = None
        if today_activities:
            last_activity = today_activities[0]
        
        inactivity_info = self.check_inactivity()
        
        return {
            'today_activity_count': activity_count,
            'activity_types': dict(activity_types),
            'last_activity': last_activity,
            'inactivity_alert': inactivity_info,
            'last_activity_time': self._last_activity_time
        }
    
    def trigger_inactivity_alert(self):
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        contact = self.db.get_user_emergency_contact(user_id)
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        last_activity_str = ''
        if self._last_activity_time:
            last_activity_str = f'最后活动时间: {self._last_activity_time.strftime("%Y-%m-%d %H:%M")}'
        
        alert_message = (
            f'检测到长时间未活动。{last_activity_str}。'
            f'请联系 {contact_name} 确认用户状态。'
        )
        
        self.db.add_alert(
            user_id=user_id,
            alert_type='inactivity',
            message=alert_message
        )
        
        self.db.add_activity_log(
            user_id=user_id,
            activity_type='inactivity_alert',
            details='长时间未活动预警'
        )
    
    def get_last_activity_time(self) -> Optional[datetime]:
        return self._last_activity_time
    
    def reset_activity_timer(self):
        self._last_activity_time = datetime.now()
