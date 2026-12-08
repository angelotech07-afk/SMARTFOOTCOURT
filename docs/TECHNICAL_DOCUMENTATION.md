# SmartFoodCourt – Technical Documentation (B.Sc. Computer Science Final-Year Project)

## 1. Problem Statement & Motivation
Campus food courts frequently suffer from long queues during break intervals, manual token errors, cash-handling delays, unverified order claims, and daily food over-preparation or stockouts. **SmartFoodCourt** addresses these operational bottlenecks using an integrated web ordering workflow, cryptographic QR collection verification, WebSocket queue synchronization, complaint/feedback resolution, and machine-learning demand forecasting.

---

## 2. Database Schema (13 Normalized Tables)

All entities are modeled in SQLAlchemy 2.0 (`backend/app/models/`) and versioned with Alembic (`database/migrations/`):

1. `users`: Core identity, email (unique), bcrypt password hash, role (`student` | `staff` | `admin`), `is_active`.
2. `student_profiles`: 1-to-1 with `users`; unique `roll_number`, `department`, `year_of_study`, `phone`.
3. `staff_profiles`: 1-to-1 with `users`; unique `employee_code`, `counter_name`, `shift`.
4. `food_categories`: Menu groupings with `display_order` and `is_active`.
5. `food_items`: Belongs to `food_categories`; `price > 0` check constraint, `prep_time_minutes`, `is_available`, `is_veg`, `image_url`.
6. `inventory`: 1-to-1 with `food_items`; `current_stock >= 0`, `daily_prepared_qty`, `low_stock_threshold`.
7. `orders`: Belongs to `users` (`student_id`); unique `order_number`, `status`, `subtotal`, `tax_amount`, `total_amount`, `is_sample_data` provenance flag.
8. `order_items`: Line-item snapshots (`item_name_snapshot`, `unit_price`, `quantity >= 1`, `line_total`) preserving historical pricing integrity.
9. `payments`: Tracks `provider` (`razorpay_test` | `simulated_academic`), `razorpay_order_id`, unique `razorpay_payment_id`, `idempotency_key`, `status` (`Pending` | `Successful` | `Failed` | `Refunded`).
10. `qr_tokens`: 1-to-1 with `orders`; unique `token_code` (`TK-XXXX-XXXX`), HMAC-SHA256 `qr_signature`, base64 PNG image, `is_used`, `used_at`, `verified_by_staff_id`, `expires_at`.
11. `order_status_history`: Audit trail of every status transition with `from_status`, `to_status`, `changed_by_user_id`, and timestamp.
12. `demand_predictions`: Persisted ML output per `food_item_id` & `target_date` storing `actual_historical_avg`, `predicted_demand`, `recommended_prep_qty`, `mae_score`, `rmse_score`, and `is_based_on_sample_data`.
13. `food_wastage_records`: Stores `prepared_qty`, `ordered_qty`, `estimated_surplus_qty`, optional `recorded_wastage_qty`, and boolean `is_measured` to strictly distinguish analytical estimates from physically weighed wastage.

---

## 3. Security & Payment Integrity Design

- **Password Security**: `bcrypt` with per-user random salt (cost factor 12).
- **Stateless Auth & RBAC**: Signed HS256 JWT tokens validated via FastAPI dependencies (`require_student`, `require_staff`, `require_admin`).
- **Payment-First Order Confirmation**:
  1. Cart checkout creates an order in `Awaiting Payment`. Staff APIs filter out `Awaiting Payment` orders so kitchen preparation never begins without payment.
  2. Payment initiation records a unique `idempotency_key` and gateway order ID.
  3. Payment verification checks HMAC-SHA256 signatures on the backend (either Razorpay SDK `verify_payment_signature` or Academic Simulation HMAC).
  4. Duplicate payment callbacks and reused `razorpay_payment_id` values are rejected with HTTP `409 Conflict`.
  5. Only after verification succeeds are stock decremented, order moved to `Confirmed`, and QR token issued.
- **QR Privacy & Anti-Replay**:
  - QR payload JSON contains only `{"t": token_code, "o": order_number, "s": hmac_sig}` — **zero student PII** (no email, phone, or roll number).
  - Staff verification validates HMAC integrity, expiry, `PaymentStatus.SUCCESSFUL`, `OrderStatus.READY`, and `is_used == False`, then atomically sets `is_used = True` and `OrderStatus.COMPLETED`.

---

## 4. Machine Learning Methodology

Implemented in `backend/app/ml/engine.py`:

### 4.1 Model 1: Food Demand Prediction
- **Algorithm**: `RandomForestRegressor` (`n_estimators=150`, `max_depth=8`).
- **Features**: `food_item_id`, `category_id`, `price`, `day_of_week`, `is_weekend`, `lag_1_qty`, `rolling_3d_avg`, `rolling_7d_avg`, and cyclical encodings `day_sin`, `day_cos`.
- **Evaluation**: 80/20 train/test split evaluated with Mean Absolute Error (**MAE**) and Root Mean Squared Error (**RMSE**).
- **Output**: Predicted demand + `recommended_prep_qty = ceil(predicted_demand * 1.08)`.

### 4.2 Model 2: Peak Hour Prediction
- **Algorithm**: `GradientBoostingRegressor` (`n_estimators=120`, `max_depth=4`).
- **Features**: `hour`, `day_of_week`, `is_weekend`, cyclical `hour_sin`, `hour_cos`.
- **Output**: Hourly forecast across canteen hours (`08:00`–`20:00`), aggregated into Morning (`08–11`), Afternoon (`12–15`), and Evening (`16–20`) demand slots, top 3 peak hours, and busiest day of the week.

### 4.3 Model 3: Food Trend & Co-Occurrence Analysis
- Aggregates item-level sales velocity (top 5 most popular, bottom 5 least popular), daily/weekly revenue series, and market-basket co-occurrence pairs (`itertools.combinations`) across multi-item orders.

### 4.4 Model 4: Food Wastage Reduction
- Compares ML `recommended_prep_qty` against configured `daily_prepared_qty` to highlight over-preparation or stockout risks.
- Explicitly flags whether physical wastage has been logged (`is_measured=True`) vs analytical surplus estimation (`is_measured=False`).
