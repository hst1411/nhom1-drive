# Phân công nhiệm vụ – Nhóm 1

Ứng dụng quản trị file trên nền web, môn Hệ điều hành ET4290.

| Thành viên | Vai trò | Số file phụ trách | Số test tự động |
|---|---|---|---|
| **TV1 – Phạm Hằng** | Nền tảng và bảo mật | 13 | 12 |
| **TV2 – Hạnh** | Duyệt thư mục và giao diện chung | 5 | 7 |
| **TV3 – Anh Thư** | Thao tác file | 5 | 14 |
| **TV4 – Hải Anh** | Tải lên, tải xuống và kiểm thử | 4 | 18 |
| | **Tổng** | **27** | **51** |

Mỗi file code đều ghi ở dòng đầu: người phụ trách, đường dẫn file và các phần (hàm, API) trong file.
Lịch sử commit cũng chia theo thành viên: mỗi commit bắt đầu bằng `TVx (Tên) –`, xem bằng
`git log --oneline`.

---

## TV1 – Phạm Hằng: Nền tảng và bảo mật

**File phụ trách**

| Loại | File |
|---|---|
| Server | `server/app/main.py`, `server/app/core/config.py`, `server/app/core/security.py`, `server/app/core/auth.py`, `server/app/core/logger.py`, `server/app/core/responses.py`, `server/app/services/seed.py`, `server/app/api/routes/auth.py`, `server/app/api/routes/health.py`, `server/users.json` |
| Giao diện | `web/js/api.js` |
| Test | `server/tests/test_security.py`, `server/tests/test_health.py` |
| Khác | `run.sh`, `docs/foundation-and-security.md` (hướng dẫn cài đặt) |

**Chức năng**

1. Khung server FastAPI, cấu hình đọc từ `.env`, quy ước trả JSON `{ok, data | error}` cho cả nhóm.
2. `safe_path()`: mọi đường dẫn người dùng gửi lên đều bị giữ trong thư mục gốc, chặn `../../etc`.
3. Đăng nhập 2 loại tài khoản (admin sửa được, khách chỉ xem), phiên đăng nhập bằng cookie.
4. Nhật ký hoạt động: ghi mọi thao tác sửa đổi vào file, khóa bằng `flock` để các dòng không chèn lẫn.

**Nâng cấp**

- Mật khẩu băm PBKDF2 có salt, lưu trong `users.json` thay vì viết thẳng trong code.
- Đăng nhập sai 5 lần thì khóa tài khoản 60 giây.

**API:** `POST /api/login`, `POST /api/logout`, `GET /api/me`, `GET /api/logs`, `GET /health`

**Kiến thức Hệ điều hành:** mutex (`threading.Lock`) bảo vệ bảng phiên đăng nhập; khóa file `flock`; `resolve()` giải đường dẫn tương đối và symlink.

---

## TV2 – Hạnh: Duyệt thư mục và giao diện chung

**File phụ trách**

| Loại | File |
|---|---|
| Server | `server/app/api/routes/browse.py` |
| Giao diện | `web/index.html`, `web/css/style.css`, `web/js/browse.js` |
| Test | `server/tests/test_browse.py` |

**Chức năng**

1. Liệt kê thư mục, sắp xếp theo tên, kích thước, ngày sửa; thư mục luôn lên đầu.
2. Xem chi tiết file: kích thước, quyền `rwx`, chủ sở hữu, inode, thời gian.
3. Tìm kiếm theo tên trong toàn Drive; cây thư mục bên trái.
4. Khung giao diện chung (`App`): các thành viên khác thêm nút qua `App.registerAction()`, không sửa file của TV2.

**Nâng cấp**

- Chuyển đổi xem dạng danh sách / dạng lưới.
- Lọc theo loại file: ảnh, tài liệu, code.
- Cây thư mục bấm để thu gọn / mở rộng; thu gọn thanh bên.
- Sắp xếp tên theo thứ tự chữ cái tiếng Việt.

**API:** `GET /api/list`, `GET /api/info`, `GET /api/search`, `GET /api/tree`

**Kiến thức Hệ điều hành:** `os.scandir` (system call `getdents`), `stat`, inode, chuỗi quyền `-rw-r--r--`.

---

## TV3 – Anh Thư: Thao tác file

**File phụ trách**

| Loại | File |
|---|---|
| Server | `server/app/api/routes/fileops.py`, `server/app/services/locks.py`, `server/app/services/trash.py` |
| Giao diện | `web/js/fileops.js` |
| Test | `server/tests/test_fileops.py` |

**Chức năng**

1. Tạo thư mục, đổi tên, sao chép, di chuyển.
2. Thùng rác: xóa tạm, khôi phục về đúng chỗ cũ, xóa vĩnh viễn.
3. Sửa file văn bản trên web có khóa: người thứ hai mở cùng file bị chặn (mã 423).

**Nâng cấp**

- Kéo thả file vào một thư mục trong bảng để di chuyển.
- Khi trùng tên, hỏi "Thay thế / Giữ cả hai".
- Tự xóa vĩnh viễn mục trong thùng rác quá 30 ngày.

**API:** `POST /api/mkdir`, `/api/rename`, `/api/delete`, `/api/copy`, `/api/move`, `/api/lock`, `/api/save`, `/api/unlock`, `GET /api/trash`, `POST /api/trash/restore`, `POST /api/trash/delete`

**Kiến thức Hệ điều hành:** `rename` (xóa vào thùng rác chỉ là đổi chỗ), `mkdir`, khóa đọc chung / khóa ghi riêng bằng `flock`, mutex cho bảng khóa và thùng rác.

---

## TV4 – Hải Anh: Tải lên, tải xuống và kiểm thử

**File phụ trách**

| Loại | File |
|---|---|
| Server | `server/app/api/routes/transfer.py` |
| Giao diện | `web/js/transfer.js` |
| Test | `server/tests/test_transfer.py`, `server/tests/conftest.py` (khung kiểm thử dùng chung) |

**Chức năng**

1. Tải lên nhiều file, cả thư mục, kéo thả, có thanh tiến độ; ghi ra file `.part` rồi mới đổi tên.
2. Tải xuống, xem trước ảnh, PDF, video, file văn bản.
3. Tải thư mục dạng `.zip`, nén bằng tiến trình con.
4. Thanh dung lượng theo loại file.

**Nâng cấp**

- Chặn tải lên khi Drive vượt hạn mức 1GB; mutex để hai người tải lên cùng lúc không vượt hạn mức.
- Chọn nhiều mục rồi tải chung 1 file `.zip` (tối đa 200 mục).

**Kiểm thử tích hợp**

- Gộp code cả nhóm, chạy 51 test tự động và 37 ca bấm thử trên trình duyệt (Ubuntu 22.04 và 24.04).
- Tìm và sửa lỗi giao diện TV2 (không bấm chọn được file, mất CSS nền, tràn ngang trên điện thoại).
- Tìm và sửa lỗi "Thay thế" của TV3 làm mất dữ liệu khi thư mục đích chứa mục nguồn.
- Sửa test cho khớp đăng nhập mới của TV1; thêm `zip` vào hướng dẫn cài trên Ubuntu.

**API:** `POST /api/upload`, `GET /api/download`, `GET /api/raw`, `GET /api/preview`, `GET /api/zip`, `GET /api/zip-many`, `GET /api/usage`

**Kiến thức Hệ điều hành:** `fork` + `exec` + `waitpid` (nén zip), `rename` nguyên tử (ghi file an toàn), `statvfs` (dung lượng ổ đĩa), mutex và vùng găng (hạn mức khi tải lên cùng lúc).
