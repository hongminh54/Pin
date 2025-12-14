import sys
import threading
import time
from pathlib import Path
from typing import Optional
import winsound

import psutil
from win10toast import ToastNotifier
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QProgressBar,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
from PyQt5.QtGui import QCloseEvent, QFont, QIcon
import logging

try:
    from config import (
        NOTIFICATION_THRESHOLD,
        CHECK_INTERVAL,
        NOTIFICATION_DURATION,
        NOTIFICATION_CHANGE_THRESHOLD,
        WINDOW_WIDTH,
        WINDOW_HEIGHT,
        WINDOW_TITLE,
        COLOR_BACKGROUND,
        COLOR_PANEL,
        COLOR_TEXT_PRIMARY,
        COLOR_TEXT_SECONDARY,
        COLOR_CRITICAL,
        COLOR_WARNING,
        COLOR_NORMAL,
        NOTIFICATION_TITLE,
        NOTIFICATION_MESSAGE,
        ENABLE_SOUND,
        SOUND_FILE,
        CREATOR_NAME,
        SHOW_CREDIT,
        COLOR_CREDIT_BG,
        COLOR_CREDIT_TEXT,
        COLOR_CREDIT_ACCENT,
        COLOR_CREDIT_BORDER,
    )
except ImportError:
    NOTIFICATION_THRESHOLD = 50
    CHECK_INTERVAL = 30
    NOTIFICATION_DURATION = 10
    NOTIFICATION_CHANGE_THRESHOLD = 5
    WINDOW_WIDTH = 520
    WINDOW_HEIGHT = 420
    WINDOW_TITLE = 'Trình theo dõi pin'
    COLOR_BACKGROUND = '#0f172a'
    COLOR_PANEL = '#18253a'
    COLOR_TEXT_PRIMARY = '#e2e8f0'
    COLOR_TEXT_SECONDARY = '#94a3b8'
    COLOR_CRITICAL = '#ef4444'
    COLOR_WARNING = '#f59e0b'
    COLOR_NORMAL = '#22c55e'
    NOTIFICATION_TITLE = 'Cảnh báo pin thấp'
    NOTIFICATION_MESSAGE = 'Pin còn {percent}%. Vui lòng cắm sạc ngay!'
    ENABLE_SOUND = True
    SOUND_FILE = 'Windows Notify.wav'
    CREATOR_NAME = 'Admin'
    SHOW_CREDIT = True
    COLOR_CREDIT_BG = '#0f172a'
    COLOR_CREDIT_TEXT = '#e2e8f0'
    COLOR_CREDIT_ACCENT = '#38bdf8'
    COLOR_CREDIT_BORDER = '#38bdf8'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BatterySignals(QObject):
    """Signal container for battery updates."""

    battery_changed = pyqtSignal(int, str, bool)


class BatteryMonitor(QMainWindow):
    """Main window for battery monitoring."""

    def __init__(self) -> None:
        super().__init__()
        self.signals = BatterySignals()
        self.signals.battery_changed.connect(self.on_battery_changed)

        self.toaster: ToastNotifier = ToastNotifier()
        self.last_notification_percent: int = 100
        self.notification_threshold: int = NOTIFICATION_THRESHOLD
        self.check_interval: int = CHECK_INTERVAL
        self.is_running: bool = True
        self.monitor_thread: Optional[threading.Thread] = None
        self.tray_icon: Optional[QSystemTrayIcon] = None
        self.full_charge_notified: bool = False
        self.notified_percentages: set = set()

        self._init_ui()
        self._start_battery_monitor()

    def _init_ui(self) -> None:
        """Initialize the main window UI."""

        self.setWindowTitle(WINDOW_TITLE)
        self.setGeometry(100, 100, WINDOW_WIDTH, WINDOW_HEIGHT)

        icon_path = self._get_icon_path()
        if icon_path and icon_path.exists():
            try:
                icon = QIcon(str(icon_path))
                if not icon.isNull():
                    self.setWindowIcon(icon)
                    logger.info('Icon cửa sổ đã được tải thành công')
                else:
                    logger.warning('Icon file không hợp lệ')
            except Exception as exc:
                logger.error('Lỗi khi tải icon: %s', exc)

        stylesheet = (
            f"background-color: {COLOR_BACKGROUND};"
            f"color: {COLOR_TEXT_PRIMARY};"
            "font-family: 'Segoe UI', Arial, sans-serif;"
        )
        self.setStyleSheet(stylesheet)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout()
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)

        title = QLabel('Trạng thái pin')
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.battery_label = QLabel('100%')
        battery_font = QFont()
        battery_font.setPointSize(24)
        battery_font.setBold(True)
        self.battery_label.setFont(battery_font)
        self.battery_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.battery_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.progress_bar.setAlignment(Qt.AlignCenter)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet(
            "QProgressBar {"
            f"background-color: {COLOR_PANEL};"
            "border-radius: 10px;"
            "padding: 4px;"
            "text-align: center;"
            "}"
            "QProgressBar::chunk {"
            "border-radius: 8px;"
            "margin: 2px;"
            "background-color: #38bdf8;"
            "}"
        )
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel('Trạng thái: đang sạc')
        status_font = QFont()
        status_font.setPointSize(12)
        self.status_label.setFont(status_font)
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        info_frame = QFrame()
        info_frame.setFrameShape(QFrame.StyledPanel)
        info_frame.setStyleSheet(
            f"background-color: {COLOR_PANEL};"
            "border-radius: 12px;"
            f"color: {COLOR_TEXT_PRIMARY};"
        )

        info_layout = QVBoxLayout()
        info_layout.setContentsMargins(18, 18, 18, 18)
        info_layout.setSpacing(10)

        self.time_label = QLabel('Cập nhật: --:--:--')
        self.time_label.setStyleSheet(
            f"color: {COLOR_TEXT_SECONDARY};"
        )
        info_layout.addWidget(self.time_label)

        self.source_label = QLabel('Nguồn điện: chưa xác định')
        self.source_label.setStyleSheet(
            f"color: {COLOR_TEXT_SECONDARY};"
        )
        info_layout.addWidget(self.source_label)

        self.health_label = QLabel('Trạng thái pin: chưa xác định')
        self.health_label.setStyleSheet(
            f"color: {COLOR_TEXT_SECONDARY};"
        )
        info_layout.addWidget(self.health_label)

        info_frame.setLayout(info_layout)
        layout.addWidget(info_frame)

        button_layout = QHBoxLayout()

        hide_btn = QPushButton('Ẩn cửa sổ')
        hide_btn.setStyleSheet(self._button_style(primary=False))
        hide_btn.clicked.connect(self.hide)
        button_layout.addWidget(hide_btn)

        exit_btn = QPushButton('Thoát')
        exit_btn.setStyleSheet(self._button_style(primary=True))
        exit_btn.clicked.connect(self.close_app)
        button_layout.addWidget(exit_btn)

        layout.addLayout(button_layout)
        layout.addStretch()

        if SHOW_CREDIT:
            credit_frame = QFrame()
            credit_frame.setFrameShape(QFrame.NoFrame)
            credit_frame.setStyleSheet(
                f"background-color: transparent;"
            )
            credit_layout = QVBoxLayout()
            credit_layout.setContentsMargins(16, 16, 16, 8)
            credit_layout.setSpacing(8)

            separator = QFrame()
            separator.setFrameShape(QFrame.HLine)
            separator.setStyleSheet(
                f"background-color: {COLOR_CREDIT_BORDER};"
                "border: none;"
                "height: 2px;"
                "margin: 0px;"
            )
            credit_layout.addWidget(separator)

            credit_label = QLabel(f'Được làm bởi: {CREATOR_NAME}')
            credit_font = QFont()
            credit_font.setPointSize(9)
            credit_font.setBold(True)
            credit_label.setFont(credit_font)
            credit_label.setStyleSheet(
                f"color: {COLOR_CREDIT_ACCENT};"
                "padding: 6px 0px;"
                f"background-color: rgba(56, 189, 248, 0.05);"
                "border-radius: 4px;"
            )
            credit_label.setAlignment(Qt.AlignCenter)
            credit_layout.addWidget(credit_label)

            credit_frame.setLayout(credit_layout)
            layout.addWidget(credit_frame)

        central_widget.setLayout(layout)

        self._setup_tray()

    def _get_icon_path(self) -> Optional[Path]:
        """Get the path to the application icon file."""

        possible_paths = [
            Path(__file__).parent / 'idea.ico',
            Path.cwd() / 'idea.ico',
            Path(__file__).parent.parent / 'idea.ico',
            Path(sys._MEIPASS) / 'idea.ico' if hasattr(sys, '_MEIPASS') else None,
        ]

        for path in possible_paths:
            if path and path.exists():
                logger.info('Tìm thấy icon tại: %s', path)
                return path

        logger.warning('Không tìm thấy file icon idea.ico')
        return None

    def _setup_tray(self) -> None:
        """Configure the system tray icon and context menu."""

        tray_icon = QSystemTrayIcon(self)
        icon_path = self._get_icon_path()
        
        if icon_path and icon_path.exists():
            try:
                icon = QIcon(str(icon_path))
                if not icon.isNull():
                    tray_icon.setIcon(icon)
                    logger.info('Icon khay hệ thống đã được tải thành công')
                else:
                    icon = self.style().standardIcon(QStyle.SP_ComputerIcon)
                    tray_icon.setIcon(icon)
            except Exception as exc:
                logger.error('Lỗi khi tải icon khay: %s', exc)
                icon = self.style().standardIcon(QStyle.SP_ComputerIcon)
                tray_icon.setIcon(icon)
        else:
            icon = self.style().standardIcon(QStyle.SP_ComputerIcon)
            tray_icon.setIcon(icon)

        tray_menu = QMenu(self)
        show_action = tray_menu.addAction('Hiển thị')
        show_action.triggered.connect(self.show_window)

        exit_action = tray_menu.addAction('Thoát')
        exit_action.triggered.connect(self.close_app)

        tray_icon.setContextMenu(tray_menu)
        tray_icon.setToolTip('Pin Monitor đang chạy')
        tray_icon.show()

        self.tray_icon = tray_icon

    def show_window(self) -> None:
        """Restore the main window from the tray."""

        self.showNormal()
        self.activateWindow()

    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        """Override close event to minimize to tray."""

        if self.tray_icon and self.tray_icon.isVisible():
            event.ignore()
            self.hide()
        else:
            event.accept()

    def _start_battery_monitor(self) -> None:
        """Start the background thread that checks battery status."""

        self.monitor_thread = threading.Thread(
            target=self._monitor_battery, daemon=True
        )
        self.monitor_thread.start()

    def _monitor_battery(self) -> None:
        """Background loop to poll battery information."""

        while self.is_running:
            try:
                battery = psutil.sensors_battery()
                if battery is None:
                    logger.warning('Không tìm thấy thông tin pin.')
                    time.sleep(self.check_interval)
                    continue

                percent = int(battery.percent)
                is_plugged = bool(battery.power_plugged)
                status = 'Đang sạc' if is_plugged else 'Đang dùng pin'

                self.signals.battery_changed.emit(
                    percent, status, is_plugged
                )
                self._maybe_notify(percent, is_plugged)
                self._maybe_notify_full_charge(percent, is_plugged)
            except Exception as exc:
                logger.error('Lỗi khi kiểm tra pin: %s', exc)

            time.sleep(self.check_interval)

    def _maybe_notify(self, percent: int, is_plugged: bool) -> None:
        """Send notification when battery drops below 60%."""

        if is_plugged:
            self.last_notification_percent = 100
            self.notified_percentages.clear()
            return

        if percent > 60:
            return

        if percent in self.notified_percentages:
            return

        self._show_notification(percent)
        self._play_sound()
        self.notified_percentages.add(percent)
        self.last_notification_percent = percent

    def _maybe_notify_full_charge(
        self, percent: int, is_plugged: bool
    ) -> None:
        """Send notification when battery is fully charged."""

        if not is_plugged:
            self.full_charge_notified = False
            return

        if percent >= 95 and not self.full_charge_notified:
            self._show_full_charge_notification()
            self.full_charge_notified = True

    def on_battery_changed(
        self, percent: int, status: str, is_plugged: bool
    ) -> None:
        """Update UI labels when battery state changes."""

        self.battery_label.setText(f'{percent}%')
        self.status_label.setText(f'Trạng thái: {status}')
        self.time_label.setText(f'Cập nhật: {time.strftime("%H:%M:%S")}')

        self.progress_bar.setValue(percent)
        self.progress_bar.setFormat(f'{percent}%')

        if percent <= 20:
            color = COLOR_CRITICAL
        elif percent <= 50:
            color = COLOR_WARNING
        else:
            color = COLOR_NORMAL

        self.battery_label.setStyleSheet(f'color: {color};')

        source_text = 'Nguồn điện: đang sạc' if is_plugged else 'Nguồn điện: pin'
        self.source_label.setText(source_text)

        health_text = self._describe_health(percent)
        self.health_label.setText(health_text)

        if self.tray_icon is not None:
            tooltip = (
                f'Pin: {percent}%\nTrạng thái: {status}\n'
                f'Cập nhật: {time.strftime("%H:%M:%S")}'
            )
            self.tray_icon.setToolTip(tooltip)

        if is_plugged:
            self.last_notification_percent = 100

    def _play_sound(self) -> None:
        """Play notification sound in a separate thread."""

        if not ENABLE_SOUND:
            return

        def play_audio() -> None:
            try:
                sound_path = self._get_sound_path()
                if sound_path and sound_path.exists():
                    winsound.PlaySound(
                        str(sound_path),
                        winsound.SND_FILENAME | winsound.SND_ASYNC
                    )
                    logger.info('Phát âm thanh thông báo: %s', sound_path)
                else:
                    logger.warning('Không tìm thấy file âm thanh')
            except Exception as exc:
                logger.error('Lỗi phát âm thanh: %s', exc)

        sound_thread = threading.Thread(target=play_audio, daemon=True)
        sound_thread.start()

    def _get_sound_path(self) -> Optional[Path]:
        """Get the path to the notification sound file."""

        possible_paths = [
            Path(__file__).parent / SOUND_FILE,
            Path.cwd() / SOUND_FILE,
            Path(__file__).parent.parent / SOUND_FILE,
            Path(sys._MEIPASS) / SOUND_FILE if hasattr(sys, '_MEIPASS') else None,
        ]

        for path in possible_paths:
            if path and path.exists():
                logger.info('Tìm thấy file âm thanh tại: %s', path)
                return path

        logger.warning('Không tìm thấy file âm thanh %s', SOUND_FILE)
        return None

    def _show_notification(self, percent: int) -> None:
        """Display a Windows toast notification."""

        try:
            message = NOTIFICATION_MESSAGE.format(percent=percent)
            self.toaster.show_toast(
                NOTIFICATION_TITLE,
                message,
                duration=NOTIFICATION_DURATION,
                threaded=True,
            )
            logger.info('Gửi thông báo pin: %s%%', percent)
        except Exception as exc:
            logger.error('Lỗi hiển thị thông báo: %s', exc)

    def _show_full_charge_notification(self) -> None:
        """Display notification when battery is fully charged."""

        try:
            title = 'Pin sạc đầy'
            message = 'Pin của bạn đã sạc đầy. Vui lòng rút sạc để bảo vệ pin.'
            self.toaster.show_toast(
                title,
                message,
                duration=NOTIFICATION_DURATION,
                threaded=True,
            )
            self._play_sound()
            logger.info('Thông báo pin sạc đầy')
        except Exception as exc:
            logger.error('Lỗi hiển thị thông báo sạc đầy: %s', exc)

    def _button_style(self, primary: bool) -> str:
        """Return shared stylesheet for buttons."""

        if primary:
            return (
                "QPushButton {"
                f"background-color: {COLOR_CRITICAL};"
                "color: white;"
                "padding: 8px 16px;"
                "border-radius: 8px;"
                "}"
                "QPushButton:hover {"
                "background-color: #dc2626;"
                "}"
            )

        return (
            "QPushButton {"
            f"background-color: {COLOR_PANEL};"
            f"color: {COLOR_TEXT_PRIMARY};"
            "padding: 8px 16px;"
            "border-radius: 8px;"
            "}"
            "QPushButton:hover {"
            "background-color: #1e293b;"
            "}"
        )

    def _describe_health(self, percent: int) -> str:
        """Describe battery health state based on percentage."""

        if percent >= 80:
            return 'Trạng thái pin: tốt'
        if percent >= 50:
            return 'Trạng thái pin: trung bình'
        if percent >= 20:
            return 'Trạng thái pin: thấp'
        return 'Trạng thái pin: rất thấp'

    def close_app(self) -> None:
        """Gracefully stop monitoring and close the app."""

        self.is_running = False
        if self.tray_icon is not None:
            self.tray_icon.hide()
        QApplication.quit()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = BatteryMonitor()
    window.show()
    sys.exit(app.exec_())
