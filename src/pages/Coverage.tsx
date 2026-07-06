import { useEffect, useState } from 'react';
import { supabase } from '../lib/supabase';

export default function Coverage() {
  const [stats, setStats] = useState<{ docs: number; chunks: number; activities: number; categories: number } | null>(
    null
  );

  useEffect(() => {
    (async () => {
      const [docs, chunks, activities, docRows] = await Promise.all([
        supabase.from('documents').select('*', { count: 'exact', head: true }),
        supabase.from('document_chunks').select('*', { count: 'exact', head: true }),
        supabase.from('activities').select('*', { count: 'exact', head: true }),
        supabase.from('documents').select('sub_category'),
      ]);
      const catSet = new Set<string>();
      (docRows.data || []).forEach((r: any) => (r.sub_category || []).forEach((c: string) => catSet.add(c)));
      setStats({
        docs: docs.count || 0,
        chunks: chunks.count || 0,
        activities: activities.count || 0,
        categories: catSet.size,
      });
    })();
  }, []);

  return (
    <div className="max-w-3xl mx-auto px-8 py-12">
      <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2">Waste Management</p>
      <h1 className="font-display text-3xl font-700 text-ink mb-6">Coverage &amp; known gaps</h1>

      {stats && (
        <div className="grid grid-cols-4 gap-3 mb-10">
          {[
            { label: 'Documents', value: stats.docs },
            { label: 'Cited clauses', value: stats.chunks },
            { label: 'Categories', value: stats.categories },
            { label: 'Activities', value: stats.activities },
          ].map((s) => (
            <div key={s.label} className="p-4 rounded-lg border border-hairline bg-paper-raised text-center">
              <p className="font-display text-2xl font-700 text-ink">{s.value}</p>
              <p className="text-xs text-ink-soft mt-0.5">{s.label}</p>
            </div>
          ))}
        </div>
      )}

      <div className="p-5 rounded-lg border-2 border-seal bg-seal-soft mb-8">
        <h2 className="font-medium text-ink mb-2">Known gaps — not yet covered</h2>
        <ul className="text-sm text-ink space-y-1.5">
          <li>
            <span className="font-medium">Textile Waste</span> — still a draft MoEFCC framework, not yet a notified
            law. We track this and will add it once finalized.
          </li>
          <li>
            <span className="font-medium">Ship Recycling</span> — governed by the Ministry of Shipping under a
            separate legal track (Recycling of Ships Act, 2019). Not yet built into this sector.
          </li>
        </ul>
      </div>

      <div className="text-sm text-ink-soft leading-relaxed space-y-3">
        <p>
          Every document in this database has been read in full — not summarized secondhand — against the actual
          gazette text, and cross-checked for supersession (older rules replaced by newer ones are marked, not
          deleted).
        </p>
        <p>
          This is a living dataset. Indian waste management regulation changed substantially across 2024–2026 alone;
          we re-audit periodically to catch new amendments and replacements. If you spot something outdated, that's
          useful to know — this product is only as good as its last verification pass.
        </p>
      </div>
    </div>
  );
}
