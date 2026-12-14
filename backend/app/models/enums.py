import enum


class UserRole(str, enum.Enum):
    STUDENT = "student"
    STAFF = "staff"
    ADMIN = "admin"


class FoodType(str, enum.Enum):
    VEG = "VEG"
    NON_VEG = "NON_VEG"
    EGG = "EGG"


class OrderStatus(str, enum.Enum):
    AWAITING_PAYMENT = "Awaiting Payment"
    PAID = "Paid"
    CANCELLATION_PENDING = "Cancellation Pending"
    COLLECTED = "Collected"
    # Historical statuses preserved so existing database records remain readable
    CONFIRMED = "Confirmed"
    ACCEPTED = "Accepted"
    PREPARING = "Preparing"
    PREPARED = "Prepared"
    READY = "Ready"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


COLLECTABLE_ORDER_STATUSES = (
    OrderStatus.PAID,
    OrderStatus.CONFIRMED,
    OrderStatus.ACCEPTED,
    OrderStatus.PREPARING,
    OrderStatus.PREPARED,
    OrderStatus.READY,
)

COLLECTED_ORDER_STATUSES = (
    OrderStatus.COLLECTED,
    OrderStatus.COMPLETED,
)


class PackingStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    PACKED = "PACKED"


class PaymentStatus(str, enum.Enum):
    PENDING = "Pending"
    SUCCESSFUL = "Successful"
    FAILED = "Failed"
    REFUNDED = "Refunded"


class PaymentProvider(str, enum.Enum):
    RAZORPAY_TEST = "razorpay_test"
    SIMULATED_ACADEMIC = "simulated_academic"


class ReservationStatus(str, enum.Enum):
    RESERVED = "RESERVED"
    CONSUMED = "CONSUMED"
    RELEASED = "RELEASED"
    RESTORED = "RESTORED"


class StockMovementType(str, enum.Enum):
    INITIAL_STOCK = "INITIAL_STOCK"
    RESTOCK = "RESTOCK"
    MANUAL_ADJUSTMENT = "MANUAL_ADJUSTMENT"
    ORDER_RESERVED = "ORDER_RESERVED"
    PAYMENT_CONFIRMED = "PAYMENT_CONFIRMED"
    RESERVATION_RELEASED = "RESERVATION_RELEASED"
    ORDER_CANCELLED_RESTORE = "ORDER_CANCELLED_RESTORE"


class ComplaintCategory(str, enum.Enum):
    FOOD_QUALITY = "Food Quality"
    WRONG_FOOD_ITEM = "Wrong Food Item"
    MISSING_FOOD_ITEM = "Missing Food Item"
    PAYMENT_ISSUE = "Payment Issue"
    ORDER_DELAY = "Order Delay"
    STAFF_BEHAVIOUR = "Staff Behaviour"
    HYGIENE_AND_CLEANLINESS = "Hygiene and Cleanliness"
    QR_TOKEN_ISSUE = "QR / Token Issue"
    OTHER = "Other"


class ComplaintStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"
