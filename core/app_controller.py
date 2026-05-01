import threading
import time
from typing import Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import sys
import logging

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import Config, theme
from database import Database
from vision import GestureRecognizer, FaceRecognizer, FallDetector, MedicineVerifier
from speech import SpeechRecognizer, CommandHandler
from behavior import BehaviorAnalyzer
from services import UserService, AlertService, ActivityService, VideoProcessor
from ui import MainView, MainViewModel, GestureHandler, FaceDetectHandler, FallDetectHandler, MedicineHandler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AppController(GestureHandler, FaceDetectHandler, FallDetectHandler, MedicineHandler):
    def __init__(self):
        self._config: Optional[Config] = None
        self._db: Optional[Database] = None
        
        self._user_service: Optional[UserService] = None
        self._alert_service: Optional[AlertService] = None
        self._activity_service: Optional[ActivityService] = None
        
        self._gesture_recognizer: Optional[GestureRecognizer] = None
        self._face_recognizer: Optional[FaceRecognizer] = None
        self._fall_detector: Optional[FallDetector] = None
        self._medicine_verifier: Optional[MedicineVerifier] = None
        self._video_processor: Optional[VideoProcessor] = None
        
        self._speech_recognizer: Optional[SpeechRecognizer] = None
        self._command_handler: Optional[CommandHandler] = None
        self._behavior_analyzer: Optional[BehaviorAnalyzer] = None
        
        self._view: Optional[MainView] = None
        self._view_model: Optional[MainViewModel] = None
        
        self._is_running = False
        self._medicine_reminder_thread: Optional[threading.Thread] = None
        self._inactivity_check_thread: Optional[threading.Thread] = None
    
    def initialize(self):
        logger.info("正在初始化应用控制器...")
        
        self._config = Config()
        self._db = Database()
        
        self._user_service = UserService(self._db)
        self._alert_service = AlertService(self._db, self._user_service)
        self._activity_service = ActivityService(self._db, self._user_service)
        
        user_name = self._config.get('user.name', '用户')
        age = self._config.get('user.age')
        emergency_name = self._config.get('user.emergency_contact.name')
        emergency_phone = self._config.get('user.emergency_contact.phone')
        
        self._user_service.get_or_create_user(user_name, age, emergency_name, emergency_phone)
        
        self._gesture_recognizer = GestureRecognizer(self._config)
        self._face_recognizer = FaceRecognizer(self._config, self._db)
        self._fall_detector = FallDetector(self._config, self._db)
        self._medicine_verifier = MedicineVerifier(self._config, self._db)
        
        self._video_processor = VideoProcessor(
            self._config,
            self._gesture_recognizer,
            self._face_recognizer,
            self._fall_detector,
            self._medicine_verifier
        )
        
        self._speech_recognizer = SpeechRecognizer(self._config)
        self._command_handler = CommandHandler(self._config, self._db)
        
        self._behavior_analyzer = BehaviorAnalyzer(self._config, self._db)
        self._behavior_analyzer.initialize()
        self._behavior_analyzer.record_activity('system_start', details='系统启动')
        
        self._view = MainView()
        
        self._view_model = MainViewModel(
            self._config,
            self._user_service,
            self._alert_service,
            self._activity_service,
            self._video_processor
        )
        
        self._view_model.set_view(self._view)
        self._view_model.set_gesture_handler(self)
        self._view_model.set_face_handler(self)
        self._view_model.set_fall_handler(self)
        self._view_model.set_medicine_handler(self)
        
        self._view_model.initialize()
        
        logger.info("应用控制器初始化完成")
    
    def start(self):
        logger.info("正在启动应用...")
        self._is_running = True
        
        camera_started = self._view_model.start_video_processing()
        
        if not camera_started:
            self._view_model.add_alert("警告: 无法打开摄像头", 'warning')
            self._view_model.update_status("摄像头不可用", 'warning')
        else:
            self._view_model.add_alert("智伴银龄系统已启动", 'success')
            self._view_model.update_status("系统就绪", 'success')
        
        speech_initialized = self._speech_recognizer.initialize()
        if not speech_initialized:
            self._view_model.add_alert("语音功能未完全配置", 'warning')
        else:
            self._speech_recognizer.start_continuous_listen(
                on_result=self._handle_speech_result,
                on_error=self._handle_speech_error
            )
        
        self._start_medicine_reminder_thread()
        self._start_inactivity_check_thread()
        
        logger.info("应用启动完成，开始运行主循环")
        self._view_model.start()
    
    def _start_medicine_reminder_thread(self):
        self._medicine_reminder_thread = threading.Thread(
            target=self._medicine_reminder_loop,
            daemon=True,
            name='MedicineReminderThread'
        )
        self._medicine_reminder_thread.start()
        logger.info("服药提醒线程已启动")
    
    def _start_inactivity_check_thread(self):
        self._inactivity_check_thread = threading.Thread(
            target=self._inactivity_check_loop,
            daemon=True,
            name='InactivityCheckThread'
        )
        self._inactivity_check_thread.start()
        logger.info("不活动检测线程已启动")
    
    def _medicine_reminder_loop(self):
        reminded_times = set()
        
        while self._is_running:
            try:
                current_time = datetime.now().strftime("%H:%M")
                schedules = self._config.get('medicine.schedules', [])
                
                for schedule in schedules:
                    scheduled_time = schedule.get('time')
                    medicine_name = schedule.get('name', '药物')
                    
                    if scheduled_time == current_time and scheduled_time not in reminded_times:
                        self._trigger_medicine_reminder(medicine_name)
                        reminded_times.add(scheduled_time)
                
                time.sleep(theme.time.MEDICINE_REMINDER_CHECK_INTERVAL_SECONDS)
                
                if datetime.now().strftime("%H:%M") == "00:00":
                    reminded_times.clear()
                    
            except Exception as e:
                logger.error(f"服药提醒循环异常: {e}")
                time.sleep(5)
    
    def _inactivity_check_loop(self):
        while self._is_running:
            try:
                inactivity_alert = self._behavior_analyzer.check_inactivity()
                
                if inactivity_alert:
                    self._view_model.add_alert(inactivity_alert['message'], 'warning')
                    self._view_model.update_status("检测到长时间未活动", 'warning')
                    self._behavior_analyzer.trigger_inactivity_alert()
                    
                    if self._speech_recognizer:
                        self._speech_recognizer.speak("检测到长时间未活动，您还好吗？")
                
                time.sleep(theme.time.INACTIVITY_CHECK_INTERVAL_MS / 1000)
                
            except Exception as e:
                logger.error(f"不活动检测循环异常: {e}")
                time.sleep(60)
    
    def _trigger_medicine_reminder(self, medicine_name: str):
        self._view_model.add_alert(f"该吃药了! 请服用: {medicine_name}", 'warning')
        self._view_model.update_status(f"服药提醒: {medicine_name}", 'warning')
        
        self._behavior_analyzer.record_activity(
            'medicine_reminder',
            details=f'提醒服药: {medicine_name}'
        )
        
        if self._speech_recognizer:
            self._speech_recognizer.speak(f"该吃药了，请服用{medicine_name}")
    
    def on_gesture_detected(self, gesture: str, confidence: float):
        logger.info(f"检测到手势: {gesture}, 置信度: {confidence:.2f}")
        
        if gesture == 'wave':
            self._view_model.update_status(
                f"检测到挥手求助 (置信度: {confidence:.2f})",
                'danger'
            )
            self._view_model.add_alert("检测到您在挥手，需要帮助吗？", 'warning')
            
            self._behavior_analyzer.record_activity(
                'gesture_wave',
                details=f'挥手求助，置信度: {confidence:.2f}'
            )
            
            if self._speech_recognizer:
                self._speech_recognizer.speak("检测到您在挥手，需要帮助吗？")
        
        elif gesture == 'ok':
            self._view_model.update_status(
                f"检测到OK手势，确认安全 (置信度: {confidence:.2f})",
                'success'
            )
            self._view_model.add_alert("好的，知道您安全就好。", 'success')
            
            self._behavior_analyzer.record_activity(
                'gesture_ok',
                details=f'OK手势，置信度: {confidence:.2f}'
            )
            self._behavior_analyzer.reset_activity_timer()
            
            if self._speech_recognizer:
                self._speech_recognizer.speak("好的，知道您安全就好。")
    
    def on_face_check_in(self, face_info: Dict[str, Any]):
        last_check_in = face_info.get('last_check_in')
        if last_check_in:
            time_str = last_check_in.strftime("%H:%M:%S")
            self._view_model.add_alert(f"签到成功! 时间: {time_str}", 'success')
            self._view_model.update_status("签到成功", 'success')
            
            self._behavior_analyzer.record_activity('check_in', details='人脸签到')
            self._behavior_analyzer.reset_activity_timer()
            
            if self._speech_recognizer:
                self._speech_recognizer.speak("签到成功")
    
    def on_fall_detected(self, fall_info: Dict[str, Any]):
        confidence = fall_info.get('confidence', 0.0)
        logger.warning(f"检测到跌倒! 置信度: {confidence:.2f}")
        
        self._view_model.update_status(
            f"跌倒检测确认! 置信度: {confidence:.2f}",
            'danger'
        )
        self._view_model.add_alert(f"紧急! 检测到跌倒，请立即查看!", 'danger')
        
        self._alert_service.add_fall_alert(confidence)
        self._behavior_analyzer.record_activity(
            'fall_detected',
            details=f'跌倒检测，置信度: {confidence:.2f}'
        )
        
        if self._speech_recognizer:
            self._speech_recognizer.speak(
                "检测到跌倒，正在通知紧急联系人。请保持冷静。"
            )
    
    def on_medicine_taken(self, medicine_info: Dict[str, Any]):
        confidence = medicine_info.get('confidence', 0.0)
        logger.info(f"服药确认成功! 置信度: {confidence:.2f}")
        
        self._view_model.add_alert(
            f"服药确认成功! 置信度: {confidence:.2f}",
            'success'
        )
        self._view_model.update_status("服药已确认", 'success')
        
        self._behavior_analyzer.reset_activity_timer()
        
        if self._speech_recognizer:
            self._speech_recognizer.speak("好的，已确认您已服药。")
    
    def _handle_speech_result(self, text: str):
        if not text:
            return
        
        logger.info(f"识别到语音: {text}")
        self._view_model.add_alert(f"识别到语音: {text}", 'info')
        
        self._behavior_analyzer.record_activity(
            'voice_command',
            details=f'语音指令: {text}'
        )
        self._behavior_analyzer.reset_activity_timer()
        
        success, result = self._command_handler.execute_command(text)
        
        if success:
            self._view_model.add_alert(result, 'success')
            if self._speech_recognizer:
                self._speech_recognizer.speak(result)
        else:
            if "未识别到指令" not in result:
                self._view_model.add_alert(result, 'warning')
    
    def _handle_speech_error(self, error: str):
        logger.debug(f"语音识别错误: {error}")
    
    def stop(self):
        logger.info("正在停止应用...")
        self._is_running = False
        
        if self._video_processor:
            self._video_processor.stop()
        
        if self._gesture_recognizer:
            self._gesture_recognizer.release()
        if self._face_recognizer:
            self._face_recognizer.release()
        if self._fall_detector:
            self._fall_detector.release()
        if self._medicine_verifier:
            self._medicine_verifier.release()
        
        if self._speech_recognizer and self._speech_recognizer.is_listening():
            self._speech_recognizer.stop_continuous_listen()
        if self._speech_recognizer:
            self._speech_recognizer.release()
        
        if self._view_model:
            self._view_model.stop()
        
        logger.info("应用已停止")
