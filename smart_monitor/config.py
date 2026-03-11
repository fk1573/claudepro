import os


class Config:
    # ----- Flask -----
    SECRET_KEY = 'smart-monitor-secret-key-change-in-production'

    # ----- 数据库 -----
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATABASE_PATH = os.path.join(BASE_DIR, 'database.db')

    # ----- 模型路径 -----
    WEIGHTS_DIR = os.path.join(BASE_DIR, 'weights')
    GENERAL_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'yolov8n.pt')
    FIGHT_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'best_fight.pt')
    FALL_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'best_fall.pt')

    # ----- 检测参数 -----
    GENERAL_CONF_THRESHOLD = 0.5
    FIGHT_CONF_THRESHOLD = 0.55
    FALL_CONF_THRESHOLD = 0.55
    IOU_THRESHOLD = 0.45

    # 通用模型中需要关注的 COCO 类别 ID
    # 0=person, 2=car, 3=motorcycle, 5=bus, 7=truck
    PERSON_CLASS_IDS = [0]
    VEHICLE_CLASS_IDS = [2, 3, 5, 7]
    TARGET_CLASS_IDS = PERSON_CLASS_IDS + VEHICLE_CLASS_IDS

    # ----- 跟踪器参数 -----
    MAX_DISAPPEARED_FRAMES = 30
    MAX_MATCH_DISTANCE = 80

    # ----- 速度估算参数 -----
    PIXELS_PER_METER = 50.0
    SPEED_HISTORY_FRAMES = 10

    # ----- 异常行为时序确认参数 (核心防误报机制) -----
    FIGHT_WINDOW_SIZE = 15
    FIGHT_CONFIRM_THRESHOLD = 8
    FALL_WINDOW_SIZE = 12
    FALL_CONFIRM_THRESHOLD = 6
    ALERT_COOLDOWN_SECONDS = 15

    # ----- 跌倒辅助判定 -----
    FALL_ASPECT_RATIO_THRESHOLD = 1.2
    FALL_Y_DROP_THRESHOLD = 40

    # ----- 视频源 -----
    # 0 = 本地摄像头, 或填写视频文件路径, 或 RTSP 地址
    VIDEO_SOURCE = 0

    # ----- 截图保存 -----
    ALERT_IMAGE_DIR = os.path.join(BASE_DIR, 'static', 'alerts')

    # ----- 异常检测跳帧 (性能优化) -----
    ANOMALY_DETECT_INTERVAL = 2
