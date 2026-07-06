import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

export default function SearchBar({ currentCategory }: { currentCategory?: string }) {
  const [query, setQuery] = useState('');
  const [scopeToCategory, setScopeToCategory] = useState(false);
  const navigate = useNavigate();
  const { sector } = useParams();

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim() || !sector) return;
    const params = new URLSearchParams({ q: query.trim() });
    if (scopeToCategory && currentCategory) {
      params.set('category', currentCategory);
    }
    navigate(`/sector/${sector}/search?${params.toString()}`);
  }

  return (
    <form onSubmit={handleSubmit} className="w-full">
      <div className="flex items-stretch gap-0 rounded-lg border-2 border-ink overflow-hidden bg-paper-raised shadow-sm">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. Can a municipality outsource plastic waste collection?"
          className="flex-1 px-4 py-3.5 text-[15px] bg-transparent outline-none placeholder:text-ink-soft/50"
        />
        <button
          type="submit"
          className="px-6 bg-ink text-paper-raised font-medium text-sm hover:bg-ink-soft transition-colors"
        >
          Ask
        </button>
      </div>
      {currentCategory && (
        <label className="flex items-center gap-2 mt-2.5 text-xs text-ink-soft cursor-pointer w-fit">
          <input
            type="checkbox"
            checked={scopeToCategory}
            onChange={(e) => setScopeToCategory(e.target.checked)}
            className="accent-saffron"
          />
          Only search within <span className="font-medium text-ink">{currentCategory}</span>
        </label>
      )}
    </form>
  );
}
