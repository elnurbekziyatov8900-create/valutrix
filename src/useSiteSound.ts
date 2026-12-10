import { useEffect, useRef, useState } from 'react';
import { sound } from './content';

const MUTE_KEY = 'site-sound-muted';
const UNLOCK_EVENTS = ['pointerdown', 'keydown', 'touchend'] as const;

function readMuted() {
  try { return localStorage.getItem(MUTE_KEY) === '1'; } catch { return false; }
}

/* Home page sound: the intro clip and the music start together, `delayMs`
   after the page opens. Browsers block sound until the visitor interacts with
   the page, so if playing is refused it is retried on the first tap, click or
   key press. */
export function useSiteSound() {
  const [muted, setMuted] = useState(readMuted);
  const mutedRef = useRef(muted);
  const control = useRef<{ pause: () => void; resume: () => void } | null>(null);

  useEffect(() => {
    const intro = new Audio(sound.intro);
    const music = new Audio(sound.music);
    intro.preload = 'auto';
    music.preload = 'auto';

    const playAll = () => {
      if (mutedRef.current) return;
      const tracks = [music, ...(intro.ended ? [] : [intro])];
      Promise.all(tracks.map((a) => a.play())).catch(() => {
        tracks.forEach((a) => a.pause());
        waitForGesture();
      });
    };

    const onGesture = () => {
      stopWaiting();
      playAll();
    };
    const waitForGesture = () => UNLOCK_EVENTS.forEach((e) => window.addEventListener(e, onGesture));
    const stopWaiting = () => UNLOCK_EVENTS.forEach((e) => window.removeEventListener(e, onGesture));

    const startTimer = window.setTimeout(playAll, sound.delayMs);

    control.current = {
      pause: () => {
        intro.pause();
        music.pause();
      },
      resume: playAll,
    };

    return () => {
      window.clearTimeout(startTimer);
      stopWaiting();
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
