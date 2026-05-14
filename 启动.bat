@echo off
chcp 65001 >nul
title 同花顺 S&P 500 估值监控

set PATH=C:\Program Files\Python312;C:\Program Files\Python312\Scripts;C:\Users\86170\AppData\Roaming\Python\Python312\Scripts;%PATH%
cd /d D:\Claude\sp500-monitor

echo.
echo ======================================
echo    S&P 500 估值监控 & 定投建议
echo    策略: 柯林斯 + 银行螺丝钉
echo ======================================
echo.

REM Check if dependencies are installed
python -c "import streamlit" 2>nul
if errorlevel 1 (
    echo [*] 正在安装依赖...
    python -m pip install -r requirements.txt
    echo.
)

echo [*] 启动仪表盘...
echo [*] 浏览器打开 http://localhost:8501
echo.

streamlit run app.py

pause
