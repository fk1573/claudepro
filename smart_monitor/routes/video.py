import threading
import time
import cv2
from flask import Blueprint, Response, jsonify, render_template
from config import Config
from routes.auth import login_required

video_bp = Blueprint('video', __name__)


class SharedState:
    def __init__(self):
        self.lock = threading.Lock()
        self.person_count = 0
        self.vehicle_count = 0
        self.speeds = {}
        self.current_alerts = []
        self.recent_alert_image = None
        self.fps = 0


shared = SharedState()


class TemporalConfirmer:
    def __init__(self, window_size, threshold, cooldown_frames=90):
        self.window_size = window_size
        self.threshold = threshold
        self.cooldown_frames = cooldown_frames
        self.buffer = []
        self.cooldown_counter = 0
        self.last_confirmed_confidence = 0.0

    def update(self, detected, confidence=0.0):
        if self.cooldown_counter > 0:
            self.cooldown_counter -= 1
            return False

        self.buffer.append({'detected': detected, 'confidence': confidence})
        if len(self.buffer) > self.window_size:
            self.buffer.pop(0)

        positive_count = sum(1 for item in self.buffer if item['detected'])

        if positive_count >= self.threshold:
            avg_conf = sum(
                item['confidence'] for item in self.buffer if item['detected']
            ) / max(positive_count, 1)
            self.cooldown_counter = self.cooldown_frames
            self.buffer.clear()
            self.last_confirmed_confidence = avg_conf
            return True
        return False


# 全局组件引用
detector = None
tracker = None
speed_estimator = None
video_stream = None
alert_manager = None
fight_confirmer = None
fall_confirmer = None


def init_video_components():
    global detector, tracker, speed_estimator, video_stream
    global alert_manager, fight_confirmer, fall_confirmer

    from models.detector import Detector
    from models.tracker import CentroidTracker
    from models.speed_estimator import SpeedEstimator
    from utils.video_stream import VideoStream
    from utils.alert_manager import AlertManager

    detector = Detector()
    tracker = CentroidTracker()
    speed_estimator = SpeedEstimator()
    video_stream = VideoStream()
    alert_manager = AlertManager()
    fight_confirmer = TemporalConfirmer(
        window_size=Config.FIGHT_WINDOW_SIZE,
        threshold=Config.FIGHT_CONFIRM_THRESHOLD
    )
    fall_confirmer = TemporalConfirmer(
        window_size=Config.FALL_WINDOW_SIZE,
        threshold=Config.FALL_CONFIRM_THRESHOLD
    )


def process_frame(frame):
    # 第1步: 通用检测 (人/车)
    general_detections = detector.detect_general(frame)

    # 第2步: 跟踪
    tracked_objects = tracker.update(general_detections)

    # 第3步: 速度估算
    speeds = speed_estimator.estimate_all(tracker)

    # 第4步: 统计计数
    counts = tracker.get_counts()

    # 第5步: 异常行为检测
    person_detections = [d for d in general_detections
                         if d['class_name'] == 'person']
    anomalies = detector.detect_anomaly(frame, person_detections)

    fight_detections = [a for a in anomalies if a['category'] == 'fight']
    fall_detections = [a for a in anomalies if a['category'] == 'fall']

    # 第6步: 时序确认
    fight_max_conf = max(
        [d['confidence'] for d in fight_detections], default=0
    )
    fall_max_conf = max(
        [d['confidence'] for d in fall_detections], default=0
    )

    fight_confirmed = fight_confirmer.update(
        detected=len(fight_detections) > 0,
        confidence=fight_max_conf
    )
    fall_confirmed = fall_confirmer.update(
        detected=len(fall_detections) > 0,
        confidence=fall_max_conf
    )

    # 第7步: 确认后触发截图报警
    current_alerts = []
    if fight_confirmed:
        alert_path = alert_manager.save_alert_snapshot(
            frame, 'fight', fight_detections, fight_max_conf
        )
        if alert_path:
            current_alerts.append({
                'type': 'fight', 'confidence': fight_max_conf
            })

    if fall_confirmed:
        alert_path = alert_manager.save_alert_snapshot(
            frame, 'fall', fall_detections, fall_max_conf
        )
        if alert_path:
            current_alerts.append({
                'type': 'fall', 'confidence': fall_max_conf
            })

    # 第8步: 绘制标注
    annotated = frame.copy()

    # 绘制跟踪目标
    for obj_id, obj_info in tracked_objects.items():
        x1, y1, x2, y2 = obj_info['bbox']
        class_name = obj_info['class_name']
        speed = speeds.get(obj_id, 0)

        color = (0, 255, 0) if class_name == 'person' else (255, 165, 0)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

        label = f"ID:{obj_id} {class_name}"
        if speed > 0.5:
            label += f" {speed:.1f}km/h"
        cv2.putText(annotated, label, (x1, y1 - 8),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    # 绘制异常检测
    for anomaly in anomalies:
        x1, y1, x2, y2 = anomaly['bbox']
        label = f"{anomaly['class_name']} {anomaly['confidence']:.2f}"
        cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 0, 255), 3)
        cv2.putText(annotated, label, (x1, y1 - 8),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

    # 绘制统计信息面板
    overlay = annotated.copy()
    cv2.rectangle(overlay, (10, 10), (280, 100), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.5, annotated, 0.5, 0, annotated)
    cv2.putText(annotated, f"Person: {counts['person']}", (20, 35),
                 cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    cv2.putText(annotated, f"Vehicle: {counts['vehicle']}", (20, 60),
                 cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 165, 0), 2)
    fps_val = video_stream.get_fps() if video_stream else 30
    cv2.putText(annotated, f"FPS: {fps_val:.0f}", (20, 85),
                 cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    # 第9步: 更新共享状态
    with shared.lock:
        shared.person_count = counts['person']
        shared.vehicle_count = counts['vehicle']
        shared.speeds = speeds
        shared.current_alerts = current_alerts

    return annotated


def generate_frames():
    while True:
        ret, frame = video_stream.get_frame()
        if not ret or frame is None:
            time.sleep(0.1)
            continue

        annotated_frame = process_frame(frame)

        ret, buffer = cv2.imencode(
            '.jpg', annotated_frame, [cv2.IMWRITE_JPEG_QUALITY, 80]
        )
        if not ret:
            continue

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n'
               + buffer.tobytes() + b'\r\n')


@video_bp.route('/')
@login_required
def index():
    return render_template('index.html')


@video_bp.route('/video_feed')
@login_required
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@video_bp.route('/stats')
@login_required
def stats():
    with shared.lock:
        data = {
            'person_count': shared.person_count,
            'vehicle_count': shared.vehicle_count,
            'speeds': {str(k): v for k, v in shared.speeds.items()},
            'alerts': shared.current_alerts,
        }
    return jsonify(data)
