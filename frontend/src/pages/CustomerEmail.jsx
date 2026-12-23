import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { apiClient } from "../api/apiClient";
import { useAuth } from "../auth/AuthContext";

export default function CustomerEmail() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [confirmation, setConfirmation] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setConfirmation(null);
    setSubmitting(true);
    try {
      const ticket = await apiClient.createTicket(
        message.trim(),
        "Email",
        subject.trim(),
      );
      setConfirmation(ticket);
      setSubject("");
      setMessage("");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="hero-card">
      <p className="eyebrow">Simulated email support</p>
      <h2>Compose an email request</h2>
      <p className="muted">
        This creates a support ticket in the existing workflow. No external
        email is sent or received.
      </p>
      <div className="email-addresses">
        <span><b>From:</b> {user.email}</span>
        <span>
          <b>To:</b>{" "}
          {import.meta.env.VITE_SUPPORT_EMAIL || "support@example.com"}
        </span>
      </div>
      <form className="support-request" onSubmit={submit}>
        <label htmlFor="email-subject">Subject</label>
        <input
          id="email-subject"
          value={subject}
          onChange={(event) => setSubject(event.target.value)}
          minLength="1"
          maxLength="255"
          required
        />
        <label htmlFor="email-message">Message</label>
        <textarea
          id="email-message"
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          minLength="1"
          maxLength="4000"
          rows="8"
          required
        />
        <div className="form-footer">
          <span>{message.length} / 4000</span>
          <button className="button button-primary" disabled={submitting}>
            {submitting ? "Submitting..." : "Submit simulated email"}
          </button>
        </div>
      </form>
      {error && <div className="form-error" role="alert">{error}</div>}
      {confirmation && (
        <div className="success-panel" role="status">
          <div>
            <strong>Simulated email submitted</strong>
            <span>Ticket #{confirmation.ticket_id} was created.</span>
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
  );
}
