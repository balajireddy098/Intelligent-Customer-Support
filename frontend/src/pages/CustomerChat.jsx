import { useEffect, useState } from "react";

import { apiClient } from "../api/apiClient";
import StatusBadge from "../components/StatusBadge";

const ACTIVE = new Set(["OPEN", "PROCESSING"]);

export default function CustomerChat() {
  const [ticketId, setTicketId] = useState(null);
  const [ticket, setTicket] = useState(null);
  const [orders, setOrders] = useState([]);
  const [previous, setPrevious] = useState([]);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  async function loadPrevious() {
    try {
      const payload = await apiClient.listTickets({ channel: "Chat" });
      setPrevious(payload.tickets);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadTicket(id, quiet = false) {
    if (!quiet) setError("");
    try {
      const payload = await apiClient.getTicket(id);
      setTicket(payload);
      if (payload.status === "AWAITING_INFORMATION") {
        const orderPayload = await apiClient.listOrders();
        setOrders(orderPayload.orders);
      }
    } catch (requestError) {
      if (!quiet) setError(requestError.message);
    }
  }

  useEffect(() => {
    loadPrevious();
    const interval = window.setInterval(loadPrevious, 5000);
    return () => window.clearInterval(interval);
  }, []);

  useEffect(() => {
    if (!ticketId) return undefined;
    loadTicket(ticketId);
  }, [ticketId]);

  useEffect(() => {
    if (!ticket || !ACTIVE.has(ticket.status)) return undefined;
    const interval = window.setInterval(
      () => loadTicket(ticket.ticket_id, true),
      3000,
    );
    return () => window.clearInterval(interval);
  }, [ticket?.status, ticket?.ticket_id]);

  async function submit(event) {
    event.preventDefault();
    if (sending || !message.trim()) return;
    setSending(true);
    setError("");
    try {
      let id = ticketId;
      if (!id) {
        const created = await apiClient.createTicket(message.trim(), "Chat");
        id = created.ticket_id;
        setTicketId(id);
      } else {
        await apiClient.addFollowUp(id, message.trim());
      }
      setMessage("");
      await loadTicket(id);
      await loadPrevious();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSending(false);
    }
  }

  function startNew() {
    setTicketId(null);
    setTicket(null);
    setMessage("");
    setError("");
  }

  async function selectOrder(orderId) {
    if (sending || !ticketId) return;
    setSending(true);
    setError("");
    try {
      await apiClient.addFollowUp(ticketId, `My order is ${orderId}.`);
      setMessage("");
      await loadTicket(ticketId);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSending(false);
    }
  }

  if (loading) {
    return (
      <div className="content-state" role="status">
        <span className="spinner" /> Loading chat history...
      </div>
    );
  }

  return (
    <section>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Customer chat</p>
          <h2>Chat support</h2>
          <p>Continue a conversation within the same support ticket.</p>
        </div>
        <button className="button button-secondary" onClick={startNew}>
          New chat
        </button>
      </div>
      {error && <div className="form-error" role="alert">{error}</div>}
      <div className="chat-layout">
        <aside className="chat-history">
          <h3>Previous chats</h3>
          {previous.length === 0 ? (
            <p className="muted">No previous chat tickets.</p>
          ) : (
            previous.map((item) => (
              <button
                key={item.ticket_id}
                className={ticketId === item.ticket_id ? "active" : ""}
                onClick={() => setTicketId(item.ticket_id)}
              >
                <strong>Ticket #{item.ticket_id}</strong>
                <span>{item.message}</span>
                <StatusBadge status={item.status} />
              </button>
            ))
          )}
        </aside>
        <div className="chat-panel">
          {ticket && (
            <div className="chat-ticket-heading">
              <strong>Ticket #{ticket.ticket_id}</strong>
              <StatusBadge status={ticket.status} />
            </div>
          )}
          <div className="chat-messages">
            {ticket?.messages?.length ? (
              ticket.messages.map((item) => (
                <article
                  key={item.message_id}
                  className={item.sender_role === "CUSTOMER" ? "bubble customer" : "bubble support"}
                >
                  <span>{item.sender_role === "CUSTOMER" ? "You" : "Support"}</span>
                  <p>{item.message}</p>
                </article>
              ))
            ) : (
              <p className="muted">
                Start a conversation by describing your support request.
              </p>
            )}
          </div>
          {ticket?.status === "AWAITING_INFORMATION" && (
            <div className="chat-order-selection">
              <strong>Choose your order</strong>
              {orders.length === 0 ? (
                <p className="muted">No authorized orders are available.</p>
              ) : (
                orders.map((order) => (
                  <button
                    key={order.order_id}
                    disabled={sending}
                    onClick={() => selectOrder(order.order_id)}
                  >
                    {order.order_id} · {order.product}
                  </button>
                ))
              )}
            </div>
          )}
          <form className="chat-form" onSubmit={submit}>
            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              maxLength="4000"
              rows="3"
              placeholder="Type your message..."
              required
            />
            <button className="button button-primary" disabled={sending}>
              {sending ? "Sending..." : "Send"}
            </button>
          </form>
        </div>
      </div>
    </section>
  );
}
