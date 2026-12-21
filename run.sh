#!/bin/bash
# ========================================================================
# Phụ trách : TV1 – Phạm Hằng (Nền tảng và bảo mật)
# File      : run.sh
# ========================================================================
# Chạy server: ./run.sh   rồi mở http://localhost:8000
cd "$(dirname "$0")/server" || exit 1
if [ ! -d .venv ]; then
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
fi
# Mặc định chỉ mở trên chính máy này (127.0.0.1) vì mật khẩu demo rất đơn giản.
# Muốn máy khác cùng mạng LAN vào được thì chạy:  HOST=0.0.0.0 bash run.sh
.venv/bin/uvicorn app.main:app --reload --host "${HOST:-127.0.0.1}" --port 8000
