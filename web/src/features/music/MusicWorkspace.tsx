import { Stack, Text, Title } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { unwrap } from '../../api/http';
import type { OmnixModuleDefinition } from '../../app/modules';
import { WorkspacePanel } from '../../design/primitives';
import { api } from './api/gateway';

export function MusicWorkspace({ module }: { module: OmnixModuleDefinition }) {
  const songs = useQuery({ queryKey: ['feature', 'music', 'songs'], queryFn: () => unwrap(api.GET('/api/music/songs')) });
  return (
    <WorkspacePanel label={module.label}>
      <Stack gap="xs">
        <Title order={2}>{module.label}</Title>
        {(songs.data?.items ?? []).map((song) => <Text key={song.id}>{song.title}</Text>)}
      </Stack>
    </WorkspacePanel>
  );
}
