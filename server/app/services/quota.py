# ========================================================================
# Phụ trách : TV4 – Hải Anh (Tải lên, tải xuống và kiểm thử)
# File      : server/app/services/quota.py
# Các phần  :
#     used_bytes(), size_of(), check()
# ========================================================================
# Hạn mức dung lượng của cả Drive.
# Mọi thao tác làm TĂNG dung lượng (tải lên, sao chép, khôi phục từ thùng rác,
# lưu file đang sửa) đều phải: lấy quota_lock -> tính dung lượng -> ghi.
# Đó là một ĐOẠN GĂNG: không khóa thì 2 thao tác cùng lúc đều thấy "còn chỗ"
# rồi cùng ghi -> vượt hạn mức.
import os
import threading
from pathlib import Path

from fastapi import HTTPException

from app.core.config import TRASH_DIR, settings
from app.core.security import root_dir

quota_lock = threading.Lock()


def used_bytes() -> int:
    """Tổng dung lượng file trong Drive, không tính thùng rác."""
    total = 0
    for folder, dirs, names in os.walk(root_dir()):
        dirs[:] = [d for d in dirs if d != TRASH_DIR]
        for n in names:
            try:
                total += os.stat(os.path.join(folder, n)).st_size
            except FileNotFoundError:  # file vừa bị người khác xóa
                continue
    return total


def size_of(path: Path) -> int:
    """Dung lượng 1 file, hoặc tổng các file bên trong 1 thư mục."""
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def check(extra: int, action: str) -> None:
    """Gọi khi ĐANG giữ quota_lock: thêm `extra` byte có vượt hạn mức không?"""
    quota = settings.quota_mb * 1024 * 1024
    if extra > 0 and used_bytes() + extra > quota:
        raise HTTPException(
            413, f"Không đủ dung lượng để {action}: Drive đã dùng gần hết "
                 f"hạn mức {settings.quota_mb}MB")
