/** Thin capability-checked wrapper around the browser speech synthesis API. */

/** Return whether speech synthesis is available in the current browser. */
export function canSpeak(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
}

/** Stop active speech when the browser exposes the synthesis API. */
export function stopSpeaking(): void {
  if (!canSpeak()) return;
  try {
    window.speechSynthesis.cancel();
  } catch {
    // Ignore restricted browser errors.
  }
}

/** Speak a non-empty summary and return false when the capability or request is unavailable. */
export function speakText(text: string, locale = 'en-IN', onEnd?: () => void): boolean {
  if (!canSpeak() || !text.trim()) return false;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = locale;
    utter.rate = 0.98;
    utter.onend = () => onEnd?.();
    utter.onerror = () => onEnd?.();
    window.speechSynthesis.speak(utter);
    return true;
  } catch {
    onEnd?.();
    return false;
  }
}
