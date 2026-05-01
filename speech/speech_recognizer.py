import os
import threading
import time
from typing import Optional, Callable, Tuple
from config import Config

try:
    from aip import AipSpeech
    BAIDU_AVAILABLE = True
except ImportError:
    BAIDU_AVAILABLE = False

try:
    import pyaudio
    import wave
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False

try:
    import pyttsx3
    PYTTsx3_AVAILABLE = True
except ImportError:
    PYTTsx3_AVAILABLE = False


class SpeechRecognizer:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.client = None
        self.tts_engine = None
        self._is_listening = False
        self._listen_thread: Optional[threading.Thread] = None
        self._on_result_callback: Optional[Callable[[str], None]] = None
        self._on_error_callback: Optional[Callable[[str], None]] = None
        
        self._audio_format = 16
        self._channels = 1
        self._rate = 16000
        self._chunk = 1024
        self._record_seconds = 3
    
    def initialize(self) -> bool:
        if not BAIDU_AVAILABLE:
            print("警告: 百度AI SDK未安装，请运行 pip install baidu-aip")
            return False
        
        if not PYAUDIO_AVAILABLE:
            print("警告: PyAudio未安装，请运行 pip install pyaudio")
            return False
        
        app_id = self.config.get('baidu_api.app_id', '')
        api_key = self.config.get('baidu_api.api_key', '')
        secret_key = self.config.get('baidu_api.secret_key', '')
        
        if not all([app_id, api_key, secret_key]):
            print("警告: 百度API密钥未配置，请在config.json中设置baidu_api")
            return False
        
        self.client = AipSpeech(app_id, api_key, secret_key)
        
        if PYTTsx3_AVAILABLE:
            try:
                self.tts_engine = pyttsx3.init()
                self.tts_engine.setProperty('rate', 150)
                self.tts_engine.setProperty('volume', 1.0)
            except Exception as e:
                print(f"TTS初始化失败: {e}")
        
        return True
    
    def _get_file_content(self, file_path: str) -> bytes:
        with open(file_path, 'rb') as fp:
            return fp.read()
    
    def recognize_audio_file(self, file_path: str) -> Tuple[bool, str]:
        if self.client is None:
            return False, "语音识别客户端未初始化"
        
        try:
            audio_content = self._get_file_content(file_path)
            result = self.client.asr(audio_content, 'wav', self._rate, {'dev_pid': 1537})
            
            if result['err_no'] == 0:
                text = ''.join(result['result'])
                return True, text
            else:
                return False, f"识别错误: {result.get('err_msg', '未知错误')}"
        
        except Exception as e:
            return False, f"识别异常: {str(e)}"
    
    def listen_and_recognize(self) -> Tuple[bool, str]:
        if not PYAUDIO_AVAILABLE:
            return False, "PyAudio不可用"
        
        p = None
        stream = None
        temp_file = 'temp_record.wav'
        
        try:
            p = pyaudio.PyAudio()
            stream = p.open(
                format=p.get_format_from_width(self._audio_format // 8),
                channels=self._channels,
                rate=self._rate,
                input=True,
                frames_per_buffer=self._chunk
            )
            
            frames = []
            for _ in range(0, int(self._rate / self._chunk * self._record_seconds)):
                data = stream.read(self._chunk, exception_on_overflow=False)
                frames.append(data)
            
            stream.stop_stream()
            stream.close()
            p.terminate()
            
            wf = wave.open(temp_file, 'wb')
            wf.setnchannels(self._channels)
            wf.setsampwidth(p.get_sample_size(pyaudio.paInt16))
            wf.setframerate(self._rate)
            wf.writeframes(b''.join(frames))
            wf.close()
            
            success, result = self.recognize_audio_file(temp_file)
            
            if os.path.exists(temp_file):
                os.remove(temp_file)
            
            return success, result
        
        except Exception as e:
            if stream:
                stream.stop_stream()
                stream.close()
            if p:
                p.terminate()
            if os.path.exists(temp_file):
                os.remove(temp_file)
            return False, f"录音失败: {str(e)}"
    
    def start_continuous_listen(self, on_result: Callable[[str], None],
                                  on_error: Optional[Callable[[str], None]] = None):
        if self._is_listening:
            return
        
        self._on_result_callback = on_result
        self._on_error_callback = on_error
        self._is_listening = True
        self._listen_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._listen_thread.start()
    
    def stop_continuous_listen(self):
        self._is_listening = False
        if self._listen_thread:
            self._listen_thread.join(timeout=2)
            self._listen_thread = None
    
    def _listen_loop(self):
        while self._is_listening:
            success, result = self.listen_and_recognize()
            
            if success and self._on_result_callback:
                self._on_result_callback(result)
            elif not success and self._on_error_callback:
                self._on_error_callback(result)
            
            time.sleep(0.1)
    
    def speak(self, text: str) -> bool:
        if self.tts_engine is None:
            print(f"语音输出: {text}")
            return False
        
        try:
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
            return True
        except Exception as e:
            print(f"语音合成失败: {e}")
            return False
    
    def is_listening(self) -> bool:
        return self._is_listening
    
    def release(self):
        self.stop_continuous_listen()
        if self.tts_engine:
            try:
                self.tts_engine.stop()
            except:
                pass
        self.client = None
        self.tts_engine = None
