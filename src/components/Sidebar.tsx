import { useEffect, useState } from 'react';
import { Link, useParams, useLocation } from 'react-router-dom';
import { supabase } from '../lib/supabase';

const SECTORS = [
  { slug: 'waste-management', label: 'Waste Management', live: true },
  { slug: 'msme', label: 'MSME', live: false },
  { slug: 'labour', label: 'Labour', live: false },
  { slug: 'food-safety', label: 'Food Safety', live: false },
];

function sectorLabelToDbValue(_slug: string) {
  return 'Waste Management'; // only live sector today; extend this map as more sectors ship
}

export default function Sidebar() {
  const { sector, category } = useParams();
  const location = useLocation();
  const [categories, setCategories] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!sector) return;
    setLoading(true);
    supabase
      .from('documents')
      .select('sub_category')
      .eq('sector', sectorLabelToDbValue(sector))
      .then(({ data }) => {
        const set = new Set<string>();
        (data || []).forEach((row: any) => {
          (row.sub_category || []).forEach((c: string) => set.add(c));
        });
        setCategories(Array.from(set).sort());
        setLoading(false);
      });
  }, [sector]);

  return (
    <aside className="w-72 shrink-0 border-r border-hairline bg-paper-raised/60 h-screen sticky top-0 overflow-y-auto">
      <div className="p-5 border-b border-hairline">
        <Link to="/" className="flex items-baseline gap-1.5">
          <span className="font-display text-2xl font-700 text-ink">AskGoI</span>
        </Link>
        <p className="text-xs text-ink-soft mt-1 leading-snug">
          Your guide to Indian government policies, rules &amp; regulations
        </p>
      </div>

      <div className="p-4">
        <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2 px-1">Sectors</p>
        <nav className="space-y-0.5 mb-6">
          {SECTORS.map((s) => (
            <div key={s.slug}>
              {s.live ? (
                <Link
                  to={`/sector/${s.slug}`}
                  className={`block px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    sector === s.slug
                      ? 'bg-ink text-paper-raised'
                      : 'text-ink hover:bg-saffron-soft'
                  }`}
                >
                  {s.label}
                </Link>
              ) : (
                <div className="flex items-center justify-between px-3 py-2 rounded-md text-sm text-ink-soft/50 cursor-default">
                  <span>{s.label}</span>
                  <span className="text-[10px] font-mono border border-hairline rounded px-1.5 py-0.5">soon</span>
                </div>
              )}
            </div>
          ))}
        </nav>

        {sector && (
          <>
            <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2 px-1">Categories</p>
            {loading ? (
              <p className="text-xs text-ink-soft px-3 py-2">Loading…</p>
            ) : (
              <nav className="space-y-0.5">
                {categories.map((c) => {
                  const catSlug = encodeURIComponent(c);
                  const isActive = category === catSlug;
                  return (
                    <Link
                      key={c}
                      to={`/sector/${sector}/category/${catSlug}`}
                      className={`block px-3 py-1.5 rounded-md text-[13px] leading-snug transition-colors ${
                        isActive
                          ? 'bg-saffron-soft text-ink font-medium border-l-2 border-saffron -ml-px pl-[11px]'
                          : 'text-ink-soft hover:bg-saffron-soft/50 hover:text-ink'
                      }`}
                    >
                      {c}
                    </Link>
                  );
                })}
              </nav>
            )}

            <div className="mt-6 pt-4 border-t border-hairline space-y-0.5">
              <Link
                to={`/sector/${sector}/activities`}
                className={`block px-3 py-1.5 rounded-md text-[13px] ${
                  location.pathname.includes('/activities') ? 'bg-ink text-paper-raised' : 'text-ink-soft hover:bg-saffron-soft/50'
                }`}
              >
                Browse by activity
              </Link>
              <Link
                to={`/sector/${sector}/coverage`}
                className={`block px-3 py-1.5 rounded-md text-[13px] ${
                  location.pathname.includes('/coverage') ? 'bg-ink text-paper-raised' : 'text-ink-soft hover:bg-saffron-soft/50'
                }`}
              >
                Coverage &amp; known gaps
              </Link>
            </div>
          </>
        )}
      </div>
    </aside>
  );
}
