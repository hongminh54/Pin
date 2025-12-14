"""Cấu hình cho ứng dụng Pin Monitor."""

# Ngưỡng cảnh báo pin (%)
NOTIFICATION_THRESHOLD = 50

# Khoảng thời gian kiểm tra pin (giây)
CHECK_INTERVAL = 30

# Thời gian hiển thị thông báo (giây)
NOTIFICATION_DURATION = 10

# Mức thay đổi % pin để gửi lại thông báo
NOTIFICATION_CHANGE_THRESHOLD = 5

# Cấu hình giao diện
WINDOW_WIDTH = 500
WINDOW_HEIGHT = 480
WINDOW_TITLE = 'Trình theo dõi pin'

# Bảng màu giao diện (mã HEX)
COLOR_BACKGROUND = '#0f172a'
COLOR_PANEL = '#18253a'
COLOR_TEXT_PRIMARY = '#e2e8f0'
COLOR_TEXT_SECONDARY = '#94a3b8'
COLOR_CRITICAL = '#ef4444'
COLOR_WARNING = '#f59e0b'
COLOR_NORMAL = '#22c55e'

# Cấu hình thông báo
NOTIFICATION_TITLE = 'Cảnh báo pin thấp'
NOTIFICATION_MESSAGE = 'Pin còn {percent}%. Vui lòng cắm sạc ngay!'

# Cấu hình âm thanh
ENABLE_SOUND = True
SOUND_FILE = 'Windows Notify.wav'

# Cấu hình credit
CREATOR_NAME = 'Nguyễn Hồng Minh 12a3'
SHOW_CREDIT = True
COLOR_CREDIT_BG = '#0f172a'
COLOR_CREDIT_TEXT = '#e2e8f0'
COLOR_CREDIT_ACCENT = '#38bdf8'
COLOR_CREDIT_BORDER = '#38bdf8'
