import { Text, Title } from '@mantine/core';
import type { OmnixModuleDefinition } from '../../app/modules';
import { WorkspacePanel } from '../../design/primitives';
import { useSearchParam } from '../../shared/useSearchParam';
import { CreateIcon, LibraryIcon, NoteIcon, StylesIcon } from './icons';
import { CreateSongForm } from './CreateSongForm';
import { EngineStrip } from './EngineStrip';
import { Library } from './Library';
import { RequestList } from './RequestList';
import { pauseOthers } from './oneAtATime';
import { SongView } from './SongView';
import { Styles } from './Styles';
import { isUnfinished, useEngine, useRequests } from './useMusic';
import './MusicWorkspace.css';

export function MusicWorkspace({ module }: { module: OmnixModuleDefinition }) {
  const requests = useRequests();
  const engine = useEngine(Boolean(requests.data?.some((request) => request.takes.some(isUnfinished))));
  // Nothing: the Create page. `library`: the Library. `styles`: the learnt styles. Anything else is the open song's id.
  const [open, setOpen] = useSearchParam('open');
  const openLibrary = () => setOpen('library');
  return (
    <WorkspacePanel label={module.label}>
      <div className="music-app" data-own-theme onPlayCapture={(event) => { if (event.target instanceof HTMLMediaElement) pauseOthers(event.currentTarget, event.target); }}>
        <header className="music-header">
          <div className="music-lead-in">
            <div className="music-name"><span className="music-badge" aria-hidden="true"><NoteIcon /></span><div><Title order={2}>{module.label}</Title><Text size="sm">{module.summary}</Text></div></div>
            <nav className="music-tabs" aria-label="Music pages">
              <button type="button" aria-current={open ? undefined : 'page'} onClick={() => setOpen(null)}><CreateIcon />Create</button>
              <button type="button" aria-current={open && open !== 'styles' ? 'page' : undefined} onClick={openLibrary}><LibraryIcon />Library</button>
              {engine.data?.info.styles ? <button type="button" aria-current={open === 'styles' ? 'page' : undefined} onClick={() => setOpen('styles')}><StylesIcon />Styles</button> : null}
            </nav>
          </div>
          <EngineStrip engine={engine.data} />
        </header>
        {open === 'library' ? <Library engine={engine.data} uploads={requests.data?.filter((request) => request.operation === 'upload') ?? []} onOpen={setOpen} />
          : open === 'styles' ? <Styles engine={engine.data} />
          : open ? <SongView key={open} songId={open} engine={engine.data} engineError={engine.error} onClose={openLibrary} />
            : (
              <div className="music-create">
                <CreateSongForm engine={engine.data} error={engine.error} />
                <div className="music-side">
                  <h3>Takes</h3>
                  <RequestList requests={requests.data?.filter((request) => request.operation !== 'upload')} error={requests.error} empty="The takes of your new songs appear here." onOpenSong={setOpen} />
                </div>
              </div>
            )}
      </div>
    </WorkspacePanel>
  );
}
