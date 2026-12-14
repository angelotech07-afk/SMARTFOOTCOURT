import json
import os
from pathlib import Path
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient

# Point tests to an isolated temporary SQLite DB before importing app modules
TEST_DB_FILE = Path(tempfile.gettempdir()) / "smartcanteen_test.db"
if TEST_DB_FILE.exists():
    TEST_DB_FILE.unlink()

os.environ["USE_SQLITE_FALLBACK"] = "true"
os.environ["SQLITE_FALLBACK_URL"] = f"sqlite:///{TEST_DB_FILE.as_posix()}"
os.environ["RAZORPAY_KEY_ID"] = ""
os.environ["RAZORPAY_KEY_SECRET"] = ""
TEST_ML_DIR = Path(tempfile.gettempdir()) / "smartcanteen_test_ml"
TEST_ML_DIR.mkdir(parents=True, exist_ok=True)
os.environ["ML_MODELS_DIR"] = str(TEST_ML_DIR)

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
get_settings.cache_clear()

from main import app  # noqa: E402
from database.seed import seed_database  # noqa: E402

seed_database()
# Run seed a second time to verify strict idempotency (no duplicate food items)
seed_database()

client = TestClient(app)


def _login(email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_roles():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    reg = client.post(
        "/api/auth/register",
        json={
            "email": "newstudent@smartcanteen.edu",
            "full_name": "Kiran Patel",
            "password": "Password@123",
            "roll_number": "CS2024999",
            "department": "Computer Science",
            "year_of_study": 3,
        },
    )
    assert reg.status_code == 201, reg.text
    stu_token = reg.json()["access_token"]

    assert client.get("/api/staff/orders", headers=_headers(stu_token)).status_code == 403
    assert client.get("/api/admin/overview", headers=_headers(stu_token)).status_code == 403

    staff_token = _login("staff@smartcanteen.edu", "Staff@123")
    assert client.get("/api/admin/overview", headers=_headers(staff_token)).status_code == 403
    assert client.get("/api/staff/orders", headers=_headers(staff_token)).status_code == 200

    admin_token = _login("admin@smartcanteen.edu", "Admin@123")
    ov = client.get("/api/admin/overview", headers=_headers(admin_token))
    assert ov.status_code == 200
    assert ov.json()["total_students"] >= 4


def test_expanded_menu_catalogue_filters_search_and_sort():
    cats = client.get("/api/menu/categories").json()
    assert len(cats) == 12
    cat_names = {c["name"] for c in cats}
    expected_cats = {
        "Breakfast",
        "Lunch & Meals",
        "Snacks & Street Food",
        "Puffs & Bakery",
        "Mixtures & Savouries",
        "Biscuits & Cookies",
        "Fresh Juices",
        "Milkshakes & Cold Coffee",
        "Hot Beverages",
        "Cold Drinks",
        "Ice Creams & Desserts",
        "Evening Specials",
    }
    assert cat_names == expected_cats

    all_items = client.get("/api/menu/items").json()
    assert 130 <= len(all_items) <= 165
    assert len(all_items) == 148
    names = [i["name"] for i in all_items]
    assert len(names) == len(set(names)), "Duplicate food items detected!"

    # Verify all 148 items have unique real local food photograph paths
    image_urls = [i["image_url"] for i in all_items]
    assert len(image_urls) == len(set(image_urls)) == 148
    for url in image_urls:
        assert url.startswith("/images/foods/") and url.endswith(".jpg"), f"Invalid food photo URL: {url}"
        assert (ROOT_DIR / "frontend" / "public" / url.lstrip("/")).is_file(), f"Missing image file: {url}"

    for required_name in [
        "Idli", "Puttu and Kadala Curry", "Bread Omelette",
        "Full Meals", "Chicken Biryani", "Egg Biryani", "Veg Biryani", "Parotta and Salna",
        "Samosa", "Paneer Tikka Roll", "Veg Puff", "Egg Puff", "Chicken Puff",
        "Kerala Mixture", "Oreo", "Watermelon Juice", "KitKat Shake", "Filter Coffee",
        "Buttermilk", "Falooda", "Pani Puri", "Shawarma", "Chicken Kothu Parotta",
    ]:
        match = next((i for i in all_items if i["name"] == required_name), None)
        assert match is not None, f"Missing item: {required_name}"
        assert match["image_url"].startswith("/images/foods/")

    # Dietary filters: VEG, NON_VEG, EGG
    veg_items = client.get("/api/menu/items?food_type=VEG").json()
    nonveg_items = client.get("/api/menu/items?food_type=NON_VEG").json()
    egg_items = client.get("/api/menu/items?food_type=EGG").json()
    assert len(veg_items) + len(nonveg_items) + len(egg_items) == len(all_items)
    assert all(i["food_type"] == "VEG" for i in veg_items)
    assert all(i["food_type"] == "NON_VEG" for i in nonveg_items)
    assert all(i["food_type"] == "EGG" for i in egg_items)
    assert len(nonveg_items) >= 8
    assert len(egg_items) >= 6

    # Category & cross-tagged Evening Specials filter
    evening_cat = next(c for c in cats if c["name"] == "Evening Specials")
    evening_items = client.get(f"/api/menu/items?category_id={evening_cat['id']}").json()
    assert len(evening_items) == 12

    snacks_cat = next(c for c in cats if c["name"] == "Snacks & Street Food")
    snacks_items = client.get(f"/api/menu/items?category_id={snacks_cat['id']}").json()
    assert len(snacks_items) >= 24

    # Price filters
    under_30 = client.get("/api/menu/items?price_range=under_30").json()
    assert len(under_30) > 0 and all(float(i["price"]) < 30 for i in under_30)

    mid_30_60 = client.get("/api/menu/items?price_range=30_to_60").json()
    assert len(mid_30_60) > 0 and all(30 <= float(i["price"]) <= 60 for i in mid_30_60)

    above_100 = client.get("/api/menu/items?price_range=above_100").json()
    assert len(above_100) > 0 and all(float(i["price"]) > 100 for i in above_100)

    # Combined simultaneous filters: VEG + Snacks & Street Food + 30_to_60 + max_prep_time=10 + available
    combo = client.get(
        f"/api/menu/items?category_id={snacks_cat['id']}&food_type=VEG&price_range=30_to_60&max_prep_time=10&availability=available"
    ).json()
    assert len(combo) > 0
    assert all(
        i["food_type"] == "VEG"
        and 30 <= float(i["price"]) <= 60
        and i["prep_time_minutes"] <= 10
        and i["is_available"]
        for i in combo
    )

    # Search by subcategory
    sub_search = client.get("/api/menu/items?search=Kerala%20Breakfast").json()
    assert any(i["name"] == "Puttu and Kadala Curry" for i in sub_search)

    # Sorting checks
    asc = client.get("/api/menu/items?sort_by=price_asc").json()
    assert [float(i["price"]) for i in asc] == sorted(float(i["price"]) for i in asc)

    desc = client.get("/api/menu/items?sort_by=price_desc").json()
    assert [float(i["price"]) for i in desc] == sorted((float(i["price"]) for i in desc), reverse=True)

    alpha = client.get("/api/menu/items?sort_by=alphabetical").json()
    assert [i["name"].lower() for i in alpha] == sorted(i["name"].lower() for i in alpha)


def test_admin_menu_crud_with_subcategory_food_type_and_availability():
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")
    stu_token = _login("student@smartcanteen.edu", "Student@123")
    cats = client.get("/api/menu/categories").json()
    breakfast_cat = next(c for c in cats if c["name"] == "Breakfast")

    create_resp = client.post(
        "/api/menu/items",
        headers=_headers(admin_token),
        json={
            "category_id": breakfast_cat["id"],
            "subcategory": "Bread & Eggs",
            "name": "Test Egg Dosa",
            "description": "Crispy dosa topped with spiced beaten egg",
            "price": "70.00",
            "prep_time_minutes": 8,
            "is_available": True,
            "food_type": "EGG",
            "is_featured": True,
            "initial_stock": 30,
            "daily_prepared_qty": 30,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    assert created["food_type"] == "EGG"
    assert created["is_veg"] is False
    assert created["is_featured"] is True
    assert created["subcategory"] == "Bread & Eggs"
    item_id = created["id"]

    # Disable availability and ensure student cannot order unavailable item
    upd = client.put(
        f"/api/menu/items/{item_id}",
        headers=_headers(admin_token),
        json={"price": "75.00", "is_available": False},
    )
    assert upd.status_code == 200
    assert float(upd.json()["price"]) == 75.0
    assert upd.json()["is_available"] is False

    unavail_list = client.get("/api/menu/items?availability=unavailable").json()
    assert any(i["id"] == item_id for i in unavail_list)

    bad_order = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": item_id, "quantity": 1}]},
    )
    assert bad_order.status_code == 400

    dele = client.delete(f"/api/menu/items/{item_id}", headers=_headers(admin_token))
    assert dele.status_code == 200
    assert dele.json()["deleted"] is True


def test_full_order_payment_qr_and_websocket_flow():
    stu_token = _login("student@smartcanteen.edu", "Student@123")
    staff_token = _login("staff@smartcanteen.edu", "Staff@123")

    items = client.get("/api/menu/items?available_only=true").json()
    pani_puri = next(i for i in items if i["name"] == "Pani Puri")
    oreo_shake = next(i for i in items if i["name"] == "Oreo Shake")

    # 1. Create order -> Awaiting Payment (not visible to kitchen, no pickup token, no QR)
    ord_resp = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={
            "items": [
                {"food_item_id": pani_puri["id"], "quantity": 2},
                {"food_item_id": oreo_shake["id"], "quantity": 1},
            ],
            "notes": "Extra spicy mint water",
        },
    )
    assert ord_resp.status_code == 201, ord_resp.text
    order = ord_resp.json()
    assert order["status"] == "Awaiting Payment"
    assert float(order["subtotal"]) == 160.0
    assert float(order["tax_amount"]) == 8.0
    assert float(order["total_amount"]) == 168.0
    assert order["qr_token"] is None
    assert order["pickup_token"] is None
    assert order["pickup_lane"] is None

    # Unpaid order cannot appear on staff kitchen queue and cannot be collected
    kitchen_before = client.get("/api/staff/orders", headers=_headers(staff_token)).json()
    assert not any(o["id"] == order["id"] for o in kitchen_before)
    assert (
        client.post(
            "/api/staff/pickup/collect",
            headers=_headers(staff_token),
            json={"order_id": order["id"], "collection_method": "TOKEN"},
        ).status_code
        == 400
    )

    # Deprecated manual staff status / packing / student self-collection routes return 410 Gone
    assert (
        client.patch(
            f"/api/staff/orders/{order['id']}/status",
            headers=_headers(staff_token),
            json={"status": "Accepted"},
        ).status_code
        == 410
    )
    assert (
        client.patch(
            f"/api/staff/orders/{order['id']}/items/{order['items'][0]['id']}/checklist",
            headers=_headers(staff_token),
            json={"is_prepared": True, "is_packed": True},
        ).status_code
        == 410
    )
    assert (
        client.post(
            f"/api/staff/orders/{order['id']}/pack-ready",
            headers=_headers(staff_token),
            json={"mark_all_items_verified": True},
        ).status_code
        == 410
    )
    assert (
        client.post(
            f"/api/orders/{order['id']}/confirm-collection",
            headers=_headers(stu_token),
        ).status_code
        == 400
    )

    # 2. Failed payment cancels order without token or QR
    fail_ord = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": pani_puri["id"], "quantity": 1}]},
    ).json()
    init_fail = client.post(
        "/api/payments/initiate",
        headers=_headers(stu_token),
        json={"order_id": fail_ord["id"]},
    ).json()
    fail_resp = client.post(
        "/api/payments/fail",
        headers=_headers(stu_token),
        json={"order_id": fail_ord["id"], "razorpay_order_id": init_fail["razorpay_order_id"], "reason": "User cancelled"},
    )
    assert fail_resp.status_code == 200
    assert fail_resp.json()["status"] == "Cancelled"
    assert fail_resp.json()["qr_token"] is None
    assert fail_resp.json()["pickup_token"] is None

    # 3. Valid simulated payment -> Paid + Rack Token + Signed QR + automatic Kitchen receipt
    init_ok = client.post(
        "/api/payments/initiate",
        headers=_headers(stu_token),
        json={"order_id": order["id"]},
    )
    assert init_ok.status_code == 200
    init_data = init_ok.json()
    sim_pid, sim_sig = init_data["simulation_signature_preview"].split("|", 1)

    with client.websocket_connect(f"/ws/orders/student?token={stu_token}") as stu_ws, \
         client.websocket_connect(f"/ws/orders/staff?token={staff_token}") as staff_ws:
        assert stu_ws.receive_json()["event"] == "connected"
        assert staff_ws.receive_json()["event"] == "connected"

        bad_verify = client.post(
            "/api/payments/verify",
            headers=_headers(stu_token),
            json={
                "order_id": order["id"],
                "razorpay_order_id": init_data["razorpay_order_id"],
                "razorpay_payment_id": sim_pid,
                "razorpay_signature": "tampered_sig",
            },
        )
        assert bad_verify.status_code == 400

        ok_verify = client.post(
            "/api/payments/verify",
            headers=_headers(stu_token),
            json={
                "order_id": order["id"],
                "razorpay_order_id": init_data["razorpay_order_id"],
                "razorpay_payment_id": sim_pid,
                "razorpay_signature": sim_sig,
            },
        )
        assert ok_verify.status_code == 200, ok_verify.text
        paid = ok_verify.json()
        assert paid["status"] == "Paid"
        assert paid["pickup_token"] is not None
        assert paid["pickup_lane"] in ("A", "B", "C", "D")
        assert paid["pickup_rack"] == f"Rack {paid['pickup_lane']}"
        assert paid["qr_token"] is not None
        assert paid["qr_token"]["qr_image_base64"].startswith("data:image/png;base64,")
        token_code = paid["qr_token"]["token_code"]
        qr_payload = json.dumps(
            {
                "t": token_code,
                "o": paid["order_number"],
                "s": paid["qr_token"]["qr_signature"],
            },
            separators=(",", ":"),
        )

        assert stu_ws.receive_json()["event"] == "order_confirmed"
        staff_ev = staff_ws.receive_json()
        assert staff_ev["event"] == "order_confirmed"
        assert staff_ev["order"]["id"] == order["id"]
        assert staff_ev["order"]["status"] == "Paid"
        assert staff_ws.receive_json()["event"] == "display_board_updated"

        # Immediately appears in Staff Kitchen Orders without manual buttons
        uncollected_list = client.get(
            "/api/staff/orders?collection_state=uncollected",
            headers=_headers(staff_token),
        ).json()
        assert any(o["id"] == order["id"] and o["status"] == "Paid" for o in uncollected_list)

        # Duplicate payment blocked
        assert (
            client.post(
                "/api/payments/initiate",
                headers=_headers(stu_token),
                json={"order_id": order["id"]},
            ).status_code
            == 409
        )

        # Invalid/tampered QR blocked
        tampered_qr = client.post(
            "/api/staff/qr/verify",
            headers=_headers(staff_token),
            json={"qr_payload": qr_payload[:-4] + "0000", "mark_completed": False},
        )
        assert tampered_qr.status_code == 200
        assert tampered_qr.json()["valid"] is False

        # Preview QR scan (mark_completed=False) validates parcel & rack WITHOUT auto-completing
        preview_qr = client.post(
            "/api/staff/qr/verify",
            headers=_headers(staff_token),
            json={"qr_payload": qr_payload, "mark_completed": False},
        )
        assert preview_qr.json()["valid"] is True
        assert preview_qr.json()["order"]["status"] == "Paid"
        assert preview_qr.json()["order"]["pickup_token"] == paid["pickup_token"]

        # Explicit Staff Handover Confirm completes collection (Paid -> Collected)
        good_qr = client.post(
            "/api/staff/qr/verify",
            headers=_headers(staff_token),
            json={"token_code": token_code, "mark_completed": True},
        )
        assert good_qr.json()["valid"] is True
        done = good_qr.json()["order"]
        assert done["status"] == "Collected"
        assert done["collected_at"] is not None
        assert done["collected_by_name"] is not None
        assert done["collection_method"] == "QR"
        assert stu_ws.receive_json()["event"] == "order_collected"
        assert staff_ws.receive_json()["event"] == "order_collected"

        # Duplicate QR scan / confirm blocked
        dup_qr = client.post(
            "/api/staff/qr/verify",
            headers=_headers(staff_token),
            json={"token_code": token_code, "mark_completed": True},
        )
        assert dup_qr.json()["valid"] is False

        dup_lookup = client.get(
            f"/api/staff/pickup/lookup?query={paid['pickup_token']}",
            headers=_headers(staff_token),
        )
        assert dup_lookup.json()["valid"] is False

    # Student & Staff history verification
    assert not any(o["id"] == order["id"] for o in client.get("/api/orders/my/active", headers=_headers(stu_token)).json())
    assert any(o["id"] == order["id"] and o["status"] == "Collected" for o in client.get("/api/orders/my", headers=_headers(stu_token)).json())
    assert any(o["id"] == order["id"] and o["status"] == "Collected" for o in client.get("/api/staff/orders?collection_state=collected", headers=_headers(staff_token)).json())


def test_analytics_and_ml_endpoints():
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")

    dash = client.get("/api/analytics/dashboard", headers=_headers(admin_token))
    assert dash.status_code == 200
    assert len(dash.json()["daily_revenue"]) == 14

    train_resp = client.post("/api/analytics/ml/train", headers=_headers(admin_token))
    assert train_resp.status_code == 200
    ml = train_resp.json()
    assert ml["status"] == "trained"
    assert len(ml["demand_predictions"]) == 148

    insights = client.get("/api/analytics/ml/insights", headers=_headers(admin_token))
    assert insights.status_code == 200
    assert len(insights.json()["wastage"]["recommendations"]) == 148


def test_complaints_feedback_permissions_history_and_notifications():
    from io import BytesIO
    from PIL import Image

    stu_token = _login("student@smartcanteen.edu", "Student@123")
    priya_token = _login("priya@smartcanteen.edu", "Student@123")
    staff1_token = _login("staff@smartcanteen.edu", "Staff@123")
    staff2_token = _login("chef@smartcanteen.edu", "Staff@123")
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")

    # 1. Attachment upload validation (reject non-images & corrupted bytes; accept valid PNG)
    bad_ext = client.post(
        "/api/complaints/upload-attachment",
        headers=_headers(stu_token),
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    bad_bytes = client.post(
        "/api/complaints/upload-attachment",
        headers=_headers(stu_token),
        files={"file": ("fake.jpg", b"not-a-real-jpeg", "image/jpeg")},
    )
    assert bad_bytes.status_code == 400

    buf = BytesIO()
    Image.new("RGB", (120, 80), color=(220, 90, 40)).save(buf, format="PNG")
    buf.seek(0)
    ok_upload = client.post(
        "/api/complaints/upload-attachment",
        headers=_headers(stu_token),
        files={"file": ("proof.png", buf.read(), "image/png")},
    )
    assert ok_upload.status_code == 200, ok_upload.text
    att_url = ok_upload.json()["attachment_url"]
    assert att_url.startswith("/static/uploads/cmp_")

    # 2. Student links own order; cannot link another student's order
    stu_orders = client.get("/api/orders/my", headers=_headers(stu_token)).json()
    menu_item = client.get("/api/menu/items?available_only=true").json()[0]
    priya_created = client.post(
        "/api/orders",
        headers=_headers(priya_token),
        json={"items": [{"food_item_id": menu_item["id"], "quantity": 1}]},
    )
    assert priya_created.status_code == 201, priya_created.text
    priya_orders = client.get("/api/orders/my", headers=_headers(priya_token)).json()
    assert len(stu_orders) >= 1 and len(priya_orders) >= 1

    cross_order = client.post(
        "/api/complaints",
        headers=_headers(stu_token),
        json={
            "category": "Order Delay",
            "order_id": priya_orders[0]["id"],
            "subject": "Order delay test",
            "description": "Trying to link another student's order should be blocked.",
        },
    )
    assert cross_order.status_code == 403

    created_resp = client.post(
        "/api/complaints",
        headers=_headers(stu_token),
        json={
            "category": "Food Quality",
            "order_id": stu_orders[0]["id"],
            "subject": "Cold Veg Biryani delivered at counter",
            "description": "The biryani packet collected was lukewarm and lacked raita.",
            "attachment_url": att_url,
        },
    )
    assert created_resp.status_code == 201, created_resp.text
    comp = created_resp.json()
    comp_id = comp["id"]
    assert comp["complaint_code"].startswith("CMP-")
    assert comp["status"] == "SUBMITTED"
    assert comp["attachment_url"] == att_url
    assert len(comp["history"]) == 1

    # 3. Strict RBAC checks
    assert client.get(f"/api/complaints/{comp_id}", headers=_headers(priya_token)).status_code == 403
    assert client.get(f"/api/complaints/{comp_id}", headers=_headers(staff1_token)).status_code == 403
    assert client.get(f"/api/complaints/{comp_id}", headers=_headers(staff2_token)).status_code == 403
    assert client.get("/api/complaints/admin/all", headers=_headers(stu_token)).status_code == 403
    assert (
        client.patch(
            f"/api/complaints/{comp_id}/admin-manage",
            headers=_headers(stu_token),
            json={"status": "RESOLVED"},
        ).status_code
        == 403
    )

    # 4. Admin assigns to staff1 (Rajesh Kumar), updates to UNDER_REVIEW, responds
    staff_users = client.get("/api/admin/users?role=staff", headers=_headers(admin_token)).json()
    staff1 = next(u for u in staff_users if u["email"] == "staff@smartcanteen.edu")

    mgr1 = client.patch(
        f"/api/complaints/{comp_id}/admin-manage",
        headers=_headers(admin_token),
        json={
            "status": "UNDER_REVIEW",
            "assigned_staff_id": staff1["id"],
            "admin_response": "Assigned to Counter A supervisor for immediate verification.",
        },
    )
    assert mgr1.status_code == 200, mgr1.text
    assert mgr1.json()["status"] == "UNDER_REVIEW"
    assert mgr1.json()["assigned_staff_id"] == staff1["id"]

    # Assigned staff can view & update to IN_PROGRESS; unassigned chef still blocked (403)
    assert client.get(f"/api/complaints/{comp_id}", headers=_headers(staff2_token)).status_code == 403
    assigned_list = client.get("/api/complaints/assigned", headers=_headers(staff1_token)).json()
    assert any(c["id"] == comp_id for c in assigned_list)

    stf_upd = client.patch(
        f"/api/complaints/{comp_id}/staff-update",
        headers=_headers(staff1_token),
        json={"status": "IN_PROGRESS", "resolution_notes": "Preparing fresh hot replacement portion."},
    )
    assert stf_upd.status_code == 200
    assert stf_upd.json()["status"] == "IN_PROGRESS"

    # 5. Student posts follow-up message; Admin marks RESOLVED
    follow_up = client.post(
        f"/api/complaints/{comp_id}/messages",
        headers=_headers(stu_token),
        json={"message": "Thank you, I am waiting near Counter A."},
    )
    assert follow_up.status_code == 201
    assert len(follow_up.json()["messages"]) == 1

    resolved = client.patch(
        f"/api/complaints/{comp_id}/admin-manage",
        headers=_headers(admin_token),
        json={
            "status": "RESOLVED",
            "resolution_notes": "Fresh hot biryani with raita handed over to student.",
        },
    )
    assert resolved.status_code == 200
    res_data = resolved.json()
    assert res_data["status"] == "RESOLVED"
    assert res_data["resolved_at"] is not None
    action_types = [h["action_type"] for h in res_data["history"]]
    assert "SUBMITTED" in action_types
    assert "STAFF_ASSIGNED" in action_types
    assert "STATUS_CHANGED" in action_types
    assert "ADMIN_RESPONSE" in action_types
    assert "FOLLOW_UP_MESSAGE" in action_types

    # 6. Student notifications & read-all
    notifs = client.get("/api/notifications/my", headers=_headers(stu_token)).json()
    assert notifs["unread_count"] >= 2
    assert any(comp["complaint_code"] in n["title"] for n in notifs["items"])
    assert client.post("/api/notifications/read-all", headers=_headers(stu_token)).status_code == 200
    notifs_after = client.get("/api/notifications/my", headers=_headers(stu_token)).json()
    assert notifs_after["unread_count"] == 0

    # 7. Separate General Feedback & Ratings + Admin Complaint Analytics
    fb_resp = client.post(
        "/api/feedback",
        headers=_headers(stu_token),
        json={
            "order_id": stu_orders[0]["id"],
            "category": "Food Taste & Quality",
            "overall_rating": 5,
            "food_quality_rating": 5,
            "service_speed_rating": 4,
            "comment": "Quick counter response and great masala dosa overall.",
        },
    )
    assert fb_resp.status_code == 201, fb_resp.text
    assert len(client.get("/api/feedback/my", headers=_headers(stu_token)).json()) >= 1
    assert len(client.get("/api/feedback/admin/all", headers=_headers(admin_token)).json()) >= 1

    ana = client.get("/api/complaints/admin/analytics", headers=_headers(admin_token)).json()
    assert ana["total_complaints"] >= 1
    assert ana["resolved_complaints"] >= 1
    assert ana["most_common_category"] == "Food Quality"
    assert ana["total_feedbacks"] >= 1
    assert ana["average_overall_rating"] >= 1.0


def test_multi_lane_tokens_handover_admin_racks_and_100_concurrent_orders():
    from concurrent.futures import ThreadPoolExecutor
    from app.database.session import SessionLocal
    from app.models.order import Order

    stu_token = _login("student@smartcanteen.edu", "Student@123")
    staff_token = _login("staff@smartcanteen.edu", "Staff@123")
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")
    stu_profile = client.get("/api/auth/me", headers=_headers(stu_token)).json()

    menu_items = client.get("/api/menu/items").json()
    hot_item = next((m for m in menu_items if "dosa" in m["name"].lower()), menu_items[0])
    cold_item = next(
        (m for m in menu_items if m["id"] != hot_item["id"] and ("juice" in m["name"].lower() or "ice" in m["name"].lower() or "coffee" in m["name"].lower())),
        menu_items[1],
    )
    for item_id in (hot_item["id"], cold_item["id"]):
        inv_resp = client.put(
            f"/api/menu/items/{item_id}",
            headers=_headers(admin_token),
            json={"current_stock": 600, "daily_prepared_qty": 600, "is_available": True},
        )
        assert inv_resp.status_code == 200, inv_resp.text

    def _create_and_pay_one(idx: int, pay: bool = True, items_override=None):
        order_resp = client.post(
            "/api/orders",
            headers=_headers(stu_token),
            json={
                "items": items_override
                or [{"food_item_id": hot_item["id"], "quantity": 1}],
                "notes": f"Parallel batch #{idx}",
            },
        )
        assert order_resp.status_code == 201, order_resp.text
        ord_data = order_resp.json()
        if not pay:
            return ord_data

        init_resp = client.post(
            "/api/payments/initiate",
            headers=_headers(stu_token),
            json={"order_id": ord_data["id"]},
        )
        assert init_resp.status_code == 200, init_resp.text
        init = init_resp.json()
        sim_pid, sim_sig = init["simulation_signature_preview"].split("|", 1)
        ver_resp = client.post(
            "/api/payments/verify",
            headers=_headers(stu_token),
            json={
                "order_id": ord_data["id"],
                "razorpay_order_id": init["razorpay_order_id"],
                "razorpay_payment_id": sim_pid,
                "razorpay_signature": sim_sig,
            },
        )
        assert ver_resp.status_code == 200, ver_resp.text
        return ver_resp.json()

    # 1. Failed / unpaid order MUST NOT receive a pickup token or lookup result
    unpaid = _create_and_pay_one(0, pay=False)
    assert unpaid["pickup_token"] is None
    assert unpaid["pickup_lane"] is None
    assert (
        client.get(
            f"/api/staff/pickup/lookup?query={unpaid['order_number']}",
            headers=_headers(staff_token),
        ).json()["valid"]
        is False
    )

    # 2. Admin configures 1, 2, 3, and 4 active pickup racks
    assert client.put("/api/admin/pickup/lanes", headers=_headers(admin_token), json={"active_lane_count": 1}).status_code == 200
    one_rack_order = _create_and_pay_one(1, pay=True)
    assert one_rack_order["pickup_lane"] == "A"
    assert one_rack_order["pickup_rack"] == "Rack A"

    assert client.put("/api/admin/pickup/lanes", headers=_headers(admin_token), json={"active_lane_count": 2}).status_code == 200
    two_lane_orders = [_create_and_pay_one(10 + i, pay=True) for i in range(4)]
    assert all(o["pickup_lane"] in ("A", "B") for o in two_lane_orders)

    assert client.put("/api/admin/pickup/lanes", headers=_headers(admin_token), json={"active_lane_count": 3}).status_code == 200
    three_lane_orders = [_create_and_pay_one(20 + i, pay=True) for i in range(3)]
    assert {o["pickup_lane"] for o in three_lane_orders}.issubset({"A", "B", "C"})

    assert client.put("/api/admin/pickup/lanes", headers=_headers(admin_token), json={"active_lane_count": 4}).status_code == 200

    # 3. Paid mixed-item order immediately shows storage cues, Rack label & appears on privacy-safe display board
    mixed_order = _create_and_pay_one(
        2,
        pay=True,
        items_override=[
            {"food_item_id": hot_item["id"], "quantity": 1},
            {"food_item_id": cold_item["id"], "quantity": 1},
        ],
    )
    assert mixed_order["status"] == "Paid"
    assert mixed_order["pickup_token"] is not None
    assert mixed_order["pickup_lane"] in ("A", "B", "C", "D")
    assert mixed_order["pickup_rack"] == f"Rack {mixed_order['pickup_lane']}"
    assert all(it.get("storage_temp") in ("HOT", "COLD", "FROZEN", "AMBIENT") for it in mixed_order["items"])

    board_resp = client.get("/api/display/board")
    assert board_resp.status_code == 200
    board_text = board_resp.text
    assert mixed_order["pickup_token"] in board_text
    assert stu_profile["full_name"] not in board_text
    assert stu_profile["email"] not in board_text
    if stu_profile.get("roll_number"):
        assert stu_profile["roll_number"] not in board_text

    # 4. Concurrent 2-staff handover race on later_order -> strictly 1 succeeds, 1 fails
    later_order = two_lane_orders[-1]

    def _race_collect(_):
        return client.post(
            "/api/staff/pickup/collect",
            headers=_headers(staff_token),
            json={"order_id": later_order["id"], "collection_method": "TOKEN"},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        race_results = list(pool.map(_race_collect, [1, 2]))

    ok_count = sum(1 for r in race_results if r.status_code == 200 and r.json().get("valid") is True)
    assert ok_count == 1, f"Expected exactly 1 winning handover, got {[(r.status_code, r.text) for r in race_results]}"

    # Earlier mixed_order lookup preview by token (does NOT complete) -> then confirm via TOKEN
    lookup_earlier = client.get(
        f"/api/staff/pickup/lookup?query={mixed_order['pickup_token']}",
        headers=_headers(staff_token),
    )
    assert lookup_earlier.status_code == 200
    assert lookup_earlier.json()["valid"] is True
    assert lookup_earlier.json()["order"]["status"] == "Paid"

    collect_earlier = client.post(
        "/api/staff/pickup/collect",
        headers=_headers(staff_token),
        json={"pickup_token": mixed_order["pickup_token"], "collection_method": "TOKEN"},
    )
    assert collect_earlier.status_code == 200
    assert collect_earlier.json()["valid"] is True
    assert collect_earlier.json()["order"]["status"] == "Collected"
    assert collect_earlier.json()["order"]["collection_method"] == "TOKEN"

    # Collected tokens disappear immediately from live display board
    board_after = client.get("/api/display/board").json()
    ready_tokens_flat = [t["pickup_token"] for l in board_after["lanes"] for t in l["ready_tokens"]]
    assert mixed_order["pickup_token"] not in ready_tokens_flat
    assert later_order["pickup_token"] not in ready_tokens_flat

    # 5. 100 rapid concurrent paid checkouts -> balanced unique tokens across Racks A/B/C/D & persistence check
    with ThreadPoolExecutor(max_workers=8) as pool:
        batch_orders = list(pool.map(lambda i: _create_and_pay_one(100 + i, pay=True), range(100)))

    batch_tokens = [o["pickup_token"] for o in batch_orders]
    batch_lanes = {o["pickup_lane"] for o in batch_orders}
    assert all(tok is not None for tok in batch_tokens)
    assert len(set(batch_tokens)) == 100
    assert batch_lanes == {"A", "B", "C", "D"}

    # 6. Admin overview & rack monitoring + Staff summary checks
    admin_lanes = client.get("/api/admin/pickup/lanes", headers=_headers(admin_token))
    assert admin_lanes.status_code == 200
    assert sum(l["total_assigned"] for l in admin_lanes.json()["lanes"]) >= 105

    admin_ov = client.get("/api/admin/overview?include_sample=false", headers=_headers(admin_token)).json()
    assert admin_ov["paid_orders_count"] >= 105
    assert admin_ov["collected_orders"] >= 2
    assert admin_ov["uncollected_orders"] >= 100
    assert admin_ov["successful_payments_count"] >= 105
    assert set(admin_ov["rack_breakdown"].keys()) == {"A", "B", "C", "D"}
    assert len(admin_ov["popular_items"]) >= 1
    assert len(admin_ov["peak_hours"]) >= 1

    staff_sum = client.get("/api/staff/summary", headers=_headers(staff_token)).json()
    assert staff_sum["total_paid_orders_today"] >= 105
    assert staff_sum["collected_count"] >= 2
    assert staff_sum["uncollected_count"] >= 100

    # Fresh SessionLocal read simulating restart persistence
    with SessionLocal() as fresh_db:
        persisted = fresh_db.query(Order).filter(Order.pickup_token.in_(batch_tokens)).all()
        assert len(persisted) == 100
        assert all(o.status == "Paid" for o in persisted)


def test_backward_compat_and_student_active_passes_isolation():
    from app.database.session import SessionLocal
    from app.models.order import Order

    stu1_token = _login("student@smartcanteen.edu", "Student@123")
    stu2_token = _login("newstudent@smartcanteen.edu", "Password@123")
    staff_token = _login("staff@smartcanteen.edu", "Staff@123")
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")

    menu_items = client.get("/api/menu/items?available_only=true").json()
    item = menu_items[0]

    def _create_paid_order(token: str):
        o = client.post(
            "/api/orders",
            headers=_headers(token),
            json={"items": [{"food_item_id": item["id"], "quantity": 1}]},
        )
        assert o.status_code == 201, o.text
        oid = o.json()["id"]
        init = client.post("/api/payments/initiate", headers=_headers(token), json={"order_id": oid}).json()
        pid, sig = init["simulation_signature_preview"].split("|", 1)
        ver = client.post(
            "/api/payments/verify",
            headers=_headers(token),
            json={
                "order_id": oid,
                "razorpay_order_id": init["razorpay_order_id"],
                "razorpay_payment_id": pid,
                "razorpay_signature": sig,
            },
        )
        assert ver.status_code == 200, ver.text
        return ver.json()

    # Zero sample/demo leak & empty initial active passes for fresh student
    fresh_stu_all = client.get("/api/orders/my", headers=_headers(stu2_token)).json()
    assert all(o["is_sample_data"] is False for o in fresh_stu_all)
    assert not any(o["order_number"].startswith("SC-DEMO-") for o in fresh_stu_all)
    assert client.get("/api/orders/my/active", headers=_headers(stu2_token)).json() == []

    # Create 2 paid orders -> both immediately active & ready for pickup with tokens/QR
    s2_o1 = _create_paid_order(stu2_token)
    s2_o2 = _create_paid_order(stu2_token)
    active_before = client.get("/api/orders/my/active", headers=_headers(stu2_token)).json()
    assert {o["id"] for o in active_before} == {s2_o1["id"], s2_o2["id"]}

    # Backward compatibility: simulate a legacy historical "Ready" order and verify staff can still collect it -> Collected
    with SessionLocal() as db:
        legacy_row = db.get(Order, s2_o1["id"])
        legacy_row.status = "Ready"
        db.commit()

    handover_1 = client.post(
        "/api/staff/pickup/collect",
        headers=_headers(staff_token),
        json={"pickup_token": s2_o1["pickup_token"], "collection_method": "TOKEN"},
    )
    assert handover_1.status_code == 200
    assert handover_1.json()["order"]["status"] == "Collected"

    # Only s2_o2 stays in active passes
    active_mid = client.get("/api/orders/my/active", headers=_headers(stu2_token)).json()
    assert [o["id"] for o in active_mid] == [s2_o2["id"]]

    # Staff collects s2_o2 via QR -> /my/active becomes []
    qr_payload_2 = json.dumps(
        {
            "t": s2_o2["qr_token"]["token_code"],
            "o": s2_o2["order_number"],
            "s": s2_o2["qr_token"]["qr_signature"],
        },
        separators=(",", ":"),
    )
    handover_2 = client.post(
        "/api/staff/qr/verify",
        headers=_headers(staff_token),
        json={"qr_payload": qr_payload_2, "mark_completed": True},
    )
    assert handover_2.status_code == 200
    assert handover_2.json()["valid"] is True
    assert handover_2.json()["order"]["status"] == "Collected"

    stu2_relogin = _login("newstudent@smartcanteen.edu", "Password@123")
    assert client.get("/api/orders/my/active", headers=_headers(stu2_relogin)).json() == []
    stu2_history = client.get("/api/orders/my", headers=_headers(stu2_relogin)).json()
    assert len(stu2_history) == 2
    assert all(o["status"] == "Collected" and o["collected_at"] is not None for o in stu2_history)

    # Admin analytics counts historical "Completed" & new "Collected" together without error
    with SessionLocal() as db:
        hist_row = db.get(Order, s2_o1["id"])
        hist_row.status = "Completed"
        db.commit()

    ov_compat = client.get("/api/admin/overview?include_sample=false", headers=_headers(admin_token)).json()
    assert ov_compat["collected_orders"] >= 2


def test_student_paid_order_collected_confirmation_and_qr_expiry():
    from concurrent.futures import ThreadPoolExecutor
    from app.database.session import SessionLocal
    from app.models.enums import OrderStatus
    from app.models.order import Order, QRToken

    stu1_token = _login("student@smartcanteen.edu", "Student@123")
    stu2_token = _login("priya@smartcanteen.edu", "Student@123")
    staff_token = _login("staff@smartcanteen.edu", "Staff@123")
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")

    menu_items = client.get("/api/menu/items?available_only=true").json()
    item = menu_items[0]

    def _create_paid_order(token: str):
        o = client.post(
            "/api/orders",
            headers=_headers(token),
            json={"items": [{"food_item_id": item["id"], "quantity": 1}]},
        )
        assert o.status_code == 201, o.text
        oid = o.json()["id"]
        init = client.post("/api/payments/initiate", headers=_headers(token), json={"order_id": oid}).json()
        pid, sig = init["simulation_signature_preview"].split("|", 1)
        ver = client.post(
            "/api/payments/verify",
            headers=_headers(token),
            json={
                "order_id": oid,
                "razorpay_order_id": init["razorpay_order_id"],
                "razorpay_payment_id": pid,
                "razorpay_signature": sig,
            },
        )
        assert ver.status_code == 200, ver.text
        return ver.json()

    # Unpaid and Cancelled orders cannot be marked as collected (400 Bad Request)
    unpaid_ord = client.post(
        "/api/orders",
        headers=_headers(stu1_token),
        json={"items": [{"food_item_id": item["id"], "quantity": 1}]},
    ).json()
    assert (
        client.post(
            f"/api/orders/{unpaid_ord['id']}/confirm-collection",
            headers=_headers(stu1_token),
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/orders/{unpaid_ord['id']}/cancel",
            headers=_headers(stu1_token),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/orders/{unpaid_ord['id']}/confirm-collection",
            headers=_headers(stu1_token),
        ).status_code
        == 400
    )

    # 1. Student places order and completes payment -> appears in Student History as Paid
    paid_ord = _create_paid_order(stu1_token)
    assert paid_ord["status"] == "Paid"
    stu_history_before = client.get("/api/orders/my", headers=_headers(stu1_token)).json()
    assert any(o["id"] == paid_ord["id"] and o["status"] == "Paid" for o in stu_history_before)

    # 2. Other student cannot modify stu1's paid order (403 Forbidden)
    other_stu_attempt = client.post(
        f"/api/orders/{paid_ord['id']}/confirm-collection",
        headers=_headers(stu2_token),
    )
    assert other_stu_attempt.status_code == 403
    with SessionLocal() as db:
        assert db.get(Order, paid_ord["id"]).status == OrderStatus.PAID

    # 3. Student clicks MARK AS COLLECTED -> Completed in DB, Student, Staff, and Admin dashboards + QR expired
    with client.websocket_connect(f"/ws/orders/student?token={stu1_token}") as stu_ws, \
         client.websocket_connect(f"/ws/orders/staff?token={staff_token}") as staff_ws:
        assert stu_ws.receive_json()["event"] == "connected"
        assert staff_ws.receive_json()["event"] == "connected"

        confirm_resp = client.post(
            f"/api/orders/{paid_ord['id']}/confirm-collection",
            headers=_headers(stu1_token),
        )
        assert confirm_resp.status_code == 200, confirm_resp.text
        done = confirm_resp.json()
        assert done["status"] == "Completed"
        assert done["collected_at"] is not None
        assert done["completed_at"] is not None
        assert done["collection_confirmation_source"] == "STUDENT"
        assert done["collection_method"] == "STUDENT_APP"
        assert done["qr_token"]["is_used"] is True

        stu_ev = stu_ws.receive_json()
        assert stu_ev["event"] == "order_collected"
        assert stu_ev["order"]["id"] == paid_ord["id"]
        assert stu_ev["order"]["status"] == "Completed"

        staff_ev = staff_ws.receive_json()
        assert staff_ev["event"] == "order_collected"
        assert staff_ev["order"]["id"] == paid_ord["id"]
        assert staff_ev["order"]["status"] == "Completed"

    # Verify DB state & QR token expiration in single transaction
    with SessionLocal() as db:
        persisted = db.get(Order, paid_ord["id"])
        assert persisted.status == OrderStatus.COMPLETED
        assert persisted.collected_at is not None
        qr_row = db.query(QRToken).filter(QRToken.order_id == paid_ord["id"]).first()
        assert qr_row is not None
        assert qr_row.is_used is True
        assert qr_row.used_at is not None

    # Student Dashboard -> History shows Completed (no duplicate entry)
    stu_my = client.get("/api/orders/my", headers=_headers(stu1_token)).json()
    matching_stu = [o for o in stu_my if o["id"] == paid_ord["id"]]
    assert len(matching_stu) == 1
    assert matching_stu[0]["status"] == "Completed"
    assert not any(o["id"] == paid_ord["id"] for o in client.get("/api/orders/my/active", headers=_headers(stu1_token)).json())

    # Staff Dashboard shows Completed (no duplicate)
    staff_all = client.get("/api/staff/orders", headers=_headers(staff_token)).json()
    matching_staff = [o for o in staff_all if o["id"] == paid_ord["id"]]
    assert len(matching_staff) == 1
    assert matching_staff[0]["status"] == "Completed"
    staff_collected = client.get("/api/staff/orders?collection_state=collected", headers=_headers(staff_token)).json()
    assert next(o for o in staff_collected if o["id"] == paid_ord["id"])["status"] == "Completed"
    assert not any(o["id"] == paid_ord["id"] for o in client.get("/api/staff/orders?collection_state=uncollected", headers=_headers(staff_token)).json())

    # Admin Dashboard shows Completed
    admin_orders = client.get("/api/admin/orders?limit=20", headers=_headers(admin_token)).json()
    assert next(o for o in admin_orders if o["id"] == paid_ord["id"])["status"] == "Completed"

    # 4. Scanning expired QR token again shows exact expired message & blocks reuse
    qr_payload = json.dumps(
        {
            "t": paid_ord["qr_token"]["token_code"],
            "o": paid_ord["order_number"],
            "s": paid_ord["qr_token"]["qr_signature"],
        },
        separators=(",", ":"),
    )
    rescan_qr = client.post(
        "/api/staff/qr/verify",
        headers=_headers(staff_token),
        json={"qr_payload": qr_payload, "mark_completed": True},
    )
    assert rescan_qr.status_code == 200
    assert rescan_qr.json()["valid"] is False
    assert rescan_qr.json()["message"] == "This order has already been collected. QR token expired."

    rescan_preview = client.post(
        "/api/staff/qr/verify",
        headers=_headers(staff_token),
        json={"token_code": paid_ord["qr_token"]["token_code"], "mark_completed": False},
    )
    assert rescan_preview.json()["valid"] is False
    assert rescan_preview.json()["message"] == "This order has already been collected. QR token expired."

    rescan_lookup = client.get(
        f"/api/staff/pickup/lookup?query={paid_ord['pickup_token']}",
        headers=_headers(staff_token),
    )
    assert rescan_lookup.json()["valid"] is False
    assert rescan_lookup.json()["message"] == "This order has already been collected. QR token expired."

    # 5. Repeated student click & staff handover on already-collected order blocked (409)
    assert (
        client.post(
            f"/api/orders/{paid_ord['id']}/confirm-collection",
            headers=_headers(stu1_token),
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/staff/pickup/collect",
            headers=_headers(staff_token),
            json={"order_id": paid_ord["id"], "collection_method": "TOKEN"},
        ).status_code
        == 409
    )

    # 6. Concurrent double-click race test on another Paid order -> strictly 1 succeeds, 1 gets 409
    race_ord = _create_paid_order(stu1_token)

    def _click(_):
        return client.post(
            f"/api/orders/{race_ord['id']}/confirm-collection",
            headers=_headers(stu1_token),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_click, [1, 2]))

    assert sum(1 for r in results if r.status_code == 200 and r.json()["status"] == "Completed") == 1
    assert sum(1 for r in results if r.status_code == 409) == 1


def test_inventory_rbac_restock_alerts_reservations_cancellations_and_concurrency():
    from concurrent.futures import ThreadPoolExecutor
    from app.database.session import SessionLocal
    from app.models.menu import Inventory, StockReservation

    stu_token = _login("student@smartcanteen.edu", "Student@123")
    priya_token = _login("priya@smartcanteen.edu", "Student@123")
    staff_token = _login("staff@smartcanteen.edu", "Staff@123")
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")

    cats = client.get("/api/menu/categories").json()
    snacks_cat = next(c for c in cats if c["name"] == "Snacks & Street Food")

    # 1. Admin creates a food item with initial stock, threshold, and unit
    create_res = client.post(
        "/api/menu/items",
        headers=_headers(admin_token),
        json={
            "category_id": snacks_cat["id"],
            "subcategory": "Audit Snacks",
            "name": "Inventory Audit Cutlet",
            "description": "Crispy vegetable cutlet for inventory tests",
            "price": "25.00",
            "prep_time_minutes": 6,
            "is_available": True,
            "food_type": "VEG",
            "initial_stock": 12,
            "daily_prepared_qty": 12,
            "low_stock_threshold": 5,
            "unit": "pieces",
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    fid = created["id"]
    assert created["inventory"]["current_stock"] == 12
    assert created["inventory"]["reserved_stock"] == 0
    assert created["inventory"]["low_stock_threshold"] == 5
    assert created["inventory"]["unit"] == "pieces"
    assert created["inventory"]["stock_status"] == "IN_STOCK"

    # Second item for rollback & multi-item validation tests
    item2_res = client.post(
        "/api/menu/items",
        headers=_headers(admin_token),
        json={
            "category_id": snacks_cat["id"],
            "name": "Inventory Audit Roll",
            "price": "35.00",
            "initial_stock": 2,
            "daily_prepared_qty": 2,
            "low_stock_threshold": 2,
            "unit": "rolls",
        },
    )
    assert item2_res.status_code == 201, item2_res.text
    fid2 = item2_res.json()["id"]

    # 3 & 4. RBAC: Student blocked from inventory/menu mutations; Staff blocked from menu CRUD & admin settings
    assert client.get("/api/inventory", headers=_headers(stu_token)).status_code == 403
    assert client.get("/api/inventory/alerts", headers=_headers(stu_token)).status_code == 403
    assert client.get("/api/inventory/movements", headers=_headers(stu_token)).status_code == 403
    assert client.post(f"/api/inventory/{fid}/restock", headers=_headers(stu_token), json={"quantity": 5, "reason": "Hack"}).status_code == 403
    assert client.patch(f"/api/inventory/{fid}/availability", headers=_headers(stu_token), json={"is_available": False}).status_code == 403
    assert client.patch(f"/api/inventory/{fid}/settings", headers=_headers(stu_token), json={"low_stock_threshold": 1}).status_code == 403
    assert client.post("/api/menu/items", headers=_headers(stu_token), json={"category_id": snacks_cat["id"], "name": "StuItem", "price": "10.00"}).status_code == 403

    assert client.post("/api/menu/items", headers=_headers(staff_token), json={"category_id": snacks_cat["id"], "name": "StaffItem", "price": "10.00"}).status_code == 403
    assert client.put(f"/api/menu/items/{fid}", headers=_headers(staff_token), json={"price": "99.00"}).status_code == 403
    assert client.delete(f"/api/menu/items/{fid}", headers=_headers(staff_token)).status_code == 403
    assert client.patch(f"/api/inventory/{fid}/settings", headers=_headers(staff_token), json={"low_stock_threshold": 1}).status_code == 403

    # 2 & 5. Staff & Admin additive restocking correctly increases current_stock and logs StockMovement
    staff_restock = client.post(
        f"/api/inventory/{fid}/restock",
        headers=_headers(staff_token),
        json={"quantity": 8, "reason": "New Batch", "update_daily_prepared": True, "notes": "Fresh morning tray"},
    )
    assert staff_restock.status_code == 200, staff_restock.text
    assert staff_restock.json()["current_stock"] == 20
    assert staff_restock.json()["daily_prepared_qty"] == 20

    admin_restock = client.post(
        f"/api/inventory/{fid}/restock",
        headers=_headers(admin_token),
        json={"quantity": 5, "reason": "Additional Preparation", "update_daily_prepared": False},
    )
    assert admin_restock.status_code == 200
    assert admin_restock.json()["current_stock"] == 25
    assert admin_restock.json()["daily_prepared_qty"] == 20

    # Invalid restock quantity rejected
    assert client.post(f"/api/inventory/{fid}/restock", headers=_headers(staff_token), json={"quantity": 0, "reason": "Zero"}).status_code == 422

    # Staff can mark item temporarily unavailable & restore it
    assert client.patch(f"/api/inventory/{fid}/availability", headers=_headers(staff_token), json={"is_available": False}).json()["is_available"] is False
    assert client.post("/api/orders", headers=_headers(stu_token), json={"items": [{"food_item_id": fid, "quantity": 1}]}).status_code == 400
    assert client.patch(f"/api/inventory/{fid}/availability", headers=_headers(staff_token), json={"is_available": True}).json()["is_available"] is True

    # Admin updates threshold & unit via settings
    settings_upd = client.patch(
        f"/api/inventory/{fid}/settings",
        headers=_headers(admin_token),
        json={"low_stock_threshold": 6, "unit": "plates"},
    )
    assert settings_upd.status_code == 200
    assert settings_upd.json()["low_stock_threshold"] == 6
    assert settings_upd.json()["unit"] == "plates"

    # 8. Orders cannot exceed available stock + atomic rollback if any item in multi-item order fails
    too_many = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={
            "items": [
                {"food_item_id": fid, "quantity": 4},
                {"food_item_id": fid2, "quantity": 5},  # exceeds fid2 stock (2)
            ]
        },
    )
    assert too_many.status_code == 400
    # Verify fid stock was NOT partially deducted on rollback (stays 25)
    inv_after_fail = next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)
    assert inv_after_fail["current_stock"] == 25
    assert inv_after_fail["reserved_stock"] == 0

    # 9. Order placement reserves stock; idempotency_key prevents duplicate reservations; payment confirms once
    idem_key = f"test-idem-{fid}-1"
    ord_r1 = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": fid, "quantity": 20}], "idempotency_key": idem_key},
    )
    assert ord_r1.status_code == 201, ord_r1.text
    ord_r2 = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": fid, "quantity": 20}], "idempotency_key": idem_key},
    )
    assert ord_r2.status_code == 201
    assert ord_r2.json()["id"] == ord_r1.json()["id"]

    # After reserving 20 of 25: current_stock == 5 <= threshold 6 -> LOW_STOCK alert active!
    inv_mid = next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)
    assert inv_mid["current_stock"] == 5
    assert inv_mid["reserved_stock"] == 20
    assert inv_mid["is_low_stock"] is True
    assert inv_mid["stock_status"] == "LOW_STOCK"

    # 6. Low-stock alert detection in /api/inventory/alerts
    alerts_low = client.get("/api/inventory/alerts", headers=_headers(staff_token)).json()
    assert any(it["food_item_id"] == fid and it["current_stock"] == 5 for it in alerts_low["low_stock_items"])

    # Pay order -> confirms reservation (reserved_stock -> 0, current_stock stays 5)
    init_ok = client.post("/api/payments/initiate", headers=_headers(stu_token), json={"order_id": ord_r1.json()["id"]}).json()
    pid, sig = init_ok["simulation_signature_preview"].split("|", 1)
    ver_ok = client.post(
        "/api/payments/verify",
        headers=_headers(stu_token),
        json={
            "order_id": ord_r1.json()["id"],
            "razorpay_order_id": init_ok["razorpay_order_id"],
            "razorpay_payment_id": pid,
            "razorpay_signature": sig,
        },
    )
    assert ver_ok.status_code == 200, ver_ok.text
    # Retry identical verify callback -> idempotent return, NO double deduction
    ver_retry = client.post(
        "/api/payments/verify",
        headers=_headers(stu_token),
        json={
            "order_id": ord_r1.json()["id"],
            "razorpay_order_id": init_ok["razorpay_order_id"],
            "razorpay_payment_id": pid,
            "razorpay_signature": sig,
        },
    )
    assert ver_retry.status_code == 200

    inv_paid = next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)
    assert inv_paid["current_stock"] == 5
    assert inv_paid["reserved_stock"] == 0

    with SessionLocal() as db:
        res_row = db.query(StockReservation).filter(StockReservation.order_id == ord_r1.json()["id"]).first()
        assert res_row.status.value == "CONSUMED"

    # 10. Failed payment releases reservation
    fail_ord = client.post("/api/orders", headers=_headers(stu_token), json={"items": [{"food_item_id": fid, "quantity": 3}]}).json()
    assert next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)["current_stock"] == 2
    fail_init = client.post("/api/payments/initiate", headers=_headers(stu_token), json={"order_id": fail_ord["id"]}).json()
    fail_ver = client.post(
        "/api/payments/verify",
        headers=_headers(stu_token),
        json={
            "order_id": fail_ord["id"],
            "razorpay_order_id": fail_init["razorpay_order_id"],
            "razorpay_payment_id": "sim_fail_1",
            "razorpay_signature": "bad",
            "simulate_outcome": "failed",
        },
    )
    assert fail_ver.status_code == 402
    # Calling /payments/fail afterward must NOT release twice
    client.post("/api/payments/fail", headers=_headers(stu_token), json={"order_id": fail_ord["id"], "reason": "Dup fail"})
    inv_after_fail_pay = next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)
    assert inv_after_fail_pay["current_stock"] == 5
    assert inv_after_fail_pay["reserved_stock"] == 0

    # 11. Unpaid cancellation releases reservation exactly once
    unpaid_cancel_ord = client.post("/api/orders", headers=_headers(stu_token), json={"items": [{"food_item_id": fid, "quantity": 2}]}).json()
    assert next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)["current_stock"] == 3
    assert client.post(f"/api/orders/{unpaid_cancel_ord['id']}/cancel", headers=_headers(stu_token)).status_code == 200
    assert client.post(f"/api/orders/{unpaid_cancel_ord['id']}/cancel", headers=_headers(stu_token)).status_code == 400
    inv_after_cancel = next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)
    assert inv_after_cancel["current_stock"] == 5
    assert inv_after_cancel["reserved_stock"] == 0

    # 12. Eligible paid cancellation restores stock exactly once (Admin only, expires QR, honest simulated status)
    assert client.post(f"/api/admin/orders/{ord_r1.json()['id']}/cancel", headers=_headers(stu_token), json={"reason": "Test"}).status_code == 403
    assert client.post(f"/api/admin/orders/{ord_r1.json()['id']}/cancel", headers=_headers(staff_token), json={"reason": "Test"}).status_code == 403

    paid_cancel = client.post(
        f"/api/admin/orders/{ord_r1.json()['id']}/cancel",
        headers=_headers(admin_token),
        json={"reason": "Kitchen batch recalled"},
    )
    assert paid_cancel.status_code == 200, paid_cancel.text
    assert paid_cancel.json()["status"] == "Cancelled"
    assert paid_cancel.json()["payments"][0]["status"] == "Refunded"
    # Duplicate paid cancellation rejected -> stock restored only once (5 + 20 = 25)
    assert client.post(f"/api/admin/orders/{ord_r1.json()['id']}/cancel", headers=_headers(admin_token), json={"reason": "Dup"}).status_code == 409
    assert next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid)["current_stock"] == 25
    # Cancelled order's QR code is expired/rejected
    assert client.post(
        "/api/staff/qr/verify",
        headers=_headers(staff_token),
        json={"token_code": ver_ok.json()["qr_token"]["token_code"], "mark_completed": True},
    ).json()["valid"] is False

    # Restocking clears alert cleanly
    alerts_cleared = client.get("/api/inventory/alerts", headers=_headers(staff_token)).json()
    assert not any(it["food_item_id"] == fid for it in alerts_cleared["low_stock_items"])

    # 7. Out-of-stock blocking (drain fid2 stock of 2 -> 0)
    drain_ord = client.post("/api/orders", headers=_headers(stu_token), json={"items": [{"food_item_id": fid2, "quantity": 2}]}).json()
    init_d = client.post("/api/payments/initiate", headers=_headers(stu_token), json={"order_id": drain_ord["id"]}).json()
    dpid, dsig = init_d["simulation_signature_preview"].split("|", 1)
    assert client.post(
        "/api/payments/verify",
        headers=_headers(stu_token),
        json={"order_id": drain_ord["id"], "razorpay_order_id": init_d["razorpay_order_id"], "razorpay_payment_id": dpid, "razorpay_signature": dsig},
    ).status_code == 200

    # fid2 now has current_stock == 0 -> excluded from available_only=true, included in unavailable, flagged in alerts, blocked at order
    avail_menu = client.get("/api/menu/items?available_only=true").json()
    assert not any(i["id"] == fid2 for i in avail_menu)
    unavail_menu = client.get("/api/menu/items?availability=unavailable").json()
    assert any(i["id"] == fid2 for i in unavail_menu)
    alerts_oos = client.get("/api/inventory/alerts", headers=_headers(staff_token)).json()
    assert any(it["food_item_id"] == fid2 and it["current_stock"] == 0 for it in alerts_oos["out_of_stock_items"])
    assert client.post("/api/orders", headers=_headers(priya_token), json={"items": [{"food_item_id": fid2, "quantity": 1}]}).status_code == 400

    # 13. Concurrent checkout cannot oversell: set fid2 stock to 2 and race 6 concurrent orders of qty 1
    assert client.post(f"/api/inventory/{fid2}/restock", headers=_headers(staff_token), json={"quantity": 2, "reason": "Race batch"}).status_code == 200

    def _race_order(idx: int):
        tok = stu_token if idx % 2 == 0 else priya_token
        return client.post("/api/orders", headers=_headers(tok), json={"items": [{"food_item_id": fid2, "quantity": 1}]})

    with ThreadPoolExecutor(max_workers=6) as pool:
        race_res = list(pool.map(_race_order, range(6)))

    wins = [r for r in race_res if r.status_code == 201]
    losses = [r for r in race_res if r.status_code in (400, 409)]
    assert len(wins) == 2, f"Expected strictly 2 reserved orders, got {[r.status_code for r in race_res]}"
    assert len(losses) == 4
    inv_race = next(i for i in client.get("/api/inventory", headers=_headers(staff_token)).json() if i["food_item_id"] == fid2)
    assert inv_race["current_stock"] == 0
    assert inv_race["reserved_stock"] == 2

    # Clean up race orders by cancelling one and paying one
    for idx, win in enumerate(wins):
        tok = stu_token if win.json()["student_id"] == client.get("/api/auth/me", headers=_headers(stu_token)).json()["id"] else priya_token
        if idx == 0:
            client.post(f"/api/orders/{win.json()['id']}/cancel", headers=_headers(tok))
        else:
            w_init = client.post("/api/payments/initiate", headers=_headers(tok), json={"order_id": win.json()["id"]}).json()
            wpid, wsig = w_init["simulation_signature_preview"].split("|", 1)
            w_ver = client.post(
                "/api/payments/verify",
                headers=_headers(tok),
                json={"order_id": win.json()["id"], "razorpay_order_id": w_init["razorpay_order_id"], "razorpay_payment_id": wpid, "razorpay_signature": wsig},
            )
            assert w_ver.status_code == 200
            # Collected order cannot be cancelled afterward (409)
            w_qr = client.post("/api/staff/qr/verify", headers=_headers(staff_token), json={"token_code": w_ver.json()["qr_token"]["token_code"], "mark_completed": True})
            assert w_qr.json()["valid"] is True
            assert client.post(f"/api/admin/orders/{win.json()['id']}/cancel", headers=_headers(admin_token), json={"reason": "Late"}).status_code == 409

    # Verify stock movement history recorded all lifecycle transitions before testing missing-inventory edge case
    movements = client.get(f"/api/inventory/movements?food_item_id={fid}", headers=_headers(staff_token)).json()
    mov_types = {m["movement_type"] for m in movements}
    assert {"INITIAL_STOCK", "RESTOCK", "ORDER_RESERVED", "PAYMENT_CONFIRMED", "RESERVATION_RELEASED", "ORDER_CANCELLED_RESTORE"}.issubset(mov_types)

    # 14. Missing inventory records cannot bypass stock validation
    with SessionLocal() as db:
        inv_row = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
        db.delete(inv_row)
        db.commit()

    assert not any(i["id"] == fid for i in client.get("/api/menu/items?available_only=true").json())
    missing_inv_order = client.post("/api/orders", headers=_headers(stu_token), json={"items": [{"food_item_id": fid, "quantity": 1}]})
    assert missing_inv_order.status_code == 400
    assert "Inventory record is missing" in missing_inv_order.json()["detail"]

    # Restocking recreates inventory cleanly
    recreated = client.post(f"/api/inventory/{fid}/restock", headers=_headers(staff_token), json={"quantity": 15, "reason": "Re-initialized"})
    assert recreated.status_code == 200 and recreated.json()["current_stock"] == 15


def test_race_conditions_payment_cancel_collection_and_n_plus_1(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timedelta, timezone
    import threading
    from sqlalchemy import event
    import razorpay

    from app.database.session import SessionLocal, engine
    from app.models.enums import (
        OrderStatus,
        PaymentProvider,
        PaymentStatus,
        ReservationStatus,
        StockMovementType,
    )
    from app.models.menu import Inventory, StockMovement, StockReservation
    from app.models.order import Order, Payment
    from app.services.inventory_service import get_inventory_alerts_summary

    stu_token = _login("student@smartcanteen.edu", "Student@123")
    staff_token = _login("staff@smartcanteen.edu", "Staff@123")
    admin_token = _login("admin@smartcanteen.edu", "Admin@123")

    cats = client.get("/api/menu/categories").json()
    snacks_cat = next(c for c in cats if c["name"] == "Snacks & Street Food")
    item_resp = client.post(
        "/api/menu/items",
        headers=_headers(admin_token),
        json={
            "category_id": snacks_cat["id"],
            "name": "Concurrency Guard Cutlet",
            "price": "30.00",
            "initial_stock": 50,
            "daily_prepared_qty": 50,
            "low_stock_threshold": 5,
            "unit": "pieces",
        },
    )
    assert item_resp.status_code == 201, item_resp.text
    fid = item_resp.json()["id"]

    # 1. Pending orders never auto-expire + concurrent duplicate payment verification callbacks consume strictly once
    ord_old = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": fid, "quantity": 2}]},
    ).json()
    init_old = client.post(
        "/api/payments/initiate",
        headers=_headers(stu_token),
        json={"order_id": ord_old["id"]},
    ).json()
    pid_old, sig_old = init_old["simulation_signature_preview"].split("|", 1)

    with SessionLocal() as db:
        o_old = db.get(Order, ord_old["id"])
        o_old.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()

    # Booting app lifespan or checking inventory must NEVER auto-cancel pending unpaid orders
    with TestClient(app) as live_client:
        assert live_client.get("/api/inventory", headers=_headers(staff_token)).status_code == 200
        assert live_client.get("/api/inventory/alerts", headers=_headers(staff_token)).status_code == 200
    with SessionLocal() as db:
        assert db.get(Order, ord_old["id"]).status == OrderStatus.AWAITING_PAYMENT

    barrier = threading.Barrier(2)

    def _do_verify():
        barrier.wait()
        return client.post(
            "/api/payments/verify",
            headers=_headers(stu_token),
            json={
                "order_id": ord_old["id"],
                "razorpay_order_id": init_old["razorpay_order_id"],
                "razorpay_payment_id": pid_old,
                "razorpay_signature": sig_old,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        v_resps = list(pool.map(lambda _: _do_verify(), range(2)))

    assert any(r.status_code == 200 for r in v_resps)
    assert all(r.status_code in (200, 409) for r in v_resps)
    with SessionLocal() as db:
        o_after = db.get(Order, ord_old["id"])
        assert o_after.status == OrderStatus.PAID
        assert o_after.qr_token is not None
        res_rows = db.query(StockReservation).filter(StockReservation.order_id == ord_old["id"]).all()
        assert len(res_rows) == 1 and res_rows[0].status == ReservationStatus.CONSUMED
        conf_movs = (
            db.query(StockMovement)
            .filter(
                StockMovement.order_id == ord_old["id"],
                StockMovement.movement_type == StockMovementType.PAYMENT_CONFIRMED,
            )
            .all()
        )
        assert len(conf_movs) == 1
        inv_after = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
        assert inv_after.current_stock == 48
        assert inv_after.reserved_stock == 0

    # Reset item stock cleanly to 50 for deterministic assertions in remaining subtests
    with SessionLocal() as db:
        inv_reset = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
        inv_reset.current_stock = 50
        inv_reset.reserved_stock = 0
        db.commit()

    # 2. Payment failure vs unpaid cancellation race -> stock released strictly once
    ord_race = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": fid, "quantity": 4}]},
    ).json()
    init_race = client.post(
        "/api/payments/initiate",
        headers=_headers(stu_token),
        json={"order_id": ord_race["id"]},
    ).json()

    b2 = threading.Barrier(2)

    def _fail_call():
        b2.wait()
        return client.post(
            "/api/payments/fail",
            headers=_headers(stu_token),
            json={
                "order_id": ord_race["id"],
                "razorpay_order_id": init_race["razorpay_order_id"],
                "reason": "Gateway timeout during cancel race",
            },
        )

    def _cancel_unpaid():
        b2.wait()
        return client.post(f"/api/orders/{ord_race['id']}/cancel", headers=_headers(stu_token))

    with ThreadPoolExecutor(max_workers=2) as pool:
        rf = pool.submit(_fail_call)
        rc = pool.submit(_cancel_unpaid)
        fail_resp = rf.result()
        c_resp = rc.result()

    assert fail_resp.status_code in (200, 400, 409)
    assert c_resp.status_code in (200, 400, 409)
    assert 200 in (fail_resp.status_code, c_resp.status_code)
    with SessionLocal() as db:
        inv_f = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
        assert inv_f.current_stock == 50
        assert inv_f.reserved_stock == 0
        rel_movs = (
            db.query(StockMovement)
            .filter(
                StockMovement.order_id == ord_race["id"],
                StockMovement.movement_type == StockMovementType.RESERVATION_RELEASED,
            )
            .all()
        )
        assert len(rel_movs) == 1

    # 4. Paid cancellation vs QR collection race + duplicate paid cancellation guard
    for _trial in range(3):
        ord_paid = client.post(
            "/api/orders",
            headers=_headers(stu_token),
            json={"items": [{"food_item_id": fid, "quantity": 2}]},
        ).json()
        init_p = client.post(
            "/api/payments/initiate",
            headers=_headers(stu_token),
            json={"order_id": ord_paid["id"]},
        ).json()
        ppid, psig = init_p["simulation_signature_preview"].split("|", 1)
        pv = client.post(
            "/api/payments/verify",
            headers=_headers(stu_token),
            json={
                "order_id": ord_paid["id"],
                "razorpay_order_id": init_p["razorpay_order_id"],
                "razorpay_payment_id": ppid,
                "razorpay_signature": psig,
            },
        )
        assert pv.status_code == 200
        pv_data = pv.json()
        qr_payload = json.dumps(
            {
                "t": pv_data["qr_token"]["token_code"],
                "o": pv_data["order_number"],
                "s": pv_data["qr_token"]["qr_signature"],
            },
            separators=(",", ":"),
        )

        with SessionLocal() as db:
            stock_before_race = db.query(Inventory).filter(Inventory.food_item_id == fid).first().current_stock

        b4 = threading.Barrier(2)

        def _admin_cancel():
            b4.wait()
            return client.post(
                f"/api/admin/orders/{ord_paid['id']}/cancel",
                headers=_headers(admin_token),
                json={"reason": "Kitchen outage race check"},
            )

        def _staff_collect():
            b4.wait()
            return client.post(
                "/api/staff/qr/verify",
                headers=_headers(staff_token),
                json={"qr_payload": qr_payload, "mark_completed": True},
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_ac = pool.submit(_admin_cancel)
            f_sc = pool.submit(_staff_collect)
            ac_resp = f_ac.result()
            sc_resp = f_sc.result()

        with SessionLocal() as db:
            o_res = db.get(Order, ord_paid["id"])
            inv_after_race = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
            restore_movs = (
                db.query(StockMovement)
                .filter(
                    StockMovement.order_id == ord_paid["id"],
                    StockMovement.movement_type == StockMovementType.ORDER_CANCELLED_RESTORE,
                )
                .all()
            )
            if o_res.status == OrderStatus.CANCELLED:
                assert ac_resp.status_code == 200
                assert sc_resp.json()["valid"] is False
                assert inv_after_race.current_stock == stock_before_race + 2
                assert len(restore_movs) == 1
            else:
                assert o_res.status == OrderStatus.COLLECTED
                assert ac_resp.status_code == 409
                assert sc_resp.json()["valid"] is True
                assert inv_after_race.current_stock == stock_before_race
                assert len(restore_movs) == 0

        # Restore stock baseline to 50 before next check
        with SessionLocal() as db:
            inv_b = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
            inv_b.current_stock = 50
            inv_b.reserved_stock = 0
            db.commit()

    # Duplicate concurrent paid cancellation on same order -> strictly 1 stock restore
    ord_dup = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": fid, "quantity": 5}]},
    ).json()
    init_d = client.post("/api/payments/initiate", headers=_headers(stu_token), json={"order_id": ord_dup["id"]}).json()
    dpid, dsig = init_d["simulation_signature_preview"].split("|", 1)
    assert (
        client.post(
            "/api/payments/verify",
            headers=_headers(stu_token),
            json={
                "order_id": ord_dup["id"],
                "razorpay_order_id": init_d["razorpay_order_id"],
                "razorpay_payment_id": dpid,
                "razorpay_signature": dsig,
            },
        ).status_code
        == 200
    )

    b5 = threading.Barrier(2)

    def _dup_cancel(_):
        b5.wait()
        return client.post(
            f"/api/admin/orders/{ord_dup['id']}/cancel",
            headers=_headers(admin_token),
            json={"reason": "Duplicate cancel protection"},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        dc_resps = list(pool.map(_dup_cancel, range(2)))

    assert sorted(r.status_code for r in dc_resps) == [200, 409]
    with SessionLocal() as db:
        inv_d = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
        assert inv_d.current_stock == 50
        d_movs = (
            db.query(StockMovement)
            .filter(
                StockMovement.order_id == ord_dup["id"],
                StockMovement.movement_type == StockMovementType.ORDER_CANCELLED_RESTORE,
            )
            .all()
        )
        assert len(d_movs) == 1

    # 5. Failed Razorpay refund & mid-flight CANCELLATION_PENDING blocking QR collection
    ord_gw = client.post(
        "/api/orders",
        headers=_headers(stu_token),
        json={"items": [{"food_item_id": fid, "quantity": 3}]},
    ).json()
    init_gw = client.post("/api/payments/initiate", headers=_headers(stu_token), json={"order_id": ord_gw["id"]}).json()
    gpid, gsig = init_gw["simulation_signature_preview"].split("|", 1)
    gw_verified = client.post(
        "/api/payments/verify",
        headers=_headers(stu_token),
        json={
            "order_id": ord_gw["id"],
            "razorpay_order_id": init_gw["razorpay_order_id"],
            "razorpay_payment_id": gpid,
            "razorpay_signature": gsig,
        },
    )
    assert gw_verified.status_code == 200
    gw_data = gw_verified.json()
    gw_qr = json.dumps(
        {
            "t": gw_data["qr_token"]["token_code"],
            "o": gw_data["order_number"],
            "s": gw_data["qr_token"]["qr_signature"],
        },
        separators=(",", ":"),
    )
    gw_token = gw_data["pickup_token"]

    # Upgrade payment row to RAZORPAY_TEST to exercise 2-phase external refund path
    with SessionLocal() as db:
        gw_pay = (
            db.query(Payment)
            .filter(Payment.order_id == ord_gw["id"], Payment.status == PaymentStatus.SUCCESSFUL)
            .first()
        )
        gw_pay.provider = PaymentProvider.RAZORPAY_TEST
        gw_pay_id = gw_pay.id
        db.commit()

    refund_entered = threading.Event()
    release_refund = threading.Event()
    refund_outcome = {"fail": True}

    class _StubPaymentResource:
        def refund(self, rp_pid, amount_paise):
            refund_entered.set()
            release_refund.wait(timeout=5)
            if refund_outcome["fail"]:
                raise RuntimeError("Simulated Razorpay gateway timeout")
            return {"id": "rfnd_test_ok", "payment_id": rp_pid, "amount": amount_paise, "status": "processed"}

    class _StubRazorpayClient:
        def __init__(self, auth=None):
            self.payment = _StubPaymentResource()

    monkeypatch.setattr(razorpay, "Client", _StubRazorpayClient)
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_stub_key")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "rzp_test_stub_secret")
    get_settings.cache_clear()
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut_cancel = pool.submit(
                lambda: client.post(
                    f"/api/admin/orders/{ord_gw['id']}/cancel",
                    headers=_headers(admin_token),
                    json={"reason": "Testing failed gateway refund"},
                )
            )
            assert refund_entered.wait(timeout=5)

            # While external refund HTTP call is in-flight, order must be in CANCELLATION_PENDING & block all collection paths
            with SessionLocal() as db:
                assert db.get(Order, ord_gw["id"]).status == OrderStatus.CANCELLATION_PENDING

            mid_verify = client.post(
                "/api/staff/qr/verify",
                headers=_headers(staff_token),
                json={"qr_payload": gw_qr, "mark_completed": True},
            )
            assert mid_verify.status_code == 200
            assert mid_verify.json()["valid"] is False
            assert "cancellation" in mid_verify.json()["message"].lower()

            mid_collect = client.post(
                "/api/staff/pickup/collect",
                headers=_headers(staff_token),
                json={"order_id": ord_gw["id"], "collection_method": "TOKEN"},
            )
            assert mid_collect.status_code == 409

            mid_stu_collect = client.post(
                f"/api/orders/{ord_gw['id']}/confirm-collection",
                headers=_headers(stu_token),
            )
            assert mid_stu_collect.status_code == 409

            mid_dup_cancel = client.post(
                f"/api/admin/orders/{ord_gw['id']}/cancel",
                headers=_headers(admin_token),
                json={"reason": "Concurrent duplicate cancel"},
            )
            assert mid_dup_cancel.status_code == 409

            release_refund.set()
            failed_cancel_resp = fut_cancel.result()

        assert failed_cancel_resp.status_code == 502
        with SessionLocal() as db:
            o_gw_after_fail = db.get(Order, ord_gw["id"])
            assert o_gw_after_fail.status == OrderStatus.PAID
            inv_gw_fail = db.query(Inventory).filter(Inventory.food_item_id == fid).first()
            assert inv_gw_fail.current_stock == 47
            assert (
                db.query(StockMovement)
                .filter(
                    StockMovement.order_id == ord_gw["id"],
                    StockMovement.movement_type == StockMovementType.ORDER_CANCELLED_RESTORE,
                )
                .count()
                == 0
            )
            assert db.get(Payment, gw_pay_id).status == PaymentStatus.SUCCESSFUL

        # Now allow refund to succeed cleanly -> cancels order, marks payment Refunded, restores stock once
        refund_outcome["fail"] = False
        ok_cancel_resp = client.post(
            f"/api/admin/orders/{ord_gw['id']}/cancel",
            headers=_headers(admin_token),
            json={"reason": "Retry after gateway recovers"},
        )
        assert ok_cancel_resp.status_code == 200
        assert ok_cancel_resp.json()["status"] == "Cancelled"
        with SessionLocal() as db:
            assert db.get(Payment, gw_pay_id).status == PaymentStatus.REFUNDED
            assert db.query(Inventory).filter(Inventory.food_item_id == fid).first().current_stock == 50
            assert (
                db.query(StockMovement)
                .filter(
                    StockMovement.order_id == ord_gw["id"],
                    StockMovement.movement_type == StockMovementType.ORDER_CANCELLED_RESTORE,
                )
                .count()
                == 1
            )
        # Expired QR/token must reject after successful refund cancellation
        after_refund_lookup = client.get(
            "/api/staff/pickup/lookup",
            headers=_headers(staff_token),
            params={"token_code": gw_token},
        )
        assert after_refund_lookup.json()["valid"] is False
    finally:
        monkeypatch.setenv("RAZORPAY_KEY_ID", "")
        monkeypatch.setenv("RAZORPAY_KEY_SECRET", "")
        get_settings.cache_clear()

    # 6. Verify N+1 fix on get_inventory_alerts_summary (constant query count regardless of item count)
    query_count = {"n": 0}

    def _count_queries(conn, cursor, statement, parameters, context, executemany):
        query_count["n"] += 1

    event.listen(engine, "before_cursor_execute", _count_queries)
    try:
        with SessionLocal() as db:
            summary = get_inventory_alerts_summary(db)
            assert (summary["in_stock_count"] + summary["low_stock_count"] + summary["out_of_stock_count"]) >= 10
    finally:
        event.remove(engine, "before_cursor_execute", _count_queries)

    assert query_count["n"] <= 3, f"Expected eager-loaded alerts query count <= 3, got {query_count['n']}"






