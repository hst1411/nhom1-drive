# ========================================================================
# Phụ trách : TV2 – Hạnh (Duyệt thư mục và giao diện chung)
# File      : server/tests/test_browse.py
# Các phần  :
#     test_list_thu_muc_len_dau(), test_an_thung_rac(), test_sap_xep_theo_kich_thuoc()
#     test_list_khong_ton_tai(), test_info(), test_search(), test_tree()
#     test_sap_xep_ten_tieng_viet_va_chu_so()
# ========================================================================
from app.core.security import root_dir


def test_list_thu_muc_len_dau(admin):
    items = admin.get("/api/list").json()["data"]["items"]
    assert [i["name"] for i in items] == ["docs", "b.md"]


def test_an_thung_rac(admin):
    admin.post("/api/delete", json={"paths": ["b.md"]})
    names = [i["name"] for i in admin.get("/api/list").json()["data"]["items"]]
    assert ".trash" not in names and "b.md" not in names


def test_sap_xep_theo_kich_thuoc(admin):
    items = admin.get("/api/list", params={"path": "docs", "sort": "size",
                                           "order": "desc"}).json()["data"]["items"]
    assert items[0]["name"] == "sub"


def test_list_khong_ton_tai(admin):
    assert admin.get("/api/list", params={"path": "khongco"}).status_code == 404


def test_info(admin):
    d = admin.get("/api/info", params={"path": "docs/a.txt"}).json()["data"]
    assert d["size"] == 5 and d["permissions"].startswith("-r")


def test_search(admin):
    items = admin.get("/api/search", params={"q": "A.T"}).json()["data"]["items"]
    assert [i["path"] for i in items] == ["docs/a.txt"]


def test_tree(admin):
    t = admin.get("/api/tree").json()["data"]
    assert t["children"][0]["name"] == "docs"
    assert t["children"][0]["children"][0]["name"] == "sub"


def test_sap_xep_ten_tieng_viet_va_chu_so(admin):
    for ten in ["Zalo.txt", "2024.txt", "file.txt", "Ăn.txt", "an.txt", "bé.txt", "be.txt"]:
        (root_dir() / ten).write_text("x")
    items = admin.get("/api/list", params={"path": ""}).json()["data"]["items"]
    files = [i["name"] for i in items if not i["is_dir"] and i["name"] != "b.md"]
    assert files == ["2024.txt", "an.txt", "Ăn.txt", "be.txt", "bé.txt", "file.txt", "Zalo.txt"]
