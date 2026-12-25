import { defineModule } from '../../app/moduleManifest';

/** Hidden from the sidebar until the studio is released (the plan's step 1.8); `/music` still opens it. */
export const musicModule = defineModule({
  id: 'music',
  label: 'Music Studio',
  summary: 'Write a song, make takes of it, and edit it section by section.',
  route: '/music',
  icon: '♪',
  backendModules: ['music'],
  apiPrefixes: ['/api/music'],
  sidebar: false,
  loadWorkspace: () => import('./MusicWorkspace').then((module) => module.MusicWorkspace),
});
