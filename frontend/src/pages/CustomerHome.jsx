import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { apiClient } from "../api/apiClient";

export default function CustomerHome() {
  const navigate = useNavigate();
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [confirmation, setConfirmation] = useState(null);

  async function submitRequest(event) {
    event.preventDefault();
    setError("");
    setConfirmation(null);
    setSubmitting(true);

    try {
      const ticket = await apiClient.createTicket(message.trim());
      setConfirmation(ticket);
      setMessage("");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="customer-page">
      <section className="hero-card">
        <div>
          <p className="eyebrow">Customer support</p>
          <h2>How can we help?</h2>
          <p>
            Describe your problem in your own words. Your request will be
            submitted immediately for AI-assisted processing.
          </p>
        </div>

        <form className="support-request" onSubmit={submitRequest}>
          <label htmlFor="support-message">Describe your support request</label>
          <textarea
            id="support-message"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            minLength="1"
            maxLength="4000"
            rows="7"
            placeholder="For example: My order has not arrived and I would like an update."
            required
          />
          <div className="form-footer">
            <span>{message.length} / 4000</span>
            <button className="button button-primary" disabled={submitting}>
              {submitting ? "Submitting..." : "Submit request"}
            </button>
          </div>
        </form>

        {error && (
          <div className="form-error" role="alert">
            {error}
          </div>
        )}

        {confirmation && (
          <div className="success-panel" role="status">
            <div>
              <strong>Request submitted</strong>
              <span>
                Ticket #{confirmation.ticket_id} was created successfully.
              </span>
            </div>
            <button
              className="button button-secondary"
              onClick={() =>
                navigate(`/customer/tickets/${confirmation.ticket_id}`)
              }
            >
              View ticket
            </button>
          </div>
        )}
      </section>
      <section className="channel-options">
        <Link to="/customer">
          <strong>Web form</strong>
          <span>Describe your request in a natural-language form.</span>
        </Link>
        <Link to="/customer/chat">
          <strong>Chat</strong>
          <span>Continue a conversation within one ticket.</span>
        </Link>
        <Link to="/customer/email">
          <strong>Simulated email</strong>
          <span>Submit a subject and message without external email.</span>
        </Link>
      </section>
    </div>
  );
}
