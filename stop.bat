@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo 正在停止「研途面板」（端口 5000 前台 / 5001 后台）...

set FOUND=0
for %%P in (5000 5001) do (
  for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%%P" ^| findstr LISTENING') do (
    echo   结束监听 %%P 端口的进程 PID %%p
    taskkill /F /PID %%p >nul 2>&1
    set FOUND=1
  )
)

if "%FOUND%"=="0" (
  echo   没有发现正在运行的服务。
) else (
  echo 已停止。
)
timeout /t 2 >nul
