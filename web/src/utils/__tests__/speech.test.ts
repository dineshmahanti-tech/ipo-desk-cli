import { afterEach, describe, expect, it, vi } from 'vitest';
import { canSpeak, speakText, stopSpeaking } from '../speech';

class FakeUtterance {
  lang = '';
  rate = 1;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(public text: string) {}
}

const installSpeech = (overrides: { cancel?: () => void; speak?: (utter: unknown) => void } = {}) => {
  const cancel = vi.fn(overrides.cancel ?? (() => undefined));
  const speak = vi.fn(overrides.speak ?? (() => undefined));
  vi.stubGlobal('window', { speechSynthesis: { cancel, speak } });
  vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance);
  return { cancel, speak };
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('speech capability fallback', () => {
  it('reports unsupported when window is missing', () => {
    vi.stubGlobal('window', undefined);
    expect(canSpeak()).toBe(false);
    expect(speakText('Hello')).toBe(false);
  });

  it('reports unsupported when speechSynthesis is absent', () => {
    vi.stubGlobal('window', {});
    vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance);
    expect(canSpeak()).toBe(false);
    expect(speakText('Hello', 'en-IN', vi.fn())).toBe(false);
  });

  it('reports unsupported when the utterance constructor is absent', () => {
    vi.stubGlobal('window', { speechSynthesis: { cancel: vi.fn(), speak: vi.fn() } });
    vi.stubGlobal('SpeechSynthesisUtterance', undefined);
    expect(canSpeak()).toBe(false);
    expect(speakText('Hello')).toBe(false);
  });

  it('does not throw when stopping an unsupported browser', () => {
    vi.stubGlobal('window', undefined);
    expect(() => stopSpeaking()).not.toThrow();
  });

  it('swallows cancel errors while stopping', () => {
    installSpeech({ cancel: () => { throw new Error('blocked'); } });
    expect(() => stopSpeaking()).not.toThrow();
  });
});

describe('speakText', () => {
  it('rejects blank text without touching speech', () => {
    const { cancel, speak } = installSpeech();
    const onEnd = vi.fn();
    expect(speakText('   ', 'en-IN', onEnd)).toBe(false);
    expect(cancel).not.toHaveBeenCalled();
    expect(speak).not.toHaveBeenCalled();
    expect(onEnd).not.toHaveBeenCalled();
  });

  it('speaks text with the requested locale and completes callbacks', () => {
    const { cancel, speak } = installSpeech();
    const onEnd = vi.fn();
    expect(speakText('IPO brief', 'en-IN', onEnd)).toBe(true);
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(speak).toHaveBeenCalledTimes(1);
    const utterance = speak.mock.calls[0][0] as FakeUtterance;
    expect(utterance.text).toBe('IPO brief');
    expect(utterance.lang).toBe('en-IN');
    expect(utterance.rate).toBeCloseTo(0.98);
    utterance.onend?.();
    utterance.onerror?.();
    expect(onEnd).toHaveBeenCalledTimes(2);
  });

  it('returns false and fires onEnd when speaking throws', () => {
    installSpeech({ speak: () => { throw new Error('not allowed'); } });
    const onEnd = vi.fn();
    expect(speakText('IPO brief', 'en-IN', onEnd)).toBe(false);
    expect(onEnd).toHaveBeenCalledTimes(1);
  });
});
