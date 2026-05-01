from typing import Dict, Callable, Optional, List
from config import Config
from database import Database


class CommandHandler:
    def __init__(self, config: Optional[Config] = None, db: Optional[Database] = None):
        self.config = config or Config()
        self.db = db or Database()
        self._commands: Dict[str, Callable] = {}
        self._command_keywords: Dict[str, List[str]] = {}
        self._register_builtin_commands()
    
    def _register_builtin_commands(self):
        self.register_command(
            'call_help',
            ['帮助', '救命', '救我', '报警', '紧急', '需要帮助', '快来人'],
            self._handle_help
        )
        
        self.register_command(
            'check_medicine',
            ['吃药', '服药', '今天吃什么药', '药', '吃药时间'],
            self._handle_check_medicine
        )
        
        self.register_command(
            'check_status',
            ['状态', '怎么样', '没事吧', '好吗', '健康'],
            self._handle_check_status
        )
        
        self.register_command(
            'contact_family',
            ['儿子', '女儿', '家人', '打电话', '联系家人', '孩子'],
            self._handle_contact_family
        )
        
        self.register_command(
            'confirm_ok',
            ['我没事', '很好', '没问题', '安全', '一切正常'],
            self._handle_confirm_ok
        )
    
    def register_command(self, command_name: str, keywords: List[str], handler: Callable):
        self._commands[command_name] = handler
        self._command_keywords[command_name] = [kw.lower() for kw in keywords]
    
    def parse_command(self, text: str) -> Optional[tuple]:
        if not text:
            return None
        
        text_lower = text.lower()
        
        for command_name, keywords in self._command_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    return command_name, keyword
        
        return None
    
    def execute_command(self, text: str) -> tuple:
        parsed = self.parse_command(text)
        
        if parsed is None:
            return False, f"未识别到指令: {text}"
        
        command_name, matched_keyword = parsed
        
        if command_name in self._commands:
            try:
                user_name = self.config.get('user.name', '用户')
                user_id = self.db.get_or_create_user(user_name)
                self.db.add_voice_command(user_id, text, command_name)
                
                result = self._commands[command_name](text, matched_keyword)
                return True, result
            except Exception as e:
                return False, f"执行指令失败: {str(e)}"
        
        return False, f"未知指令: {command_name}"
    
    def _handle_help(self, text: str, keyword: str) -> str:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        contact = self.db.get_user_emergency_contact(user_id)
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        alert_message = f"用户发出紧急求助请求。请立即联系 {contact_name}。"
        
        self.db.add_alert(
            user_id=user_id,
            alert_type='emergency_call',
            message=alert_message
        )
        
        self.db.add_activity_log(
            user_id=user_id,
            activity_type='emergency_request',
            details=f"语音求助: {text}"
        )
        
        return f"已收到您的求助请求！正在通知 {contact_name}。请保持冷静，我们会尽快联系帮助人员。"
    
    def _handle_check_medicine(self, text: str, keyword: str) -> str:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        schedules = self.config.get('medicine.schedules', [])
        
        if not schedules:
            return "您今天没有安排服药计划。"
        
        medicine_info = "您今天的服药安排是："
        for schedule in schedules:
            time = schedule.get('time', '未知时间')
            name = schedule.get('name', '未知药物')
            medicine_info += f" {time} 吃 {name}，"
        
        if medicine_info.endswith('，'):
            medicine_info = medicine_info[:-1]
        
        medicine_info += "。到时间我会提醒您的。"
        
        return medicine_info
    
    def _handle_check_status(self, text: str, keyword: str) -> str:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        check_ins = self.db.get_today_check_ins(user_id)
        check_in_count = len(check_ins)
        
        alerts = self.db.get_unread_alerts(user_id)
        alert_count = len(alerts)
        
        status_parts = []
        
        if check_in_count > 0:
            status_parts.append(f"您今天已经签到 {check_in_count} 次")
        else:
            status_parts.append("您今天还没有签到")
        
        if alert_count > 0:
            status_parts.append(f"有 {alert_count} 条未读提醒")
        else:
            status_parts.append("没有未读提醒")
        
        status_parts.append("系统运行正常")
        
        return "，".join(status_parts) + "。"
    
    def _handle_contact_family(self, text: str, keyword: str) -> str:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        contact = self.db.get_user_emergency_contact(user_id)
        
        if contact and contact.get('phone'):
            contact_name = contact.get('name', '家人')
            contact_phone = contact.get('phone', '')
            
            self.db.add_activity_log(
                user_id=user_id,
                activity_type='contact_family',
                details=f"请求联系 {contact_name}"
            )
            
            return f"正在为您联系 {contact_name}，电话号码是 {contact_phone}。请稍候..."
        
        return "您还没有设置紧急联系人信息。请在设置中添加家人联系方式。"
    
    def _handle_confirm_ok(self, text: str, keyword: str) -> str:
        user_name = self.config.get('user.name', '用户')
        user_id = self.db.get_or_create_user(user_name)
        
        self.db.add_activity_log(
            user_id=user_id,
            activity_type='confirm_ok',
            details="用户确认状态正常"
        )
        
        self.db.add_gesture_record(user_id, 'voice_ok', 1.0)
        
        return "好的，知道您一切正常就好。如果有需要，随时告诉我。"
    
    def get_supported_commands(self) -> Dict[str, List[str]]:
        return self._command_keywords.copy()
