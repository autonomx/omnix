import { Text, Title } from '@mantine/core';
import type { OmnixModuleDefinition } from '../../app/modules';
import { WorkspacePanel } from '../../design/primitives';
import { CreateSongForm } from './CreateSongForm';
import { EngineStrip } from './EngineStrip';
import { RequestList } from './RequestList';
import { isUnfinished, useEngine, useRequests } from './useMusic';
import './MusicWorkspace.css';

export function MusicWorkspace({ module }: { module: OmnixModuleDefinition }) {
  const requests = useRequests();
  const engine = useEngine(Boolean(requests.data?.some((request) => request.takes.some(isUnfinished))));
  return (
    <WorkspacePanel label={module.label}>
      <div className="music-app">
        <header className="music-header">
          <div><Title order={2}>{module.label}</Title><Text size="sm">{module.summary}</Text></div>
          <EngineStrip engine={engine.data} />
        </header>
        <div className="music-create">
          <CreateSongForm engine={engine.data} error={engine.error} />
          <RequestList requests={requests} empty="The takes of your new songs appear here." />
        </div>
      </div>
    </WorkspacePanel>
  );
}
