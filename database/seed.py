from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import random
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import hash_password
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.ml.engine import train_and_evaluate_models
from app.models.analytics import FoodWastageRecord
from app.models.enums import OrderStatus, PackingStatus, PaymentProvider, PaymentStatus, UserRole
from app.models.menu import FoodItem
from app.models.order import Order, OrderItem, OrderStatusHistory, Payment
from app.models.user import StaffProfile, StudentProfile, User
from app.services.food_catalogue import sync_menu_catalogue
from app.services.pickup_service import assign_pickup_token_to_order, ensure_default_lanes, infer_storage_temp
from app.services.qr_service import issue_qr_token_for_order


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # Ensure 4 default pickup lanes (A, B, C, D) exist idempotently
        ensure_default_lanes(db)
        # Always upsert all 12 categories and 148 food items idempotently
        food_map = sync_menu_catalogue(db)

        # Preserve existing users and orders if already seeded
        if db.query(User).filter(User.email == "admin@smartcanteen.edu").first():
            db.commit()
            total_items = db.query(FoodItem).count()
            print(f"Existing users/orders preserved. Synced menu catalogue cleanly ({total_items} distinct food items).")
            return

        # 1. Users
        admin_user = User(
            email="admin@smartcanteen.edu",
            full_name="Dr. Meera Krishnan (Admin)",
            password_hash=hash_password("Admin@123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        staff_1 = User(
            email="staff@smartcanteen.edu",
            full_name="Rajesh Kumar",
            password_hash=hash_password("Staff@123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        staff_2 = User(
            email="chef@smartcanteen.edu",
            full_name="Anitha Devi",
            password_hash=hash_password("Staff@123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        student_1 = User(
            email="student@smartcanteen.edu",
            full_name="Aarav Sharma",
            password_hash=hash_password("Student@123"),
            role=UserRole.STUDENT,
            is_active=True,
        )
        student_2 = User(
            email="priya@smartcanteen.edu",
            full_name="Priya Nair",
            password_hash=hash_password("Student@123"),
            role=UserRole.STUDENT,
            is_active=True,
        )
        student_3 = User(
            email="rohan@smartcanteen.edu",
            full_name="Rohan Verma",
            password_hash=hash_password("Student@123"),
            role=UserRole.STUDENT,
            is_active=True,
        )
        db.add_all([admin_user, staff_1, staff_2, student_1, student_2, student_3])
        db.flush()

        db.add_all([
            StaffProfile(user_id=staff_1.id, employee_code="EMP-101", counter_name="Counter A - Pickup", shift="08:00 - 16:00", phone="9876543210"),
            StaffProfile(user_id=staff_2.id, employee_code="EMP-102", counter_name="Kitchen & Express", shift="10:00 - 18:00", phone="9876543211"),
            StudentProfile(user_id=student_1.id, roll_number="CS2024001", department="Computer Science", year_of_study=3, phone="9123456780"),
            StudentProfile(user_id=student_2.id, roll_number="CS2024002", department="Computer Science", year_of_study=3, phone="9123456781"),
            StudentProfile(user_id=student_3.id, roll_number="IT2024014", department="Information Technology", year_of_study=2, phone="9123456782"),
        ])
        db.flush()

        # 2. Seed 28 days of clearly labelled Sample Historical Orders for ML training & Analytics
        rng = random.Random(2026)
        students = [student_1, student_2, student_3]
        now = datetime.now(timezone.utc)

        slot_combos = {
            "morning": [
                (["Masala Dosa", "Filter Coffee"], 0.30),
                (["Idli Sambar", "Filter Coffee"], 0.25),
                (["Ghee Pongal", "Tea"], 0.18),
                (["Bread Omelette", "Tea"], 0.15),
                (["Puttu and Kadala Curry", "Black Tea"], 0.12),
            ],
            "lunch": [
                (["Veg Biryani", "Cold Coffee Frappe"], 0.24),
                (["Chicken Biryani", "Lemon Soda"], 0.24),
                (["Full Meals", "Buttermilk"], 0.20),
                (["Paneer Butter Masala Bowl", "Mango Juice"], 0.16),
                (["Chicken Fried Rice", "Sprite"], 0.16),
            ],
            "evening": [
                (["Pani Puri", "Cold Coffee"], 0.24),
                (["Shawarma", "Oreo Shake"], 0.22),
                (["Pav Bhaji", "Watermelon Juice"], 0.20),
                (["Veg Puff", "Tea"], 0.18),
                (["Samosa Chaat", "Filter Coffee"], 0.16),
            ],
        }

        order_counter = 1
        for days_ago in range(28, 0, -1):
            day_dt = now - timedelta(days=days_ago)
            is_weekend = day_dt.weekday() >= 5
            base_orders = rng.randint(6, 10) if is_weekend else rng.randint(14, 22)

            for _ in range(base_orders):
                slot_pick = rng.choices(["morning", "lunch", "evening"], weights=[0.28, 0.45, 0.27])[0]
                if slot_pick == "morning":
                    hour = rng.choices([8, 9, 10, 11], weights=[0.2, 0.4, 0.3, 0.1])[0]
                elif slot_pick == "lunch":
                    hour = rng.choices([12, 13, 14, 15], weights=[0.35, 0.42, 0.18, 0.05])[0]
                else:
                    hour = rng.choices([16, 17, 18, 19], weights=[0.35, 0.38, 0.2, 0.07])[0]

                minute = rng.randint(0, 59)
                order_dt = day_dt.replace(hour=hour, minute=minute, second=rng.randint(0, 59), microsecond=0)

                combos = slot_combos[slot_pick]
                chosen_names = rng.choices([c[0] for c in combos], weights=[c[1] for c in combos])[0]

                is_cancelled = rng.random() < 0.05
                student = rng.choice(students)

                subtotal = Decimal("0.00")
                o_items = []
                for fname in chosen_names:
                    fi = food_map[fname]
                    qty = rng.choices([1, 2], weights=[0.82, 0.18])[0]
                    lt = (Decimal(fi.price) * Decimal(qty)).quantize(Decimal("0.01"))
                    subtotal += lt
                    o_items.append(
                        OrderItem(
                            food_item_id=fi.id,
                            item_name_snapshot=fi.name,
                            unit_price=fi.price,
                            quantity=qty,
                            line_total=lt,
                        )
                    )

                tax = (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))
                total = (subtotal + tax).quantize(Decimal("0.01"))

                order = Order(
                    order_number=f"SC-SMP-{order_counter:04d}",
                    student_id=student.id,
                    status=OrderStatus.CANCELLED if is_cancelled else OrderStatus.COMPLETED,
                    subtotal=subtotal,
                    tax_amount=tax,
                    total_amount=total,
                    notes="Sample historical record for ML training",
                    is_sample_data=True,
                    created_at=order_dt,
                    updated_at=order_dt,
                    confirmed_at=None if is_cancelled else order_dt + timedelta(minutes=1),
                    completed_at=None if is_cancelled else order_dt + timedelta(minutes=14),
                    items=o_items,
                )
                db.add(order)
                db.flush()

                db.add(
                    Payment(
                        order_id=order.id,
                        student_id=student.id,
                        provider=PaymentProvider.SIMULATED_ACADEMIC,
                        razorpay_order_id=f"sim_seed_ord_{order_counter}",
                        razorpay_payment_id=None if is_cancelled else f"sim_seed_pay_{order_counter}",
                        idempotency_key=f"seed_idem_{order_counter}",
                        amount=total,
                        currency="INR",
                        status=PaymentStatus.FAILED if is_cancelled else PaymentStatus.SUCCESSFUL,
                        failure_reason="Sample simulated timeout" if is_cancelled else None,
                        created_at=order_dt,
                        updated_at=order_dt,
                    )
                )
                order_counter += 1

        # 3. Ensure no unsolicited live demo orders are pre-populated for student accounts
        # Students start with a clean Active Orders view until they place their own order.

        # 4. Seed Sample Wastage Estimation Records
        yesterday = (now - timedelta(days=1)).date()
        for fname, prep_q, ord_q in [
            ("Ghee Pongal", 35, 19),
            ("Paneer Butter Masala Bowl", 48, 34),
            ("Chocolate Walnut Brownie", 35, 22),
        ]:
            db.add(
                FoodWastageRecord(
                    food_item_id=food_map[fname].id,
                    record_date=yesterday,
                    prepared_qty=prep_q,
                    ordered_qty=ord_q,
                    estimated_surplus_qty=max(0, prep_q - ord_q),
                    recorded_wastage_qty=None,
                    is_measured=False,
                    notes="Sample analytical surplus estimate (not physically weighed).",
                    is_sample_data=True,
                )
            )

        db.commit()
        summary = train_and_evaluate_models(db)
        print(
            f"Database seeded successfully! Distinct items: {len(food_map)}, Sample orders: {order_counter - 1}, "
            f"ML status: {summary.get('status')}, MAE: {summary.get('demand_model', {}).get('mae')}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
