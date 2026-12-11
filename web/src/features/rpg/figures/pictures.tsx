/**
 * Painted pictures in play (docs/rpg/design/looks.md, "Painted mode"; Q-284, Q-287 to Q-291). In a painted world the
 * server serves each ready image by thing (`creature:{id}`, `person:{id}`, `item:{kind}:{material}`); a figure shows
 * its image where one is ready and its drawing otherwise. A drawn world, or a campaign with no world, has none.
 */

import { createContext, useContext, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import { unwrap } from '../../../api/http';
import { api } from '../api/gateway';

const NO_PICTURES: Record<string, string> = {};
const PicturesContext = createContext<Record<string, string>>(NO_PICTURES);

/** The asset's address, as the World Forge's images are served. */
export const pictureUrl = (assetId: string) => `/api/assets/${encodeURIComponent(assetId)}/file`;

async function getSessionPictures(sessionId: string): Promise<Record<string, string>> {
  const response = await unwrap(api.GET('/api/rpg/sessions/{session_id}/images', { params: { path: { session_id: sessionId } } }));
  return response.mode === 'painted' ? response.images : NO_PICTURES;
}

/** The campaign's painted pictures, for every figure inside. Asked once a campaign is open, and again after a while
 * (an owner may paint in the World Forge meanwhile); never in the way of play. */
export function RpgPicturesProvider({ children, sessionId }: { children: ReactNode; sessionId: string }) {
  const pictures = useQuery({
    queryKey: ['rpg-session-pictures', sessionId],
    queryFn: () => getSessionPictures(sessionId),
    enabled: sessionId.length > 0,
    staleTime: 60_000,
  });
  return <PicturesContext.Provider value={pictures.data ?? NO_PICTURES}>{children}</PicturesContext.Provider>;
}

/** Given pictures, for a view that is no campaign's: the World Forge's preview of its painted maps. */
export function RpgPicturesValue({ children, images }: { children: ReactNode; images: Record<string, string> }) {
  return <PicturesContext.Provider value={images}>{children}</PicturesContext.Provider>;
}

/** Every painted picture ready, by thing (asset ids): for a drawing that looks up several at once. */
export function usePictures(): Record<string, string> {
  return useContext(PicturesContext);
}

/** The painted picture's address for a thing, when its world is painted and one is ready. */
export function usePicture(key: string): string | undefined {
  const assetId = useContext(PicturesContext)[key];
  return assetId ? pictureUrl(assetId) : undefined;
}
