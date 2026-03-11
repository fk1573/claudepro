import time
from collections import OrderedDict
import numpy as np
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from config import Config


class CentroidTracker:
    def __init__(self, max_disappeared=Config.MAX_DISAPPEARED_FRAMES,
                 max_distance=Config.MAX_MATCH_DISTANCE):
        self.next_id = 0
        self.objects = OrderedDict()
        self.bboxes = OrderedDict()
        self.class_names = OrderedDict()
        self.disappeared = OrderedDict()
        self.position_history = OrderedDict()
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance

    def _register(self, centroid, bbox, class_name):
        self.objects[self.next_id] = centroid
        self.bboxes[self.next_id] = bbox
        self.class_names[self.next_id] = class_name
        self.disappeared[self.next_id] = 0
        self.position_history[self.next_id] = [
            (centroid[0], centroid[1], time.time())
        ]
        self.next_id += 1

    def _deregister(self, object_id):
        del self.objects[object_id]
        del self.bboxes[object_id]
        del self.class_names[object_id]
        del self.disappeared[object_id]
        del self.position_history[object_id]

    def update(self, detections):
        if not detections:
            for object_id in list(self.disappeared.keys()):
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self._deregister(object_id)
            return self._build_result()

        input_centroids = []
        input_bboxes = []
        input_classes = []
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2
            input_centroids.append((cx, cy))
            input_bboxes.append(det['bbox'])
            input_classes.append(det['class_name'])

        if len(self.objects) == 0:
            for i in range(len(input_centroids)):
                self._register(input_centroids[i], input_bboxes[i],
                               input_classes[i])
            return self._build_result()

        object_ids = list(self.objects.keys())
        object_centroids = list(self.objects.values())
        D = cdist(np.array(object_centroids), np.array(input_centroids))

        rows, cols = linear_sum_assignment(D)

        used_rows = set()
        used_cols = set()

        for row, col in zip(rows, cols):
            if D[row][col] > self.max_distance:
                continue
            object_id = object_ids[row]
            self.objects[object_id] = input_centroids[col]
            self.bboxes[object_id] = input_bboxes[col]
            self.class_names[object_id] = input_classes[col]
            self.disappeared[object_id] = 0
            self.position_history[object_id].append(
                (input_centroids[col][0], input_centroids[col][1], time.time())
            )
            max_history = Config.SPEED_HISTORY_FRAMES * 3
            if len(self.position_history[object_id]) > max_history:
                self.position_history[object_id] = \
                    self.position_history[object_id][-max_history:]
            used_rows.add(row)
            used_cols.add(col)

        unused_rows = set(range(len(object_ids))) - used_rows
        unused_cols = set(range(len(input_centroids))) - used_cols

        for row in unused_rows:
            object_id = object_ids[row]
            self.disappeared[object_id] += 1
            if self.disappeared[object_id] > self.max_disappeared:
                self._deregister(object_id)

        for col in unused_cols:
            self._register(input_centroids[col], input_bboxes[col],
                           input_classes[col])

        return self._build_result()

    def _build_result(self):
        result = OrderedDict()
        for obj_id in self.objects:
            result[obj_id] = {
                'centroid': self.objects[obj_id],
                'bbox': self.bboxes[obj_id],
                'class_name': self.class_names[obj_id]
            }
        return result

    def get_position_history(self, object_id):
        return self.position_history.get(object_id, [])

    def get_counts(self):
        person_count = sum(
            1 for v in self.class_names.values() if v == 'person'
        )
        vehicle_count = sum(
            1 for v in self.class_names.values() if v == 'vehicle'
        )
        return {'person': person_count, 'vehicle': vehicle_count}
