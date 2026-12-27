@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ================================================
echo   研途面板 - 个人学习与研究管理站
echo -------------------------------------------------
echo   前台（只读展示） http://127.0.0.1:5000
echo   后台（改数据）   http://127.0.0.1:5001
echo   端口/口令等配置都在 config.py 里改
echo ================================================
echo.

rem 没有虚拟环境就自动建一个并装依赖（首次运行会慢一点，之后就快了）
if not exist ".venv\Scripts\python.exe" (
  echo [首次运行] 未找到 .venv，正在创建虚拟环境并安装依赖...
  python -m venv .venv
  if errorlevel 1 (
    echo.
    echo [失败] 创建虚拟环境失败。请先安装 Python 3.9+ 并勾选 "Add Python to PATH"，
    echo        或手动执行: python -m venv .venv ^&^& .venv\Scripts\python -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 (
    echo.
    echo [失败] 依赖安装失败，请检查网络后重试。
    echo.
    pause
    exit /b 1
  )
  echo [完成] 依赖安装完毕。
  echo.
)

".venv\Scripts\python.exe" app.py

pause
