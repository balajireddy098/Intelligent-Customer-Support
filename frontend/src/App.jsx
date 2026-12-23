import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import AppLayout from "./components/AppLayout";
import ProtectedRoute, {
  workspacePath,
} from "./components/ProtectedRoute";
import { LoginPage, RegisterPage } from "./pages/AuthPage";
import CustomerHome from "./pages/CustomerHome";
import CustomerTickets from "./pages/CustomerTickets";
import CustomerTicketDetail from "./pages/CustomerTicketDetail";
import CustomerChat from "./pages/CustomerChat";
import CustomerEmail from "./pages/CustomerEmail";
import SupportDashboard from "./pages/SupportDashboard";
import SupportTicketDetail from "./pages/SupportTicketDetail";
import ManagerDashboard from "./pages/ManagerDashboard";
import ManagerTicketDetail from "./pages/ManagerTicketDetail";
import WorkspacePage from "./pages/WorkspacePage";

export default function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="loading-screen" role="status">
        <span className="spinner" />
        Loading...
      </div>
    );
  }

  return (
    <Routes>
      <Route
        path="/"
        element={
          user ? (
            <Navigate to={workspacePath(user.role)} replace />
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        path="/customer"
        element={
          <ProtectedRoute roles={["CUSTOMER"]}>
            <AppLayout role="CUSTOMER" />
          </ProtectedRoute>
        }
      >
        <Route index element={<CustomerHome />} />
        <Route path="tickets" element={<CustomerTickets />} />
        <Route path="tickets/:ticketId" element={<CustomerTicketDetail />} />
        <Route path="chat" element={<CustomerChat />} />
        <Route path="email" element={<CustomerEmail />} />
      </Route>

      <Route
        path="/support"
        element={
          <ProtectedRoute roles={["SUPPORT_AGENT"]}>
            <AppLayout role="SUPPORT_AGENT" />
          </ProtectedRoute>
        }
      >
        <Route index element={<SupportDashboard />} />
        <Route path="tickets/:ticketId" element={<SupportTicketDetail />} />
      </Route>

      <Route
        path="/manager"
        element={
          <ProtectedRoute roles={["MANAGER"]}>
            <AppLayout role="MANAGER" />
          </ProtectedRoute>
        }
      >
        <Route index element={<ManagerDashboard />} />
        <Route path="approvals" element={<ManagerDashboard />} />
        <Route path="audit" element={<ManagerDashboard />} />
        <Route path="tickets/:ticketId" element={<ManagerTicketDetail />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
