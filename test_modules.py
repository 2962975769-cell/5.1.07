import sys
import io
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

sys.path.insert(0, str(Path(__file__).parent))

print("=" * 50)
print("模块导入测试")
print("=" * 50)

try:
    from config import Config
    print("OK: config 模块导入成功")
except ImportError as e:
    print(f"ERROR: config 模块导入失败: {e}")

try:
    from database import Database
    print("OK: database 模块导入成功")
except ImportError as e:
    print(f"ERROR: database 模块导入失败: {e}")

try:
    from behavior import BehaviorAnalyzer
    print("OK: behavior 模块导入成功")
except ImportError as e:
    print(f"ERROR: behavior 模块导入失败: {e}")

try:
    from speech import SpeechRecognizer, CommandHandler
    print("OK: speech 模块导入成功")
except ImportError as e:
    print(f"ERROR: speech 模块导入失败: {e}")

try:
    from vision import (
        Camera, 
        GestureRecognizer, 
        FaceRecognizer, 
        FallDetector, 
        MedicineVerifier
    )
    print("OK: vision 模块导入成功")
except ImportError as e:
    print(f"ERROR: vision 模块导入失败: {e}")

try:
    from ui import MainWindow
    print("OK: ui 模块导入成功")
except ImportError as e:
    print(f"ERROR: ui 模块导入失败: {e}")

print()
print("=" * 50)
print("核心功能测试")
print("=" * 50)

try:
    config = Config()
    user_name = config.get('user.name')
    print(f"OK: 配置加载成功 - 用户: {user_name}")
except Exception as e:
    print(f"ERROR: 配置加载失败: {e}")

try:
    db = Database()
    db.get_or_create_user('测试用户', 70, '儿子', '13800000000')
    print("OK: 数据库初始化成功")
except Exception as e:
    print(f"ERROR: 数据库初始化失败: {e}")

try:
    from speech.command_handler import CommandHandler
    handler = CommandHandler()
    commands = handler.get_supported_commands()
    print(f"OK: 语音指令处理器初始化成功 - 支持 {len(commands)} 种指令")
    for cmd, keywords in commands.items():
        print(f"    - {cmd}: {keywords}")
except Exception as e:
    print(f"ERROR: 语音指令处理器初始化失败: {e}")

try:
    from behavior.behavior_analyzer import BehaviorAnalyzer
    analyzer = BehaviorAnalyzer()
    analyzer.initialize()
    analyzer.record_activity('test_activity', details='测试活动')
    summary = analyzer.get_activity_summary()
    print(f"OK: 行为分析器初始化成功 - 今日活动数: {summary.get('today_activity_count', 0)}")
except Exception as e:
    print(f"ERROR: 行为分析器初始化失败: {e}")

print()
print("=" * 50)
print("测试完成!")
print("=" * 50)
