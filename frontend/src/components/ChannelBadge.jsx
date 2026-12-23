export default function ChannelBadge({ channel }) {
  const value = channel || "Web";
  return (
    <span className={`channel-badge channel-${value.toLowerCase()}`}>
      {value}
    </span>
  );
}
