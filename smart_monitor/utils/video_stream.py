import cv2
from config import Config


class VideoStream:
    def __init__(self, source=None):
        if source is None:
            source = Config.VIDEO_SOURCE
        self.source = source
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            print(f"[警告] 无法打开视频源: {source}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        if self.fps <= 0 or self.fps > 120:
            self.fps = 30.0

    def get_frame(self):
        ret, frame = self.cap.read()
        if not ret:
            if isinstance(self.source, str):
                # 视频文件结束，重头播放
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = self.cap.read()
            else:
                # 摄像头断开，尝试重新打开
                self.cap.release()
                self.cap = cv2.VideoCapture(self.source)
                ret, frame = self.cap.read()
        return ret, frame

    def get_fps(self):
        return self.fps

    def release(self):
        if self.cap:
            self.cap.release()
