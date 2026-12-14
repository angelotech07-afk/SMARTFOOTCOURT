import { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { CartProvider } from './context/CartContext';
import { ToastProvider, useToast } from './context/ToastContext';
import { api } from './services/api';
import { useInventoryWebSocket, useOrderWebSocket } from './hooks/useOrderWebSocket';

import LoginPage from './pages/auth/LoginPage';
import RegisterPage from './pages/auth/RegisterPage';

import StudentLayout from './layouts/StudentLayout';
import StudentMenuPage from './pages/student/StudentMenuPage';
import StudentCartCheckoutPage from './pages/student/StudentCartCheckoutPage';
import StudentOrdersPage from './pages/student/StudentOrdersPage';
import StudentPaymentsPage from './pages/student/StudentPaymentsPage';
import StudentComplaintsPage from './pages/student/StudentComplaintsPage';
import StudentProfilePage from './pages/student/StudentProfilePage';

import StaffLayout from './layouts/StaffLayout';
import StaffQueuePage from './pages/staff/StaffQueuePage';
import StaffInventoryPage from './pages/staff/StaffInventoryPage';
import StaffVerifyQRPage from './pages/staff/StaffVerifyQRPage';
import StaffCollectionHistoryPage from './pages/staff/StaffCollectionHistoryPage';
import StaffSummaryPage from './pages/staff/StaffSummaryPage';
import StaffComplaintsPage from './pages/staff/StaffComplaintsPage';

import AdminLayout from './layouts/AdminLayout';
import AdminOverviewPage from './pages/admin/AdminOverviewPage';
import AdminPickupLanesPage from './pages/admin/AdminPickupLanesPage';
import AdminMenuPage from './pages/admin/AdminMenuPage';
import AdminUsersPage from './pages/admin/AdminUsersPage';
import AdminTransactionsPage from './pages/admin/AdminTransactionsPage';
import AdminComplaintsPage from './pages/admin/AdminComplaintsPage';
import AdminAnalyticsMLPage from './pages/admin/AdminAnalyticsMLPage';
import AdminReportsPage from './pages/admin/AdminReportsPage';

import PickupDisplayBoardPage from './pages/display/PickupDisplayBoardPage';

const ACTIVE_ORDER_STATUSES = ['Paid', 'Confirmed', 'Accepted', 'Preparing', 'Prepared', 'Ready'];

function StudentPortal() {
  const { showToast } = useToast();
  const [orders, setOrders] = useState([]);
  const [activeOrders, setActiveOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [unreadComplaints, setUnreadComplaints] = useState(0);

  const fetchOrders = useCallback(async () => {
    try {
      const [allData, activeData, notifRes] = await Promise.all([
        api.get('/api/orders/my'),
        api.get('/api/orders/my/active'),
        api.get('/api/notifications/my'),
      ]);
      setOrders(allData);
      setActiveOrders(activeData);
      setUnreadComplaints(notifRes?.unread_count || 0);
    } catch {
      // handled on mount
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOrders();
  }, [fetchOrders]);

  const handleWsEvent = useCallback(
    (msg) => {
      if (msg?.event?.startsWith('complaint_')) {
        if (msg.event === 'complaint_updated' || msg.event === 'complaint_message') {
          setUnreadComplaints((n) => n + 1);
          showToast(msg.summary || 'Your complaint has a new update.', {
            type: 'info',
            title: 'Complaint Update',
          });
        }
        return;
      }
      if (!msg?.order) return;
      const incoming = msg.order;
      setOrders((prev) => {
        const exists = prev.some((o) => o.id === incoming.id);
        return exists
          ? prev.map((o) => (o.id === incoming.id ? incoming : o))
          : [incoming, ...prev];
      });
      setActiveOrders((prev) => {
        const isStillActive = ACTIVE_ORDER_STATUSES.includes(incoming.status);
        if (!isStillActive) {
          return prev.filter((o) => o.id !== incoming.id);
        }
        const exists = prev.some((o) => o.id === incoming.id);
        return exists
          ? prev.map((o) => (o.id === incoming.id ? incoming : o))
          : [incoming, ...prev];
      });
      if (msg.event === 'order_collected') {
        showToast(`Order ${incoming.pickup_token || incoming.order_number} collected!`, {
          type: 'success',
          title: 'Order Collected',
        });
      } else if (msg.event === 'order_cancelled') {
        showToast(`Order ${incoming.order_number} was cancelled.`, {
          type: 'info',
          title: 'Order Cancelled',
        });
      }
    },
    [showToast]
  );

  const handleOrderUpdated = useCallback(
    (updatedOrder) => {
      if (updatedOrder?.id) {
        setOrders((prev) =>
          prev.some((o) => o.id === updatedOrder.id)
            ? prev.map((o) => (o.id === updatedOrder.id ? updatedOrder : o))
            : [updatedOrder, ...prev]
        );
        setActiveOrders((prev) =>
          ACTIVE_ORDER_STATUSES.includes(updatedOrder.status)
            ? prev.map((o) => (o.id === updatedOrder.id ? updatedOrder : o))
            : prev.filter((o) => o.id !== updatedOrder.id)
        );
      }
      fetchOrders();
    },
    [fetchOrders]
  );

  const wsStatus = useOrderWebSocket('student', handleWsEvent, true);

  return (
    <Routes>
      <Route element={<StudentLayout wsStatus={wsStatus} unreadComplaints={unreadComplaints} />}>
        <Route path="menu" element={<StudentMenuPage activeOrders={activeOrders} />} />
        <Route path="cart" element={<StudentCartCheckoutPage onOrderUpdated={fetchOrders} />} />
        <Route
          path="orders"
          element={
            <StudentOrdersPage
              orders={orders}
              loading={loading}
              onRefresh={fetchOrders}
              onOrderUpdated={handleOrderUpdated}
            />
          }
        />
        <Route path="payments" element={<StudentPaymentsPage />} />
        <Route
          path="complaints"
          element={<StudentComplaintsPage orders={orders} onNotificationCountChange={setUnreadComplaints} />}
        />
        <Route path="profile" element={<StudentProfilePage />} />
        <Route path="*" element={<Navigate to="/student/menu" replace />} />
      </Route>
    </Routes>
  );
}

function StaffPortal() {
  const { showToast } = useToast();
  const [orders, setOrders] = useState([]);
  const [alerts, setAlerts] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchQueue = useCallback(async () => {
    try {
      const [data, alertRes] = await Promise.all([
        api.get('/api/staff/orders'),
        api.get('/api/inventory/alerts').catch(() => null),
      ]);
      setOrders(data);
      if (alertRes) setAlerts(alertRes);
    } catch {
      // ignore transient error
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchQueue();
  }, [fetchQueue]);

  const handleWsEvent = useCallback(
    (msg) => {
      if (!msg?.order) return;
      setOrders((prev) => {
        const exists = prev.some((o) => o.id === msg.order.id);
        return exists
          ? prev.map((o) => (o.id === msg.order.id ? msg.order : o))
          : [msg.order, ...prev];
      });
      if (msg.event === 'order_confirmed') {
        const tokenLabel = msg.order.pickup_token
          ? `Token ${msg.order.pickup_token} (Rack ${msg.order.pickup_lane}) · `
          : '';
        showToast(`${tokenLabel}New paid order ${msg.order.order_number} sent to Kitchen!`, {
          type: 'success',
          title: 'New Paid Order',
        });
      } else if (msg.event === 'order_collected') {
        showToast(
          `${msg.order.pickup_token || msg.order.order_number} collected at Rack ${msg.order.pickup_lane || '-'}.`,
          {
            type: 'info',
            title: 'Collection Completed',
          }
        );
      } else if (msg.event === 'order_cancelled') {
        showToast(
          `Order ${msg.order.order_number} was cancelled and stock restored.`,
          {
            type: 'info',
            title: 'Order Cancelled',
          }
        );
      }
    },
    [showToast]
  );

  const handleInventoryWs = useCallback((msg) => {
    if (msg?.event === 'inventory_updated' && msg.alerts) {
      setAlerts(msg.alerts);
    }
  }, []);

  const wsStatus = useOrderWebSocket('staff', handleWsEvent, true);
  useInventoryWebSocket(handleInventoryWs, true);

  return (
    <Routes>
      <Route element={<StaffLayout wsStatus={wsStatus} alertCount={alerts?.total_alert_count ?? 0} />}>
        <Route path="queue" element={<StaffQueuePage orders={orders} loading={loading} onRefresh={fetchQueue} alerts={alerts} />} />
        <Route path="inventory" element={<StaffInventoryPage onAlertsChange={setAlerts} />} />
        <Route path="verify" element={<StaffVerifyQRPage orders={orders} onRefresh={fetchQueue} />} />
        <Route path="history" element={<StaffCollectionHistoryPage orders={orders} loading={loading} onRefresh={fetchQueue} />} />
        <Route path="summary" element={<StaffSummaryPage />} />
        <Route path="complaints" element={<StaffComplaintsPage />} />
        <Route path="lanes" element={<Navigate to="/staff/queue" replace />} />
        <Route path="*" element={<Navigate to="/staff/queue" replace />} />
      </Route>
    </Routes>
  );
}

function AdminPortal() {
  return (
    <Routes>
      <Route element={<AdminLayout />}>
        <Route path="overview" element={<AdminOverviewPage />} />
        <Route path="lanes" element={<AdminPickupLanesPage />} />
        <Route path="menu" element={<AdminMenuPage />} />
        <Route path="users" element={<AdminUsersPage />} />
        <Route path="transactions" element={<AdminTransactionsPage />} />
        <Route path="complaints" element={<AdminComplaintsPage />} />
        <Route path="analytics" element={<AdminAnalyticsMLPage />} />
        <Route path="reports" element={<AdminReportsPage />} />
        <Route path="*" element={<Navigate to="/admin/overview" replace />} />
      </Route>
    </Routes>
  );
}

function RoleGuard({ allowed, children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm font-semibold text-slate-500">
        Loading SmartFoodCourt...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!allowed.includes(user.role)) {
    const dest = user.role === 'admin' ? '/admin/overview' : user.role === 'staff' ? '/staff/queue' : '/student/menu';
    return <Navigate to={dest} replace />;
  }
  return children;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === 'admin') return <Navigate to="/admin/overview" replace />;
  if (user.role === 'staff') return <Navigate to="/staff/queue" replace />;
  return <Navigate to="/student/menu" replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <CartProvider>
            <Routes>
              <Route path="/" element={<HomeRedirect />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/display" element={<PickupDisplayBoardPage />} />

              <Route
                path="/student/*"
                element={
                  <RoleGuard allowed={['student']}>
                    <StudentPortal />
                  </RoleGuard>
                }
              />
              <Route
                path="/staff/*"
                element={
                  <RoleGuard allowed={['staff']}>
                    <StaffPortal />
                  </RoleGuard>
                }
              />
              <Route
                path="/admin/*"
                element={
                  <RoleGuard allowed={['admin']}>
                    <AdminPortal />
                  </RoleGuard>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </CartProvider>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
