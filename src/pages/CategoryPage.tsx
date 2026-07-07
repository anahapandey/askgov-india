import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import { StatusBadge, GovSiteNotice, getPrimaryLink, CachedBadge, VerifyAtSourceLink, isDeadEndLink } from '../components/Badges';
import SearchBar from '../components/SearchBar';
import type { Document } from '../lib/types';

// Controlled ordering so "Acts/Rules" always appear before "Guidelines/FAQ" etc.
const TYPE_ORDER = [
  'Rules (Principal)',
  'Rules (Principal) — Full Text Verified',
  'Amendment',
  'Amendment — Full Text Verified',
  'Guidelines',
  'Guidelines/SOP',
  'SOP',
  'Compliance / EC Guidelines',
  'Draft/Proposed',
  'FAQ',
];

function typeRank(t: string) {
  const idx = TYPE_ORDER.indexOf(t);
  return idx === -1 ? 999 : idx;
}

export default function CategoryPage() {
  const { category } = useParams();
  const [docs, setDocs] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const categoryName = category ? decodeURIComponent(category) : '';

  useEffect(() => {
    if (!categoryName) return;
    setLoading(true);
    supabase
      .from('documents')
      .select('*')
      .contains('sub_category', [categoryName])
      .then(({ data }) => {
        setDocs((data as Document[]) || []);
        setLoading(false);
      });
  }, [categoryName]);

  const grouped = docs.reduce<Record<string, Document[]>>((acc, d) => {
    (acc[d.document_type] ||= []).push(d);
    return acc;
  }, {});

  const groupNames = Object.keys(grouped).sort((a, b) => typeRank(a) - typeRank(b));

  return (
    <div className="max-w-3xl mx-auto px-8 py-12">
      <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2">Waste Management</p>
      <h1 className="font-display text-3xl font-700 text-ink mb-6">{categoryName}</h1>

      <SearchBar currentCategory={categoryName} />

      {loading ? (
        <p className="text-sm text-ink-soft mt-10">Loading documents…</p>
      ) : (
        <div className="mt-12 space-y-10">
          {groupNames.map((type) => (
            <div key={type}>
              <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
                {type.replace(' — Full Text Verified', '')} · {grouped[type].length}
              </h2>
              <div className="space-y-3">
                {grouped[type].map((doc) => (
                  <div
                    key={doc.doc_id}
                    className="p-4 rounded-lg border border-hairline bg-paper-raised hover:border-ink transition-colors"
                  >
                    <a
                      href={getPrimaryLink(doc)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <h3 className="font-medium text-[15px] text-ink leading-snug">
                          {doc.title.replace(' [FULL TEXT INGESTED]', '')}
                        </h3>
                        <div className="flex items-center gap-1.5 shrink-0">
                          {doc.cached_copy_url && <CachedBadge />}
                          {isDeadEndLink(doc) && (
                            <span className="text-[10px] font-medium text-seal bg-seal-soft px-1.5 py-0.5 rounded">
                              No direct link yet
                            </span>
                          )}
                          <StatusBadge status={doc.status} />
                        </div>
                      </div>
                      <p className="text-sm text-ink-soft mt-1.5 leading-snug">{doc.summary}</p>
                      <div className="flex items-center gap-3 mt-2.5 text-xs text-ink-soft font-mono">
                        {doc.notification_no && doc.notification_no !== '—' && <span>{doc.notification_no}</span>}
                        {doc.date_notified && <span>{doc.date_notified}</span>}
                        <span className="text-saffron ml-auto">
                          {doc.cached_copy_url
                            ? 'View document →'
                            : isDeadEndLink(doc)
                            ? 'Search for exact document →'
                            : 'View official source →'}
                        </span>
                      </div>
                    </a>
                    <div className="mt-1.5">
                      <VerifyAtSourceLink doc={doc} />
                    </div>
                    {!doc.cached_copy_url && (
                      <GovSiteNotice url={doc.official_source_url} notificationNo={doc.notification_no} title={doc.title} />
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
          {groupNames.length === 0 && (
            <p className="text-sm text-ink-soft">No documents found in this category yet.</p>
          )}
        </div>
      )}
    </div>
  );
}
