from flask import Flask, redirect, url_for
from config import Config
from utils.database import init_db
from routes.auth import auth_bp
from routes.video import video_bp, init_video_components
from routes.alerts import alerts_bp

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

# 注册蓝图
app.register_blueprint(auth_bp)
app.register_blueprint(video_bp)
app.register_blueprint(alerts_bp)

# 初始化数据库
init_db()

# 初始化视频处理组件
init_video_components()


@app.route('/')
def root():
    return redirect(url_for('auth.login'))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
