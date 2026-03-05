"""
核心检测引擎
封装 YOLOv8 主检测模型、暴力行为识别模型、跌倒行为识别模型的加载与推理逻辑
使用 PIL 绘制中文文字，解决 OpenCV putText 不支持中文的问题
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config


def _load_font(size=20):
    """加载中文字体，按优先级依次尝试"""
    for path in config.FONT_PATHS:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # 回退到默认字体
    return ImageFont.load_default()


# 预加载不同大小的字体
FONT_SMALL = _load_font(16)
FONT_MEDIUM = _load_font(20)
FONT_LARGE = _load_font(24)


def _cv2_to_pil(cv_img):
    """OpenCV BGR 图像转 PIL RGB 图像"""
    return Image.fromarray(cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB))


def _pil_to_cv2(pil_img):
    """PIL RGB 图像转 OpenCV BGR 图像"""
    return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)


def put_chinese_text(cv_img, text, position, font=None, color=(255, 255, 255)):
    """
    在 OpenCV 图像上绘制中文文字
    参数:
        cv_img: OpenCV BGR 图像
        text: 要绘制的文字
        position: (x, y) 文字左上角坐标
        font: PIL 字体对象
        color: RGB 颜色元组
    返回:
        绘制文字后的 OpenCV BGR 图像
    """
    if font is None:
        font = FONT_MEDIUM
    pil_img = _cv2_to_pil(cv_img)
    draw = ImageDraw.Draw(pil_img)
    draw.text(position, text, font=font, fill=color)
    return _pil_to_cv2(pil_img)


class Detector:
    """
    检测引擎：管理三个 YOLOv8 模型的加载和推理
    - 主模型：人/车辆检测与计数
    - 暴力模型：打架行为识别
    - 跌倒模型：跌倒行为识别
    """

    def __init__(self):
        self.main_model = None
        self.fight_model = None
        self.fall_model = None
        self.confidence = config.DEFAULT_CONFIDENCE
        self._load_models()

    def _load_models(self):
        """加载所有模型，文件不存在时优雅降级"""
        try:
            from ultralytics import YOLO
        except ImportError:
            print("[错误] 未安装 ultralytics 库，请执行: pip install ultralytics")
            return

        # 加载主检测模型
        if os.path.exists(config.MAIN_MODEL_PATH):
            try:
                self.main_model = YOLO(config.MAIN_MODEL_PATH)
                print(f"[信息] 主检测模型加载成功: {config.MAIN_MODEL_PATH}")
            except Exception as e:
                print(f"[警告] 主检测模型加载失败: {e}")
        else:
            print(f"[警告] 主检测模型文件不存在: {config.MAIN_MODEL_PATH}，跳过人车检测功能")

        # 加载暴力行为识别模型
        if os.path.exists(config.FIGHT_MODEL_PATH):
            try:
                self.fight_model = YOLO(config.FIGHT_MODEL_PATH)
                print(f"[信息] 暴力行为模型加载成功: {config.FIGHT_MODEL_PATH}")
            except Exception as e:
                print(f"[警告] 暴力行为模型加载失败: {e}")
        else:
            print(f"[警告] 暴力行为模型文件不存在: {config.FIGHT_MODEL_PATH}，跳过暴力检测功能")

        # 加载跌倒行为识别模型
        if os.path.exists(config.FALL_MODEL_PATH):
            try:
                self.fall_model = YOLO(config.FALL_MODEL_PATH)
                print(f"[信息] 跌倒行为模型加载成功: {config.FALL_MODEL_PATH}")
            except Exception as e:
                print(f"[警告] 跌倒行为模型加载失败: {e}")
        else:
            print(f"[警告] 跌倒行为模型文件不存在: {config.FALL_MODEL_PATH}，跳过跌倒检测功能")

    def set_confidence(self, confidence):
        """设置检测置信度阈值"""
        self.confidence = max(0.1, min(1.0, confidence))

    def detect_main(self, frame):
        """
        使用主模型检测人物和车辆
        返回:
            detections: 列表，每项为 dict {
                'bbox': (x1, y1, x2, y2),
                'class_id': int,
                'class_name': str,
                'confidence': float
            }
            counts: dict，各类别数量统计
        """
        detections = []
        counts = {cls_id: 0 for cls_id in config.DETECT_CLASSES}

        if self.main_model is None:
            return detections, counts

        results = self.main_model(frame, conf=self.confidence, verbose=False)

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                cls_id = int(box.cls[0])
                if cls_id not in config.DETECT_CLASSES:
                    continue
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                class_name = config.CLASS_NAMES_CN.get(cls_id, f"类别{cls_id}")
                detections.append({
                    'bbox': (x1, y1, x2, y2),
                    'class_id': cls_id,
                    'class_name': class_name,
                    'confidence': conf,
                })
                counts[cls_id] = counts.get(cls_id, 0) + 1

        return detections, counts

    def detect_fight(self, frame):
        """
        使用暴力行为模型检测打架
        返回:
            fight_detections: 列表，每项为 dict {
                'bbox': (x1, y1, x2, y2),
                'confidence': float,
                'label': str
            }
        """
        fight_detections = []
        if self.fight_model is None:
            return fight_detections

        results = self.fight_model(frame, conf=self.confidence, verbose=False)

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                fight_detections.append({
                    'bbox': (x1, y1, x2, y2),
                    'confidence': conf,
                    'label': '暴力行为',
                })

        return fight_detections

    def detect_fall(self, frame):
        """
        使用跌倒行为模型检测跌倒
        返回:
            fall_detections: 列表，每项为 dict {
                'bbox': (x1, y1, x2, y2),
                'confidence': float,
                'label': str
            }
        """
        fall_detections = []
        if self.fall_model is None:
            return fall_detections

        results = self.fall_model(frame, conf=self.confidence, verbose=False)

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                fall_detections.append({
                    'bbox': (x1, y1, x2, y2),
                    'confidence': conf,
                    'label': '跌倒检测',
                })

        return fall_detections

    def draw_main_detections(self, frame, detections, track_speeds=None):
        """
        在画面上绘制人车检测框和标注信息
        参数:
            frame: OpenCV BGR 图像
            detections: detect_main 返回的检测列表
            track_speeds: dict {track_id: speed_kmh}，来自 tracker 模块
        返回:
            绘制后的图像
        """
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            cls_id = det['class_id']
            class_name = det['class_name']
            conf = det['confidence']
            track_id = det.get('track_id')
            speed_kmh = None

            # 确定框颜色
            color = (0, 255, 0)  # 默认绿色
            if track_id is not None and track_speeds and track_id in track_speeds:
                speed_kmh = track_speeds[track_id]
                # 判断是否超速
                warn_threshold = (config.PERSON_SPEED_WARN
                                  if cls_id == config.PERSON_CLASS_ID
                                  else config.VEHICLE_SPEED_WARN)
                if speed_kmh > warn_threshold:
                    color = (0, 255, 255)  # 黄色告警

            # 绘制检测框
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

            # 构建标注文字
            label = f"{class_name} {conf:.2f}"
            if track_id is not None:
                label = f"[{track_id}] {label}"
            if speed_kmh is not None:
                label += f" 速度:{speed_kmh:.1f}km/h"

            # 绘制标签背景
            bbox = FONT_SMALL.getbbox(label)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            cv2.rectangle(frame, (x1, y1 - text_h - 8), (x1 + text_w + 8, y1), color, -1)

            # 使用 PIL 绘制中文文字
            frame = put_chinese_text(frame, label, (x1 + 4, y1 - text_h - 6),
                                     font=FONT_SMALL, color=(0, 0, 0))

        return frame

    def draw_fight_detections(self, frame, fight_detections):
        """绘制暴力行为检测框（红色粗框）"""
        for det in fight_detections:
            x1, y1, x2, y2 = det['bbox']
            conf = det['confidence']
            # 红色粗框，厚度3px
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 3)

            label = f"\u26a0 暴力行为 {conf:.2f}"
            bbox = FONT_MEDIUM.getbbox(label)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            cv2.rectangle(frame, (x1, y1 - text_h - 10), (x1 + text_w + 10, y1), (0, 0, 255), -1)
            frame = put_chinese_text(frame, label, (x1 + 5, y1 - text_h - 8),
                                     font=FONT_MEDIUM, color=(255, 255, 255))

        return frame

    def draw_fall_detections(self, frame, fall_detections):
        """绘制跌倒行为检测框（橙色粗框）"""
        for det in fall_detections:
            x1, y1, x2, y2 = det['bbox']
            conf = det['confidence']
            # 橙色粗框，厚度3px
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 165, 255), 3)

            label = f"\u26a0 跌倒检测 {conf:.2f}"
            bbox = FONT_MEDIUM.getbbox(label)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            cv2.rectangle(frame, (x1, y1 - text_h - 10), (x1 + text_w + 10, y1), (0, 165, 255), -1)
            frame = put_chinese_text(frame, label, (x1 + 5, y1 - text_h - 8),
                                     font=FONT_MEDIUM, color=(255, 255, 255))

        return frame

    def draw_count_panel(self, frame, counts, fps=0.0):
        """
        在画面顶部绘制半透明计数面板
        显示各类目标数量和帧率
        """
        h, w = frame.shape[:2]
        panel_height = 40

        # 绘制半透明背景
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, panel_height), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

        # 构建计数文字
        person_count = counts.get(config.PERSON_CLASS_ID, 0)
        vehicle_count = sum(
            counts.get(cls_id, 0) for cls_id in config.VEHICLE_CLASSES
        )
        info_text = (f"行人: {person_count}  |  车辆: {vehicle_count}  |  "
                     f"FPS: {fps:.1f}")

        frame = put_chinese_text(frame, info_text, (10, 8),
                                 font=FONT_MEDIUM, color=(255, 255, 255))

        return frame
