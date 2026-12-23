import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

const roleLabels = {
  CUSTOMER: "Customer",
  SUPPORT_AGENT: "Support Agent",
  MANAGER: "Manager",
};

export default function AppLayout({ role }) {
  const { user, logout } = useAuth();
  const basePath = role === "SUPPORT_AGENT" ? "/support" : `/${role.toLowerCase()}`;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">ICS</span>
          <span>Customer Support</span>
        </div>
        <nav aria-label="Workspace navigation">
          {role === "CUSTOMER" ? (
            <>
              <NavLink to="/customer" end>
                Home
              </NavLink>
              <NavLink to="/customer/tickets">
                My Tickets
              </NavLink>
              <NavLink to="/customer/chat">
                Chat
              </NavLink>
              <NavLink to="/customer/email">
                Email
              </NavLink>
            </>
          ) : role === "MANAGER" ? (
            <>
              <NavLink to="/manager" end>
                Overview
              </NavLink>
              <NavLink to="/manager/approvals">
                Approvals
              </NavLink>
              <NavLink to="/manager/audit">
                Audit
              </NavLink>
            </>
          ) : (
            <NavLink to={basePath} end>
              Overview
            </NavLink>
          )}
        </nav>
        <div className="sidebar-profile">
          <span className="role-pill">{roleLabels[role]}</span>
          <strong>{user.display_name}</strong>
          <span>{user.department || user.email}</span>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <div>
            <span className="eyebrow">{roleLabels[role]} workspace</span>
            <h1>Welcome, {user.display_name}</h1>
          </div>
          <button className="button button-secondary" onClick={logout}>
            Log out
          </button>
        </header>
        <main className="workspace">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
