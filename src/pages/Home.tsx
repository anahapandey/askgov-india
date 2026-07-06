import { Link } from 'react-router-dom';

const SECTORS = [
  {
    slug: 'waste-management',
    label: 'Waste Management',
    live: true,
    description: 'Plastic, e-waste, batteries, bio-medical, solid waste, construction waste, hazardous waste, and more — 70 official documents, fully verified.',
  },
  { slug: 'msme', label: 'MSME', live: false, description: 'Coming soon.' },
  { slug: 'labour', label: 'Labour', live: false, description: 'Coming soon.' },
  { slug: 'food-safety', label: 'Food Safety', live: false, description: 'Coming soon.' },
];

export default function Home() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-6 py-16">
      <div className="max-w-2xl w-full text-center mb-12">
        <h1 className="font-display text-5xl font-700 text-ink mb-4">AskGoT</h1>
        <p className="text-lg text-ink-soft leading-relaxed">
          Your AI-powered guide to Indian government policies, rules, and regulations —
          every claim traced to an official document, every document traced to its source.
        </p>
      </div>

      <div className="max-w-2xl w-full">
        <p className="text-[11px] font-mono uppercase tracking-wider text-ink-soft mb-3 text-left">
          Select a sector to begin
        </p>
        <div className="grid gap-3">
          {SECTORS.map((s) =>
            s.live ? (
              <Link
                key={s.slug}
                to={`/sector/${s.slug}`}
                className="group block text-left p-5 rounded-lg border-2 border-ink bg-paper-raised hover:bg-ink hover:text-paper-raised transition-colors"
              >
                <div className="flex items-center justify-between">
                  <h2 className="font-display text-xl font-600">{s.label}</h2>
                  <span className="citation-stamp group-hover:bg-paper-raised group-hover:text-ink">Live</span>
                </div>
                <p className="text-sm mt-1.5 opacity-80 leading-snug">{s.description}</p>
              </Link>
            ) : (
              <div
                key={s.slug}
                className="p-5 rounded-lg border border-hairline bg-paper-raised/40 text-left opacity-50"
              >
                <div className="flex items-center justify-between">
                  <h2 className="font-display text-xl font-600 text-ink">{s.label}</h2>
                  <span className="text-[11px] font-mono border border-hairline rounded px-2 py-0.5 text-ink-soft">
                    coming soon
                  </span>
                </div>
                <p className="text-sm mt-1.5 text-ink-soft">{s.description}</p>
              </div>
            )
          )}
        </div>
      </div>

      <p className="text-xs text-ink-soft mt-12 max-w-md text-center leading-relaxed">
        We ask you to pick a sector first so answers stay precise — mixing regulations
        across unrelated sectors would make citations less reliable, not more helpful.
      </p>
    </div>
  );
}
