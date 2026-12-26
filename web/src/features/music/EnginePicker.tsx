import { Text } from '@mantine/core';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { errorText, musicClient, musicKeys, type EngineChoice } from './api/musicClient';
import { useEngines, useRefresh } from './useMusic';

/** What a song needs with this model, and whether that is free. Nothing when it isn't known. */
function needsText({ standing }: EngineChoice, loaded: boolean): string {
  const { needs_gpu_gb: needs, gpu_free_gb: free, gpu_total_gb: total } = standing;
  if (!needs) return '';
  const asks = `A three-minute song needs about ${needs} GB of free graphics memory`;
  if (total !== null && total < needs) return `${asks}, and this card has ${total} GB in all.`;
  // While a model is loaded, what is free is what it left over.
  if (loaded || free === null) return `${asks}.`;
  if (free >= needs) return `${asks}; ${free} GB is free now.`;
  return `${asks}, and ${free} GB is free now. Omnix makes room by unloading idle voice, image and portrait models. Speech recognition stays loaded.`;
}

/** The model that songs are made with, for the whole computer. A model that can't be used yet says why. */
export function EnginePicker({ loaded }: { loaded: boolean }) {
  const refresh = useRefresh();
  const queryClient = useQueryClient();
  const engines = useEngines().data;
  const choose = useMutation({
    mutationFn: (id: string) => musicClient.chooseEngine(id),
    onSuccess: (now) => queryClient.setQueryData(musicKeys.engines, now),
    onSettled: refresh,
  });
  if (!engines?.choices.length) return null;
  const { choices, may_choose: may, answered } = engines;
  const selected = choices.find((choice) => choice.selected);
  const chosen = choose.isPending ? choose.variables : selected?.info.id ?? '';
  const shown = choices.find((choice) => choice.info.id === chosen);
  const note = shown ? shown.standing.missing || needsText(shown, loaded) : '';
  const absent = choices.filter((choice) => choice.standing.missing && choice !== shown);
  return (
    <div className="music-model">
      <label>Music model<select aria-label="Music model" value={chosen} disabled={!may || choose.isPending} title={may ? undefined : 'Only the owner of this computer can change the model'} onChange={(event) => choose.mutate(event.currentTarget.value)}>
        {choices.map(({ info, standing }) => <option key={info.id} value={info.id} disabled={Boolean(standing.missing)}>{info.label}{standing.missing ? ' (can’t be used yet)' : standing.needs_gpu_gb ? `, ${standing.needs_gpu_gb} GB` : ''}</option>)}
      </select></label>
      {note ? <Text size="xs" className="music-quiet">{note}</Text> : null}
      {choices.length > 1 ? (
        <details>
          <summary>About changing the model</summary>
          <Text size="xs">A song that is being made is finished first. Songs that still wait are made with the new model. A learnt style works only with the model that learnt it.</Text>
          {answered ? null : <Text size="xs">The music service is off, so what each model needs isn’t known yet.</Text>}
          {absent.map(({ info, standing }) => <Text key={info.id} size="xs">{info.label}: {standing.missing}</Text>)}
        </details>
      ) : null}
      {choose.error ? <Text size="xs" role="alert">{errorText(choose.error)}</Text> : null}
    </div>
  );
}
