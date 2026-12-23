import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import StatusBadge from "../components/StatusBadge";
import ChannelBadge from "../components/ChannelBadge";

const ACTIVE_STATUSES = new Set(["OPEN", "PROCESSING"]);

function parseToolResults(value) {
  if (!value) return [];
  try {
    const parsed = typeof value === "string" ? JSON.parse(value) : value;
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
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

export default function SupportTicketDetail() {
  const { ticketId } = useParams();
  const [ticket, setTicket] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [draft, setDraft] = useState("");
  const [resolutionMessage, setResolutionMessage] = useState("");
  const [sending, setSending] = useState(false);

  async function loadTicket({ quiet = false } = {}) {
    if (!quiet) setError("");
    try {
      const payload = await apiClient.getTicket(ticketId);
      setTicket(payload);
      if (!quiet || !draft) setDraft(payload.response || "");
    } catch (requestError) {
      if (!quiet) setError(requestError.message);
    } finally {
      if (!quiet) setLoading(false);
    }
  }

  useEffect(() => {
    setLoading(true);
    loadTicket();
  }, [ticketId]);

  useEffect(() => {
    if (!ticket || !ACTIVE_STATUSES.has(ticket.status)) return undefined;
    const interval = window.setInterval(() => loadTicket({ quiet: true }), 3000);
    return () => window.clearInterval(interval);
  }, [ticket?.status, ticketId]);

  async function respond(status, message = draft.trim()) {
    if (sending) return;
    setError("");
    setSuccess("");
    setSending(true);
    try {
      await apiClient.sendSupportResponse(ticketId, message, status);
      setSuccess(
        status === "RESOLVED"
          ? "The ticket was resolved."
          : status === "AWAITING_INFORMATION"
            ? "The customer was asked for additional information."
            : "The customer-facing response was sent.",
      );
      if (status !== "RESOLVED") setDraft("");
      else setResolutionMessage("");
      await loadTicket();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSending(false);
    }
  }

  if (loading) {
    return (
      <div className="content-state" role="status">
        <span className="spinner" />
        Loading ticket...
      </div>
    );
  }

  if (error && !ticket) {
    return (
      <div className="content-state">
        <div className="form-error" role="alert">{error}</div>
        <button className="button button-secondary" onClick={() => loadTicket()}>
          Try again
        </button>
      </div>
    );
  }

  const toolResults = parseToolResults(ticket.internal_tool_results);

  return (
    <section className="ticket-detail support-detail">
      <div className="detail-heading">
        <div>
          <Link className="back-link" to="/support">
            ← Support dashboard
          </Link>
          <p className="eyebrow">Ticket details</p>
          <h2>Ticket #{ticket.ticket_id}</h2>
        </div>
        <StatusBadge status={ticket.status} />
      </div>

      <div className="ticket-channel-row">
        <ChannelBadge channel={ticket.channel} />
        {ticket.email_subject && <strong>Subject: {ticket.email_subject}</strong>}
      </div>

      {error && <div className="form-error" role="alert">{error}</div>}
      {success && <div className="success-inline" role="status">{success}</div>}

      <div className="ticket-summary">
        <span>Customer request</span>
        <p>{ticket.message}</p>
        <small>
          Submitted {new Date(ticket.created_at).toLocaleString()}
        </small>
      </div>

      <div className="classification-grid">
        {[
          ["Classification", ticket.category],
          ["Intent", ticket.intent],
          ["Priority", ticket.priority],
          ["Sentiment", ticket.sentiment],
          ["Department", ticket.department],
        ].map(([label, value]) => (
          <article key={label}>
            <span>{label}</span>
            <strong>{value || "Not available"}</strong>
          </article>
        ))}
      </div>

      {ticket.ai_recommendation && (
        <section className="detail-section">
          <h3>Internal AI recommendation</h3>
          <p className="internal-note">{ticket.ai_recommendation}</p>
        </section>
      )}

      {toolResults.length > 0 && (
        <section className="detail-section">
          <h3>Verified business information</h3>
          <div className="tool-result-grid">
            {toolResults.map((result, index) => (
              <article className="tool-result" key={`${result.tool}-${index}`}>
                <strong>{result.tool?.replaceAll("_", " ") || "Tool result"}</strong>
                <span>
                  {result.result?.success === false
                    ? "Verification failed"
                    : "Verified"}
                </span>
                {result.result?.data && (
                  <div>
                    {Object.entries(result.result.data).map(([key, value]) => (
                      <p key={key}>
                        <b>{key.replaceAll("_", " ")}:</b>{" "}
                        {readableValue(value)}
                      </p>
                    ))}
                  </div>
                )}
                {result.result?.error && <p>{result.result.error}</p>}
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="conversation">
        <h3>Conversation history</h3>
        {ticket.messages?.length ? (
          <div className="message-list">
            {ticket.messages.map((message) => (
              <article
                className={`message message-${message.sender_role === "CUSTOMER" ? "customer" : "support"}`}
                key={message.message_id}
              >
                <div className="message-meta">
                  <strong>
                    {message.sender_role === "CUSTOMER"
                      ? "Customer"
                      : message.sender_role === "SUPPORT_AGENT"
                        ? "Support"
                        : "Customer Support"}
                  </strong>
                  <time>{new Date(message.created_at).toLocaleString()}</time>
                </div>
                <p>{message.message}</p>
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">No conversation messages yet.</p>
        )}
      </section>

      <section className="detail-section response-editor">
        <h3>Customer-facing response</h3>
        <p>
          Review and edit the available draft before sending it to the customer.
        </p>
        <textarea
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          minLength="1"
          maxLength="4000"
          rows="6"
          required
        />
        <div className="response-actions">
          <label htmlFor="resolution-message">
            Optional final resolution message
          </label>
          <textarea
            id="resolution-message"
            value={resolutionMessage}
            onChange={(event) => setResolutionMessage(event.target.value)}
            maxLength="4000"
            rows="3"
          />
          <button
            className="button button-primary"
            disabled={sending || !draft.trim()}
            onClick={() => respond("ANSWERED")}
          >
            Send response
          </button>
          <button
            className="button button-secondary"
            disabled={sending || !draft.trim()}
            onClick={() => respond("AWAITING_INFORMATION")}
          >
            Request information
          </button>
          <button
            className="button button-secondary"
            disabled={sending || !draft.trim() || ticket.status === "RESOLVED"}
            onClick={() =>
              respond("RESOLVED", resolutionMessage.trim())
            }
          >
            Resolve ticket
          </button>
        </div>
      </section>
    </section>
  );
}
