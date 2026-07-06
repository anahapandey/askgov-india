import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import { CitationStamp, GovSiteNotice, getPrimaryLink, CachedBadge, VerifyAtSourceLink } from '../components/Badges';
import type { Activity, TopicBrief, Document } from '../lib/types';

export default function ActivityDetail() {
  const { activityId } = useParams();
  const [activity, setActivity] = useState<Activity | null>(null);
  const [brief, setBrief] = useState<TopicBrief | null>(null);
  const [docsById, setDocsById] = useState<Record<string, Document>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!activityId) return;
    Promise.all([
      supabase.from('activities').select('*').eq('activity_id', activityId).single(),
      supabase.from('topic_briefs').select('*').eq('scope_id', activityId).single(),
    ]).then(async ([actRes, briefRes]) => {
      setActivity(actRes.data as Activity);
      const b = briefRes.data as TopicBrief;
      setBrief(b);
      if (b?.generated_from?.length) {
        const { data: docs } = await supabase.from('documents').select('*').in('doc_id', b.generated_from);
        const map: Record<string, Document> = {};
        (docs || []).forEach((d: any) => (map[d.doc_id] = d));
        setDocsById(map);
      }
      setLoading(false);
    });
  }, [activityId]);

  function openDoc(docId: string) {
    const doc = docsById[docId];
    if (doc) window.open(getPrimaryLink(doc), '_blank', 'noopener,noreferrer');
  }

  if (loading) return <div className="max-w-3xl mx-auto px-8 py-12 text-sm text-ink-soft">Loading…</div>;
  if (!activity || !brief)
    return <div className="max-w-3xl mx-auto px-8 py-12 text-sm text-ink-soft">Activity not found.</div>;

  return (
    <div className="max-w-3xl mx-auto px-8 py-12">
      <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2">Waste Management · Activity</p>
      <h1 className="font-display text-3xl font-700 text-ink mb-4">{activity.title}</h1>
      <p className="text-[15px] text-ink leading-relaxed mb-8">{brief.plain_summary}</p>

      <section className="mb-10">
        <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
          Who this applies to
        </h2>
        <p className="text-sm text-ink-soft leading-relaxed">{brief.applicability}</p>
      </section>

      <section className="mb-10">
        <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
          Key obligations
        </h2>
        <ul className="space-y-3">
          {brief.key_obligations.map((o, i) => (
            <li key={i} className="flex items-start gap-3">
              <span className="text-saffron mt-1 text-xs">●</span>
              <div className="flex-1">
                <p className="text-sm text-ink leading-snug">{o.obligation}</p>
                <div className="mt-1.5">
                  <CitationStamp docId={o.source_doc_id} clauseRef={o.clause_ref} onClick={() => openDoc(o.source_doc_id)} />
                </div>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="mb-10">
        <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
          Compliance checklist
        </h2>
        <ul className="space-y-2.5">
          {brief.compliance_checklist.map((c, i) => (
            <li key={i} className="flex items-start gap-2.5">
              <span className="mt-0.5 w-4 h-4 border border-ink-soft rounded-sm shrink-0" />
              <div className="flex-1">
                <p className="text-sm text-ink leading-snug">{c.item}</p>
                <div className="mt-1">
                  <CitationStamp docId={c.source_doc_id} clauseRef={c.clause_ref} onClick={() => openDoc(c.source_doc_id)} />
                </div>
              </div>
            </li>
          ))}
        </ul>
      </section>

      {brief.definitions && brief.definitions.length > 0 && (
        <section className="mb-10">
          <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
            Definitions
          </h2>
          <dl className="space-y-3">
            {brief.definitions.map((d, i) => (
              <div key={i}>
                <dt className="text-sm font-medium text-ink">{d.term}</dt>
                <dd className="text-sm text-ink-soft leading-snug">{d.definition}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <section>
        <h2 className="font-mono text-xs uppercase tracking-wider text-ink-soft mb-3 pb-2 border-b border-hairline">
          Official documents referenced
        </h2>
        <div className="space-y-2">
          {brief.generated_from.map((docId) => {
            const doc = docsById[docId];
            if (!doc) return null;
            return (
              <div key={docId} className="p-3 rounded-lg border border-hairline hover:border-ink transition-colors">
                <a href={getPrimaryLink(doc)} target="_blank" rel="noopener noreferrer" className="block text-sm">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-ink">{doc.title.replace(' [FULL TEXT INGESTED]', '')}</span>
                    {doc.cached_copy_url && <CachedBadge />}
                  </div>
                  <span className="block text-xs text-ink-soft mt-0.5">{getPrimaryLink(doc)}</span>
                </a>
                <div className="mt-1">
                  <VerifyAtSourceLink doc={doc} />
                </div>
                {!doc.cached_copy_url && (
                  <GovSiteNotice url={doc.official_source_url} notificationNo={doc.notification_no} title={doc.title} />
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
