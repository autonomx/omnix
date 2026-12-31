import { LIVE_VOICE_PCM_WORKLET_NAME } from './live-voice-pcm-worklet';
import { ASSISTANT_AUDIO_DUCK_EVENT, ASSISTANT_VOICE_INTERRUPT_EVENT } from '../../../events/bus';
import { INTERRUPTION_TAIL_SECONDS } from './live-voice-pcm-session';

let liveVoiceDuckBridgeInstalled = false;

const activeGains = new Set<GainNode>();
let currentGain = 1;
// An interruption ends the ducking, but the reply's voice is still trailing off: until when (each gain's audio clock)
// the volume may only fall, so that voice does not swell as it goes.
const raisesHeldUntil = new WeakMap<GainNode, number>();

type DuckBridgeWindow = Window & typeof globalThis & {
  AudioWorkletNode?: typeof AudioWorkletNode;
};

export function initializeLiveVoiceAudioDuckBridge(): () => void {
  if (typeof window === 'undefined') return () => undefined;
  const liveWindow = window as DuckBridgeWindow;
  const OriginalCtor = liveWindow.AudioWorkletNode;
  if (!OriginalCtor || liveVoiceDuckBridgeInstalled) return () => undefined;
  liveVoiceDuckBridgeInstalled = true;

  const WrappedCtor = new Proxy(OriginalCtor, {
    construct(target, args, newTarget) {
      const node = Reflect.construct(target, args, newTarget) as AudioWorkletNode;
      const context = args[0] as BaseAudioContext | undefined;
      const name = args[1];
      if (name === LIVE_VOICE_PCM_WORKLET_NAME && context) installGainStage(node, context);
      return node;
    },
  });
  liveWindow.AudioWorkletNode = WrappedCtor as typeof AudioWorkletNode;

  const handleDuck = (event: Event): void => {
    const detail = (event as CustomEvent<{ gain?: number }>).detail;
    const previous = currentGain;
    currentGain = clampGain(detail?.gain);
    for (const gain of activeGains) applyGain(gain, currentGain, currentGain > previous);
  };
  // Before the listeners that stop the reply and restore its volume.
  const handleInterrupt = (): void => {
    for (const gain of activeGains) raisesHeldUntil.set(gain, gain.context.currentTime + INTERRUPTION_TAIL_SECONDS + 0.05);
  };
  window.addEventListener(ASSISTANT_AUDIO_DUCK_EVENT, handleDuck);
  window.addEventListener(ASSISTANT_VOICE_INTERRUPT_EVENT, handleInterrupt, { capture: true });

  return () => {
    window.removeEventListener(ASSISTANT_AUDIO_DUCK_EVENT, handleDuck);
    window.removeEventListener(ASSISTANT_VOICE_INTERRUPT_EVENT, handleInterrupt, { capture: true });
    if (liveWindow.AudioWorkletNode === WrappedCtor) liveWindow.AudioWorkletNode = OriginalCtor;
    liveVoiceDuckBridgeInstalled = false;
    activeGains.clear();
    currentGain = 1;
  };
}

function installGainStage(node: AudioWorkletNode, context: BaseAudioContext): void {
  const gain = context.createGain();
  gain.gain.value = currentGain;
  activeGains.add(gain);
  const originalConnect = node.connect.bind(node) as (
    destination: AudioNode,
    output?: number,
    input?: number,
  ) => AudioNode;
  const originalDisconnect = node.disconnect.bind(node) as (...args: unknown[]) => void;
  let destinationBridged = false;

  node.connect = ((destination: AudioNode, output?: number, input?: number) => {
    if (destination === context.destination && output === undefined && input === undefined) {
      if (!destinationBridged) {
        originalConnect(gain);
        gain.connect(destination);
        destinationBridged = true;
      }
      return destination;
    }
    return originalConnect(destination, output, input);
  }) as typeof node.connect;

  node.disconnect = ((...args: unknown[]) => {
    activeGains.delete(gain);
    try { gain.disconnect(); } catch { /* already disconnected */ }
    originalDisconnect(...args);
  }) as typeof node.disconnect;
}

function applyGain(gain: GainNode, value: number, raise: boolean): void {
  if (typeof gain.gain.setTargetAtTime === 'function') {
    const now = gain.context.currentTime;
    // A change waiting for the hold to end gives way to this one.
    if ((raisesHeldUntil.get(gain) ?? 0) > now) gain.gain.cancelScheduledValues(now);
    gain.gain.setTargetAtTime(value, raise ? Math.max(now, raisesHeldUntil.get(gain) ?? 0) : now, 0.025);
  } else {
    gain.gain.value = value;
  }
}

function clampGain(value: unknown): number {
  return typeof value === 'number' && Number.isFinite(value) ? Math.min(1, Math.max(0.05, value)) : 1;
}
