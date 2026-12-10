import { useEffect, useRef, useState } from 'react';
import { sound } from './content';

const MUTE_KEY = 'site-sound-muted';
const UNLOCK_EVENTS = ['pointerdown', 'keydown', 'touchend'] as const;

function readMuted() {
  try { return localStorage.getItem(MUTE_KEY) === '1'; } catch { return false; }
}

/* Home page sound: one pre-mixed track (the intro voice is mixed into the
   music so it lands on the bass hit), started `delayMs` after the page opens.
   Browsers block sound until the visitor interacts with the page, so if
   playing is refused it is retried on the first tap, click or key press. */
export function useSiteSound() {
  const [muted, setMuted] = useState(readMuted);
  const mutedRef = useRef(muted);
  const control = useRef<{ pause: () => void; resume: () => void } | null>(null);

  useEffect(() => {
    const track = new Audio(sound.src);
    track.preload = 'auto';

    const play = () => {
      if (!mutedRef.current) track.play().catch(waitForGesture);
    };
    const onGesture = () => {
      stopWaiting();
      play();
    };
    const waitForGesture = () => UNLOCK_EVENTS.forEach((e) => window.addEventListener(e, onGesture));
    const stopWaiting = () => UNLOCK_EVENTS.forEach((e) => window.removeEventListener(e, onGesture));

    const startTimer = window.setTimeout(play, sound.delayMs);

    control.current = { pause: () => track.pause(), resume: play };

    return () => {
      window.clearTimeout(startTimer);
      stopWaiting();
      track.pause();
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
