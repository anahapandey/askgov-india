export function isCpcbLink(url: string) {
  return url.includes('cpcb.nic.in');
}

export function GovSiteNotice({ url, notificationNo, title }: { url: string; notificationNo?: string | null; title?: string }) {
  if (!isCpcbLink(url)) return null;
  const searchQuery = notificationNo && notificationNo !== '—' ? notificationNo : title;
  const fallbackUrl = searchQuery
    ? `https://www.google.com/search?q=${encodeURIComponent(searchQuery + ' gazette notification')}`
    : null;
  if (!fallbackUrl) return null;

  return (
    <div
      className="mt-2 flex items-center gap-2 flex-wrap rounded-md border border-hairline bg-paper px-2.5 py-2"
      onClick={(e) => e.stopPropagation()}
    >
      <span className="text-[11px] text-ink-soft">
        This government page sometimes times out.
      </span>
      <a
        href={fallbackUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-1 text-[11px] font-semibold text-white bg-saffron hover:bg-ink px-2.5 py-1 rounded transition-colors"
      >
        🔍 Search for it instead →
      </a>
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const isActive = status.toLowerCase().startsWith('active');
  const isSuperseded = status.toLowerCase().startsWith('superseded');
  const isDraft = status.toLowerCase().includes('draft');

  let classes = 'bg-superseded-soft text-superseded';
  let label = status;
  if (isActive) {
    classes = 'bg-verified-soft text-verified';
    label = status.length > 24 ? 'Active' : status;
  } else if (isSuperseded) {
    classes = 'bg-superseded-soft text-superseded line-through decoration-1';
    label = 'Superseded';
  } else if (isDraft) {
    classes = 'bg-seal-soft text-seal';
    label = 'Draft — not in force';
  }

  return (
    <span className={`inline-block text-[11px] font-medium px-2 py-0.5 rounded-full ${classes}`}>
      {label}
    </span>
  );
}

export function CitationStamp({
  docId,
  clauseRef,
  onClick,
}: {
  docId: string;
  clauseRef?: string | null;
  onClick?: () => void;
}) {
  return (
    <button onClick={onClick} className="citation-stamp" type="button">
      <span>{docId}</span>
      {clauseRef && (
        <>
          <span className="opacity-40">·</span>
          <span>{clauseRef}</span>
        </>
      )}
    </button>
  );
}
