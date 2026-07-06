import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import type { Activity } from '../lib/types';

export default function ActivitiesList() {
  const { sector } = useParams();
  const [activities, setActivities] = useState<Activity[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    supabase
      .from('activities')
      .select('*')
      .contains('sectors', ['Waste Management'])
      .then(({ data }) => {
        setActivities((data as Activity[]) || []);
        setLoading(false);
      });
  }, []);

  return (
    <div className="max-w-3xl mx-auto px-8 py-12">
      <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-2">Waste Management</p>
      <h1 className="font-display text-3xl font-700 text-ink mb-2">Browse by activity</h1>
      <p className="text-sm text-ink-soft mb-8">
        Looking for what applies to something you're doing — not a specific document? Start here.
      </p>

      {loading ? (
        <p className="text-sm text-ink-soft">Loading…</p>
      ) : (
        <div className="grid gap-3">
          {activities.map((a) => (
            <Link
              key={a.activity_id}
              to={`/sector/${sector}/activity/${a.activity_id}`}
              className="p-4 rounded-lg border border-hairline bg-paper-raised hover:border-ink transition-colors"
            >
              <h2 className="font-medium text-[15px] text-ink">{a.title}</h2>
              {a.description && <p className="text-sm text-ink-soft mt-1 leading-snug">{a.description}</p>}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
