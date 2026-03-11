from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from functools import wraps
from utils.database import register_user, verify_user

auth_bp = Blueprint('auth', __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash('请输入用户名和密码', 'error')
            return render_template('login.html')
        success, msg = verify_user(username, password)
        if success:
            session['user_id'] = username
            return redirect(url_for('video.index'))
        flash(msg, 'error')
    return render_template('login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        if not username or not password:
            flash('请输入用户名和密码', 'error')
            return render_template('register.html')
        if password != confirm_password:
            flash('两次密码输入不一致', 'error')
            return render_template('register.html')
        success, msg = register_user(username, password)
        if success:
            flash('注册成功，请登录', 'success')
            return redirect(url_for('auth.login'))
        flash(msg, 'error')
    return render_template('register.html')


@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
