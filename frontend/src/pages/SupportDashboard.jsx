import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import { useAuth } from "../auth/AuthContext";
import StatusBadge from "../components/StatusBadge";
import ChannelBadge from "../components/ChannelBadge";

const SUMMARY_STATUSES = [
  ["TOTAL", "Total"],
  ["OPEN", "Open"],
  ["PROCESSING", "Processing"],
  ["AWAITING_INFORMATION", "Awaiting information"],
  ["ANSWERED", "Answered"],
  ["ESCALATED", "Escalated"],
  ["PENDING_APPROVAL", "Pending approval"],
  ["APPROVED_FOR_PROCESSING", "Approved for processing"],
  ["REJECTED", "Rejected"],
  ["RESOLVED", "Resolved"],
];

const CATEGORY_OPTIONS = [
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
];

export default function SupportDashboard() {
  const { user } = useAuth();
  const [tickets, setTickets] = useState([]);
  const [allTickets, setAllTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [category, setCategory] = useState("");
  const [channel, setChannel] = useState("");

  async function loadTickets({ quiet = false } = {}) {
    if (!quiet) setError("");
    try {
      const [allPayload, payload] = await Promise.all([
        apiClient.listTickets(),
        apiClient.listTickets({ status, priority, category, channel }),
      ]);
      setTickets(payload.tickets);
      setAllTickets(allPayload.tickets);
    } catch (requestError) {
      if (!quiet) setError(requestError.message);
    } finally {
      if (!quiet) setLoading(false);
    }
  }

  useEffect(() => {
    loadTickets();
  }, [status, priority, category, channel]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      loadTickets({ quiet: true });
    }, 5000);
    return () => window.clearInterval(interval);
  }, [status, priority, category, channel]);

  const counts = useMemo(() => {
    const result = Object.fromEntries(SUMMARY_STATUSES.map(([key]) => [key, 0]));
    result.TOTAL = allTickets.length;
    allTickets.forEach((ticket) => {
      if (Object.hasOwn(result, ticket.status)) result[ticket.status] += 1;
    });
    return result;
  }, [allTickets]);

  const visibleTickets = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return tickets;
    return tickets.filter((ticket) =>
      [
        ticket.ticket_id,
        ticket.message,
        ticket.customer_id,
        ticket.intent,
        ticket.category,
      ].some((value) => String(value || "").toLowerCase().includes(query)),
    );
  }, [tickets, search]);

  if (loading) {
    return (
      <div className="content-state" role="status">
        <span className="spinner" />
        Loading department tickets...
      </div>
    );
  }

  return (
    <section>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Department queue</p>
          <h2>Support dashboard</h2>
          <p>Tickets assigned to {user.department || "your department"}.</p>
        </div>
        <button
          className="button button-secondary"
          onClick={() => loadTickets()}
        >
          Refresh
        </button>
      </div>

      {error && (
        <div className="form-error" role="alert">
          {error}
          <button className="text-button" onClick={() => loadTickets()}>
            Try again
          </button>
        </div>
      )}

      <div className="summary-grid">
        {SUMMARY_STATUSES.map(([key, label]) => (
          <article className="summary-card" key={key}>
            <span>{label}</span>
            <strong>{counts[key]}</strong>
          </article>
        ))}
      </div>

      <div className="queue-toolbar">
        <label className="search-field">
          Search tickets
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Ticket, customer, intent or request"
          />
        </label>
        <label>
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All statuses</option>
            <option value="OPEN">Open</option>
            <option value="PROCESSING">Processing</option>
            <option value="AWAITING_INFORMATION">Awaiting information</option>
            <option value="ANSWERED">Answered</option>
            <option value="ESCALATED">Escalated</option>
            <option value="PENDING_APPROVAL">Pending approval</option>
            <option value="APPROVED_FOR_PROCESSING">Approved for processing</option>
            <option value="REJECTED">Rejected</option>
            <option value="RESOLVED">Resolved</option>
          </select>
        </label>
        <label>
          Priority
          <select value={priority} onChange={(event) => setPriority(event.target.value)}>
            <option value="">All priorities</option>
            <option value="LOW">Low</option>
            <option value="MEDIUM">Medium</option>
            <option value="HIGH">High</option>
            <option value="CRITICAL">Critical</option>
          </select>
        </label>
        <label>
          Category
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
          >
            <option value="">All categories</option>
            {CATEGORY_OPTIONS.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </label>
        <button
          className="button button-secondary"
          onClick={() => {
            setSearch("");
            setStatus("");
            setPriority("");
            setCategory("");
            setChannel("");
          }}
        >
          Clear filters
        </button>
        <label>
          Channel
          <select value={channel} onChange={(event) => setChannel(event.target.value)}>
            <option value="">All channels</option>
            <option value="Web">Web</option>
            <option value="Chat">Chat</option>
            <option value="Email">Email</option>
          </select>
        </label>
      </div>

      {visibleTickets.length === 0 ? (
        <div className="empty-state">
          <h3>No tickets found</h3>
          <p>There are no department tickets matching these filters.</p>
        </div>
      ) : (
        <div className="ticket-list">
          {visibleTickets.map((ticket) => (
            <Link
              className="ticket-row"
              key={ticket.ticket_id}
              to={`/support/tickets/${ticket.ticket_id}`}
            >
              <div>
                <span className="ticket-id">Ticket #{ticket.ticket_id}</span>
                <ChannelBadge channel={ticket.channel} />
                <p>{ticket.message}</p>
                <small>
                  {ticket.priority || "No priority"} · {ticket.category || "Unclassified"}
                  {ticket.email_subject && ` · ${ticket.email_subject}`}
                  {" · "}Customer {ticket.customer_id || "unknown"} ·
                  {" "}
                  {new Date(ticket.created_at).toLocaleString()}
                </small>
              </div>
              <StatusBadge status={ticket.status} />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
