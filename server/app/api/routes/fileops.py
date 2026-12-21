# ========================================================================
# Phụ trách : TV3 – Anh Thư (Thao tác file)
# File      : server/app/api/routes/fileops.py
# Các phần  :
#     _selected(), mkdir()  [POST /api/mkdir], rename()  [POST /api/rename]
#     delete()  [POST /api/delete], trash_list()  [GET /api/trash]
#     trash_restore()  [POST /api/trash/restore]
#     trash_delete()  [POST /api/trash/delete], _check_dest(), _copy_or_move()
#     _do_copy_or_move(), copy()  [POST /api/copy], move()  [POST /api/move]
#     _text_file(), lock()  [POST /api/lock], unlock()  [POST /api/unlock]
#     save()  [POST /api/save]
# ========================================================================
# Tạo thư mục, đổi tên, xóa vào thùng rác, khôi phục, sao chép, di chuyển,
# và sửa file text có khóa (2 người không sửa cùng lúc được).
# System call chính: mkdir, rename, (copy = open/read/write), flock.
import fcntl
import os
import shutil
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.auth import current_user, require_admin
from app.core.logger import log_action
from app.core.responses import ok
from app.core.security import (check_name, must_exist, not_root, safe_path,
                               to_rel, unique_name)
from app.services import locks, quota, trash

router = APIRouter(prefix="/api", tags=["fileops"])

TEXT_EXT = {"txt", "md", "csv", "json", "py", "c", "cpp", "h", "sh", "html",
            "css", "js", "log", "xml", "yml", "yaml", "ini"}
MAX_TEXT = 1024 * 1024  # chỉ cho sửa file text dưới 1MB


class MkdirBody(BaseModel):
    path: str = ""   # thư mục cha
    name: str


class RenameBody(BaseModel):
    path: str
    new_name: str


class PathsBody(BaseModel):
    paths: list[str]


class CopyMoveBody(BaseModel):
    paths: list[str]
    dest: str        # thư mục đích
    on_conflict: Literal["keep", "replace", "ask"] = "keep"


class TrashIdBody(BaseModel):
    id: str | None = None


class PathBody(BaseModel):
    path: str


class SaveTextBody(BaseModel):
    path: str
    content: str


def _selected(paths: list[str]) -> list[Path]:
    """Kiểm tra từng đường dẫn được chọn, bỏ mục trùng, và bỏ mục con nếu đã chọn
    cả thư mục cha của nó (vd chọn "A" và "A/b.txt" từ kết quả tìm kiếm):
    xử lý "A" là đủ, nếu không thì "A/b.txt" sẽ không còn khi tới lượt -> lỗi giữa chừng."""
    items: list[Path] = []
    for p in paths:
        t = not_root(must_exist(safe_path(p)))
        if t not in items:
            items.append(t)
    return [t for t in items if not any(o in t.parents for o in items)]


@router.post("/mkdir")
def mkdir(body: MkdirBody, user: dict = Depends(require_admin)):
    parent = must_exist(safe_path(body.path))
    if not parent.is_dir():
        raise HTTPException(400, "Thư mục cha không hợp lệ")
    target = parent / check_name(body.name)
    if target.exists():
        raise HTTPException(409, "Đã có file hoặc thư mục trùng tên")
    target.mkdir()
    log_action(user["username"], "mkdir", to_rel(target))
    return ok({"path": to_rel(target)})


@router.post("/rename")
def rename(body: RenameBody, user: dict = Depends(require_admin)):
    src = not_root(must_exist(safe_path(body.path)))
    locks.check_free(to_rel(src), user["username"])
    dst = src.parent / check_name(body.new_name)
    # samefile: trên macOS (không phân biệt hoa/thường) "a.txt" -> "A.txt" vẫn là chính file đó
    if dst.exists() and not dst.samefile(src):
        raise HTTPException(409, "Đã có file hoặc thư mục trùng tên")
    old = to_rel(src)
    os.rename(src, dst)
    log_action(user["username"], "rename", f"{old} -> {dst.name}")
    return ok({"path": to_rel(dst)})


@router.post("/delete")
def delete(body: PathsBody, user: dict = Depends(require_admin)):
    targets = _selected(body.paths)
    for t in targets:  # kiểm tra hết trước, tránh xóa được một nửa
        locks.check_free(to_rel(t), user["username"])
    done = []
    for t in targets:
        entry = trash.move_to_trash(t, user["username"])
        log_action(user["username"], "delete", entry["original"])
        done.append(entry)
    return ok({"deleted": done})


@router.get("/trash")
def trash_list(user: dict = Depends(current_user)):
    return ok(trash.list_trash())


@router.post("/trash/restore")
def trash_restore(body: TrashIdBody, user: dict = Depends(require_admin)):
    if not body.id:
        raise HTTPException(400, "Thiếu id")
    with quota.quota_lock:  # khôi phục làm tăng dung lượng Drive -> kiểm tra hạn mức
        entry = trash.get_entry(body.id)
        quota.check(entry["size"] if entry else 0, "khôi phục")
        path = trash.restore(body.id)
    log_action(user["username"], "restore", path)
    return ok({"path": path})


@router.post("/trash/delete")
def trash_delete(body: TrashIdBody, user: dict = Depends(require_admin)):
    count = trash.delete_forever(body.id)
    log_action(user["username"], "delete_forever", body.id or "ALL")
    return ok({"count": count})


def _check_dest(src: Path, dest: Path) -> None:
    if src.is_dir() and (dest == src or src in dest.parents):
        raise HTTPException(400, f"Không thể đưa '{src.name}' vào chính nó")


def _copy_or_move(body: CopyMoveBody, user: dict, action: str):
    dest = must_exist(safe_path(body.dest))
    if not dest.is_dir():
        raise HTTPException(400, "Đích phải là thư mục")
    sources = _selected(body.paths)

    conflicts = []
    for s in sources:
        _check_dest(s, dest)
        if action == "move":
            locks.check_free(to_rel(s), user["username"])
        if s.parent != dest:
            candidate = dest / s.name
            if candidate.exists():
                if body.on_conflict == "ask":
                    conflicts.append(s.name)
                elif body.on_conflict == "replace":
                    # Không cho thay thế thư mục đang chứa chính mục nguồn (vd. đưa A/A ra ngoài),
                    # nếu không sẽ xóa luôn mục nguồn -> mất dữ liệu
                    if candidate in s.parents:
                        raise HTTPException(400, f"Không thể thay thế '{s.name}' vì nó đang chứa mục cần di chuyển")
                    locks.check_free(to_rel(candidate), user["username"])

    if conflicts:
        raise HTTPException(409, f"Đã tồn tại ở đích: {', '.join(conflicts)}")

    with quota.quota_lock:  # sao chép làm tăng dung lượng -> kiểm tra hạn mức trong đoạn găng
        if action == "copy":
            quota.check(sum(quota.size_of(s) for s in sources), "sao chép")
        return _do_copy_or_move(sources, dest, body, user, action)


def _do_copy_or_move(sources: list[Path], dest: Path, body: CopyMoveBody, user: dict, action: str):
    results = []
    for s in sources:
        if action == "move" and s.parent == dest:
            results.append(to_rel(s))  # di chuyển vào chỗ cũ thì thôi
            continue
        if body.on_conflict == "replace" and s.parent != dest:
            target = dest / s.name
            if target.exists():
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
        else:
            target = unique_name(dest, s.name, s.is_dir())

        if action == "copy":
            if s.is_dir():
                shutil.copytree(s, target)
            else:
                shutil.copy2(s, target)   # copy2 giữ cả thời gian sửa đổi
        else:
            shutil.move(s, target)        # cùng ổ đĩa thì bên trong là rename()
        log_action(user["username"], action, f"{to_rel(target)}")
        results.append(to_rel(target))
    return ok({"paths": results})


@router.post("/copy")
def copy(body: CopyMoveBody, user: dict = Depends(require_admin)):
    return _copy_or_move(body, user, "copy")


@router.post("/move")
def move(body: CopyMoveBody, user: dict = Depends(require_admin)):
    return _copy_or_move(body, user, "move")


# ---------- Sửa file text có khóa ----------

def _text_file(path: str) -> Path:
    target = must_exist(safe_path(path))
    if not target.is_file() or target.suffix.lower().lstrip(".") not in TEXT_EXT:
        raise HTTPException(400, "Chỉ sửa được file văn bản (.txt, .md, .c, ...)")
    if target.stat().st_size > MAX_TEXT:
        raise HTTPException(400, "File quá lớn để sửa trên web")
    return target


@router.post("/lock")
def lock(body: PathBody, user: dict = Depends(require_admin)):
    """Mở file để sửa: lấy khóa rồi trả nội dung."""
    target = _text_file(body.path)
    info = locks.acquire(to_rel(target), user["username"])
    with open(target, encoding="utf-8", errors="replace") as f:
        fcntl.flock(f, fcntl.LOCK_SH)   # khóa đọc: ai đang ghi thì chờ
        content = f.read()
        fcntl.flock(f, fcntl.LOCK_UN)
    return ok({"path": to_rel(target), "content": content, "expires": info["expires"]})


@router.post("/unlock")
def unlock(body: PathBody, user: dict = Depends(require_admin)):
    locks.release(to_rel(safe_path(body.path)), user["username"])
    return ok()


@router.post("/save")
def save(body: SaveTextBody, user: dict = Depends(require_admin)):
    target = _text_file(body.path)
    rel = to_rel(target)
    if locks.holder(rel) != user["username"]:
        raise HTTPException(423, "Bạn chưa mở khóa file này hoặc khóa đã hết hạn")
    new_size = len(body.content.encode("utf-8"))
    if new_size > MAX_TEXT:
        raise HTTPException(400, "Nội dung quá lớn để lưu (tối đa 1MB)")
    with quota.quota_lock:  # file to ra thì cũng tính vào hạn mức
        quota.check(new_size - target.stat().st_size, "lưu file")
        with open(target, "r+", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)   # khóa ghi: không ai đọc/ghi chen vào
            f.seek(0)
            f.write(body.content)
            f.truncate()
            fcntl.flock(f, fcntl.LOCK_UN)
    locks.acquire(rel, user["username"])  # lưu xong thì gia hạn khóa
    log_action(user["username"], "edit", rel)
    return ok({"path": rel, "size": target.stat().st_size})
