import os
import time
from datetime import datetime
import cv2
from config import Config
from utils.database import save_alert


class AlertManager:
    def __init__(self):
        self.last_alert_time = {'fight': 0, 'fall': 0}
        os.makedirs(Config.ALERT_IMAGE_DIR, exist_ok=True)

    def can_alert(self, alert_type):
        return (time.time() - self.last_alert_time.get(alert_type, 0)
                > Config.ALERT_COOLDOWN_SECONDS)

    def save_alert_snapshot(self, frame, alert_type, detections, confidence):
        if not self.can_alert(alert_type):
            return None

        annotated_frame = frame.copy()

        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
            label = f"{alert_type.upper()} {det['confidence']:.2f}"
            cv2.putText(annotated_frame, label, (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            # 半透明红色覆盖层
            overlay = annotated_frame.copy()
            cv2.rectangle(overlay, (x1, y1), (x2, y2), (0, 0, 255), -1)
            cv2.addWeighted(overlay, 0.15, annotated_frame, 0.85, 0,
                            annotated_frame)

        # 顶部警告横幅
        h, w = annotated_frame.shape[:2]
        cv2.rectangle(annotated_frame, (0, 0), (w, 40), (0, 0, 200), -1)
        cv2.putText(annotated_frame,
                    f"WARNING: {alert_type.upper()} DETECTED",
                    (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                    (255, 255, 255), 2)

        filename = f"{alert_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        filepath = os.path.join(Config.ALERT_IMAGE_DIR, filename)
        cv2.imwrite(filepath, annotated_frame)

        save_alert(alert_type, confidence, f"alerts/{filename}")
        self.last_alert_time[alert_type] = time.time()
        return filepath
