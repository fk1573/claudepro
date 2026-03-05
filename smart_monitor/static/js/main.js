/**
 * 智能监控系统 - 前端交互逻辑
 * 负责状态轮询、视频源控制、异常事件展示
 */

// ===================== 状态轮询 =====================

let statusTimer = null;
let alertTimer = null;
let uploadedVideoPath = null;

/**
 * 启动状态轮询（每500ms）
 */
function startPolling() {
    statusTimer = setInterval(fetchStatus, 500);
    alertTimer = setInterval(fetchAlerts, 2000);
}

/**
 * 获取系统状态
 */
async function fetchStatus() {
    try {
        const resp = await fetch('/api/status');
        const data = await resp.json();

        // 更新统计数据
        document.getElementById('personCount').textContent = data.person_count;
        document.getElementById('vehicleCount').textContent = data.vehicle_count;
        document.getElementById('fpsValue').textContent = data.fps.toFixed(1);

        // 更新运行状态指示灯
        const dot = document.getElementById('statusDot');
        const text = document.getElementById('statusText');
        if (data.running) {
            dot.classList.add('active');
            text.textContent = '运行中';
        } else {
            dot.classList.remove('active');
            text.textContent = '已停止';
        }
    } catch (e) {
        console.error('状态获取失败:', e);
    }
}

/**
 * 获取异常事件列表
 */
async function fetchAlerts() {
    try {
        const resp = await fetch('/api/alerts');
        const data = await resp.json();
        renderAlerts(data.alerts);
        renderScreenshots(data.alerts);
    } catch (e) {
        console.error('事件获取失败:', e);
    }
}

/**
 * 渲染异常事件日志
 */
function renderAlerts(alerts) {
    const container = document.getElementById('alertLog');
    if (!alerts || alerts.length === 0) {
        container.innerHTML = '<div class="empty-hint">暂无异常事件</div>';
        return;
    }

    container.innerHTML = alerts.map(alert => {
        const typeClass = alert.type === 'fight' ? 'fight' : 'fall';
        return `
            <div class="alert-item ${typeClass}">
                <span class="alert-time">${alert.time}</span>
                <span class="alert-type ${typeClass}">${alert.label}</span>
                <span class="alert-conf">${alert.confidence}</span>
            </div>
        `;
    }).join('');

    // 滚动到最新事件
    container.scrollTop = 0;
}

/**
 * 渲染异常截图缩略图
 */
function renderScreenshots(alerts) {
    const container = document.getElementById('screenshotGrid');

    // 筛选有截图的事件
    const withScreenshots = alerts.filter(a => a.screenshot);
    if (withScreenshots.length === 0) {
        container.innerHTML = '<div class="empty-hint">暂无截图</div>';
        return;
    }

    container.innerHTML = withScreenshots.slice(0, 12).map(alert => {
        const src = `/api/screenshots/${alert.screenshot}`;
        const typeLabel = alert.type === 'fight' ? '暴力' : '跌倒';
        return `
            <div class="screenshot-thumb" onclick="showImage('${src}')">
                <img src="${src}" alt="${typeLabel}" loading="lazy">
                <div class="thumb-label">${typeLabel} ${alert.time.split(' ')[1]}</div>
            </div>
        `;
    }).join('');
}

// ===================== 检测控制 =====================

/**
 * 开始检测
 */
async function startDetection() {
    const source = getVideoSource();
    const confidence = parseFloat(document.getElementById('confidenceSlider').value);

    try {
        const resp = await fetch('/api/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ source: source, confidence: confidence }),
        });
        const data = await resp.json();

        if (data.status === 'ok') {
            document.getElementById('btnStart').disabled = true;
            document.getElementById('btnStop').disabled = false;
            // 刷新视频流
            const img = document.getElementById('videoFeed');
            img.src = '/video_feed?' + Date.now();
        } else {
            alert('启动失败: ' + data.message);
        }
    } catch (e) {
        alert('请求失败: ' + e.message);
    }
}

/**
 * 停止检测
 */
async function stopDetection() {
    try {
        const resp = await fetch('/api/stop', { method: 'POST' });
        const data = await resp.json();

        if (data.status === 'ok') {
            document.getElementById('btnStart').disabled = false;
            document.getElementById('btnStop').disabled = true;
        }
    } catch (e) {
        alert('请求失败: ' + e.message);
    }
}

/**
 * 获取当前选择的视频源
 */
function getVideoSource() {
    const type = document.getElementById('sourceType').value;
    switch (type) {
        case 'camera':
            return document.getElementById('cameraId').value;
        case 'rtsp':
            return document.getElementById('rtspUrl').value;
        case 'file':
            return uploadedVideoPath || '0';
        default:
            return '0';
    }
}

// ===================== 视频源切换 =====================

/**
 * 视频源类型变更时切换输入控件
 */
function onSourceTypeChange() {
    const type = document.getElementById('sourceType').value;

    document.getElementById('cameraInput').classList.toggle('hidden', type !== 'camera');
    document.getElementById('rtspInput').classList.toggle('hidden', type !== 'rtsp');
    document.getElementById('fileInput').classList.toggle('hidden', type !== 'file');
}

/**
 * 视频文件上传处理
 */
document.addEventListener('DOMContentLoaded', function () {
    const fileInput = document.getElementById('videoFile');
    fileInput.addEventListener('change', async function () {
        if (this.files.length === 0) return;

        const file = this.files[0];
        document.getElementById('fileName').textContent = file.name;

        const formData = new FormData();
        formData.append('video', file);

        try {
            const resp = await fetch('/api/upload_video', {
                method: 'POST',
                body: formData,
            });
            const data = await resp.json();
            if (data.status === 'ok') {
                uploadedVideoPath = data.path;
            } else {
                alert('上传失败: ' + data.message);
            }
        } catch (e) {
            alert('上传失败: ' + e.message);
        }
    });
});

// ===================== 置信度滑块 =====================

document.addEventListener('DOMContentLoaded', function () {
    const slider = document.getElementById('confidenceSlider');
    const display = document.getElementById('confidenceValue');
    slider.addEventListener('input', function () {
        display.textContent = parseFloat(this.value).toFixed(2);
    });
});

// ===================== 图片弹窗 =====================

/**
 * 显示大图
 */
function showImage(src) {
    document.getElementById('modalImage').src = src;
    document.getElementById('imageModal').classList.remove('hidden');
}

/**
 * 关闭弹窗
 */
function closeModal() {
    document.getElementById('imageModal').classList.add('hidden');
}

// ESC 键关闭弹窗
document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeModal();
});

// ===================== 时钟 =====================

function updateClock() {
    const now = new Date();
    const str = now.getFullYear() + '-' +
        String(now.getMonth() + 1).padStart(2, '0') + '-' +
        String(now.getDate()).padStart(2, '0') + ' ' +
        String(now.getHours()).padStart(2, '0') + ':' +
        String(now.getMinutes()).padStart(2, '0') + ':' +
        String(now.getSeconds()).padStart(2, '0');
    document.getElementById('currentTime').textContent = str;
}

// ===================== 初始化 =====================

document.addEventListener('DOMContentLoaded', function () {
    updateClock();
    setInterval(updateClock, 1000);
    startPolling();
});
