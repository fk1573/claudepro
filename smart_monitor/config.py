"""
全局配置文件
包含模型路径、检测参数、截图设置等所有可配置项
"""
import os

# 项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 模型路径配置
MAIN_MODEL_PATH = os.path.join(BASE_DIR, "models", "yolov8n.pt")
FIGHT_MODEL_PATH = os.path.join(BASE_DIR, "models", "beat_fight.pt")
FALL_MODEL_PATH = os.path.join(BASE_DIR, "models", "best_fall.pt")

# 检测参数
DEFAULT_CONFIDENCE = 0.5

# 目标类别 ID（COCO 数据集）
PERSON_CLASS_ID = 0
BICYCLE_CLASS_ID = 1
CAR_CLASS_ID = 2
MOTORCYCLE_CLASS_ID = 3
BUS_CLASS_ID = 5
TRUCK_CLASS_ID = 7

# 需要检测的类别
DETECT_CLASSES = [
    PERSON_CLASS_ID, BICYCLE_CLASS_ID, CAR_CLASS_ID,
    MOTORCYCLE_CLASS_ID, BUS_CLASS_ID, TRUCK_CLASS_ID,
]

# 类别中文名称映射
CLASS_NAMES_CN = {
    PERSON_CLASS_ID: "行人",
    BICYCLE_CLASS_ID: "自行车",
    CAR_CLASS_ID: "小汽车",
    MOTORCYCLE_CLASS_ID: "摩托车",
    BUS_CLASS_ID: "公交车",
    TRUCK_CLASS_ID: "卡车",
}

# 车辆类别集合（用于速度告警阈值判断）
VEHICLE_CLASSES = {CAR_CLASS_ID, BUS_CLASS_ID, TRUCK_CLASS_ID, MOTORCYCLE_CLASS_ID, BICYCLE_CLASS_ID}

# 速度估算参数
PIXELS_PER_METER = 50          # 像素与实际距离的换算比例
SPEED_SMOOTH_WINDOW = 10       # 速度平滑滑动窗口大小（帧数）
PERSON_SPEED_WARN = 15         # 行人速度告警阈值（km/h）
VEHICLE_SPEED_WARN = 120       # 车辆速度告警阈值（km/h）
TRACK_MAX_LOST_FRAMES = 30     # 目标丢失超过此帧数则删除追踪

# 截图与报警配置
SCREENSHOT_DIR = os.path.join(BASE_DIR, "screenshots")
SCREENSHOT_COOLDOWN = 5        # 同类事件截图冷却时间（秒）
MAX_ALERTS = 50                # 最大保留异常事件数量

# 中文字体路径（按优先级尝试）
FONT_PATHS = [
    os.path.join(BASE_DIR, "simhei.ttf"),
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]

# 视频上传目录
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
