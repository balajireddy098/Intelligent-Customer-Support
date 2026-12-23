import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

export default function ProtectedRoute({ roles, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="loading-screen" role="status">
        <span className="spinner" />
        Loading workspace...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (!roles.includes(user.role)) {
    return <Navigate to={workspacePath(user.role)} replace />;
  }

  return children;
}

export function workspacePath(role) {
  if (role === "SUPPORT_AGENT") return "/support";
  if (role === "MANAGER") return "/manager";
  return "/customer";
}
