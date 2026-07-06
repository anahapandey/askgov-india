import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import SearchBar from '../components/SearchBar';

export default function SectorDashboard() {
  const { sector } = useParams();
  const [categories, setCategories] = useState<{ name: string; count: number }[]>([]);
  const [totalDocs, setTotalDocs] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    supabase
      .from('documents')
      .select('sub_category')
      .eq('sector', 'Waste Management')
      .then(({ data }) => {
        const counts = new Map<string, number>();
        (data || []).forEach((row: any) => {
          (row.sub_category || []).forEach((c: string) => {
            counts.set(c, (counts.get(c) || 0) + 1);
          });
        });
        setCategories(
          Array.from(counts.entries())
            .map(([name, count]) => ({ name, count }))
            .sort((a, b) => b.count - a.count)
        );
        setTotalDocs(data?.length || 0);
        setLoading(false);
      });
  }, [sector]);

  return (
    <div className="max-w-3xl mx-auto px-8 py-12">
      <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2">Waste Management</p>
      <h1 className="font-display text-3xl font-700 text-ink mb-6">Ask a question, or browse below</h1>

      <SearchBar />

      <div className="mt-4 flex flex-wrap gap-2">
        {['Can a municipality outsource plastic waste collection?', 'Who is a bulk waste generator?', 'Is my EV battery covered under Battery Waste Rules?'].map(
          (ex) => (
            <Link
              key={ex}
              to={`/sector/${sector}/search?q=${encodeURIComponent(ex)}`}
              className="text-xs px-3 py-1.5 rounded-full border border-hairline text-ink-soft hover:border-saffron hover:text-ink transition-colors"
            >
              {ex}
            </Link>
          )
        )}
      </div>

      <div className="mt-14">
        <div className="flex items-baseline justify-between mb-4">
          <h2 className="font-display text-xl font-600 text-ink">Browse by category</h2>
          <span className="text-xs text-ink-soft font-mono">{totalDocs} documents total</span>
        </div>

        {loading ? (
          <p className="text-sm text-ink-soft">Loading categories…</p>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            {categories.map((c) => (
              <Link
                key={c.name}
                to={`/sector/${sector}/category/${encodeURIComponent(c.name)}`}
                className="p-4 rounded-lg border border-hairline bg-paper-raised hover:border-ink transition-colors group"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-[15px] text-ink">{c.name}</span>
                  <span className="text-xs font-mono text-ink-soft group-hover:text-saffron">{c.count}</span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
