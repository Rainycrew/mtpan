"""应用配置 —— 全部写在这个文件里，不用任何环境变量、不用 .env。

要改端口、口令、上传目录，直接改下面的 Config 就行：

    HOST / PORT            前台（只读展示）：0.0.0.0 表示所有网卡都能访问（公网 IP + 端口直连）
    ADMIN_HOST / ADMIN_PORT 后台（改数据）：同样填 0.0.0.0 才是公网可访问
    ADMIN_TOKEN            公网开放后台时**必须**设置，否则服务会拒绝启动（见 app.py）
    SECRET_KEY             随便一串随机字符
"""

import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_UPLOAD_EXTENSIONS = (
    "pdf,doc,docx,ppt,pptx,xls,xlsx,txt,md,csv,zip,rar,7z,"
    "png,jpg,jpeg,gif,webp,svg,bib,tex"
)


class Config:
    """Flask 配置对象（普通 Python 类，改完存盘重启即可生效）。"""

    # ==================================================================
    # 一、对外访问（公网 IP + 端口号直连）
    # ==================================================================
    # 前台：只读展示页。0.0.0.0 = 监听所有网卡，别人用 http://你的公网IP:5000 就能打开
    HOST = "0.0.0.0"
    PORT = 5000

    # 后台：管理页面 + 写接口。填 0.0.0.0 才能用 http://你的公网IP:5001/admin 远程管理
    # （想更安全就改回 "127.0.0.1"，然后用 SSH 隧道访问）
    ADMIN_HOST = "0.0.0.0"
    ADMIN_PORT = 5001

    # 后台口令：可以直接填写自己的强口令；留空且后台监听公网地址时，首次启动会
    # 自动生成随机口令并写回本文件（终端会打印）。不要把生产口令提交到 Git。
    ADMIN_TOKEN = ""

    # 会话密钥：仅用于 Flask 内部签名，随便一串随机字符即可
    SECRET_KEY = "mtpan-" + secrets.token_hex(16)

    # 调试模式：公网部署保持 False（True 会暴露调试器，很危险）
    DEBUG = False

    # ==================================================================
    # 二、数据与文件
    # ==================================================================
    # SQLite 数据库文件（项目里的 data/ 目录）
    DATABASE = str(BASE_DIR / "data" / "mtpan.sqlite3")

    # 上传的附件目录（项目根目录下的 uploads/）
    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    MAX_UPLOAD_MB = 12
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    ALLOWED_EXTENSIONS = {
        ext.strip().lower().lstrip(".")
        for ext in DEFAULT_UPLOAD_EXTENSIONS.split(",")
        if ext.strip()
    }

    # ==================================================================
    # 三、业务参数
    # ==================================================================
    # 作息时间，格式 "08:40-09:20,09:25-10:05,..."；留空用 timetable.py 里的默认值
    PERIOD_TIMES = ""
    STATUS_MAX_LENGTH = 60
    # 首页「最近考试」展示条数
    DASHBOARD_EXAM_LIMIT = 4
    # 学期第一周的周一（YYYY-MM-DD）；留空则用后台「学期设置」里存的值
    SEMESTER_START = ""
    # 学期总周数（周次选择器用）
    SEMESTER_WEEKS = 20

    JSON_AS_ASCII = False
    JSON_SORT_KEYS = False
