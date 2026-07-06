import { useEffect, useState } from 'react';
import { useParams, useSearchParams, Link } from 'react-router-dom';
import { StatusBadge, CitationStamp } from '../components/Badges';
import SearchBar from '../components/SearchBar';
import type { SearchResult } from '../lib/types';

export default function SearchResults() {
  const { sector } = useParams();
  const [searchParams] = useSearchParams();
  const query = searchParams.get('q') || '';
  const category = searchParams.get('category') || undefined;

  const [result, setResult] = useState<SearchResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedSource, setExpandedSource] = useState<string | null>(null);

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

            {result.sources.length > 0 && (
              <div className="mt-10">
                <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
                  Sources referenced · {result.sources.length}
                </h2>
                <div className="space-y-3">
                  {result.sources.map((s, i) => (
                    <div key={i} className="p-4 rounded-lg border border-hairline bg-paper-raised">
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2 flex-wrap">
                          <CitationStamp
                            docId={s.doc_id}
                            clauseRef={s.clause_ref}
                            onClick={() => setExpandedSource(expandedSource === s.doc_id + i ? null : s.doc_id + i)}
                          />
                          {s.title && <span className="text-sm text-ink-soft">{s.title}</span>}
                        </div>
                        {s.status && <StatusBadge status={s.status} />}
                      </div>
                      {expandedSource === s.doc_id + i && (
                        <div className="mt-3 pt-3 border-t border-hairline text-sm text-ink-soft">
                          <p>{s.chunk_text}</p>
                          {s.exact_figures && (
                            <p className="mt-1.5 font-mono text-xs text-ink bg-saffron-soft/60 rounded p-2">
                              {s.exact_figures}
                            </p>
                          )}
                          {s.official_source_url && (
                            <a
                              href={s.official_source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-block mt-2 text-saffron text-xs font-medium"
                            >
                              View official document →
                            </a>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
