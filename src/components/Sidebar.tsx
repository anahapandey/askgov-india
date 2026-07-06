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
  const [categoriesBySector, setCategoriesBySector] = useState<Record<string, string[]>>({});
  const [expandedSector, setExpandedSector] = useState<string | null>(sector || null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (sector) setExpandedSector(sector);
  }, [sector]);

  function toggleSector(slug: string, live: boolean) {
    if (!live) return;
    const willExpand = expandedSector !== slug;
    setExpandedSector(willExpand ? slug : null);
    if (willExpand && !categoriesBySector[slug]) {
      setLoading(true);
      supabase
        .from('documents')
        .select('sub_category')
        .eq('sector', sectorLabelToDbValue(slug))
        .then(({ data }) => {
          const set = new Set<string>();
          (data || []).forEach((row: any) => {
            (row.sub_category || []).forEach((c: string) => set.add(c));
          });
          setCategoriesBySector((prev) => ({ ...prev, [slug]: Array.from(set).sort() }));
          setLoading(false);
        });
    }
  }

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
        <nav className="space-y-1">
          {SECTORS.map((s) => {
            const isExpanded = expandedSector === s.slug;
            return (
              <div key={s.slug}>
                <button
                  onClick={() => toggleSector(s.slug, s.live)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-md text-sm font-medium transition-colors text-left ${
                    !s.live
                      ? 'text-ink-soft/50 cursor-default'
                      : sector === s.slug
                      ? 'bg-ink text-paper-raised'
                      : 'text-ink hover:bg-saffron-soft'
                  }`}
                >
                  <span>{s.label}</span>
                  {s.live ? (
                    <span className={`text-xs transition-transform ${isExpanded ? 'rotate-90' : ''}`}>›</span>
                  ) : (
                    <span className="text-[10px] font-mono border border-hairline rounded px-1.5 py-0.5">soon</span>
                  )}
                </button>

                {s.live && isExpanded && (
                  <div className="ml-2 mt-1 pl-3 border-l border-hairline space-y-0.5">
                    <Link
                      to={`/sector/${s.slug}`}
                      className={`block px-2.5 py-1.5 rounded-md text-[13px] font-medium transition-colors ${
                        location.pathname === `/sector/${s.slug}`
                          ? 'text-saffron'
                          : 'text-ink-soft hover:text-ink'
                      }`}
                    >
                      Overview
                    </Link>

                    {loading && !categoriesBySector[s.slug] ? (
                      <p className="text-xs text-ink-soft px-2.5 py-1.5">Loading…</p>
                    ) : (
                      (categoriesBySector[s.slug] || []).map((c) => {
                        const catSlug = encodeURIComponent(c);
                        const isActive = sector === s.slug && category === catSlug;
                        return (
                          <Link
                            key={c}
                            to={`/sector/${s.slug}/category/${catSlug}`}
                            className={`block px-2.5 py-1.5 rounded-md text-[13px] leading-snug transition-colors ${
                              isActive
                                ? 'bg-saffron-soft text-ink font-medium'
                                : 'text-ink-soft hover:bg-saffron-soft/50 hover:text-ink'
                            }`}
                          >
                            {c}
                          </Link>
                        );
                      })
                    )}

                    <div className="pt-2 mt-2 border-t border-hairline space-y-0.5">
                      <Link
                        to={`/sector/${s.slug}/activities`}
                        className={`block px-2.5 py-1.5 rounded-md text-[13px] ${
                          location.pathname.includes('/activities') ? 'text-saffron font-medium' : 'text-ink-soft hover:text-ink'
                        }`}
                      >
                        Browse by activity
                      </Link>
                      <Link
                        to={`/sector/${s.slug}/coverage`}
                        className={`block px-2.5 py-1.5 rounded-md text-[13px] ${
                          location.pathname.includes('/coverage') ? 'text-saffron font-medium' : 'text-ink-soft hover:text-ink'
                        }`}
                      >
                        Coverage &amp; known gaps
                      </Link>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </div>
    </aside>
  );
}
