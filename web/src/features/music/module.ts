import { defineModule } from '../../app/moduleManifest';

export const musicModule = defineModule({
  id: 'music',
  label: 'Music Studio',
  summary: 'Write a song, make takes of it, and edit it section by section.',
  route: '/music',
  icon: '♪',
  modeLabel: 'Music Studio',
  backendModules: ['music'],
  apiPrefixes: ['/api/music'],
  loadWorkspace: () => import('./MusicWorkspace').then((module) => module.MusicWorkspace),
});
