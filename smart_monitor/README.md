# 智能监控系统 - 行人车辆检测与异常行为识别

基于 OpenCV + YOLOv8 的智能视频监控系统，支持实时人车检测计数、移动速度估算、暴力行为识别和跌倒检测。

## 功能特性

- **人物车辆检测与计数**：使用 YOLOv8 检测行人、自行车、小汽车、摩托车、公交车、卡车
- **移动速度估算**：基于 IoU 追踪 + 滑动窗口平滑的速度计算，支持超速告警
- **暴力行为识别**：自定义训练模型检测打架行为，自动截图报警
- **跌倒行为识别**：自定义训练模型检测跌倒行为，自动截图报警
- **Web 可视化界面**：深色主题现代化界面，实时统计、事件日志、截图预览

## 快速开始

### 1. 安装依赖

```bash
cd smart_monitor
pip install -r requirements.txt
```

### 2. 准备模型文件

将以下模型文件放入 `models/` 目录：

- `yolov8n.pt` — YOLOv8 官方预训练模型（自动下载或从 [ultralytics](https://github.com/ultralytics/ultralytics) 获取）
- `beat_fight.pt` — 暴力行为识别权重（自定义训练）
- `best_fall.pt` — 跌倒行为识别权重（自定义训练）

> 如果模型文件不存在，系统会跳过对应检测功能并在控制台提示。

### 3. 启动系统

```bash
python app.py
```

在浏览器中访问 `http://localhost:5000`

### 4. 使用说明

1. 选择视频源（摄像头 / RTSP 地址 / 上传视频文件）
2. 调整置信度阈值（默认 0.5）
3. 点击「开始检测」按钮
4. 右侧面板查看实时统计和异常事件

## 项目结构

```
smart_monitor/
├── app.py                  # Flask 主应用
├── detector.py             # 核心检测引擎
├── tracker.py              # 目标追踪与速度估算
├── alert_manager.py        # 异常报警管理
├── config.py               # 全局配置
├── templates/
│   └── index.html          # 前端界面
├── static/
│   ├── css/style.css       # 样式
│   └── js/main.js          # 前端逻辑
├── models/                 # 模型文件目录
├── screenshots/            # 异常截图目录
├── requirements.txt
└── README.md
```

## 配置说明

编辑 `config.py` 可自定义以下参数：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `DEFAULT_CONFIDENCE` | 0.5 | 检测置信度阈值 |
| `PIXELS_PER_METER` | 50 | 像素与实际距离换算比例 |
| `SPEED_SMOOTH_WINDOW` | 10 | 速度平滑窗口大小 |
| `SCREENSHOT_COOLDOWN` | 5 | 截图冷却时间（秒） |
| `PERSON_SPEED_WARN` | 15 | 行人速度告警阈值（km/h） |
| `VEHICLE_SPEED_WARN` | 120 | 车辆速度告警阈值（km/h） |

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 主页 |
| GET | `/video_feed` | MJPEG 视频流 |
| POST | `/api/start` | 开始检测 |
| POST | `/api/stop` | 停止检测 |
| GET | `/api/status` | 系统状态 |
| GET | `/api/alerts` | 异常事件列表 |
| GET | `/api/screenshots/<filename>` | 获取截图 |
| POST | `/api/upload_video` | 上传视频 |

## 技术栈

- **后端**: Flask + OpenCV + ultralytics (YOLOv8)
- **前端**: 原生 HTML/CSS/JS
- **中文渲染**: Pillow (PIL) ImageDraw
- **追踪算法**: IoU 贪心匹配
