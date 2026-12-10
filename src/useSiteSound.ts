import { useEffect, useRef, useState } from 'react';
import { sound } from './content';

const MUTE_KEY = 'site-sound-muted';
const UNLOCK_EVENTS = ['pointerdown', 'keydown', 'touchend'] as const;

function readMuted() {
  try { return localStorage.getItem(MUTE_KEY) === '1'; } catch { return false; }
}

/* Home page sound: the intro clip plays `delayMs` after the page opens, then
   the music starts `gapMs` after the intro ends. Browsers block sound until the
   visitor interacts with the page, so if a play attempt is refused it is
   retried on the first tap, click or key press. */
export function useSiteSound() {
  const [muted, setMuted] = useState(readMuted);
  const mutedRef = useRef(muted);
  const control = useRef<{ pause: () => void; resume: () => void } | null>(null);

  useEffect(() => {
    const intro = new Audio(sound.intro);
    intro.preload = 'auto';
    const music = new Audio();
    music.preload = 'none';

    let current = intro;
    let gapTimer = 0;

    const onGesture = () => {
      stopWaiting();
      if (!mutedRef.current) current.play().catch(() => {});
    };
    const waitForGesture = () => UNLOCK_EVENTS.forEach((e) => window.addEventListener(e, onGesture));
    const stopWaiting = () => UNLOCK_EVENTS.forEach((e) => window.removeEventListener(e, onGesture));

    const play = (audio: HTMLAudioElement) => {
      current = audio;
      if (!mutedRef.current) audio.play().catch(waitForGesture);
    };

    // Start buffering the music while the intro plays, so the 1 s gap is enough.
    const onIntroPlaying = () => {
      if (!music.src) { music.preload = 'auto'; music.src = sound.music; }
    };
    const onIntroEnded = () => {
      gapTimer = window.setTimeout(() => play(music), sound.gapMs);
    };
    intro.addEventListener('playing', onIntroPlaying);
    intro.addEventListener('ended', onIntroEnded);

    const startTimer = window.setTimeout(() => play(intro), sound.delayMs);

    control.current = {
      pause: () => {
        window.clearTimeout(gapTimer);
        current.pause();
      },
      resume: () => {
        if (current === intro && intro.ended) {
          if (!music.src) music.src = sound.music;
          play(music);
        } else {
          play(current);
        }
      },
    };

    return () => {
      window.clearTimeout(startTimer);
      window.clearTimeout(gapTimer);
      stopWaiting();
      intro.removeEventListener('playing', onIntroPlaying);
      intro.removeEventListener('ended', onIntroEnded);
      intro.pause();
      music.pause();
      control.current = null;
    };
  }, []);

  const toggle = () => {
    const next = !mutedRef.current;
    mutedRef.current = next;
    setMuted(next);
    try { localStorage.setItem(MUTE_KEY, next ? '1' : '0'); } catch { /* private mode */ }
    if (next) control.current?.pause();
    else control.current?.resume();
  };

  return { muted, toggle };
}
