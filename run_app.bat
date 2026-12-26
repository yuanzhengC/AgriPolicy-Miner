@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==============================================================
echo   AgriPolicy Miner - 涉农政策文本挖掘与实证量化分析平台
echo ==============================================================
echo.

if not exist ".venv\Scripts\streamlit.exe" (
    echo [提示] 未检测到 .venv 虚拟环境或 Streamlit，请先在项目根目录执行：
    echo        python -m venv .venv
    echo        .\.venv\Scripts\pip.exe install -r requirements.txt
    echo.
    pause
    exit /b 1
)

echo [启动] 正在激活本地虚拟环境并启动 Streamlit 服务...
echo [访问] 启动完成后请在浏览器打开：http://localhost:8501
echo.

call ".venv\Scripts\activate.bat"
streamlit run app.py

if errorlevel 1 (
    echo.
    echo [异常] 应用退出，请查看上方日志信息。
    pause
)
