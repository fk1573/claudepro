"""
Flask 主应用
提供 Web API 接口和页面路由，管理视频流处理线程
通过 MJPEG 推流实现实时视频画面展示
"""
import os
import time
import threading

import cv2
from flask import Flask, Response, jsonify, render_template, request, send_file

import config
from detector import Detector
from tracker import SimpleTracker
from alert_manager import AlertManager

app = Flask(__name__)

# ===================== 全局状态 =====================
detector = Detector()
tracker = SimpleTracker()
alert_manager = AlertManager()

# 视频处理状态
class AppState:
    def __init__(self):
        self.running = False          # 是否正在运行检测
        self.cap = None               # OpenCV 视频捕获对象
        self.current_frame = None     # 当前处理后的帧（带标注）
        self.frame_lock = threading.Lock()
        self.fps = 0.0                # 实时帧率
        self.counts = {}              # 最新的目标计数
        self.source = "0"             # 当前视频源
        self.thread = None            # 视频处理线程

state = AppState()

# 确保上传目录存在
os.makedirs(config.UPLOAD_DIR, exist_ok=True)


def video_processing_loop():
    """
    视频处理主循环（在独立线程中运行）
    读取视频帧 → 三模型推理 → 追踪与速度估算 → 绘制标注 → 报警处理
    """
    frame_count = 0
    fps_start_time = time.time()

    while state.running:
        if state.cap is None or not state.cap.isOpened():
            time.sleep(0.1)
            continue

        ret, frame = state.cap.read()
        if not ret:
            # 视频文件播放结束，循环播放
            if state.source != "0" and state.source.isdigit() is False:
                state.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            time.sleep(0.1)
            continue

        # 1. 主模型检测：人物和车辆
        detections, counts = detector.detect_main(frame)
        state.counts = counts

        # 2. 目标追踪
        detections = tracker.update(detections)

        # 3. 获取速度信息
        track_speeds = tracker.get_speeds()

        # 4. 暴力行为检测
        fight_detections = detector.detect_fight(frame)

        # 5. 跌倒行为检测
        fall_detections = detector.detect_fall(frame)

        # 6. 绘制所有检测结果
        annotated = frame.copy()
        annotated = detector.draw_main_detections(annotated, detections, track_speeds)
        annotated = detector.draw_fight_detections(annotated, fight_detections)
        annotated = detector.draw_fall_detections(annotated, fall_detections)

        # 7. 计算 FPS
        frame_count += 1
        elapsed = time.time() - fps_start_time
        if elapsed >= 1.0:
            state.fps = frame_count / elapsed
            frame_count = 0
            fps_start_time = time.time()

        # 8. 绘制顶部计数面板
        annotated = detector.draw_count_panel(annotated, counts, state.fps)

        # 9. 处理异常报警（使用带标注的画面截图）
        alert_manager.process_fight(annotated, fight_detections)
        alert_manager.process_fall(annotated, fall_detections)

        # 10. 更新当前帧
        with state.frame_lock:
            state.current_frame = annotated

    # 线程退出时释放资源
    if state.cap is not None:
        state.cap.release()
        state.cap = None


def generate_mjpeg():
    """MJPEG 视频流生成器"""
    while True:
        with state.frame_lock:
            frame = state.current_frame

        if frame is None:
            # 未开始检测时显示等待画面
            placeholder = _create_placeholder_frame()
            _, buffer = cv2.imencode('.jpg', placeholder)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            time.sleep(0.1)
            continue

        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        time.sleep(0.03)  # ~30fps


def _create_placeholder_frame():
    """创建等待画面占位符"""
    import numpy as np
    from detector import put_chinese_text, FONT_LARGE
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[:] = (40, 40, 40)
    frame = put_chinese_text(frame, "等待开始检测...", (200, 220),
                             font=FONT_LARGE, color=(150, 150, 150))
    return frame


def _open_video_source(source):
    """
    打开视频源
    参数:
        source: "0"/"1"等数字=摄像头, rtsp://开头=网络流, 其他=视频文件路径
    """
    if source.isdigit():
        return cv2.VideoCapture(int(source))
    else:
        return cv2.VideoCapture(source)


# ===================== 页面路由 =====================

@app.route('/')
def index():
    """返回主页"""
    return render_template('index.html')


@app.route('/video_feed')
def video_feed():
    """MJPEG 视频流接口"""
    return Response(generate_mjpeg(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


# ===================== API 接口 =====================

@app.route('/api/start', methods=['POST'])
def api_start():
    """开始检测"""
    if state.running:
        return jsonify({'status': 'error', 'message': '检测已在运行中'}), 400

    data = request.get_json(silent=True) or {}
    source = data.get('source', '0')
    confidence = float(data.get('confidence', config.DEFAULT_CONFIDENCE))

    # 设置置信度
    detector.set_confidence(confidence)

    # 打开视频源
    cap = _open_video_source(source)
    if not cap.isOpened():
        return jsonify({'status': 'error', 'message': f'无法打开视频源: {source}'}), 400

    state.cap = cap
    state.source = source
    state.running = True
    state.current_frame = None

    # 重置追踪器
    tracker.reset()

    # 启动视频处理线程
    state.thread = threading.Thread(target=video_processing_loop, daemon=True)
    state.thread.start()

    return jsonify({'status': 'ok', 'message': '检测已启动'})


@app.route('/api/stop', methods=['POST'])
def api_stop():
    """停止检测"""
    if not state.running:
        return jsonify({'status': 'error', 'message': '检测未在运行'}), 400

    state.running = False
    # 等待线程结束
    if state.thread and state.thread.is_alive():
        state.thread.join(timeout=3)

    state.current_frame = None
    state.fps = 0.0
    state.counts = {}

    return jsonify({'status': 'ok', 'message': '检测已停止'})


@app.route('/api/status', methods=['GET'])
def api_status():
    """获取系统状态"""
    person_count = state.counts.get(config.PERSON_CLASS_ID, 0)
    vehicle_count = sum(
        state.counts.get(cls_id, 0) for cls_id in config.VEHICLE_CLASSES
    )
    return jsonify({
        'running': state.running,
        'fps': round(state.fps, 1),
        'person_count': person_count,
        'vehicle_count': vehicle_count,
        'source': state.source,
    })


@app.route('/api/alerts', methods=['GET'])
def api_alerts():
    """获取异常事件列表"""
    alerts = alert_manager.get_alerts(limit=config.MAX_ALERTS)
    return jsonify({'alerts': alerts})


@app.route('/api/screenshots/<filename>')
def api_screenshot(filename):
    """获取截图文件"""
    filepath = alert_manager.get_screenshot_path(filename)
    if filepath is None:
        return jsonify({'status': 'error', 'message': '截图不存在'}), 404
    return send_file(filepath, mimetype='image/jpeg')


@app.route('/api/upload_video', methods=['POST'])
def api_upload_video():
    """上传视频文件"""
    if 'video' not in request.files:
        return jsonify({'status': 'error', 'message': '未找到视频文件'}), 400

    file = request.files['video']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': '文件名为空'}), 400

    # 保存上传的视频
    filename = file.filename
    filepath = os.path.join(config.UPLOAD_DIR, filename)
    file.save(filepath)

    return jsonify({
        'status': 'ok',
        'message': '视频上传成功',
        'path': filepath,
    })


if __name__ == '__main__':
    print("=" * 50)
    print("  智能监控系统 - 行人车辆检测与异常行为识别")
    print("  访问地址: http://localhost:5000")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
