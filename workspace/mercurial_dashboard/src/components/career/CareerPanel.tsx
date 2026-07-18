import { memo, useEffect, useState } from 'react';
import { useMercurial } from '../../state/store';

type Milestone = {
  id: string;
  name: string;
  phase: string;
  status: string;
  bank?: string | null;
  window_start: string | null;
  target: string | null;
  actions: string[];
  notes: string;
};

type Roadmap = {
  generated: string;
  phase_line: string;
  open_now: Milestone[];
  upcoming_30d: Milestone[];
  in_progress: Milestone[];
  scheduled: Milestone[];
  backlog: Milestone[];
  done: Milestone[];
  warnings: string[];
};

const SECTIONS: Array<[keyof Roadmap, string]> = [
  ['open_now', 'Open now'],
  ['in_progress', 'In progress'],
  ['upcoming_30d', 'Opening soon'],
  ['scheduled', 'Scheduled'],
  ['backlog', 'Backlog'],
  ['done', 'Done'],
];

/**
 * Career credential roadmap — read-only view of career/credentials/ROADMAP.yaml
 * via the bridge's /api/career/roadmap (roadmap_status.py). Fetched once on
 * mount; the roadmap changes a few times a year, no live stream needed.
 */
export const CareerPanel = memo(function CareerPanel() {
  const [data, setData] = useState<Roadmap | null>(null);
  const [failed, setFailed] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const setCenterTab = useMercurial((s) => s.setCenterTab);
  const setStudyBank = useMercurial((s) => s.setStudyBank);

  useEffect(() => {
    fetch('/api/career/roadmap')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setFailed(true));
  }, []);

  if (failed) return <div className="text-xs opacity-60">credential roadmap unavailable</div>;
  if (!data) return null;

  return (
    <section
      aria-label="Career credentials"
      className="glass flex h-full flex-shrink-0 flex-col overflow-hidden"
      style={{ width: 288 }}
      data-rail="career"
    >
      <div className="border-b border-white/[0.06] px-5 py-4">
        <div className="label-mercurial">credentials</div>
        <div className="mt-0.5 text-xs font-extralight text-mercury-500">{data.phase_line}</div>
      </div>

      <div className="flex-1 overflow-y-auto p-3">
        {SECTIONS.map(([key, label]) => {
          const items = data[key] as Milestone[];
          if (!items.length) return null;
          return (
            <div key={key} className="mb-2">
              <div className="label-mercurial mb-1 text-mercury-600 uppercase">{label}</div>
              <ul className="space-y-1">
                {items.map((m) => (
                  <li key={m.id} className="glass-deep overflow-hidden rounded-xl">
                    <button
                      type="button"
                      className="flex w-full flex-col px-4 py-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
                      onClick={() => setExpanded(expanded === m.id ? null : m.id)}
                    >
                      <span
                        className={`truncate text-sm font-extralight ${
                          key === 'open_now' ? 'text-volt-400 font-semibold' : 'text-mercury-100'
                        }`}
                      >
                        {m.name}
                      </span>
                      {m.target && (
                        <span className="mt-0.5 text-[10px] font-light tracking-mercurial text-mercury-500">
                          target {m.target}
                        </span>
                      )}
                    </button>
                    {expanded === m.id && (
                      <div className="space-y-1 border-t border-white/[0.06] px-4 pb-3 pt-2">
                        {m.actions.map((a) => (
                          <div key={a} className="text-[10px] font-light text-mercury-400">
                            → {a}
                          </div>
                        ))}
                        {m.notes && (
                          <div className="label-mercurial italic text-mercury-500">{m.notes}</div>
                        )}
                        {m.bank && (
                          <button
                            type="button"
                            className="label-mercurial text-arc-400 hover:text-arc-300"
                            onClick={() => {
                              setStudyBank(m.bank!);
                              setCenterTab('study');
                            }}
                          >
                            → drill {m.bank}
                          </button>
                        )}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          );
        })}

        {data.warnings.map((w) => (
          <p key={w} className="mt-1 text-xs text-amber-400">
            ⚠ {w}
          </p>
        ))}
      </div>
    </section>
  );
});
