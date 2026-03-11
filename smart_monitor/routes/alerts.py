from math import ceil
from flask import Blueprint, render_template, request, jsonify
from routes.auth import login_required
from utils.database import get_alerts

alerts_bp = Blueprint('alerts', __name__)


@alerts_bp.route('/alerts')
@login_required
def alerts_page():
    page = request.args.get('page', 1, type=int)
    alert_type = request.args.get('type', None)
    records, total = get_alerts(page=page, per_page=20, alert_type=alert_type)
    total_pages = ceil(total / 20) if total > 0 else 1
    return render_template('alerts.html', records=records, page=page,
                           total_pages=total_pages, alert_type=alert_type)


@alerts_bp.route('/api/alerts')
@login_required
def api_alerts():
    page = request.args.get('page', 1, type=int)
    alert_type = request.args.get('type', None)
    records, total = get_alerts(page=page, per_page=20, alert_type=alert_type)
    total_pages = ceil(total / 20) if total > 0 else 1
    return jsonify({
        'records': records,
        'page': page,
        'total_pages': total_pages,
        'total': total
    })
