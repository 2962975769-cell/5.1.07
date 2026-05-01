import sys
import traceback
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core import AppController

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    app = None
    
    try:
        logger.info("=" * 50)
        logger.info("智伴银龄 - 智能陪伴系统")
        logger.info("=" * 50)
        
        app = AppController()
        app.initialize()
        app.start()
        
    except KeyboardInterrupt:
        logger.info("\n检测到用户中断，正在关闭应用...")
    except Exception as e:
        logger.error(f"应用发生严重错误: {e}")
        logger.error(traceback.format_exc())
    finally:
        if app:
            app.stop()
        logger.info("应用已完全退出")


if __name__ == '__main__':
    main()
