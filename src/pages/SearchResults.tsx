import { useEffect, useState, useMemo } from 'react';
import { useParams, useSearchParams, Link } from 'react-router-dom';
import { StatusBadge, GovSiteNotice, getPrimaryLink, CachedBadge, VerifyAtSourceLink } from '../components/Badges';
import SearchBar from '../components/SearchBar';
import type { SearchResult } from '../lib/types';

interface GroupedSource {
  doc_id: string;
  title?: string;
  official_source_url?: string;
  cached_copy_url?: string | null;
  status?: string;
  clauses: { clause_ref: string | null; chunk_text: string; exact_figures: string | null }[];
}

export default function SearchResults() {
  const { sector } = useParams();
  const [searchParams] = useSearchParams();
  const query = searchParams.get('q') || '';
  const category = searchParams.get('category') || undefined;

  const [result, setResult] = useState<SearchResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedDoc, setExpandedDoc] = useState<string | null>(null);

  useEffect(() => {
    if (!query) return;
    setLoading(true);
    setError(null);
    setResult(null);

    fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, category }),
    })
      .then(async (res) => {
        if (!res.ok) {
          const body = await res.json().catch(() => ({}));
          throw new Error(body.error || `Request failed (${res.status})`);
        }
        return res.json();
      })
      .then((data) => setResult(data))
      .catch((err) => setError(err.message || 'Something went wrong'))
      .finally(() => setLoading(false));
  }, [query, category]);

  // Group multiple chunks from the same document into a single card
  const groupedSources = useMemo<GroupedSource[]>(() => {
    if (!result) return [];
    const map = new Map<string, GroupedSource>();
    for (const s of result.sources) {
      if (!map.has(s.doc_id)) {
        map.set(s.doc_id, {
          doc_id: s.doc_id,
          title: s.title,
          official_source_url: s.official_source_url,
          cached_copy_url: s.cached_copy_url,
          status: s.status,
          clauses: [],
        });
      }
      map.get(s.doc_id)!.clauses.push({
        clause_ref: s.clause_ref,
        chunk_text: s.chunk_text,
        exact_figures: s.exact_figures,
      });
    }
    return Array.from(map.values());
  }, [result]);

  return (
    <div className="max-w-3xl mx-auto px-8 py-12">
      <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2">
        {category ? `Waste Management → ${category}` : 'Waste Management'}
      </p>
      <SearchBar currentCategory={category} />

      <div className="mt-8">
        <h1 className="font-display text-xl font-600 text-ink mb-4">"{query}"</h1>

        {loading && (
          <div className="space-y-2 animate-pulse">
            <div className="h-4 bg-hairline rounded w-full" />
            <div className="h-4 bg-hairline rounded w-5/6" />
            <div className="h-4 bg-hairline rounded w-3/4" />
          </div>
        )}

        {error && (
          <div className="p-4 rounded-lg border border-seal bg-seal-soft text-sm text-ink">
            <p className="font-medium mb-1">Couldn't generate an answer right now.</p>
            <p className="text-ink-soft">{error}</p>
            <p className="text-ink-soft mt-2">
              You can still browse the{' '}
              <Link to={`/sector/${sector}`} className="underline decoration-seal">
                categories directly
              </Link>{' '}
              while this gets fixed.
            </p>
          </div>
        )}

        {result && (
          <>
            {result.matchedActivity && (
              <div className="mb-6 p-3 rounded-lg bg-saffron-soft border border-saffron/40 text-sm">
                This looks like it might be about an activity:{' '}
                <Link
                  to={`/sector/${sector}/activity/${result.matchedActivity.activity_id}`}
                  className="font-medium underline"
                >
                  {result.matchedActivity.title}
                </Link>{' '}
                — see the full compliance brief.
              </div>
            )}

            <div className="prose-answer text-[15px] leading-relaxed text-ink whitespace-pre-wrap">
              {result.answer}
            </div>

            {groupedSources.length > 0 && (
              <div className="mt-10">
                <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
                  Sources referenced · {groupedSources.length}
                </h2>
                <div className="space-y-3">
                  {groupedSources.map((doc) => {
                    const isExpanded = expandedDoc === doc.doc_id;
                    return (
                      <div
                        key={doc.doc_id}
                        className="rounded-lg border border-hairline bg-paper-raised overflow-hidden"
                      >
                        <button
                          type="button"
                          onClick={() => setExpandedDoc(isExpanded ? null : doc.doc_id)}
                          className="w-full text-left p-4 flex items-center justify-between gap-3 hover:bg-saffron-soft/30 transition-colors"
                        >
                          <div className="flex items-center gap-2.5 flex-wrap min-w-0">
                            <span className="citation-stamp shrink-0">{doc.doc_id}</span>
                            {doc.title && (
                              <span className="text-sm text-ink truncate">{doc.title}</span>
                            )}
                            <span className="text-xs text-ink-soft shrink-0">
                              ({doc.clauses.length} {doc.clauses.length === 1 ? 'clause' : 'clauses'})
                            </span>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            {doc.cached_copy_url && <CachedBadge />}
                            {doc.status && <StatusBadge status={doc.status} />}
                            <span
                              className={`text-ink-soft text-sm transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                            >
                              ⌄
                            </span>
                          </div>
                        </button>

                        {isExpanded && (
                          <div className="px-4 pb-4 pt-1 border-t border-hairline space-y-3">
                            {doc.clauses.map((c, i) => (
                              <div key={i} className={i > 0 ? 'pt-3 border-t border-hairline/60' : ''}>
                                {c.clause_ref && (
                                  <p className="text-xs font-mono text-ink-soft mb-1">{c.clause_ref}</p>
                                )}
                                <p className="text-sm text-ink-soft">{c.chunk_text}</p>
                                {c.exact_figures && (
                                  <p className="mt-1.5 font-mono text-xs text-ink bg-saffron-soft/60 rounded p-2">
                                    {c.exact_figures}
                                  </p>
                                )}
                              </div>
                            ))}
                            {doc.official_source_url && (
                              <div className="flex items-center gap-3 flex-wrap">
                                <a
                                  href={getPrimaryLink({ official_source_url: doc.official_source_url, cached_copy_url: doc.cached_copy_url })}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-block text-saffron text-xs font-medium"
                                >
                                  {doc.cached_copy_url ? 'View document →' : 'View official document →'}
                                </a>
                                <VerifyAtSourceLink doc={{ official_source_url: doc.official_source_url, cached_copy_url: doc.cached_copy_url }} />
                              </div>
                            )}
                            {!doc.cached_copy_url && (
                              <GovSiteNotice url={doc.official_source_url || ''} title={doc.title} />
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
