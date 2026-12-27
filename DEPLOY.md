# 部署指南 · Deployment Guide

> 中文在前，English follows. 所有域名 / 路径 / 口令均为占位符，请换成自己的值。  
> Chinese first, English below. All domains, paths and tokens are placeholders.

---

## 中文

### 1. 准备服务器

- 一台可运行 Python 3.9+ 的 Linux 服务器（示例路径 `/opt/mtpan`，示例域名 `study.example.com`）。
- 建议为站点创建独立系统用户 `mtpan`，并让 `data/`、`uploads/` 归它所有。
- 生产环境推荐把 Flask 绑在 `127.0.0.1`，由 Nginx 作为 HTTPS 反向代理对外。

```bash
sudo useradd --system --home-dir /opt/mtpan --shell /usr/sbin/nologin mtpan
sudo mkdir -p /opt/mtpan
# 把仓库内容上传到 /opt/mtpan（不要上传本地 data/ 里的私人数据库和 uploads/ 附件）
cd /opt/mtpan
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo chown -R mtpan:mtpan /opt/mtpan
```

### 2. 配置

编辑 `config.py`：

```python
HOST = "127.0.0.1"
PORT = 5000
ADMIN_HOST = "127.0.0.1"
ADMIN_PORT = 5001

# 生成强口令：python -c "import secrets; print(secrets.token_urlsafe(32))"
# 只写在本机 config.py，不提交到 Git
ADMIN_TOKEN = "在这里填入长随机口令"
DEBUG = False
```

如果后台绑定了公网地址而 `ADMIN_TOKEN` 仍为空，程序会拒绝裸奔：首次启动时生成随机口令、打印到终端并写回 `config.py`。生产环境更推荐显式设置自己的强口令。

### 3. systemd 常驻

`/etc/systemd/system/mtpan.service`：

```ini
[Unit]
Description=Mtpan study dashboard (Flask)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=mtpan
Group=mtpan
WorkingDirectory=/opt/mtpan
Environment=PYTHONIOENCODING=utf-8
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/mtpan/.venv/bin/python /opt/mtpan/app.py --host=127.0.0.1 --admin-host=127.0.0.1
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/mtpan/data /opt/mtpan/uploads

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now mtpan
sudo systemctl status mtpan
```

### 4. Nginx + 免费 HTTPS

下面示例把 `study.example.com` 的公开前台指向 5000，把 `admin.example.com` 的后台指向 5001；后台也可以只通过 VPN / SSH 隧道访问。

```nginx
# 前台：公开只读
server {
    listen 80;
    server_name study.example.com;
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# 后台：建议额外加 IP 白名单 / VPN / Basic Auth
server {
    listen 80;
    server_name admin.example.com;
    client_max_body_size 16m;          # 略大于 MAX_UPLOAD_MB
    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

安装 Certbot 并申请免费 Let's Encrypt 证书（证书会覆盖两个子域；按提示把证书路径写进 Nginx 的 `ssl_certificate` / `ssl_certificate_key`，并把 80 跳转到 443）：

```bash
sudo apt-get install -y certbot
sudo certbot certonly --nginx -d study.example.com -d admin.example.com
sudo nginx -t && sudo systemctl reload nginx
```

Certbot 会安装自动续期定时器。启用 HTTPS 后，请确认代理把 `X-Forwarded-Proto https` 传给 Flask。

### 5. 备份与安全

- **只备份** `data/` 与 `uploads/`（SQLite 建议用 `sqlite3 data/mtpan.sqlite3 ".backup backup.sqlite3"`）。
- 不要把 `data/`、`uploads/`、`.venv/`、日志或含口令的 `config.py` 提交到 Git / 公开网盘。
- 公开前台端口是服务端只读的；后台端口请绑定本机并放在 HTTPS + 访问控制之后。
- 单用户站点没有账号体系；如需多人使用，请自行加 SSO / 反向代理认证并做权限隔离。

---

## English

### 1. Server preparation

- A Linux host with Python 3.9+ (example path `/opt/mtpan`, example domain `study.example.com`).
- Create a dedicated system user `mtpan`; make `data/` and `uploads/` writable by it.
- In production, bind Flask to `127.0.0.1` and put an HTTPS reverse proxy (Nginx) in front.

```bash
sudo useradd --system --home-dir /opt/mtpan --shell /usr/sbin/nologin mtpan
sudo mkdir -p /opt/mtpan
# Upload the repository to /opt/mtpan (never upload a private local data/ database or uploads/)
cd /opt/mtpan
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo chown -R mtpan:mtpan /opt/mtpan
```

### 2. Configuration

Edit `config.py`:

```python
HOST = "127.0.0.1"
PORT = 5000
ADMIN_HOST = "127.0.0.1"
ADMIN_PORT = 5001

# Generate a strong token: python -c "import secrets; print(secrets.token_urlsafe(32))"
# Keep it only in this server's config.py; never commit it to Git.
ADMIN_TOKEN = "replace-with-a-long-random-token"
DEBUG = False
```

If the admin host is public and `ADMIN_TOKEN` is still empty, the app protects itself on first launch: it generates a random token, prints it in the terminal and writes it back to `config.py`. Setting your own strong token explicitly is recommended for production.

### 3. Run with systemd

`/etc/systemd/system/mtpan.service`:

```ini
[Unit]
Description=Mtpan study dashboard (Flask)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=mtpan
Group=mtpan
WorkingDirectory=/opt/mtpan
Environment=PYTHONIOENCODING=utf-8
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/mtpan/.venv/bin/python /opt/mtpan/app.py --host=127.0.0.1 --admin-host=127.0.0.1
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/mtpan/data /opt/mtpan/uploads

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now mtpan
sudo systemctl status mtpan
```

### 4. Nginx + free HTTPS

The example below routes the public site on `study.example.com` to port 5000 and the admin console on `admin.example.com` to port 5001. The admin console can also stay on VPN / SSH tunnel only.

```nginx
# Public read-only site
server {
    listen 80;
    server_name study.example.com;
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# Admin — add an IP allowlist / VPN / Basic Auth on top where possible
server {
    listen 80;
    server_name admin.example.com;
    client_max_body_size 16m;          # a little above MAX_UPLOAD_MB
    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Install Certbot and request free Let's Encrypt certificates (the certificate covers both names; point Nginx `ssl_certificate` / `ssl_certificate_key` at the issued files and redirect port 80 to 443):

```bash
sudo apt-get install -y certbot
sudo certbot certonly --nginx -d study.example.com -d admin.example.com
sudo nginx -t && sudo systemctl reload nginx
```

Certbot installs a renewal timer automatically. Make sure the proxy forwards `X-Forwarded-Proto https` after TLS is enabled.

### 5. Backups and security

- Back up only `data/` and `uploads/`. For SQLite, prefer `sqlite3 data/mtpan.sqlite3 ".backup backup.sqlite3"`.
- Never commit or publicly share `data/`, `uploads/`, `.venv/`, logs or a `config.py` containing a real token.
- The public port is read-only server-side. Keep the admin port loopback-bound and behind HTTPS plus access control.
- This is a single-owner app with no user accounts. Add SSO / proxy authentication yourself if multiple people need access.
