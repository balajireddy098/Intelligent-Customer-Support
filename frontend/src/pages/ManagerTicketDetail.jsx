import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import StatusBadge from "../components/StatusBadge";
import ChannelBadge from "../components/ChannelBadge";

function parseJson(value) {
  if (!value) return {};
  try {
    return typeof value === "string" ? JSON.parse(value) : value;
  } catch {
    return {};
  }
}

function readable(value) {
  if (value === null || value === undefined || value === "") {
    return "Not available";
  }
  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, item]) => `${key.replaceAll("_", " ")}: ${readable(item)}`)
      .join(" · ");
  }
  return String(value);
}

export default function ManagerTicketDetail() {
  const { ticketId } = useParams();
  const [ticket, setTicket] = useState(null);
  const [audit, setAudit] = useState([]);
  const [approval, setApproval] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    try {
      const [ticketPayload, auditPayload, approvalPayload] =
        await Promise.all([
          apiClient.getTicket(ticketId),
          apiClient.getAudit(ticketId),
          apiClient.listApprovals("ALL"),
        ]);
      setTicket(ticketPayload);
      setAudit(auditPayload.logs);
      setApproval(
        approvalPayload.approvals.find(
          (item) => item.ticket_id === Number(ticketId),
        ) || null,
      );
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setLoading(true);
    load();
  }, [ticketId]);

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
        <button className="button button-secondary" onClick={load}>
          Try again
        </button>
      </div>
    );
  }

  const toolResults = parseJson(ticket.internal_tool_results);
  const approvalDetails = parseJson(approval?.details);

  return (
    <section className="ticket-detail">
      <div className="detail-heading">
        <div>
          <Link className="back-link" to="/manager">
            ← Manager overview
          </Link>
          <p className="eyebrow">Manager ticket inspection</p>
          <h2>Ticket #{ticket.ticket_id}</h2>
        </div>
        <StatusBadge status={ticket.status} />
      </div>

      {error && <div className="form-error" role="alert">{error}</div>}

      <div className="ticket-channel-row">
        <ChannelBadge channel={ticket.channel} />
        {ticket.email_subject && <strong>Subject: {ticket.email_subject}</strong>}
      </div>

      <div className="ticket-summary">
        <span>Original request</span>
        <p>{ticket.message}</p>
        <small>
          Created {new Date(ticket.created_at).toLocaleString()} ·
          Updated {new Date(ticket.updated_at).toLocaleString()}
        </small>
      </div>

      <div className="classification-grid">
        {[
          ["Category", ticket.category],
          ["Intent", ticket.intent],
          ["Priority", ticket.priority],
          ["Sentiment", ticket.sentiment],
          ["Department", ticket.department],
          ["Customer", ticket.customer_id],
        ].map(([label, value]) => (
          <article key={label}>
            <span>{label}</span>
            <strong>{value || "Not available"}</strong>
          </article>
        ))}
      </div>

      {ticket.ai_recommendation && (
        <section className="detail-section">
          <h3>AI recommendation</h3>
          <p className="internal-note">{ticket.ai_recommendation}</p>
        </section>
      )}

      {Array.isArray(toolResults) && toolResults.length > 0 && (
        <section className="detail-section">
          <h3>Verified tool results</h3>
          {toolResults.map((item, index) => (
            <div className="tool-result" key={`${item.tool}-${index}`}>
              <strong>{item.tool?.replaceAll("_", " ")}</strong>
              <p>{readable(item.result?.data || item.result)}</p>
            </div>
          ))}
        </section>
      )}

      {approval && (
        <section className="detail-section">
          <h3>Approval information</h3>
          <p>
            <b>Status:</b> {approval.status.replaceAll("_", " ")}
          </p>
          <p>
            <b>Action:</b> {approval.action_type.replaceAll("_", " ")}
          </p>
          {approvalDetails.entities && (
            <p><b>Entities:</b> {readable(approvalDetails.entities)}</p>
          )}
          {approval.reviewer && (
            <p><b>Reviewer:</b> {approval.reviewer}</p>
          )}
          {approval.review_reason && (
            <p><b>Review reason:</b> {approval.review_reason}</p>
          )}
          {approval.reviewed_at && (
            <p><b>Reviewed:</b> {new Date(approval.reviewed_at).toLocaleString()}</p>
          )}
        </section>
      )}

      <section className="conversation">
        <h3>Conversation history</h3>
        {ticket.messages?.length ? (
          <div className="message-list">
            {ticket.messages.map((item) => (
              <article className="message" key={item.message_id}>
                <div className="message-meta">
                  <strong>{item.sender_role}</strong>
                  <time>{new Date(item.created_at).toLocaleString()}</time>
                </div>
                <p>{item.message}</p>
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">No conversation history.</p>
        )}
      </section>

      <section className="detail-section">
        <h3>Ticket audit trail</h3>
        {audit.length ? (
          <div className="audit-list">
            {audit.map((item) => (
              <article key={item.log_id}>
                <div>
                  <strong>{item.action.replaceAll("_", " ")}</strong>
                  <time>{new Date(item.created_at).toLocaleString()}</time>
                </div>
                {item.details && <p>{readable(parseJson(item.details))}</p>}
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">No audit events.</p>
        )}
      </section>
    </section>
  );
}
