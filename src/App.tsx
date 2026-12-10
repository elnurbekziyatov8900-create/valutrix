import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from 'react';
import { ArrowUpRight, Check, Copy, CornerDownLeft, FileText, Search, Volume2, VolumeX } from 'lucide-react';
import { about, focus, history, profile, projects, sound, stack, tagline, type Level } from './content';
import { useSiteSound } from './useSiteSound';

/* ───────────────────────── sections / files ───────────────────────── */

const FILES = [
  { id: 'top', file: 'whoami', lang: 'Shell' },
  { id: 'about', file: 'about.py', lang: 'Python' },
  { id: 'stack', file: 'stack.toml', lang: 'TOML' },
  { id: 'projects', file: 'projects/', lang: 'Directory' },
  { id: 'log', file: 'git.log', lang: 'Git' },
  { id: 'contact', file: 'contact.sh', lang: 'Shell' },
] as const;
type SectionId = (typeof FILES)[number]['id'];

const LINE = 24; // px — one "line" of the editor gutter
const allTech = stack.flatMap((g) => g.items.map((i) => i.name));
const usage = (tech: string) => projects.filter((p) => p.stack.includes(tech)).length;
const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function scrollToId(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'start' });
}

/* ───────────────────────── syntax tokens ───────────────────────── */

const K = ({ children }: { children: ReactNode }) => <span className="tk-k">{children}</span>;
const S = ({ children }: { children: ReactNode }) => <span className="tk-s">{children}</span>;
const F = ({ children }: { children: ReactNode }) => <span className="tk-f">{children}</span>;
const N = ({ children }: { children: ReactNode }) => <span className="tk-n">{children}</span>;
const C = ({ children }: { children: ReactNode }) => <span className="tk-c">{children}</span>;
const P = ({ children }: { children: ReactNode }) => <span className="tk-p">{children}</span>;

/* ───────────────────────── hooks ───────────────────────── */

function useActiveSection(): SectionId {
  const [active, setActive] = useState<SectionId>('top');
  useEffect(() => {
    const els = FILES.map((f) => document.getElementById(f.id)).filter(Boolean) as HTMLElement[];
    const io = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]) setActive(visible[0].target.id as SectionId);
      },
      { rootMargin: '-35% 0px -60% 0px' },
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);
  return active;
}

function useCurrentLine(offsetTop: number) {
  const [line, setLine] = useState(1);
  useEffect(() => {
    let raf = 0;
    const update = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const y = window.scrollY + window.innerHeight * 0.42 - offsetTop;
        setLine(Math.max(1, Math.floor(y / LINE) + 1));
      });
    };
    update();
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('scroll', update);
      window.removeEventListener('resize', update);
    };
  }, [offsetTop]);
  return line;
}

function useCopy() {
  const [copied, setCopied] = useState(false);
  const copy = useCallback(async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      window.location.href = `mailto:${text}`;
    }
  }, []);
  return { copied, copy };
}

/* ───────────────────────── chrome: top bar, gutter, status bar ───────────────────────── */

function TopBar({ active, onPalette }: { active: SectionId; onPalette: () => void }) {
  return (
    <header className="topbar">
      <a className="brand" href="#top" onClick={(e) => { e.preventDefault(); scrollToId('top'); }} aria-label={`${profile.name} — top`}>
        <span className="brand-glyph">ez</span>
        <span className="brand-path">~/{profile.handle}</span>
      </a>
      <nav className="tabs" aria-label="Sections">
        {FILES.map((f, i) => (
          <a
            key={f.id}
            href={`#${f.id}`}
            className={`tab ${active === f.id ? 'is-active' : ''}`}
            aria-current={active === f.id ? 'true' : undefined}
            onClick={(e) => { e.preventDefault(); scrollToId(f.id); }}
          >
            <span className="tab-idx">{i}</span>
            {f.file}
          </a>
        ))}
      </nav>
      <a className="cv-link" href="/cv" title="Simple document résumé — no code">
        <FileText size={15} />
        <span className="cv-link-long">Simple CV</span>
        <span className="cv-link-short">CV</span>
      </a>
      <SoundButton />
      <button className="palette-btn" onClick={onPalette} aria-label="Open command palette">
        <Search size={14} />
        <span>Go to…</span>
        <kbd>Ctrl K</kbd>
      </button>
    </header>
  );
}

function SoundButton() {
  const { muted, toggle } = useSiteSound();
  const label = muted ? sound.turnOn : sound.turnOff;
  return (
    <button className="sound-btn" onClick={toggle} aria-pressed={!muted} aria-label={label} title={label}>
      {muted ? <VolumeX size={15} /> : <Volume2 size={15} />}
    </button>
  );
}

function Gutter({ host }: { host: RefObject<HTMLElement> }) {
  const [count, setCount] = useState(120);
  const [top, setTop] = useState(0);
  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const measure = () => {
      setCount(Math.ceil(el.scrollHeight / LINE));
      setTop(el.getBoundingClientRect().top + window.scrollY);
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [host]);
  const line = useCurrentLine(top);
  const numbers = useMemo(() => Array.from({ length: count }, (_, i) => i + 1).join('\n'), [count]);
  return (
    <div className="gutter" aria-hidden="true">
      <pre>{numbers}</pre>
      <span className="gutter-cursor" style={{ transform: `translateY(${(Math.min(line, count) - 1) * LINE}px)` }}>
        {Math.min(line, count)}
      </span>
    </div>
  );
}

function StatusBar({ active }: { active: SectionId }) {
  const file = FILES.find((f) => f.id === active)!;
  const line = useCurrentLine(46);
  return (
    <footer className="statusbar" aria-label="Status bar">
      <span className="sb-branch">⎇ main</span>
      <span className="sb-live"><i /> open to opportunities</span>
      <span className="sb-file">{file.file}</span>
      <span className="sb-spacer" />
      <span className="sb-pos">Ln {line}, Col 1</span>
      <span className="sb-meta">UTF-8</span>
      <span className="sb-meta">{file.lang}</span>
      <span className="sb-meta sb-tz">{profile.location}</span>
    </footer>
  );
}

/* ───────────────────────── command palette ───────────────────────── */

type Cmd = { label: string; hint: string; run: () => void };

function Palette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState('');
  const [sel, setSel] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const { copy } = useCopy();

  const cmds: Cmd[] = useMemo(
    () => [
      ...FILES.map((f) => ({ label: `open ${f.file}`, hint: 'section', run: () => scrollToId(f.id) })),
      ...projects.map((p) => ({ label: `cd projects/${p.slug}`, hint: p.kind, run: () => scrollToId(`p-${p.slug}`) })),
      { label: 'open simple CV', hint: '/cv', run: () => { window.location.href = '/cv'; } },
      { label: 'copy email', hint: profile.email, run: () => copy(profile.email) },
      { label: 'open github', hint: 'external', run: () => window.open(profile.github, '_blank', 'noopener') },
      { label: 'open telegram', hint: profile.telegramHandle, run: () => window.open(profile.telegram, '_blank', 'noopener') },
      { label: 'open linkedin', hint: 'external', run: () => window.open(profile.linkedin, '_blank', 'noopener') },
    ],
    [copy],
  );
  const list = cmds.filter((c) => `${c.label} ${c.hint}`.toLowerCase().includes(q.toLowerCase()));

  useEffect(() => {
    if (open) {
      setQ('');
      setSel(0);
      requestAnimationFrame(() => input.current?.focus());
    }
  }, [open]);
  useEffect(() => setSel(0), [q]);

  if (!open) return null;
  const run = (c?: Cmd) => {
    if (!c) return;
    onClose();
    c.run();
  };
  return (
    <div className="palette-backdrop" onMouseDown={onClose}>
      <div className="palette" role="dialog" aria-modal="true" aria-label="Command palette" onMouseDown={(e) => e.stopPropagation()}>
        <label className="palette-input">
          <span className="tk-k">&gt;</span>
          <input
            ref={input}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="type a command or section…"
            aria-label="Search commands"
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') { e.preventDefault(); setSel((s) => Math.min(s + 1, list.length - 1)); }
              if (e.key === 'ArrowUp') { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)); }
              if (e.key === 'Enter') run(list[sel]);
              if (e.key === 'Escape') onClose();
            }}
          />
          <kbd>esc</kbd>
        </label>
        <ul className="palette-list" role="listbox">
          {list.map((c, i) => (
            <li key={c.label} role="option" aria-selected={i === sel}>
              <button className={i === sel ? 'is-sel' : ''} onMouseEnter={() => setSel(i)} onClick={() => run(c)}>
                <span>{c.label}</span>
                <small>{c.hint}</small>
                {i === sel && <CornerDownLeft size={13} />}
              </button>
            </li>
          ))}
          {list.length === 0 && <li className="palette-empty">command not found: {q}</li>}
        </ul>
      </div>
    </div>
  );
}

/* ───────────────────────── hero ───────────────────────── */

const SCRIPT = [
  { cmd: 'whoami', out: <><b>{profile.handle}</b> — {profile.role.toLowerCase()}</> },
  { cmd: 'cat focus.txt', out: <>{focus.join(' · ')}</> },
  {
    cmd: 'git log --oneline | wc -l',
    out: <>{projects.length} projects · {allTech.length} tools · shipping since <N>2025</N></>,
  },
];

function useTyping() {
  const offsets = useMemo(() => {
    let s = 8;
    return SCRIPT.map((l) => {
      const start = s;
      s += l.cmd.length + 16;
      return start;
    });
  }, []);
  const end = offsets[offsets.length - 1] + SCRIPT[SCRIPT.length - 1].cmd.length + 8;
  const [pos, setPos] = useState(() => (prefersReducedMotion() ? end : 0));
  useEffect(() => {
    if (pos >= end) return;
    const t = window.setTimeout(() => setPos((p) => p + 1), 34);
    return () => window.clearTimeout(t);
  }, [pos, end]);
  return { pos, offsets };
}

function Terminal() {
  const { pos, offsets } = useTyping();
  return (
    <div className="term" aria-label="Terminal introduction">
      <div className="pane-bar"><span>bash</span><span>~/{profile.handle}</span></div>
      <div className="term-body">
        {SCRIPT.map((l, i) => {
          const typed = Math.max(0, Math.min(l.cmd.length, pos - offsets[i]));
          const started = pos >= offsets[i];
          const done = pos >= offsets[i] + l.cmd.length + 6;
          const typing = started && !done;
          if (!started) return null;
          return (
            <div key={l.cmd} className="term-block">
              <div className="term-cmd">
                <span className="prompt">❯</span> {l.cmd.slice(0, typed)}
                {typing && <span className="caret caret-sm" />}
              </div>
              {done && <div className="term-out">{l.out}</div>}
            </div>
          );
        })}
        {pos >= offsets[offsets.length - 1] + SCRIPT[SCRIPT.length - 1].cmd.length + 6 && (
          <div className="term-cmd"><span className="prompt">❯</span> <span className="caret caret-sm" /></div>
        )}
      </div>
    </div>
  );
}

function Code({ lines, title }: { lines: ReactNode[]; title: string }) {
  return (
    <div className="code" aria-label={title}>
      <div className="pane-bar"><span>{title}</span><span>Python</span></div>
      <ol className="code-body">
        {lines.map((l, i) => <li key={i}>{l}</li>)}
      </ol>
    </div>
  );
}

function Hero() {
  const lines: ReactNode[] = [
    <><K>from</K> dataclasses <K>import</K> dataclass</>,
    <>&nbsp;</>,
    <><F>@dataclass</F>(frozen=<K>True</K>)</>,
    <><K>class</K> <F>{profile.first}</F>(<F>Engineer</F>):</>,
    <>    role     = <S>"{profile.role}"</S></>,
    <>    stack    = (<S>"Python"</S>, <S>"FastAPI"</S>, <S>"PostgreSQL"</S>)</>,
    <>    ships_to = (<S>"Docker"</S>, <S>"Nginx"</S>, <S>"AWS EC2"</S>)</>,
    <>    studies  = <S>"{profile.university}"</S>, <N>{profile.year}</N> <C># year</C></>,
    <>&nbsp;</>,
    <>    <K>def</K> <F>reach</F>(self) -&gt; <F>str</F>:</>,
    <>        <K>return</K> <S>"{profile.telegramHandle}"</S></>,
  ];
  return (
    <section className="hero" id="top">
      <div className="hero-path">
        <span className="tk-f">~/{profile.handle}</span> <span className="tk-c">on</span> <span className="tk-k">⎇ main</span>{' '}
        <span className="tk-c">via</span> <span className="tk-s">🐍 v3.11</span>
      </div>
      <h1 className="hero-name">
        <span className="hn-first">{profile.first}</span>
        <span className="hn-last">{profile.last}<span className="caret" aria-hidden="true" /></span>
      </h1>
      <p className="hero-role"><span className="tk-c">//</span> {profile.role}</p>
      <p className="hero-tagline">{tagline}</p>
      <div className="hero-actions">
        <a className="btn btn-solid" href="#projects" onClick={(e) => { e.preventDefault(); scrollToId('projects'); }}>
          ls ./projects
        </a>
        <a className="btn" href="#contact" onClick={(e) => { e.preventDefault(); scrollToId('contact'); }}>
          ./contact.sh
        </a>
        <a className="btn btn-cv" href="/cv">
          <FileText size={14} /> Simple CV
        </a>
        <a className="btn btn-ghost" href={profile.github} target="_blank" rel="noreferrer">
          github <ArrowUpRight size={14} />
        </a>
      </div>
      <div className="hero-panes">
        <Terminal />
        <Code lines={lines} title={`${profile.handle}.py`} />
      </div>
    </section>
  );
}

/* ───────────────────────── section heading ───────────────────────── */

function Head({ n, file, children }: { n: string; file: string; children: ReactNode }) {
  return (
    <header className="sec-head">
      <div className="sec-meta"><span className="sec-n">{n}</span><span className="sec-file">{file}</span><span className="sec-rule" /></div>
      <h2>{children}</h2>
    </header>
  );
}

/* ───────────────────────── about ───────────────────────── */

function About() {
  return (
    <section className="sec" id="about">
      <Head n="01" file="about.py"><K>def</K> <F>about</F><P>()</P>:</Head>
      <div className="about">
        <div className="docstring">
          <span className="tk-s q">"""</span>
          {about.map((p) => <p key={p.slice(0, 16)}>{p}</p>)}
          <span className="tk-s q">"""</span>
        </div>
        <div className="facts code-plain">
          <div><C># education</C></div>
          <div>university = <S>"{profile.university}"</S></div>
          <div>program    = <S>"{profile.program}"</S></div>
          <div>year       = <N>{profile.year}</N></div>
          <div>&nbsp;</div>
          <div><C># what I do day to day</C></div>
          <div>focus = [</div>
          {focus.map((f, i) => <div key={f}>    <S>"{f}"</S>{i < focus.length - 1 ? ',' : ''}</div>)}
          <div>]</div>
          <div>&nbsp;</div>
          <div>based_in = <S>"{profile.location}"</S></div>
        </div>
      </div>
    </section>
  );
}

/* ───────────────────────── stack ───────────────────────── */

const LEVEL: Record<Level, { bars: string; label: string }> = {
  core: { bars: '■■■', label: 'core' },
  used: { bars: '■■□', label: 'used' },
  learning: { bars: '■□□', label: 'learning' },
};

function Stack({ active, onPick }: { active: string | null; onPick: (t: string | null) => void }) {
  return (
    <section className="sec" id="stack">
      <Head n="02" file="stack.toml"><K>class</K> <F>Stack</F>:</Head>
      <div className="stack-legend">
        {(Object.keys(LEVEL) as Level[]).map((l) => (
          <span key={l}><b className={`lv lv-${l}`}>{LEVEL[l].bars}</b> {LEVEL[l].label}</span>
        ))}
        <span className="stack-hint">click a package → <span className="tk-f">grep</span> the projects that use it</span>
      </div>
      <div className="stack-grid">
        {stack.map((g) => (
          <div className="toml" key={g.group}>
            <div className="toml-head"><span className="tk-p">[</span><span className="tk-k">{g.group}</span><span className="tk-p">]</span></div>
            {g.items.map((it) => {
              const n = usage(it.name);
              const on = active === it.name;
              return (
                <button
                  key={it.name}
                  className={`pkg ${on ? 'is-on' : ''}`}
                  aria-pressed={on}
                  onClick={() => {
                    onPick(on ? null : it.name);
                    if (!on && n > 0) window.setTimeout(() => scrollToId('projects'), 120);
                  }}
                >
                  <span className="pkg-name">{it.name}</span>
                  <span className="pkg-eq">=</span>
                  <span className={`lv lv-${it.level}`}>{LEVEL[it.level].bars}</span>
                  <span className="pkg-uses">{n > 0 ? `${n}×` : ''}</span>
                </button>
              );
            })}
          </div>
        ))}
      </div>
    </section>
  );
}

/* ───────────────────────── projects ───────────────────────── */

function Projects({ active, onPick }: { active: string | null; onPick: (t: string | null) => void }) {
  const matches = active ? projects.filter((p) => p.stack.includes(active)).length : projects.length;
  return (
    <section className="sec" id="projects">
      <Head n="03" file="projects/"><span className="tk-f">ls</span> -la <span className="tk-s">projects/</span></Head>
      <div className={`grep ${active ? 'is-on' : ''}`} aria-live="polite">
        {active ? (
          <>
            <span><span className="prompt">❯</span> grep -rl <S>"{active}"</S> projects/</span>
            <span className="grep-count">{matches} match{matches === 1 ? '' : 'es'}</span>
            <button onClick={() => onPick(null)}>clear ×</button>
          </>
        ) : (
          <>
            <span><span className="prompt">❯</span> tree -L 1 projects/</span>
            <span className="grep-count">{projects.length} directories</span>
          </>
        )}
      </div>
      <div className="projects">
        {projects.map((p, i) => {
          const dim = active !== null && !p.stack.includes(active);
          return (
            <article key={p.slug} id={`p-${p.slug}`} className={`proj ${dim ? 'is-dim' : ''}`}>
              <div className="pane-bar">
                <span>projects/{p.slug}/README.md</span>
                <span className={`status st-${p.status.replace(' ', '-')}`}><i /> {p.status}</span>
              </div>
              <div className="proj-body">
                <div className="proj-top">
                  <span className="proj-n">{String(i + 1).padStart(2, '0')}</span>
                  <div>
                    <h3>{p.name}</h3>
                    <div className="proj-kind">{p.kind} · {p.year}</div>
                  </div>
                </div>
                <p className="proj-sum">{p.summary}</p>
                <ul className="diff">
                  {p.built.map((b) => <li key={b}><span className="diff-sign">+</span>{b}</li>)}
                </ul>
                <div className="imports">
                  <span className="tk-k">import</span>{' '}
                  {p.stack.map((s, j) => (
                    <span key={s}>
                      <button
                        className={`imp ${active === s ? 'is-on' : ''}`}
                        onClick={() => onPick(active === s ? null : s)}
                        aria-pressed={active === s}
                      >
                        {s}
                      </button>
                      {j < p.stack.length - 1 && <span className="tk-p">, </span>}
                    </span>
                  ))}
                </div>
              </div>
              <div className="proj-foot">
                {p.repo ? (
                  <a href={p.repo} target="_blank" rel="noreferrer">
                    <span className="tk-c">$</span> git clone …/{p.repo.split('/').pop()} <ArrowUpRight size={14} />
                  </a>
                ) : (
                  <span className="tk-c"># source available on request</span>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

/* ───────────────────────── git log ───────────────────────── */

function Log() {
  return (
    <section className="sec" id="log">
      <Head n="04" file="git.log"><span className="tk-f">git</span> log --graph <span className="tk-k">--author</span>=<S>"{profile.first}"</S></Head>
      <ol className="log">
        {history.map((h) => (
          <li key={h.sha}>
            <span className="log-node" aria-hidden="true" />
            <a className="log-sha" href={`${profile.github}/${h.repo}/commit/${h.sha}`} target="_blank" rel="noreferrer">{h.sha}</a>
            <span className="log-msg">
              {h.tag && <span className="log-tag">({h.tag})</span>} {h.msg}
            </span>
            <a className="log-repo" href={`${profile.github}/${h.repo}`} target="_blank" rel="noreferrer">{h.repo}</a>
            <span className="log-date">{h.date}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

/* ───────────────────────── contact ───────────────────────── */

function Contact() {
  const { copied, copy } = useCopy();
  const rows = [
    { k: 'mail', v: profile.email, href: `mailto:${profile.email}` },
    { k: 'telegram', v: profile.telegramHandle, href: profile.telegram, ext: true },
    { k: 'github', v: profile.githubHandle, href: profile.github, ext: true },
    { k: 'linkedin', v: 'in/elnur-ziyatov', href: profile.linkedin, ext: true },
    { k: 'phone', v: profile.phoneDisplay, href: `tel:${profile.phone}` },
    { k: 'resume', v: 'simple CV · PDF', href: '/cv', cv: true },
  ];
  return (
    <section className="sec contact" id="contact">
      <Head n="05" file="contact.sh"><span className="tk-f">ping</span> {profile.handle}</Head>
      <div className="contact-grid">
        <div>
          <p className="contact-lead">Have a backend, a bot or an AI integration to build? Write — I’ll get back to you.</p>
          <div className="contact-mail">
            <a href={`mailto:${profile.email}`}>{profile.email}</a>
            <button className="copy" onClick={() => copy(profile.email)} aria-label="Copy email address">
              {copied ? <><Check size={14} /> copied</> : <><Copy size={14} /> copy</>}
            </button>
          </div>
          <a className="btn btn-cv contact-cv" href="/cv">
            <FileText size={15} /> Open simple CV — no code, PDF-ready
          </a>
        </div>
        <div className="contact-term">
          <div className="pane-bar"><span>contact.sh</span><span>exit 0</span></div>
          <ul>
            {rows.map((r) => (
              <li key={r.k} className={'cv' in r ? 'ct-cv' : undefined}>
                <a href={r.href} {...(r.ext ? { target: '_blank', rel: 'noreferrer' } : {})}>
                  <span className="prompt">❯</span>
                  <span className="ct-k">{r.k}</span>
                  <span className="ct-v">{r.v}</span>
                  <ArrowUpRight size={14} className="ct-arrow" />
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div className="eof">
        <span className="tk-c">-- EOF --</span>
        <span>© {new Date().getFullYear()} {profile.name}</span>
        <a href="#top" onClick={(e) => { e.preventDefault(); scrollToId('top'); }}>gg ↑ back to top</a>
      </div>
    </section>
  );
}

/* ───────────────────────── app ───────────────────────── */

export default function App() {
  const active = useActiveSection();
  const [palette, setPalette] = useState(false);
  const [tech, setTech] = useState<string | null>(null);
  const main = useRef<HTMLElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest('input, textarea');
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPalette((o) => !o);
      } else if (e.key === '/' && !typing) {
        e.preventDefault();
        setPalette(true);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <>
      <a className="skip" href="#about">Skip to content</a>
      <TopBar active={active} onPalette={() => setPalette(true)} />
      <div className="editor">
        <Gutter host={main} />
        <main ref={main}>
          <Hero />
          <About />
          <Stack active={tech} onPick={setTech} />
          <Projects active={tech} onPick={setTech} />
          <Log />
          <Contact />
        </main>
      </div>
      <StatusBar active={active} />
      <Palette open={palette} onClose={() => setPalette(false)} />
    </>
  );
}
