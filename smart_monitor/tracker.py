"""
目标追踪与速度估算模块
基于 IoU（交并比）匹配相邻帧的检测框，为每个目标分配唯一 track_id
通过历史轨迹计算移动速度，使用滑动窗口平滑避免抖动
"""
import time
from collections import defaultdict, deque

import numpy as np

import config


def compute_iou(box1, box2):
    """
    计算两个边界框的 IoU（交并比）
    参数:
        box1, box2: (x1, y1, x2, y2) 格式的边界框
    返回:
        IoU 值 (0.0 ~ 1.0)
    """
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])

    inter_area = max(0, x2 - x1) * max(0, y2 - y1)
    if inter_area == 0:
        return 0.0

    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    union_area = area1 + area2 - inter_area

    return inter_area / union_area if union_area > 0 else 0.0


def box_center(bbox):
    """计算边界框中心点坐标"""
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) / 2, (y1 + y2) / 2)


class SimpleTracker:
    """
    简易目标追踪器
    - 基于 IoU 匹配相邻帧检测框
    - 为每个目标分配唯一 track_id
    - 记录历史轨迹用于速度估算
    - 超过指定帧数未匹配则删除追踪
    """

    def __init__(self, iou_threshold=0.3):
        self.next_id = 1                    # 下一个可用的 track_id
        self.iou_threshold = iou_threshold  # IoU 匹配阈值
        # 追踪状态：track_id -> {'bbox': ..., 'class_id': ..., 'lost_frames': ...}
        self.tracks = {}
        # 历史轨迹：track_id -> deque of (center_x, center_y, timestamp)
        self.history = defaultdict(lambda: deque(maxlen=config.SPEED_SMOOTH_WINDOW + 1))
        # 速度缓存：track_id -> deque of speed_m_s
        self.speed_buffer = defaultdict(lambda: deque(maxlen=config.SPEED_SMOOTH_WINDOW))

    def update(self, detections):
        """
        用当前帧检测结果更新追踪状态
        参数:
            detections: 检测列表，每项须含 'bbox' 和 'class_id' 字段
        返回:
            更新后的 detections（每项增加 'track_id' 字段）
        """
        current_time = time.time()

        if not detections:
            # 无检测结果，所有追踪目标丢失帧数 +1
            self._increment_lost()
            self._remove_stale()
            return detections

        if not self.tracks:
            # 首帧，直接为所有检测结果分配新 ID
            for det in detections:
                track_id = self._assign_new_id(det, current_time)
                det['track_id'] = track_id
            return detections

        # 构建 IoU 矩阵
        track_ids = list(self.tracks.keys())
        track_boxes = [self.tracks[tid]['bbox'] for tid in track_ids]
        det_boxes = [det['bbox'] for det in detections]

        iou_matrix = np.zeros((len(track_ids), len(det_boxes)))
        for i, tbox in enumerate(track_boxes):
            for j, dbox in enumerate(det_boxes):
                iou_matrix[i, j] = compute_iou(tbox, dbox)

        # 贪心匹配：优先匹配 IoU 最高的配对
        matched_tracks = set()
        matched_dets = set()

        while True:
            if iou_matrix.size == 0:
                break
            max_iou = iou_matrix.max()
            if max_iou < self.iou_threshold:
                break
            i, j = np.unravel_index(iou_matrix.argmax(), iou_matrix.shape)
            tid = track_ids[i]

            # 更新匹配的追踪目标
            detections[j]['track_id'] = tid
            self.tracks[tid]['bbox'] = detections[j]['bbox']
            self.tracks[tid]['class_id'] = detections[j]['class_id']
            self.tracks[tid]['lost_frames'] = 0

            # 记录历史轨迹点
            center = box_center(detections[j]['bbox'])
            self.history[tid].append((center[0], center[1], current_time))

            matched_tracks.add(i)
            matched_dets.add(j)

            # 将已匹配的行和列置零，避免重复匹配
            iou_matrix[i, :] = 0
            iou_matrix[:, j] = 0

        # 未匹配的追踪目标：丢失帧数 +1
        for i, tid in enumerate(track_ids):
            if i not in matched_tracks:
                self.tracks[tid]['lost_frames'] += 1

        # 未匹配的检测结果：创建新追踪
        for j, det in enumerate(detections):
            if j not in matched_dets:
                track_id = self._assign_new_id(det, current_time)
                det['track_id'] = track_id

        # 删除过期追踪
        self._remove_stale()

        return detections

    def get_speeds(self):
        """
        计算所有追踪目标的当前速度
        返回:
            dict {track_id: speed_kmh}
        """
        speeds = {}
        for tid, hist in self.history.items():
            if tid not in self.tracks:
                continue
            if len(hist) < 2:
                speeds[tid] = 0.0
                continue

            # 取最近两个轨迹点计算瞬时速度
            cx1, cy1, t1 = hist[-2]
            cx2, cy2, t2 = hist[-1]
            delta_time = t2 - t1

            if delta_time <= 0:
                speeds[tid] = 0.0
                continue

            pixel_distance = np.sqrt((cx2 - cx1) ** 2 + (cy2 - cy1) ** 2)
            speed_m_s = pixel_distance / config.PIXELS_PER_METER / delta_time
            self.speed_buffer[tid].append(speed_m_s)

            # 滑动窗口平均平滑
            avg_speed_m_s = sum(self.speed_buffer[tid]) / len(self.speed_buffer[tid])
            speed_kmh = avg_speed_m_s * 3.6  # m/s → km/h
            speeds[tid] = round(speed_kmh, 1)

        return speeds

    def _assign_new_id(self, det, current_time):
        """分配新的 track_id 并初始化追踪状态"""
        tid = self.next_id
        self.next_id += 1
        self.tracks[tid] = {
            'bbox': det['bbox'],
            'class_id': det['class_id'],
            'lost_frames': 0,
        }
        center = box_center(det['bbox'])
        self.history[tid].append((center[0], center[1], current_time))
        return tid

    def _increment_lost(self):
        """所有追踪目标丢失帧数 +1"""
        for tid in self.tracks:
            self.tracks[tid]['lost_frames'] += 1

    def _remove_stale(self):
        """删除丢失帧数超过阈值的追踪目标"""
        stale_ids = [
            tid for tid, info in self.tracks.items()
            if info['lost_frames'] > config.TRACK_MAX_LOST_FRAMES
        ]
        for tid in stale_ids:
            del self.tracks[tid]
            if tid in self.history:
                del self.history[tid]
            if tid in self.speed_buffer:
                del self.speed_buffer[tid]

    def reset(self):
        """重置追踪器状态"""
        self.tracks.clear()
        self.history.clear()
        self.speed_buffer.clear()
        self.next_id = 1
