// 实时统计轮询
let statsInterval = null;

function startStatsPolling() {
    if (statsInterval) return;
    statsInterval = setInterval(async () => {
        try {
            const response = await fetch('/stats');
            if (!response.ok) return;
            const data = await response.json();

            const personEl = document.getElementById('person-count');
            const vehicleEl = document.getElementById('vehicle-count');
            if (personEl) personEl.textContent = data.person_count;
            if (vehicleEl) vehicleEl.textContent = data.vehicle_count;

            updateSpeedList(data.speeds);

            if (data.alerts && data.alerts.length > 0) {
                showAlertNotification(data.alerts);
            } else {
                hideAlertPanel();
            }
        } catch (e) {
            // 忽略网络错误
        }
    }, 1000);
}

function updateSpeedList(speeds) {
    const container = document.getElementById('speed-list');
    if (!container) return;

    const entries = Object.entries(speeds || {});
    if (entries.length === 0) {
        container.innerHTML = '<p class="empty-hint">暂无跟踪目标</p>';
        return;
    }

    let html = '';
    for (const [id, speed] of entries) {
        if (speed > 0.5) {
            html += `<div class="speed-item">
                <span>ID: ${id}</span>
                <span class="speed-value">${speed.toFixed(1)} km/h</span>
            </div>`;
        }
    }
    container.innerHTML = html || '<p class="empty-hint">目标静止中</p>';
}

function showAlertNotification(alerts) {
    const panel = document.getElementById('alert-panel');
    const content = document.getElementById('alert-content');
    if (!panel || !content) return;

    panel.style.display = 'block';
    let html = '';
    for (const alert of alerts) {
        const typeName = alert.type === 'fight' ? '暴力行为' : '跌倒';
        html += `<div class="alert-item">
            <span class="alert-type">${typeName}</span>
            <span class="alert-confidence">置信度: ${alert.confidence.toFixed(2)}</span>
        </div>`;
    }
    content.innerHTML = html;

    // 3秒后隐藏
    setTimeout(hideAlertPanel, 3000);
}

function hideAlertPanel() {
    const panel = document.getElementById('alert-panel');
    if (panel) panel.style.display = 'none';
}

function loadRecentAlerts() {
    const container = document.getElementById('recent-alerts');
    if (!container) return;

    fetch('/api/alerts?page=1')
        .then(r => r.json())
        .then(data => {
            if (!data.records || data.records.length === 0) {
                container.innerHTML = '<p class="empty-hint">暂无异常记录</p>';
                return;
            }
            let html = '';
            for (const rec of data.records) {
                const typeName = rec.alert_type === 'fight' ? '暴力' : '跌倒';
                html += `<div class="recent-alert-thumb" onclick="showImage('/static/${rec.image_path}')">
                    <img src="/static/${rec.image_path}" alt="${rec.alert_type}">
                    <div class="thumb-info">${typeName} | ${rec.timestamp}</div>
                </div>`;
            }
            container.innerHTML = html;
        })
        .catch(() => {});
}

// 图片弹窗
function showImage(src) {
    const modal = document.getElementById('image-modal');
    const img = document.getElementById('modal-image');
    if (modal && img) {
        img.src = src;
        modal.classList.add('active');
    }
}

function hideImage() {
    const modal = document.getElementById('image-modal');
    if (modal) modal.classList.remove('active');
}

// 页面加载初始化
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('video-feed')) {
        startStatsPolling();
        loadRecentAlerts();
    }
});
