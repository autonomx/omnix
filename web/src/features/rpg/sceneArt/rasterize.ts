import { HEIGHT, WIDTH } from './kit';

/** Whether this browser can turn drawings into pictures (a test's document can't). */
export const canRasterize = () => typeof URL.createObjectURL === 'function' && typeof document !== 'undefined';

export const markupUrl = (markup: string) => `data:image/svg+xml,${encodeURIComponent(markup)}`;

/** Drawings laid over each other as one picture of that width. */
export async function rasterize(drawings: readonly string[], width: number, type: 'image/webp' | 'image/png' = 'image/webp'): Promise<Blob> {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = Math.round((width * HEIGHT) / WIDTH);
  const context = canvas.getContext('2d');
  if (!context) throw new Error('This browser has no canvas.');
  for (const drawing of drawings) {
    const url = URL.createObjectURL(new Blob([drawing], { type: 'image/svg+xml' }));
    try {
      const image = new Image();
      image.src = url;
      await image.decode();
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
    } finally {
      URL.revokeObjectURL(url);
    }
  }
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('The drawing could not be kept as a picture.'))), type, .92);
  });
}
