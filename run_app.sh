#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "=============================================================="
echo "  AgriPolicy Miner - 涉农政策文本挖掘与实证量化分析平台"
echo "=============================================================="
echo ""

if [ ! -f ".venv/bin/activate" ]; then
  echo "[提示] 未检测到 .venv 虚拟环境，请先在项目根目录执行："
  echo "       python3 -m venv .venv"
  echo "       source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

echo "[启动] 正在激活本地虚拟环境并启动 Streamlit 服务..."
echo "[访问] 启动完成后请在浏览器打开：http://localhost:8501"
echo ""

source ".venv/bin/activate"
exec streamlit run app.py
