import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import StatusBadge from "../components/StatusBadge";
import ChannelBadge from "../components/ChannelBadge";

export default function CustomerTickets() {
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [channel, setChannel] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [dateRange, setDateRange] = useState("all");
  const [sort, setSort] = useState("newest");

  async function loadTickets() {
    setError("");
    try {
      const payload = await apiClient.listTickets({ channel });
      setTickets(payload.tickets);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTickets();
  }, [channel]);

  const filteredTickets = useMemo(() => {
    const query = search.trim().toLowerCase();
    const now = Date.now();
    const rangeDays = {
      "7": 7,
      "30": 30,
      "90": 90,
    }[dateRange];

    const filtered = tickets.filter((ticket) => {
      const matchesQuery =
        !query ||
        [
          ticket.ticket_id,
          ticket.message,
          ticket.email_subject,
        ].some((value) =>
          String(value || "").toLowerCase().includes(query),
        );
      const matchesStatus = !status || ticket.status === status;
      const matchesDate =
        !rangeDays ||
        now - new Date(ticket.created_at).getTime() <=
          rangeDays * 24 * 60 * 60 * 1000;
      return matchesQuery && matchesStatus && matchesDate;
    });

    return [...filtered].sort((left, right) => {
      if (sort === "oldest") {
        return new Date(left.created_at) - new Date(right.created_at);
      }
      if (sort === "updated") {
        return new Date(right.updated_at) - new Date(left.updated_at);
      }
      return new Date(right.created_at) - new Date(left.created_at);
    });
  }, [tickets, search, status, dateRange, sort]);

  if (loading) {
    return (
      <div className="content-state" role="status">
        <span className="spinner" />
        Loading tickets...
      </div>
    );
  }

  if (error) {
    return (
      <div className="content-state">
        <div className="form-error" role="alert">{error}</div>
        <button className="button button-secondary" onClick={loadTickets}>
          Try again
        </button>
      </div>
    );
  }

  return (
    <section>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Support history</p>
          <h2>My Tickets</h2>
          <p>View your current requests and their customer-facing responses.</p>
        </div>
        <Link className="button button-primary" to="/customer">
          New request
        </Link>
      </div>

      <div className="filter-row">
        <label>
          Search
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Ticket ID, request or subject"
          />
        </label>
        <label>
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All statuses</option>
            <option value="OPEN">Submitted</option>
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
          Channel
          <select value={channel} onChange={(event) => setChannel(event.target.value)}>
            <option value="">All channels</option>
            <option value="Web">Web</option>
            <option value="Chat">Chat</option>
            <option value="Email">Email</option>
          </select>
        </label>
        <label>
          Date range
          <select
            value={dateRange}
            onChange={(event) => setDateRange(event.target.value)}
          >
            <option value="all">All time</option>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
          </select>
        </label>
        <label>
          Sort
          <select value={sort} onChange={(event) => setSort(event.target.value)}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="updated">Recently updated</option>
          </select>
        </label>
        <button
          className="button button-secondary"
          onClick={() => {
            setSearch("");
            setStatus("");
            setChannel("");
            setDateRange("all");
            setSort("newest");
          }}
        >
          Clear filters
        </button>
      </div>

      <p className="filter-count">{filteredTickets.length} matching tickets</p>

      {filteredTickets.length === 0 ? (
        <div className="empty-state">
          <h3>No tickets yet</h3>
          <p>Submit a support request to create your first ticket.</p>
          <Link className="button button-primary" to="/customer">
            Create a ticket
          </Link>
        </div>
      ) : (
        <div className="ticket-list">
          {filteredTickets.map((ticket) => (
            <Link
              className="ticket-row"
              key={ticket.ticket_id}
              to={`/customer/tickets/${ticket.ticket_id}`}
            >
              <div>
                <span className="ticket-id">Ticket #{ticket.ticket_id}</span>
                <ChannelBadge channel={ticket.channel} />
                <p>{ticket.message}</p>
                <small>
                  {ticket.email_subject && `${ticket.email_subject} · `}
                  Updated {new Date(ticket.updated_at).toLocaleString()}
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
