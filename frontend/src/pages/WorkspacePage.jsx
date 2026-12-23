const workspaceCopy = {
  CUSTOMER: {
    title: "Customer workspace",
    description:
      "Your authenticated customer workspace is ready. Detailed ticket tools will be added in the next phase.",
  },
  SUPPORT_AGENT: {
    title: "Support agent workspace",
    description:
      "Your department-scoped support workspace is ready. Detailed ticket queues will be added in the next phase.",
  },
  MANAGER: {
    title: "Manager workspace",
    description:
      "Your manager workspace is ready. Detailed approvals and audit tools will be added in the next phase.",
  },
};

export default function WorkspacePage({ role }) {
  const copy = workspaceCopy[role];
  return (
    <section className="workspace-card">
      <span className="status-dot" />
      <p className="eyebrow">Workspace ready</p>
      <h2>{copy.title}</h2>
      <p>{copy.description}</p>
    </section>
  );
}
