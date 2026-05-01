import sys
import os
import threading
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from database import Database
from vision import Camera, GestureRecognizer, FaceRecognizer, FallDetector, MedicineVerifier
from speech import SpeechRecognizer, CommandHandler
from behavior import BehaviorAnalyzer
from ui import MainWindow


class ZhiBanYinLingApp:
    def __init__(self):
        self.config = Config()
        self.db = Database()
        self.camera = Camera(self.config)
        self.gesture_recognizer = GestureRecognizer(self.config)
        self.face_recognizer = FaceRecognizer(self.config, self.db)
        self.fall_detector = FallDetector(self.config, self.db)
        self.medicine_verifier = MedicineVerifier(self.config, self.db)
        self.speech_recognizer = SpeechRecognizer(self.config)
        self.command_handler = CommandHandler(self.config, self.db)
        self.behavior_analyzer = BehaviorAnalyzer(self.config, self.db)
        
        self.main_window = None
        self._is_running = False
        self._capture_thread: threading.Thread = None
        self._medicine_reminder_thread: threading.Thread = None
        self._user_id = None
        
        self._last_gesture_time: dict = {}
        self._gesture_cooldown_seconds = 5
        
        self._initialize_user()
    
    def _initialize_user(self):
        user_name = self.config.get('user.name', '用户')
        age = self.config.get('user.age')
        emergency_name = self.config.get('user.emergency_contact.name')
        emergency_phone = self.config.get('user.emergency_contact.phone')
        
        self._user_id = self.db.get_or_create_user(
            user_name, age, emergency_name, emergency_phone
        )
        
        self.behavior_analyzer.initialize()
        self.behavior_analyzer.record_activity('system_start', details='系统启动')
    
    def start(self):
        self._is_running = True
        
        self.main_window = MainWindow(self.config, self.db)
        
        self.main_window.register_callback('emergency', self._handle_emergency_button)
        self.main_window.register_callback('confirm_ok', self._handle_ok_button)
        self.main_window.register_callback('check_inactivity', self._check_inactivity)
        
        if not self.camera.open():
            self.main_window.add_alert("警告: 无法打开摄像头", 'warning')
            self.main_window.update_status("摄像头不可用", 'warning')
        else:
            self.gesture_recognizer.initialize()
            self.face_recognizer.initialize()
            self.fall_detector.initialize()
            self.medicine_verifier.initialize()
            self.main_window.update_status("系统就绪", 'success')
            self.main_window.add_alert("智伴银龄系统已启动", 'success')
        
        speech_initialized = self.speech_recognizer.initialize()
        if not speech_initialized:
            self.main_window.add_alert("语音功能未完全配置", 'warning')
        else:
            self.speech_recognizer.start_continuous_listen(
                on_result=self._handle_speech_result,
                on_error=self._handle_speech_error
            )
        
        self._start_capture_thread()
        self._start_medicine_reminder_thread()
        
        self.main_window.run()
    
    def _start_capture_thread(self):
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
    
    def _start_medicine_reminder_thread(self):
        self._medicine_reminder_thread = threading.Thread(target=self._medicine_reminder_loop, daemon=True)
        self._medicine_reminder_thread.start()
    
    def _capture_loop(self):
        while self._is_running:
            if not self.camera.is_opened():
                time.sleep(0.1)
                continue
            
            ret, frame = self.camera.read_frame()
            if not ret or frame is None:
                time.sleep(0.03)
                continue
            
            annotated_frame = frame.copy()
            
            gesture, gesture_conf, gesture_frame = self.gesture_recognizer.process_frame(frame)
            if gesture:
                self._handle_gesture(gesture, gesture_conf)
                annotated_frame = gesture_frame
            
            face_info, face_frame = self.face_recognizer.process_frame(frame)
            if face_info and face_info.get('is_new_check_in'):
                self._handle_face_check_in(face_info)
                self.behavior_analyzer.record_activity('check_in', details='人脸签到')
            annotated_frame = face_frame
            
            fall_info, fall_frame = self.fall_detector.process_frame(frame)
            if fall_info and fall_info.get('confirmed'):
                self._handle_fall_detected(fall_info)
            annotated_frame = fall_frame
            
            med_info, med_frame = self.medicine_verifier.process_frame(frame)
            if med_info and med_info.get('medicine_taken'):
                self._handle_medicine_taken(med_info)
                self.behavior_analyzer.record_activity('medicine_taken', details='服药确认')
            annotated_frame = med_frame
            
            self.main_window.after(0, lambda f=annotated_frame: self.main_window.update_video_frame(f))
            
            time.sleep(0.03)
    
    def _medicine_reminder_loop(self):
        reminded_times = set()
        
        while self._is_running:
            current_time = datetime.now().strftime("%H:%M")
            schedules = self.config.get('medicine.schedules', [])
            
            for schedule in schedules:
                scheduled_time = schedule.get('time')
                medicine_name = schedule.get('name', '药物')
                
                if scheduled_time == current_time and scheduled_time not in reminded_times:
                    self._trigger_medicine_reminder(medicine_name)
                    reminded_times.add(scheduled_time)
            
            time.sleep(30)
            
            if datetime.now().strftime("%H:%M") == "00:00":
                reminded_times.clear()
    
    def _handle_gesture(self, gesture: str, confidence: float):
        current_time = time.time()
        last_time = self._last_gesture_time.get(gesture, 0)
        
        if current_time - last_time < self._gesture_cooldown_seconds:
            return
        
        self._last_gesture_time[gesture] = current_time
        
        if self._user_id:
            self.db.add_gesture_record(self._user_id, gesture, confidence)
        
        if gesture == 'wave':
            self.main_window.update_status(f"检测到挥手求助 (置信度: {confidence:.2f})", 'danger')
            self.main_window.add_alert("检测到您在挥手，需要帮助吗？", 'warning')
            self.behavior_analyzer.record_activity('gesture_wave', details=f'挥手求助，置信度: {confidence:.2f}')
            self.speech_recognizer.speak("检测到您在挥手，需要帮助吗？")
        
        elif gesture == 'ok':
            self.main_window.update_status(f"检测到OK手势，确认安全 (置信度: {confidence:.2f})", 'success')
            self.main_window.add_alert("好的，知道您安全就好。", 'success')
            self.behavior_analyzer.record_activity('gesture_ok', details=f'OK手势，置信度: {confidence:.2f}')
            self.behavior_analyzer.reset_activity_timer()
            self.speech_recognizer.speak("好的，知道您安全就好。")
    
    def _handle_face_check_in(self, face_info: dict):
        last_check_in = face_info.get('last_check_in')
        if last_check_in:
            time_str = last_check_in.strftime("%H:%M:%S")
            self.main_window.add_alert(f"签到成功! 时间: {time_str}", 'success')
            self.main_window.update_status("签到成功", 'success')
            self.speech_recognizer.speak("签到成功")
    
    def _handle_fall_detected(self, fall_info: dict):
        confidence = fall_info.get('confidence', 0.0)
        self.main_window.update_status(f"跌倒检测确认! 置信度: {confidence:.2f}", 'danger')
        self.main_window.add_alert(f"紧急! 检测到跌倒，请立即查看!", 'danger')
        self.behavior_analyzer.record_activity('fall_detected', details=f'跌倒检测，置信度: {confidence:.2f}')
        
        self.speech_recognizer.speak("检测到跌倒，正在通知紧急联系人。请保持冷静。")
    
    def _handle_medicine_taken(self, med_info: dict):
        confidence = med_info.get('confidence', 0.0)
        self.main_window.add_alert(f"服药确认成功! 置信度: {confidence:.2f}", 'success')
        self.main_window.update_status("服药已确认", 'success')
        self.behavior_analyzer.reset_activity_timer()
        self.speech_recognizer.speak("好的，已确认您已服药。")
    
    def _trigger_medicine_reminder(self, medicine_name: str):
        self.main_window.add_alert(f"该吃药了! 请服用: {medicine_name}", 'warning')
        self.main_window.update_status(f"服药提醒: {medicine_name}", 'warning')
        self.behavior_analyzer.record_activity('medicine_reminder', details=f'提醒服药: {medicine_name}')
        
        self.speech_recognizer.speak(f"该吃药了，请服用{medicine_name}")
    
    def _handle_speech_result(self, text: str):
        if not text:
            return
        
        self.main_window.add_alert(f"识别到语音: {text}", 'info')
        self.behavior_analyzer.record_activity('voice_command', details=f'语音指令: {text}')
        self.behavior_analyzer.reset_activity_timer()
        
        success, result = self.command_handler.execute_command(text)
        
        if success:
            self.main_window.add_alert(result, 'success')
            self.speech_recognizer.speak(result)
        else:
            if "未识别到指令" not in result:
                self.main_window.add_alert(result, 'warning')
    
    def _handle_speech_error(self, error: str):
        pass
    
    def _handle_emergency_button(self):
        contact = self.db.get_user_emergency_contact(self._user_id)
        contact_name = contact.get('name', '紧急联系人') if contact else '紧急联系人'
        
        alert_message = f"用户按下紧急求助按钮。请立即联系 {contact_name}。"
        
        self.db.add_alert(
            user_id=self._user_id,
            alert_type='emergency_button',
            message=alert_message
        )
        
        self.behavior_analyzer.record_activity('emergency_button', details='紧急求助按钮')
        
        self.main_window.add_alert("已发送紧急求助通知!", 'danger')
        self.main_window.update_status("紧急求助已发送", 'danger')
        self.speech_recognizer.speak(f"已发送紧急求助通知，正在联系{contact_name}")
    
    def _handle_ok_button(self):
        self.behavior_analyzer.record_activity('confirm_ok_button', details='用户确认安全')
        self.behavior_analyzer.reset_activity_timer()
        self.db.add_gesture_record(self._user_id, 'button_ok', 1.0)
    
    def _check_inactivity(self):
        inactivity_alert = self.behavior_analyzer.check_inactivity()
        
        if inactivity_alert:
            self.main_window.add_alert(inactivity_alert['message'], 'warning')
            self.main_window.update_status("检测到长时间未活动", 'warning')
            self.behavior_analyzer.trigger_inactivity_alert()
            self.speech_recognizer.speak("检测到长时间未活动，您还好吗？")
    
    def stop(self):
        self._is_running = False
        
        if self.camera.is_opened():
            self.camera.close()
        
        self.gesture_recognizer.release()
        self.face_recognizer.release()
        self.fall_detector.release()
        self.medicine_verifier.release()
        
        if self.speech_recognizer.is_listening():
            self.speech_recognizer.stop_continuous_listen()
        self.speech_recognizer.release()
        
        if self.main_window:
            self.main_window.quit()


def main():
    app = ZhiBanYinLingApp()
    
    try:
        app.start()
    except KeyboardInterrupt:
        print("\n正在关闭应用...")
        app.stop()
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        app.stop()


if __name__ == '__main__':
    main()
