import { Text } from '@mantine/core';
import { sizeText } from './musicText';
import { useStorage } from './useMusic';

/** The space music uses, with a warning at the size set in Settings. */
export function StorageLine() {
  const storage = useStorage().data;
  if (!storage) return null;
  const parts = [['versions', storage.versions - storage.binned], ['takes nobody kept', storage.takes], ['exported files', storage.exports], ['styles', storage.styles], ['the bin', storage.binned]] as const;
  const over = storage.total >= storage.warn_at;
  return (
    <Text size="sm" className={over ? 'music-storage over' : 'music-storage'} role={over ? 'alert' : undefined}>
      Music uses {sizeText(storage.total)}{over ? `, which is over the ${sizeText(storage.warn_at)} you set` : ''}
      {storage.total ? `: ${parts.filter(([, size]) => size > 0).map(([name, size]) => `${name} ${sizeText(size)}`).join(', ')}` : ''}.{' '}
      <a href="/settings?category=voice-audio">Music settings</a>
    </Text>
  );
}
