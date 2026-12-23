const statusLabels = {
  OPEN: "Submitted",
  PROCESSING: "Processing",
  AWAITING_INFORMATION: "Information needed",
  ANSWERED: "Answered",
  PENDING_APPROVAL: "Pending review",
  APPROVED_FOR_PROCESSING: "Approved",
  REJECTED: "Not approved",
  ESCALATED: "Escalated",
  RESOLVED: "Resolved",
};

export default function StatusBadge({ status }) {
  const normalized = status || "OPEN";
  const tone = normalized === "PROCESSING" || normalized === "OPEN"
    ? "active"
    : normalized === "RESOLVED" || normalized === "ANSWERED"
      ? "success"
      : normalized === "ESCALATED" || normalized === "REJECTED"
        ? "attention"
        : "neutral";

  return (
    <span className={`status-badge status-${tone}`}>
      {statusLabels[normalized] || normalized.replaceAll("_", " ").toLowerCase()}
    </span>
  );
}
