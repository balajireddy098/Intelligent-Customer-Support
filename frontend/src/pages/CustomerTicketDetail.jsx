import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import StatusBadge from "../components/StatusBadge";
import ChannelBadge from "../components/ChannelBadge";

const ACTIVE_STATUSES = new Set(["OPEN", "PROCESSING"]);

export default function CustomerTicketDetail() {
  const { ticketId } = useParams();
  const [ticket, setTicket] = useState(null);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [followUp, setFollowUp] = useState("");
  const [sending, setSending] = useState(false);
  const [success, setSuccess] = useState("");

  async function loadTicket({ quiet = false } = {}) {
    if (!quiet) setError("");
    try {
      const payload = await apiClient.getTicket(ticketId);
      setTicket(payload);
      if (payload.status === "AWAITING_INFORMATION") {
        const orderPayload = await apiClient.listOrders();
        setOrders(orderPayload.orders);
      }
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

    const interval = window.setInterval(() => {
      loadTicket({ quiet: true });
    }, 3000);
    return () => window.clearInterval(interval);
  }, [ticket?.status, ticketId]);

  async function sendFollowUp(event) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setSending(true);
    try {
      await apiClient.addFollowUp(ticketId, followUp.trim());
      setFollowUp("");
      setSuccess("Your follow-up was added.");
      await loadTicket();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSending(false);
    }
  }

  async function selectOrder(orderId) {
    setError("");
    setSuccess("");
    setSending(true);
    try {
      await apiClient.addFollowUp(
        ticketId,
        `My order is ${orderId}.`,
      );
      setSuccess(`Order ${orderId} was added to your ticket.`);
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

  return (
    <section className="ticket-detail">
      <div className="detail-heading">
        <div>
          <Link className="back-link" to="/customer/tickets">
            ← My Tickets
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
        <span>Original request</span>
        <p>{ticket.message}</p>
        <small>
          Submitted {new Date(ticket.created_at).toLocaleString()}
        </small>
      </div>

      {ticket.status === "AWAITING_INFORMATION" && (
        <section className="order-selection">
          <h3>Choose an order</h3>
          <p>Select the order related to your request.</p>
          {orders.length === 0 ? (
            <p className="muted">No orders are available for your account.</p>
          ) : (
            <div className="order-grid">
              {orders.map((order) => (
                <button
                  key={order.order_id}
                  className="order-option"
                  disabled={sending}
                  onClick={() => selectOrder(order.order_id)}
                >
                  <strong>{order.order_id}</strong>
                  <span>{order.product}</span>
                  <small>
                    {order.status} · ${Number(order.amount).toFixed(2)}
                  </small>
                </button>
              ))}
            </div>
          )}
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
                      ? "You"
                      : message.sender_role === "SUPPORT_AGENT"
                        ? "Support"
                        : "Customer Support"}
                  </strong>
                  <time>
                    {new Date(message.created_at).toLocaleString()}
                  </time>
                </div>
                <p>{message.message}</p>
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">No conversation messages yet.</p>
        )}
      </section>

      <form className="follow-up-form" onSubmit={sendFollowUp}>
        <label htmlFor="follow-up">Add a follow-up message</label>
        <textarea
          id="follow-up"
          value={followUp}
          onChange={(event) => setFollowUp(event.target.value)}
          minLength="1"
          maxLength="4000"
          rows="4"
          required
        />
        <div className="form-footer">
          <span>{followUp.length} / 4000</span>
          <button className="button button-primary" disabled={sending}>
            {sending ? "Sending..." : "Send follow-up"}
          </button>
        </div>
      </form>
    </section>
  );
}
