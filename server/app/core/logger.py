# ========================================================================
# Phụ trách : TV1 – Phạm Hằng (Nền tảng và bảo mật)
# File      : server/app/core/logger.py
# Các phần  :
#     _log_path(), _clean(), log_action(), read_logs()
# ========================================================================
# Ghi nhật ký mọi thao tác sửa đổi vào 1 file text.
# Nhiều request có thể ghi cùng lúc -> khóa file bằng fcntl.flock (Linux)
# để các dòng không bị chèn lẫn vào nhau.
import fcntl
import time
from pathlib import Path

from app.core.config import settings


def _log_path() -> Path:
    path = Path(settings.log_file).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _clean(text: str) -> str:
    """Mỗi dòng nhật ký là 5 cột ngăn bằng tab. Bỏ tab/xuống dòng trong dữ liệu người dùng
    gửi lên (vd tên đăng nhập), để không ai chèn được dòng nhật ký giả."""
    return str(text).replace("\t", " ").replace("\r", " ").replace("\n", " ")


def log_action(username: str, action: str, target: str, result: str = "OK") -> None:
    cols = [time.strftime('%Y-%m-%d %H:%M:%S'), username, action, target, result]
    line = "\t".join(_clean(c) for c in cols) + "\n"
    with open(_log_path(), "a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(line)
        fcntl.flock(f, fcntl.LOCK_UN)


def read_logs(limit: int = 200) -> list[dict]:
    path = _log_path()
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        lines = f.readlines()
        fcntl.flock(f, fcntl.LOCK_UN)

    result = []
    for line in reversed(lines[-limit:]):
        parts = line.rstrip("\n").split("\t")
        if len(parts) == 5:
            time_, user, action, target, status = parts
            result.append(
                {"time": time_, "user": user, "action": action,
                 "target": target, "result": status}
            )
    return result
