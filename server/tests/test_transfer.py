# ========================================================================
# Phụ trách : TV4 – Hải Anh (Tải lên, tải xuống và kiểm thử)
# File      : server/tests/test_transfer.py
# Các phần  :
#     test_upload_nhieu_file_va_trung_ten(), test_upload_qua_dung_luong()
#     test_upload_khach_bi_chan(), test_download(), test_preview_text(), test_zip()
#     test_zip_ca_drive_bo_qua_thung_rac(), test_usage(), test_upload_vuot_han_muc()
#     test_upload_nhieu_file_cong_don_han_muc()
#     test_usage_dung_cung_cach_tinh_voi_han_muc(), test_zip_many_cung_thu_muc()
#     test_zip_many_khac_thu_muc()
#     test_zip_many_bo_muc_trung_va_ten_bat_dau_bang_gach()
#     test_zip_many_chan_duong_dan_ngoai_va_thung_rac()
#     test_zip_many_khach_duoc_tai_va_thieu_tham_so()
#     test_hai_luot_upload_cung_luc_khong_vuot_han_muc(), test_zip_many_toi_da_200_muc()
#     test_upload_bo_qua_file_an_khong_hong_ca_luot(), test_file_tam_khi_upload_bi_an()
#     test_raw_svg_html_khong_chay_duoc_script(), test_raw_anh_pdf_van_xem_truc_tiep()
#     test_zip_khong_bo_nham_file_co_chu_trash(), test_sao_chep_khong_vuot_han_muc()
#     test_khoi_phuc_tu_thung_rac_khong_vuot_han_muc()
#     test_luu_file_khong_vuot_han_muc(), test_zip_khong_di_theo_symlink_ra_ngoai()
# ========================================================================
import io
import zipfile
from pathlib import Path

from app.core.config import settings
from app.core.security import root_dir


def test_upload_nhieu_file_va_trung_ten(admin):
    files = [("files", ("x.txt", b"1", "text/plain")),
             ("files", ("b.md", b"22", "text/markdown"))]
    r = admin.post("/api/upload", data={"path": ""}, files=files)
    paths = [f["path"] for f in r.json()["data"]["files"]]
    assert paths == ["x.txt", "b (1).md"]


def test_upload_qua_dung_luong(admin, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    r = admin.post("/api/upload", data={"path": ""},
                   files=[("files", ("to.bin", b"abc", "application/octet-stream"))])
    assert r.status_code == 413
    assert not any(p.name.startswith("to.bin") for p in root_dir().iterdir())


def test_upload_khach_bi_chan(guest):
    r = guest.post("/api/upload", data={"path": ""},
                   files=[("files", ("x.txt", b"1", "text/plain"))])
    assert r.status_code == 403


def test_download(admin, guest):
    assert admin.get("/api/download", params={"path": "docs/a.txt"}).content == b"hello"
    assert guest.get("/api/download", params={"path": "docs/a.txt"}).status_code == 200
    assert admin.get("/api/download", params={"path": "docs"}).status_code == 400


def test_preview_text(admin):
    d = admin.get("/api/preview", params={"path": "b.md"}).json()["data"]
    assert d == {"kind": "text", "content": "# B", "truncated": False}


def test_zip(admin):
    r = admin.get("/api/zip", params={"path": "docs"})
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "docs/a.txt" in names


def test_zip_ca_drive_bo_qua_thung_rac(admin):
    admin.post("/api/delete", json={"paths": ["b.md"]})
    r = admin.get("/api/zip", params={"path": ""})
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert any("a.txt" in n for n in names)
    assert not any(".trash" in n for n in names)


def test_usage(admin):
    d = admin.get("/api/usage").json()["data"]
    assert d["used"] == 8 and d["files"] == 2


# ---------- Nâng cấp tháng 12 ----------

def test_upload_vuot_han_muc(admin, monkeypatch):
    # Drive mẫu đang dùng 8 byte ("hello" + "# B"); hạn mức ~10 byte
    monkeypatch.setattr(settings, "quota_mb", 10 / (1024 * 1024))
    ok_r = admin.post("/api/upload", data={"path": ""},
                      files=[("files", ("nho.txt", b"1", "text/plain"))])
    assert ok_r.status_code == 200
    r = admin.post("/api/upload", data={"path": ""},
                   files=[("files", ("to.txt", b"12345", "text/plain"))])
    assert r.status_code == 413
    assert "hạn mức" in r.json()["error"]
    assert not any(p.name.startswith("to.txt") for p in root_dir().iterdir())


def test_upload_nhieu_file_cong_don_han_muc(admin, monkeypatch):
    # Từng file đều nhỏ, nhưng cộng dồn trong cùng 1 lần tải thì vượt
    monkeypatch.setattr(settings, "quota_mb", 12 / (1024 * 1024))
    files = [("files", ("a1.txt", b"123", "text/plain")),
             ("files", ("a2.txt", b"123", "text/plain"))]
    r = admin.post("/api/upload", data={"path": ""}, files=files)
    assert r.status_code == 413
    assert (root_dir() / "a1.txt").exists() and not (root_dir() / "a2.txt").exists()


def test_usage_dung_cung_cach_tinh_voi_han_muc(admin):
    from app.api.routes.transfer import used_bytes
    assert admin.get("/api/usage").json()["data"]["used"] == used_bytes() == 8


def test_zip_many_cung_thu_muc(admin):
    r = admin.get("/api/zip-many", params=[("paths", "docs/a.txt"), ("paths", "docs/sub")])
    assert r.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "docs/a.txt" in names and "docs/sub/" in names


def test_zip_many_khac_thu_muc(admin):
    r = admin.get("/api/zip-many", params=[("paths", "b.md"), ("paths", "docs/a.txt")])
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert sorted(names) == ["b.md", "docs/a.txt"]


def test_zip_many_bo_muc_trung_va_ten_bat_dau_bang_gach(admin):
    (root_dir() / "-T.txt").write_text("x")
    r = admin.get("/api/zip-many", params=[("paths", "-T.txt"), ("paths", "-T.txt"), ("paths", "b.md")])
    assert r.status_code == 200
    assert sorted(zipfile.ZipFile(io.BytesIO(r.content)).namelist()) == ["-T.txt", "b.md"]


def test_zip_many_chan_duong_dan_ngoai_va_thung_rac(admin):
    assert admin.get("/api/zip-many", params={"paths": "../../etc/passwd"}).status_code == 403
    admin.post("/api/delete", json={"paths": ["b.md"]})
    assert admin.get("/api/zip-many", params={"paths": ".trash"}).status_code == 403


def test_zip_many_khach_duoc_tai_va_thieu_tham_so(guest):
    assert guest.get("/api/zip-many", params={"paths": "b.md"}).status_code == 200
    assert guest.get("/api/zip-many").status_code == 422


# ---------- Sửa theo góp ý review (PR #1) ----------

def test_hai_luot_upload_cung_luc_khong_vuot_han_muc(monkeypatch):
    """Hai người cùng tải lên một lúc: hạn mức 3MB, mỗi file 2MB.
    Chỉ được lưu 1 file, file còn lại phải bị chặn 413."""
    import threading
    from fastapi.testclient import TestClient
    from app.main import app

    import time
    from app.api.routes import transfer

    monkeypatch.setattr(settings, "quota_mb", 3)
    # Tính dung lượng xong thì chờ 0.3 giây, để luồng kia kịp chen vào giữa
    # (giống 2 người bấm tải lên đúng cùng lúc)
    tinh_that = transfer.used_bytes

    def tinh_cham():
        kq = tinh_that()
        time.sleep(0.3)
        return kq
    monkeypatch.setattr(transfer, "used_bytes", tinh_cham)
    data = b"x" * (2 * 1024 * 1024)
    codes = []

    def tai_len(ten):
        c = TestClient(app)
        c.post("/api/login", json={"username": "admin", "password": "123"})
        r = c.post("/api/upload", data={"path": ""},
                   files=[("files", (ten, data, "application/octet-stream"))])
        codes.append(r.status_code)

    luong = [threading.Thread(target=tai_len, args=(f"file{i}.bin",)) for i in (1, 2)]
    for t in luong:
        t.start()
    for t in luong:
        t.join()

    assert sorted(codes) == [200, 413]
    saved = [p.name for p in root_dir().iterdir() if p.name.startswith("file")]
    assert len(saved) == 1


def test_zip_many_toi_da_200_muc(admin):
    r = admin.get("/api/zip-many", params=[("paths", "b.md")] * 201)
    assert r.status_code == 400
    assert "200" in r.json()["error"]


# ---------- Rà soát sau khi gộp (21/12) ----------

def test_upload_bo_qua_file_an_khong_hong_ca_luot(admin):
    # macOS tự sinh .DS_Store trong mọi thư mục: trước đây cả lượt tải bị lỗi 400
    files = [("files", (".DS_Store", b"x", "application/octet-stream")),
             ("files", ("anh.png", b"png", "image/png"))]
    r = admin.post("/api/upload", data={"path": ""}, files=files)
    assert r.status_code == 200
    assert r.json()["data"]["skipped"] == [".DS_Store"]
    assert (root_dir() / "anh.png").exists()
    assert not (root_dir() / ".DS_Store").exists()


def test_file_tam_khi_upload_bi_an(admin, monkeypatch):
    # File đang ghi dở phải bắt đầu bằng dấu chấm để không hiện trong danh sách
    from app.api.routes import transfer
    ten_file_tam = []
    rename_that = transfer.os.rename

    def ghi_lai(src, dst):
        ten_file_tam.append(Path(src).name)
        rename_that(src, dst)

    monkeypatch.setattr(transfer.os, "rename", ghi_lai)
    admin.post("/api/upload", data={"path": ""},
               files=[("files", ("x.txt", b"1", "text/plain"))])
    assert ten_file_tam == [".x.txt.part"]


def test_raw_svg_html_khong_chay_duoc_script(admin):
    files = [("files", ("a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "image/svg+xml")),
             ("files", ("a.html", b"<script>alert(1)</script>", "text/html"))]
    admin.post("/api/upload", data={"path": ""}, files=files)
    svg = admin.get("/api/raw", params={"path": "a.svg"})
    assert svg.headers["content-security-policy"] == "sandbox"
    html = admin.get("/api/raw", params={"path": "a.html"})
    assert html.headers["content-security-policy"] == "sandbox"
    assert html.headers["content-disposition"].startswith("attachment")


def test_raw_anh_pdf_van_xem_truc_tiep(admin):
    admin.post("/api/upload", data={"path": ""},
               files=[("files", ("a.pdf", b"%PDF-1.4", "application/pdf"))])
    r = admin.get("/api/raw", params={"path": "a.pdf"})
    assert r.headers["content-disposition"].startswith("inline")
    assert "content-security-policy" not in r.headers


def test_zip_khong_bo_nham_file_co_chu_trash(admin):
    (root_dir() / "docs" / "ghi.trash.txt").write_text("giu lai", encoding="utf-8")
    r = admin.get("/api/zip", params={"path": "docs"})
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "docs/ghi.trash.txt" in names


# ---------- Hạn mức áp dụng cho mọi thao tác làm tăng dung lượng ----------
# (fixture tạo sẵn docs/a.txt 5 byte + b.md 3 byte = 8 byte)

def test_sao_chep_khong_vuot_han_muc(admin, monkeypatch):
    monkeypatch.setattr(settings, "quota_mb", 10 / (1024 * 1024))   # hạn mức 10 byte
    r = admin.post("/api/copy", json={"paths": ["docs"], "dest": "", "on_conflict": "keep"})
    assert r.status_code == 413
    assert not (root_dir() / "docs (1)").exists()
    r = admin.post("/api/copy", json={"paths": ["b.md"], "dest": "docs"})  # 8 + 3 > 10
    assert r.status_code == 413
    monkeypatch.setattr(settings, "quota_mb", 11 / (1024 * 1024))   # vừa đủ 11 byte
    assert admin.post("/api/copy", json={"paths": ["b.md"], "dest": "docs"}).status_code == 200


def test_khoi_phuc_tu_thung_rac_khong_vuot_han_muc(admin, monkeypatch):
    admin.post("/api/delete", json={"paths": ["docs"]})          # còn lại 3 byte
    admin.post("/api/upload", data={"path": ""},
               files=[("files", ("moi.txt", b"1234567", "text/plain"))])  # 3 + 7 = 10 byte
    monkeypatch.setattr(settings, "quota_mb", 10 / (1024 * 1024))
    item = admin.get("/api/trash").json()["data"][0]
    r = admin.post("/api/trash/restore", json={"id": item["id"]})  # docs 5 byte -> 15 > 10
    assert r.status_code == 413
    assert len(admin.get("/api/trash").json()["data"]) == 1        # vẫn còn trong thùng rác


def test_luu_file_khong_vuot_han_muc(admin, monkeypatch):
    monkeypatch.setattr(settings, "quota_mb", 10 / (1024 * 1024))
    admin.post("/api/lock", json={"path": "b.md"})
    r = admin.post("/api/save", json={"path": "b.md", "content": "x" * 20})
    assert r.status_code == 413
    assert (root_dir() / "b.md").read_text() == "# B"             # file không bị đổi
    assert admin.post("/api/save", json={"path": "b.md", "content": "12345"}).status_code == 200


def test_zip_khong_di_theo_symlink_ra_ngoai(admin, tmp_path):
    bi_mat = tmp_path / "bi_mat.txt"
    bi_mat.write_text("KHONG DUOC LO")
    (root_dir() / "docs" / "link").symlink_to(bi_mat)   # link trỏ ra ngoài thư mục gốc
    r = admin.get("/api/zip", params={"path": "docs"})
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert all(b"KHONG DUOC LO" not in z.read(n) for n in z.namelist() if not n.endswith("/"))
