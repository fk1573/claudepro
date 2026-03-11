from math import sqrt
from config import Config


class SpeedEstimator:
    def __init__(self, pixels_per_meter=Config.PIXELS_PER_METER):
        self.pixels_per_meter = pixels_per_meter

    def estimate(self, position_history):
        if len(position_history) < 2:
            return 0.0

        history = position_history[-Config.SPEED_HISTORY_FRAMES:]

        dx = history[-1][0] - history[0][0]
        dy = history[-1][1] - history[0][1]
        pixel_distance = sqrt(dx ** 2 + dy ** 2)

        time_elapsed = history[-1][2] - history[0][2]
        if time_elapsed <= 0:
            return 0.0

        real_distance = pixel_distance / self.pixels_per_meter
        speed_mps = real_distance / time_elapsed
        speed_kmh = speed_mps * 3.6

        return round(speed_kmh, 1)

    def estimate_all(self, tracker):
        speeds = {}
        for object_id in tracker.objects:
            history = tracker.get_position_history(object_id)
            speeds[object_id] = self.estimate(history)
        return speeds
