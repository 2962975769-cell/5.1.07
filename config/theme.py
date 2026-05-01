from dataclasses import dataclass
from typing import Tuple, Dict


@dataclass(frozen=True)
class ColorScheme:
    PRIMARY: str = '#2E7D32'
    SECONDARY: str = '#1976D2'
    DANGER: str = '#C62828'
    WARNING: str = '#EF6C00'
    SUCCESS: str = '#2E7D32'
    INFO: str = '#1976D2'
    
    BACKGROUND: str = '#F0F4F8'
    CARD: str = '#FFFFFF'
    TEXT_PRIMARY: str = '#212121'
    TEXT_SECONDARY: str = '#666666'
    WHITE: str = '#FFFFFF'
    BLACK: str = '#000000'
    
    FOOTER_BG: str = '#E0E0E0'
    
    STATUS_COLORS: Dict[str, str] = None
    
    def __post_init__(self):
        object.__setattr__(self, 'STATUS_COLORS', {
            'success': self.SUCCESS,
            'warning': self.WARNING,
            'danger': self.DANGER,
            'info': self.INFO
        })


@dataclass(frozen=True)
class FontScheme:
    FAMILY: str = 'SimHei'
    
    HUGE: Tuple[str, int, str] = ('SimHei', 24, 'bold')
    LARGE: Tuple[str, int, str] = ('SimHei', 18, 'bold')
    MEDIUM: Tuple[str, int] = ('SimHei', 14)
    SMALL: Tuple[str, int] = ('SimHei', 12)
    
    @property
    def huge_font(self) -> Tuple[str, int, str]:
        return self.HUGE
    
    @property
    def large_font(self) -> Tuple[str, int, str]:
        return self.LARGE
    
    @property
    def medium_font(self) -> Tuple[str, int]:
        return self.MEDIUM
    
    @property
    def small_font(self) -> Tuple[str, int]:
        return self.SMALL


@dataclass(frozen=True)
class WindowConfig:
    TITLE: str = '智伴银龄 - 智能陪伴系统'
    WIDTH: int = 1000
    HEIGHT: int = 700
    MIN_WIDTH: int = 900
    MIN_HEIGHT: int = 600
    
    HEADER_HEIGHT: int = 80
    FOOTER_HEIGHT: int = 50


@dataclass(frozen=True)
class VideoConfig:
    DEFAULT_WIDTH: int = 60
    DEFAULT_HEIGHT: int = 20
    MAX_ALERTS: int = 10
    TEXT_WRAP_LENGTH: int = 250


@dataclass(frozen=True)
class ButtonConfig:
    EMERGENCY_WIDTH: int = 12
    EMERGENCY_HEIGHT: int = 2
    OK_WIDTH: int = 12
    OK_HEIGHT: int = 2


@dataclass(frozen=True)
class TimeConfig:
    TIME_UPDATE_INTERVAL_MS: int = 1000
    INACTIVITY_CHECK_INTERVAL_MS: int = 60000
    GESTURE_COOLDOWN_SECONDS: int = 5
    MEDICINE_REMINDER_CHECK_INTERVAL_SECONDS: int = 30


class Theme:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        self._colors = ColorScheme()
        self._fonts = FontScheme()
        self._window = WindowConfig()
        self._video = VideoConfig()
        self._buttons = ButtonConfig()
        self._time = TimeConfig()
    
    @property
    def colors(self) -> ColorScheme:
        return self._colors
    
    @property
    def fonts(self) -> FontScheme:
        return self._fonts
    
    @property
    def window(self) -> WindowConfig:
        return self._window
    
    @property
    def video(self) -> VideoConfig:
        return self._video
    
    @property
    def buttons(self) -> ButtonConfig:
        return self._buttons
    
    @property
    def time(self) -> TimeConfig:
        return self._time
    
    def get_status_color(self, status_type: str) -> str:
        return self._colors.STATUS_COLORS.get(status_type, self._colors.INFO)
    
    def apply_theme(self, widget, widget_type: str = None):
        pass


theme = Theme()
