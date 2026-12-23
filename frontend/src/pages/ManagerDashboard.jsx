import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import StatusBadge from "../components/StatusBadge";
import ChannelBadge from "../components/ChannelBadge";

const SUMMARY_ITEMS = [
  ["total_tickets", "Total tickets"],
  ["answered", "Answered status"],
  ["ESCALATED", "Escalated"],
  ["pending_approvals", "Pending approvals"],
  ["RESOLVED", "Resolved"],
];

function parseJson(value) {
  if (!value) return {};
  try {
    return typeof value === "string" ? JSON.parse(value) : value;
  } catch {
    return {};
  }
}

function readableValue(value) {
  if (value === null || value === undefined || value === "") return "Not available";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, item]) => `${key.replaceAll("_", " ")}: ${readableValue(item)}`)
      .join(" · ");
  }
  return String(value);
}

function DistributionChart({ title, distribution }) {
  const entries = Object.entries(distribution || {}).filter(([key]) => key);
  const maximum = Math.max(...entries.map(([, count]) => count), 1);

  return (
    <article className="chart-card">
      <h3>{title}</h3>
      {entries.length === 0 ? (
        <p className="muted">No distribution data.</p>
      ) : (
        <div className="chart-list">
          {entries.map(([label, count]) => (
            <div className="chart-row" key={label}>
              <div>
                <span>{label || "Unassigned"}</span>
                <strong>{count}</strong>
              </div>
              <div className="chart-track">
                <span style={{ width: `${(count / maximum) * 100}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </article>
  );
}

export default function ManagerDashboard() {
  const location = useLocation();
  const [dashboard, setDashboard] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [selectedApproval, setSelectedApproval] = useState(null);
  const [approvalTicket, setApprovalTicket] = useState(null);
  const [audit, setAudit] = useState([]);
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [department, setDepartment] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [channel, setChannel] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [approvalStatus, setApprovalStatus] = useState("PENDING_APPROVAL");
  const [page, setPage] = useState(1);

  async function loadManagerData({ quiet = false } = {}) {
    if (!quiet) setError("");
    try {
      const [dashboardPayload, ticketPayload, approvalPayload] =
        await Promise.all([
          apiClient.getDashboard(),
          apiClient.listTickets(),
          apiClient.listApprovals(approvalStatus),
        ]);
      setDashboard(dashboardPayload);
      setTickets(ticketPayload.tickets);
      setApprovals(approvalPayload.approvals);
    } catch (requestError) {
      if (!quiet) setError(requestError.message);
    } finally {
      if (!quiet) setLoading(false);
    }
  }

  useEffect(() => {
    setLoading(true);
    loadManagerData();
  }, [approvalStatus]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      loadManagerData({ quiet: true });
    }, 10000);
    return () => window.clearInterval(interval);
  }, [approvalStatus]);

  useEffect(() => {
    const section = location.pathname.endsWith("/approvals")
      ? "approvals"
      : location.pathname.endsWith("/audit")
        ? "audit"
        : "overview";
    document.getElementById(section)?.scrollIntoView({ behavior: "smooth" });
  }, [location.pathname]);

  const filteredTickets = useMemo(() => {
    const query = search.trim().toLowerCase();
    return tickets.filter((ticket) =>
      (!department || ticket.department === department) &&
      (!status || ticket.status === status) &&
      (!priority || ticket.priority === priority) &&
      (!channel || ticket.channel === channel) &&
      (!category || ticket.category === category) &&
      (!query || [
        ticket.ticket_id,
        ticket.customer_id,
        ticket.message,
      ].some((value) => String(value || "").toLowerCase().includes(query))),
    );
  }, [tickets, department, status, priority, channel, search, category]);

  const pageSize = 10;
  const pageCount = Math.max(1, Math.ceil(filteredTickets.length / pageSize));
  const pagedTickets = filteredTickets.slice(
    (page - 1) * pageSize,
    page * pageSize,
  );

  const departments = useMemo(
    () => [...new Set(tickets.map((ticket) => ticket.department).filter(Boolean))],
    [tickets],
  );

  async function openApproval(approval) {
    setError("");
    setSuccess("");
    setReason("");
    setSelectedApproval(approval);
    setApprovalTicket(null);
    setAudit([]);
    try {
      const [ticketPayload, auditPayload] = await Promise.all([
        apiClient.getTicket(approval.ticket_id),
        apiClient.getAudit(approval.ticket_id),
      ]);
      setApprovalTicket(ticketPayload);
      setAudit(auditPayload.logs);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function review(decision) {
    if (!reason.trim()) {
      setError("A review reason is required.");
      return;
    }
    setError("");
    setSuccess("");
    setReviewing(true);
    try {
      await apiClient.reviewApproval(
        selectedApproval.request_id,
        decision,
        reason.trim(),
      );
      setSuccess(
        decision === "APPROVED"
          ? "Approval recorded. The sensitive operation has not been executed."
          : "Request rejected. No sensitive operation was performed.",
      );
      setSelectedApproval(null);
      setApprovalTicket(null);
      setReason("");
      await loadManagerData();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setReviewing(false);
    }
  }

  if (loading) {
    return (
      <div className="content-state" role="status">
        <span className="spinner" />
        Loading manager workspace...
      </div>
    );
  }

  const statusDistribution = dashboard?.status_distribution || {};
  const summaryValues = {
    total_tickets: dashboard?.total_tickets || 0,
    answered: statusDistribution.ANSWERED || 0,
    ESCALATED: statusDistribution.ESCALATED || 0,
    pending_approvals: dashboard?.pending_approvals || 0,
    RESOLVED: statusDistribution.RESOLVED || 0,
  };

  return (
    <section>
      <div id="overview" className="page-heading">
        <div>
          <p className="eyebrow">Manager overview</p>
          <h2>Operational overview</h2>
          <p>Live statistics across all departments.</p>
        </div>
        <button className="button button-secondary" onClick={() => loadManagerData()}>
          Refresh
        </button>
      </div>

      {error && <div className="form-error" role="alert">{error}</div>}
      {success && <div className="success-inline" role="status">{success}</div>}

      <div className="summary-grid manager-summary">
        {SUMMARY_ITEMS.map(([key, label]) => (
          <article className="summary-card" key={key}>
            <span>{label}</span>
            <strong>{summaryValues[key]}</strong>
          </article>
        ))}
      </div>

      <div className="chart-grid">
        <DistributionChart
          title="Tickets by department"
          distribution={dashboard?.department_distribution}
        />
        <DistributionChart
          title="Tickets by priority"
          distribution={dashboard?.priority_distribution}
        />
        <DistributionChart
          title="Tickets by status"
          distribution={statusDistribution}
        />
        <DistributionChart
          title="Tickets by channel"
          distribution={dashboard?.channel_distribution}
        />
      </div>

      <section id="monitoring" className="manager-section">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Ticket monitoring</p>
            <h2>All departments</h2>
          </div>
          <span>{filteredTickets.length} tickets</span>
        </div>
        <div className="queue-toolbar manager-toolbar">
          <label>
            Department
            <select
              value={department}
              onChange={(event) => {
                setDepartment(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All departments</option>
              {departments.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Search
            <input
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
              placeholder="Ticket, customer or request"
            />
          </label>
          <label>
            Status
            <select
              value={status}
              onChange={(event) => {
                setStatus(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All statuses</option>
              {[
                "OPEN",
                "PROCESSING",
                "AWAITING_INFORMATION",
                "ANSWERED",
                "ESCALATED",
                "PENDING_APPROVAL",
                "APPROVED_FOR_PROCESSING",
                "REJECTED",
                "RESOLVED",
              ].map((item) => (
                <option key={item} value={item}>
                  {item.replaceAll("_", " ").toLowerCase()}
                </option>
              ))}
            </select>
          </label>
          <label>
            Priority
            <select
              value={priority}
              onChange={(event) => {
                setPriority(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All priorities</option>
              {Object.keys(dashboard?.priority_distribution || {}).map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Channel
            <select
              value={channel}
              onChange={(event) => {
                setChannel(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All channels</option>
              <option value="Web">Web</option>
              <option value="Chat">Chat</option>
              <option value="Email">Email</option>
            </select>
          </label>
          <label>
            Category
            <select
              value={category}
              onChange={(event) => {
                setCategory(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All categories</option>
              {[
                "ACCOUNT",
                "ORDER",
                "REFUND",
                "INVOICE",
                "CONTACT",
                "PAYMENT",
                "FEEDBACK",
                "DELIVERY",
                "SHIPPING",
                "SUBSCRIPTION",
                "CANCEL",
                "UNKNOWN",
              ].map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>
          <button
            className="button button-secondary"
            onClick={() => {
              setDepartment("");
              setStatus("");
              setPriority("");
              setChannel("");
              setSearch("");
              setCategory("");
              setPage(1);
            }}
          >
            Clear filters
          </button>
        </div>
        {filteredTickets.length === 0 ? (
          <div className="empty-state">
            <h3>No tickets found</h3>
            <p>No tickets match the selected monitoring filters.</p>
          </div>
        ) : (
          <div className="ticket-list">
            {pagedTickets.map((ticket) => (
              <Link
                className="ticket-row manager-ticket"
                key={ticket.ticket_id}
                to={`/manager/tickets/${ticket.ticket_id}`}
              >
                <div>
                  <span className="ticket-id">Ticket #{ticket.ticket_id}</span>
                  <ChannelBadge channel={ticket.channel} />
                  <p>{ticket.message}</p>
                  <small>
                    {ticket.department || "Unassigned"} ·
                    {" "}{ticket.priority || "No priority"} ·
                    {" "}{ticket.category || "Unclassified"} ·
                    {" "}Customer {ticket.customer_id || "unknown"} ·
                    {" "}{new Date(ticket.created_at).toLocaleString()}
                  </small>
                </div>
                <StatusBadge status={ticket.status} />
              </Link>
            ))}
          </div>
        )}
        {filteredTickets.length > pageSize && (
          <div className="pagination">
            <button
              className="button button-secondary"
              disabled={page <= 1}
              onClick={() => setPage((current) => current - 1)}
            >
              Previous
            </button>
            <span>Page {page} of {pageCount}</span>
            <button
              className="button button-secondary"
              disabled={page >= pageCount}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </button>
          </div>
        )}
      </section>

      <section id="approvals" className="manager-section">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Approval workspace</p>
            <h2>Sensitive actions</h2>
          </div>
          <select
            value={approvalStatus}
            onChange={(event) => {
              setApprovalStatus(event.target.value);
              setSelectedApproval(null);
            }}
          >
            <option value="PENDING_APPROVAL">Pending</option>
            <option value="APPROVED">Approved history</option>
            <option value="REJECTED">Rejected history</option>
            <option value="ALL">All approvals</option>
          </select>
        </div>
        <div className="approval-notice">
          Approval records a decision only. It does not execute the sensitive action.
        </div>
        {approvals.length === 0 ? (
          <div className="empty-state">
            <h3>No approval requests</h3>
            <p>There are no requests matching this approval status.</p>
          </div>
        ) : (
          <div className="approval-list">
            {approvals.map((approval) => (
              <button
                className="approval-card"
                key={approval.request_id}
                onClick={() => openApproval(approval)}
              >
                <span>Request #{approval.request_id}</span>
                <strong>{approval.action_type.replaceAll("_", " ")}</strong>
                <small>Ticket #{approval.ticket_id}</small>
                <StatusBadge status={approval.status} />
              </button>
            ))}
          </div>
        )}

        {selectedApproval && (
          <div className="approval-detail">
            <h3>Approval request #{selectedApproval.request_id}</h3>
            <p>
              <b>Status:</b> {selectedApproval.status.replaceAll("_", " ")}
            </p>
            {selectedApproval.reviewer && (
              <p><b>Reviewer:</b> {selectedApproval.reviewer}</p>
            )}
            {selectedApproval.review_reason && (
              <p><b>Review reason:</b> {selectedApproval.review_reason}</p>
            )}
            {selectedApproval.reviewed_at && (
              <p>
                <b>Reviewed:</b>{" "}
                {new Date(selectedApproval.reviewed_at).toLocaleString()}
              </p>
            )}
            <p className="approval-notice">
              Approving changes the ticket status to approved for processing. The
              requested sensitive operation remains unexecuted.
            </p>
            {approvalTicket ? (
              <>
                <div className="ticket-summary">
                  <span>Customer request</span>
                  <p>{approvalTicket.message}</p>
                </div>
                <div className="approval-facts">
                  <article>
                    <span>Requested action</span>
                    <strong>{selectedApproval.action_type.replaceAll("_", " ")}</strong>
                  </article>
                  {Object.entries(parseJson(selectedApproval.details).entities || {}).map(
                    ([key, value]) => (
                      <article key={key}>
                        <span>{key.replaceAll("_", " ")}</span>
                        <strong>{readableValue(value)}</strong>
                      </article>
                    ),
                  )}
                </div>
                {parseJson(selectedApproval.details).tool_results?.length > 0 && (
                  <div className="detail-section">
                    <h3>Verified information and eligibility</h3>
                    {parseJson(selectedApproval.details).tool_results.map(
                      (result, index) => (
                        <div className="tool-result" key={`${result.tool}-${index}`}>
                          <strong>{result.tool?.replaceAll("_", " ")}</strong>
                          <span>{result.success ? "Verified" : "Verification failed"}</span>
                          {result.data && (
                            <p>{readableValue(result.data)}</p>
                          )}
                          {result.error && <p>{result.error}</p>}
                        </div>
                      ),
                    )}
                  </div>
                )}
              </>
            ) : (
              <p className="muted">Loading approval details...</p>
            )}
            {selectedApproval.status === "PENDING_APPROVAL" && (
              <>
                <label className="reason-field">
                  Mandatory review reason
                  <textarea
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    maxLength="1000"
                    rows="4"
                    required
                  />
                </label>
                <div className="response-actions">
                  <button
                    className="button button-primary"
                    disabled={reviewing || !reason.trim()}
                    onClick={() => review("APPROVED")}
                  >
                    Approve decision
                  </button>
                  <button
                    className="button button-secondary"
                    disabled={reviewing || !reason.trim()}
                    onClick={() => review("REJECTED")}
                  >
                    Reject request
                  </button>
                </div>
              </>
            )}
          </div>
        )}
      </section>

      <section id="audit" className="manager-section">
        <div className="section-heading">
          <div>
            <p className="eyebrow">Audit trail</p>
            <h2>Review activity</h2>
          </div>
        </div>
        {selectedApproval && approvalTicket ? (
          audit.length ? (
            <div className="audit-list">
              {audit.map((entry) => (
                <article key={entry.log_id}>
                  <div>
                    <strong>{entry.action.replaceAll("_", " ")}</strong>
                    <time>{new Date(entry.created_at).toLocaleString()}</time>
                  </div>
                  {entry.details && (
                    <p>{readableValue(parseJson(entry.details))}</p>
                  )}
                </article>
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <h3>No audit events</h3>
              <p>This ticket has no recorded audit events.</p>
            </div>
          )
        ) : (
          <div className="empty-state">
            <h3>Select an approval</h3>
            <p>Open a pending approval to view its ticket audit trail.</p>
          </div>
        )}
      </section>
    </section>
  );
}
