import type { ReactNode } from 'react';

function Icon({ children }: { children: ReactNode }) {
  return <svg className="music-icon" viewBox="0 0 16 16" width="1em" height="1em" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{children}</svg>;
}

export const PlayIcon = () => <Icon><path d="M5 3.2v9.6L12.6 8z" fill="currentColor" /></Icon>;
export const PauseIcon = () => <Icon><path d="M5.4 3.5v9M10.6 3.5v9" strokeWidth="2.4" /></Icon>;
export const NoteIcon = () => <Icon><path d="M6 12V3.6l7-1.4v8.4" /><circle cx="4.2" cy="12" r="1.8" fill="currentColor" /><circle cx="11.2" cy="10.6" r="1.8" fill="currentColor" /></Icon>;
export const CreateIcon = () => <Icon><path d="M8 1.8 9.5 6 13.8 7.5 9.5 9 8 13.2 6.5 9 2.2 7.5 6.5 6zM13 11.5v3M11.5 13h3" /></Icon>;
export const LibraryIcon = () => <Icon><path d="M2.8 2.5v11M6 2.5v11M9.2 3l3.6 10.3" /></Icon>;
export const StylesIcon = () => <Icon><path d="M3.5 2v12M8 2v12M12.5 2v12" /><circle cx="3.5" cy="10" r="1.6" fill="currentColor" /><circle cx="8" cy="5" r="1.6" fill="currentColor" /><circle cx="12.5" cy="8.5" r="1.6" fill="currentColor" /></Icon>;
export const VolumeIcon = () => <Icon><path d="M2.5 6.2v3.6h2.3L8 12.4V3.6L4.8 6.2zM10.6 5.6a3.4 3.4 0 0 1 0 4.8M12.6 3.8a6 6 0 0 1 0 8.4" /></Icon>;
