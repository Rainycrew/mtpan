"""API 蓝图注册。

站点分两个角色运行（两个端口）：

* **公开端口**（前台展示）：只注册公共蓝图，并且用 before_request 把一切写操作挡掉；
  /api/admin/* 这类接口在这个端口上**根本不存在**。
* **管理端口**（后台）：注册全部蓝图，含 /api/admin/*。

每个蓝图内的写路由（POST/PUT/PATCH/DELETE）都保持原样，公开端口靠读写守卫统一拦截，
避免"某个写路由忘了加判断"这种漏洞。
"""

from .admin_api import bp as admin_api_bp
from .dashboard import bp as dashboard_bp
from .exams import bp as exams_bp
from .notifications import bp as notifications_bp
from .papers import bp as papers_bp
from .projects import bp as projects_bp
from .schedule import bp as schedule_bp
from .settings_api import bp as settings_bp
from .status import bp as status_bp
from .targets import bp as targets_bp
from .todos import bp as todos_bp
from .uploads import bp as uploads_bp

# 两个端口都注册
PUBLIC_BLUEPRINTS = (
    status_bp,
    notifications_bp,
    schedule_bp,
    exams_bp,
    todos_bp,
    papers_bp,
    projects_bp,
    targets_bp,
    dashboard_bp,
    settings_bp,
    uploads_bp,
)

# 只在管理端口注册
ADMIN_BLUEPRINTS = (admin_api_bp,)

# 兼容旧调用
BLUEPRINTS = PUBLIC_BLUEPRINTS + ADMIN_BLUEPRINTS

# 公开端口上要额外屏蔽的接口（不带 <文件名> 的附件列表接口属于后台功能）
PUBLIC_HIDDEN_PATHS = ("/api/uploads", "/api/uploads/")


def register_blueprints(app, url_prefix="/api", include_admin=True):
    for blueprint in PUBLIC_BLUEPRINTS:
        app.register_blueprint(blueprint, url_prefix=url_prefix)
    if include_admin:
        for blueprint in ADMIN_BLUEPRINTS:
            app.register_blueprint(blueprint, url_prefix=url_prefix)
    return app
