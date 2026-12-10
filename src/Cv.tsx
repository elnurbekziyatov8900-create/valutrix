import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Download, Github, GraduationCap, Linkedin, Mail, MapPin, Phone, Send, Volume2, VolumeX } from 'lucide-react';
import { cv, profile, projects } from './content';
import './cv.css';

const CV_PDF = '/Elnur-Ziyatov-CV.pdf';
const MUTE_KEY = 'cv-sound-muted';
const UNLOCK_EVENTS = ['pointerdown', 'keydown', 'touchend'] as const;

function readMuted() {
  try { return localStorage.getItem(MUTE_KEY) === '1'; } catch { return false; }
}

/* Plays the intro sound once, `delayMs` after the page opens. Browsers block
   sound until the visitor interacts with the page, so if the timed attempt is
   refused, the sound plays on the first tap, click or key press instead. */
function useIntroSound() {
  const [muted, setMuted] = useState(readMuted);
  const mutedRef = useRef(muted);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const audio = new Audio(cv.intro.sound);
    audio.preload = 'auto';
    audioRef.current = audio;

    const unlock = () => {
      stopWaiting();
      if (!mutedRef.current) audio.play().catch(() => {});
    };
    const stopWaiting = () => UNLOCK_EVENTS.forEach((e) => window.removeEventListener(e, unlock));

    const timer = window.setTimeout(() => {
      if (mutedRef.current) return;
      audio.play().catch(() => UNLOCK_EVENTS.forEach((e) => window.addEventListener(e, unlock)));
    }, cv.intro.delayMs);

    return () => {
      window.clearTimeout(timer);
      stopWaiting();
      audio.pause();
    };
  }, []);

  const toggle = () => {
    const next = !mutedRef.current;
    mutedRef.current = next;
    setMuted(next);
    try { localStorage.setItem(MUTE_KEY, next ? '1' : '0'); } catch { /* private mode */ }
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = 0;
    if (next) audio.pause();
    else audio.play().catch(() => {});
  };

  return { muted, toggle };
}

const cvProjects = cv.projects.map((slug) => projects.find((p) => p.slug === slug)!).filter(Boolean);

function Heading({ children }: { children: string }) {
  return <h2 className="cv-h">{children}</h2>;
}

export default function CvPage() {
  const sound = useIntroSound();

  useEffect(() => {
    document.title = `${profile.name} — CV`;
    document.body.classList.add('cv-mode');
    return () => document.body.classList.remove('cv-mode');
  }, []);

  const initials = `${profile.first[0]}${profile.last[0]}`;

  return (
    <div className="cvp">
      <div className="cv-toolbar">
        <a href="/" className="cv-tool"><ArrowLeft size={16} /> Developer version</a>
        <div className="cv-tool-group">
          <button
            type="button"
            className="cv-tool cv-tool-icon"
            onClick={sound.toggle}
            aria-pressed={!sound.muted}
            aria-label={sound.muted ? cv.intro.soundOn : cv.intro.soundOff}
            title={sound.muted ? cv.intro.soundOn : cv.intro.soundOff}
          >
            {sound.muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
          </button>
          <a className="cv-tool cv-tool-main" href={CV_PDF} download="Elnur-Ziyatov-CV.pdf">
            <Download size={16} /> Download PDF
          </a>
        </div>
      </div>

      <article className="cv-paper" aria-label={`${profile.name} — résumé`}>
        {/* row 1 — photo + profile */}
        <div className="cv-photo">
          {profile.photo ? (
            <img src={profile.photo} alt="Illustration: a developer at work in front of glowing monitors" />
          ) : (
            <div className="cv-monogram" aria-hidden="true">
              <span className="cv-brace">{'{'}</span>
              {initials}
              <span className="cv-brace">{'}'}</span>
            </div>
          )}
        </div>
        <section className="cv-profile">
          <Heading>Profile</Heading>
          <p>{cv.profile}</p>
          <p className="cv-seeking">{cv.seeking}</p>
        </section>

        {/* row 2 — title band */}
        <div className="cv-title"><span>{profile.role}</span></div>
        <div className="cv-name"><h1>{profile.name}</h1></div>

        {/* row 3 — sidebar + main */}
        <aside className="cv-side">
          <section className="cv-block cv-contact">
            <h3>Contact</h3>
            <ul>
              <li><Mail size={15} /><a href={`mailto:${profile.email}`}>{profile.email}</a></li>
              <li><Phone size={15} /><a href={`tel:${profile.phone}`}>{profile.phoneDisplay}</a></li>
              <li><Send size={15} /><a href={profile.telegram} target="_blank" rel="noreferrer">t.me/{profile.telegramHandle.slice(1)}</a></li>
              <li><Github size={15} /><a href={profile.github} target="_blank" rel="noreferrer">github.com/{profile.githubHandle}</a></li>
              <li><Linkedin size={15} /><a href={profile.linkedin} target="_blank" rel="noreferrer">linkedin.com/in/elnur-ziyatov</a></li>
              <li><MapPin size={15} /><span>{profile.location.split(' · ')[0]}</span></li>
            </ul>
          </section>

          <section className="cv-block cv-expertise">
            <h3>Expertise</h3>
            <ul>
              {cv.expertise.map((e) => (
                <li key={e.name}>
                  <span>{e.name}</span>
                  <span className="cv-bar" role="img" aria-label={`${e.value}%`}>
                    <i style={{ width: `${e.value}%` }} />
                  </span>
                </li>
              ))}
            </ul>
          </section>

          <section className="cv-block cv-education">
            <h3>Education</h3>
            {cv.education.map((ed) => (
              <div className="cv-edu" key={ed.place}>
                <GraduationCap size={18} />
                <div>
                  <b>{ed.place}</b>
                  <span>{ed.detail}</span>
                  <small>{ed.when}</small>
                </div>
              </div>
            ))}
            <h3 className="cv-tools-h">Tools</h3>
            <div className="cv-tools">
              {cv.tools.map((t) => <span key={t}>{t}</span>)}
            </div>
          </section>
        </aside>

        <main className="cv-main">
          <Heading>Projects &amp; Experience</Heading>
          {cvProjects.map((p) => (
            <div className="cv-job" key={p.slug}>
              <div className="cv-job-head">
                <b>{p.name}</b>
                <span>{p.kind}</span>
                <span className="cv-year">{p.year}</span>
              </div>
              <p>{cv.entries[p.slug]?.summary ?? p.summary}</p>
              <ul>
                {(cv.entries[p.slug]?.points ?? p.built.slice(0, 2)).map((b) => <li key={b}>{b}</li>)}
              </ul>
              <div className="cv-stack">{p.stack.slice(0, 6).join(' · ')}</div>
            </div>
          ))}
          <p className="cv-also"><b>Also building:</b> {cv.alsoBuilding}</p>

          <div className="cv-refs">
            <Heading>References</Heading>
            <span>Available on request.</span>
          </div>
        </main>
      </article>

      <p className="cv-hint">Download PDF — one A4 page, ready to send or print.</p>
    </div>
  );
}
