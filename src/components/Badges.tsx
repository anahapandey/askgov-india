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

/** Returns the best link to actually click: our permanent cached copy if we have one, else the live government URL. */
export function getPrimaryLink(doc: { official_source_url: string; cached_copy_url?: string | null }) {
  return doc.cached_copy_url || doc.official_source_url;
}

/** Small badge shown next to a cached document indicating it's served from our permanent archive, not live-fetched. */
export function CachedBadge() {
  return (
    <span
      className="inline-flex items-center gap-1 text-[10px] font-medium text-verified bg-verified-soft px-1.5 py-0.5 rounded"
      title="This is a permanently stored copy, so it always loads even if the government site is down"
    >
      ⚡ Archived copy
    </span>
  );
}

/** When we're serving a cached copy, still surface the live original as a secondary "verify at source" link. */
export function VerifyAtSourceLink({ doc }: { doc: { official_source_url: string; cached_copy_url?: string | null } }) {
  if (!doc.cached_copy_url) return null;
  return (
    <a
      href={doc.official_source_url}
      target="_blank"
      rel="noopener noreferrer"
      className="text-[11px] text-ink-soft underline hover:text-ink"
      onClick={(e) => e.stopPropagation()}
    >
      Verify at original government source →
    </a>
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
