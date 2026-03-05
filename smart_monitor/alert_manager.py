"""
异常行为报警管理模块
负责检测到暴力/跌倒行为时自动截图保存、维护异常事件日志
支持截图冷却机制，避免短时间内重复截图
"""
import os
import time
from datetime import datetime
from threading import Lock

import cv2

import config


class AlertManager:
    """
    报警管理器
    - 检测到异常行为时自动截图
    - 维护异常事件列表（最近 MAX_ALERTS 条）
    - 截图冷却机制防止重复截图
    - 线程安全
    """

    def __init__(self):
        self.alerts = []            # 异常事件列表
        self.lock = Lock()          # 线程锁
        # 各事件类型的最后截图时间
        self._last_screenshot_time = {}

        # 确保截图目录存在
        os.makedirs(config.SCREENSHOT_DIR, exist_ok=True)

    def process_fight(self, frame, fight_detections):
        """
        处理暴力行为检测结果
        如果有检测结果且冷却时间已过，则截图并记录事件
        """
        if not fight_detections:
            return

        now = time.time()
        last_time = self._last_screenshot_time.get('fight', 0)
        if now - last_time < config.SCREENSHOT_COOLDOWN:
            return

        # 取置信度最高的检测结果
        best = max(fight_detections, key=lambda d: d['confidence'])
        self._save_alert(frame, 'fight', '暴力行为', best['confidence'])

    def process_fall(self, frame, fall_detections):
        """
        处理跌倒行为检测结果
        如果有检测结果且冷却时间已过，则截图并记录事件
        """
        if not fall_detections:
            return

        now = time.time()
        last_time = self._last_screenshot_time.get('fall', 0)
        if now - last_time < config.SCREENSHOT_COOLDOWN:
            return

        best = max(fall_detections, key=lambda d: d['confidence'])
        self._save_alert(frame, 'fall', '跌倒检测', best['confidence'])

    def _save_alert(self, frame, event_type, event_label, confidence):
        """
        保存异常事件截图和日志记录
        参数:
            frame: 带有检测标注的画面（已绘制检测框）
            event_type: 事件类型标识（'fight' / 'fall'）
            event_label: 事件中文名称
            confidence: 检测置信度
        """
        now = time.time()
        dt = datetime.now()
        timestamp_str = dt.strftime("%Y%m%d_%H%M%S")
        filename = f"{event_type}_{timestamp_str}.jpg"
        filepath = os.path.join(config.SCREENSHOT_DIR, filename)

        # 保存截图
        try:
            cv2.imwrite(filepath, frame)
        except Exception as e:
            print(f"[错误] 截图保存失败: {e}")
            return

        # 更新冷却时间
        self._last_screenshot_time[event_type] = now

        # 记录事件
        alert_record = {
            'time': dt.strftime("%Y-%m-%d %H:%M:%S"),
            'type': event_type,
            'label': event_label,
            'confidence': round(confidence, 2),
            'screenshot': filename,
        }

        with self.lock:
            self.alerts.append(alert_record)
            # 超过最大记录数时移除最早的
            if len(self.alerts) > config.MAX_ALERTS:
                self.alerts = self.alerts[-config.MAX_ALERTS:]

        print(f"[报警] {event_label} (置信度: {confidence:.2f}) - 截图: {filename}")

    def get_alerts(self, limit=None):
        """
        获取异常事件列表（按时间倒序）
        参数:
            limit: 返回条数限制，默认返回全部
        返回:
            异常事件列表
        """
        with self.lock:
            alerts = list(reversed(self.alerts))
            if limit:
                alerts = alerts[:limit]
            return alerts

    def get_screenshot_path(self, filename):
        """
        获取截图文件完整路径
        返回路径或 None（文件不存在时）
        """
        filepath = os.path.join(config.SCREENSHOT_DIR, filename)
        if os.path.exists(filepath):
            return filepath
        return None
