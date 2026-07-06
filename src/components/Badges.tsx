export function isCpcbLink(url: string) {
  return url.includes('cpcb.nic.in');
}

export function GovSiteNotice({ url, notificationNo, title }: { url: string; notificationNo?: string | null; title?: string }) {
  if (!isCpcbLink(url)) return null;
  const searchQuery = notificationNo && notificationNo !== '—' ? notificationNo : title;
  const fallbackUrl = searchQuery
    ? `https://www.google.com/search?q=${encodeURIComponent(searchQuery + ' gazette notification')}`
    : null;
  return (
    <span className="text-[11px] text-ink-soft/80 italic block mt-1">
      This is a CPCB-hosted page and occasionally times out.{' '}
      {fallbackUrl && (
        <>
          If it doesn't load,{' '}
          <a
            href={fallbackUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="not-italic underline text-saffron"
            onClick={(e) => e.stopPropagation()}
          >
            search for it by notification number instead
          </a>
          .
        </>
      )}
    </span>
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
