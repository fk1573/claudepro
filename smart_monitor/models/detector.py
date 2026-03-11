from ultralytics import YOLO
from config import Config


class Detector:
    def __init__(self):
        self.general_model = YOLO(Config.GENERAL_MODEL_PATH)
        self.fight_model = YOLO(Config.FIGHT_MODEL_PATH)
        self.fall_model = YOLO(Config.FALL_MODEL_PATH)

        self.fight_model_task = self.fight_model.task
        self.fall_model_task = self.fall_model.task

        print(f"暴力模型类型: {self.fight_model_task}, "
              f"类别: {self.fight_model.names}")
        print(f"跌倒模型类型: {self.fall_model_task}, "
              f"类别: {self.fall_model.names}")

        self.frame_count = 0

    def detect_general(self, frame):
        results = self.general_model.predict(
            frame,
            conf=Config.GENERAL_CONF_THRESHOLD,
            iou=Config.IOU_THRESHOLD,
            verbose=False
        )
        detections = []
        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            if cls_id not in Config.TARGET_CLASS_IDS:
                continue
            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
            conf = float(box.conf[0])
            if cls_id in Config.PERSON_CLASS_IDS:
                class_name = 'person'
            else:
                class_name = 'vehicle'
            detections.append({
                'bbox': [x1, y1, x2, y2],
                'confidence': conf,
                'class_name': class_name,
                'class_id': cls_id,
                'category': 'normal'
            })
        return detections

    def detect_anomaly(self, frame, person_detections):
        self.frame_count += 1
        if self.frame_count % Config.ANOMALY_DETECT_INTERVAL != 0:
            return []

        anomalies = []

        # ---- 暴力检测 ----
        if self.fight_model_task == 'detect':
            results = self.fight_model.predict(
                frame, conf=Config.FIGHT_CONF_THRESHOLD,
                iou=Config.IOU_THRESHOLD, verbose=False
            )
            for box in results[0].boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                conf = float(box.conf[0])
                cls_name = self.fight_model.names[int(box.cls[0])]
                anomalies.append({
                    'bbox': [x1, y1, x2, y2],
                    'confidence': conf,
                    'class_name': cls_name,
                    'category': 'fight'
                })
        elif self.fight_model_task == 'classify':
            pairs = self._find_close_person_pairs(
                person_detections, distance_threshold=150
            )
            for region_bbox in pairs:
                x1, y1, x2, y2 = region_bbox
                h, w = frame.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                crop = frame[y1:y2, x1:x2]
                if crop.size == 0:
                    continue
                result = self.fight_model.predict(crop, verbose=False)
                probs = result[0].probs
                fight_class_idx = self._find_class_index(
                    self.fight_model.names,
                    ['fight', 'violence', 'beating']
                )
                if fight_class_idx is not None:
                    fight_prob = float(probs.data[fight_class_idx])
                    if fight_prob >= Config.FIGHT_CONF_THRESHOLD:
                        anomalies.append({
                            'bbox': [x1, y1, x2, y2],
                            'confidence': fight_prob,
                            'class_name': 'fight',
                            'category': 'fight'
                        })

        # ---- 跌倒检测 ----
        if self.fall_model_task == 'detect':
            results = self.fall_model.predict(
                frame, conf=Config.FALL_CONF_THRESHOLD,
                iou=Config.IOU_THRESHOLD, verbose=False
            )
            for box in results[0].boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                conf = float(box.conf[0])
                box_width = x2 - x1
                box_height = y2 - y1
                aspect_ratio = box_width / max(box_height, 1)
                if (aspect_ratio >= Config.FALL_ASPECT_RATIO_THRESHOLD
                        or conf >= 0.75):
                    anomalies.append({
                        'bbox': [x1, y1, x2, y2],
                        'confidence': conf,
                        'class_name': 'fall',
                        'category': 'fall'
                    })
        elif self.fall_model_task == 'classify':
            for det in person_detections:
                x1, y1, x2, y2 = det['bbox']
                h, w = frame.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                crop = frame[y1:y2, x1:x2]
                if crop.size == 0:
                    continue
                result = self.fall_model.predict(crop, verbose=False)
                probs = result[0].probs
                fall_class_idx = self._find_class_index(
                    self.fall_model.names,
                    ['fall', 'fallen', 'falling']
                )
                if fall_class_idx is not None:
                    fall_prob = float(probs.data[fall_class_idx])
                    box_w = x2 - x1
                    box_h = y2 - y1
                    aspect_ratio = box_w / max(box_h, 1)
                    if fall_prob >= Config.FALL_CONF_THRESHOLD:
                        if (aspect_ratio >= Config.FALL_ASPECT_RATIO_THRESHOLD
                                or fall_prob >= 0.75):
                            anomalies.append({
                                'bbox': [x1, y1, x2, y2],
                                'confidence': fall_prob,
                                'class_name': 'fall',
                                'category': 'fall'
                            })

        return anomalies

    def _find_close_person_pairs(self, person_detections,
                                  distance_threshold=150):
        regions = []
        persons = [d for d in person_detections
                   if d['class_name'] == 'person']
        used = set()
        for i in range(len(persons)):
            for j in range(i + 1, len(persons)):
                cx_i = (persons[i]['bbox'][0] + persons[i]['bbox'][2]) / 2
                cy_i = (persons[i]['bbox'][1] + persons[i]['bbox'][3]) / 2
                cx_j = (persons[j]['bbox'][0] + persons[j]['bbox'][2]) / 2
                cy_j = (persons[j]['bbox'][1] + persons[j]['bbox'][3]) / 2
                dist = ((cx_i - cx_j) ** 2 + (cy_i - cy_j) ** 2) ** 0.5
                if dist < distance_threshold:
                    x1 = min(persons[i]['bbox'][0], persons[j]['bbox'][0])
                    y1 = min(persons[i]['bbox'][1], persons[j]['bbox'][1])
                    x2 = max(persons[i]['bbox'][2], persons[j]['bbox'][2])
                    y2 = max(persons[i]['bbox'][3], persons[j]['bbox'][3])
                    regions.append([x1, y1, x2, y2])
                    used.add(i)
                    used.add(j)
        if not regions:
            for p in persons:
                regions.append(p['bbox'])
        return regions

    def _find_class_index(self, names_dict, keywords):
        for idx, name in names_dict.items():
            if name.lower() in [k.lower() for k in keywords]:
                return idx
        return None
