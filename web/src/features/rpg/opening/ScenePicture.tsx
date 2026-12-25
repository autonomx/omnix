import { useQuery } from '@tanstack/react-query';
import { useNavigate } from '@tanstack/react-router';
import { useEffect, useId, useRef } from 'react';
import { unwrap } from '../../../api/http';
import { api } from '../api/gateway';
import type { components } from '../api/generated';
import { OpeningIcon } from './openingIcons';
import { RaisedButton } from './RaisedButton';
import type { ScenePictureState } from './useScenePicture';

type ImageModelStatus = components['schemas']['ImageModelStatusResponse'];

/** Scenes are always painted by FLUX.2 klein, the one that can follow a drawing (Q-1099). */
const PAINTER = 'flux_klein';
const LOOKED_AT_EVERY_MS = 4_000;

interface ScenePictureProps {
  picture: ScenePictureState;
  isOpen: boolean;
  disabled: boolean;
  onOpen: (isOpen: boolean) => void;
}

/** *Picture*, in the title screen's corner: has the place painted, and says first what that takes. */
export function ScenePicture({ picture, isOpen, disabled, onOpen }: ScenePictureProps) {
  const button = useRef<HTMLButtonElement>(null);
  const panelId = useId();
  const close = () => { onOpen(false); button.current?.focus(); };
  return (
    <>
      <button ref={button} type="button" className="rpg-opening-link" disabled={disabled} aria-expanded={isOpen}
        aria-controls={isOpen ? panelId : undefined} onClick={() => onOpen(!isOpen)}>
        <OpeningIcon name="picture" /> Picture
      </button>
      {isOpen ? <PicturePanel id={panelId} picture={picture} onClose={close} /> : null}
    </>
  );
}

function PicturePanel({ id, picture, onClose }: { id: string; picture: ScenePictureState; onClose: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, []);
  const isUnderWay = picture.state === 'queued' || picture.state === 'painting';
  // Only an open panel asks for the image model's state: opening the RPG asks the image service nothing.
  const model = useQuery({
    queryKey: ['feature', 'rpg', 'scene-painter'],
    queryFn: (): Promise<ImageModelStatus> =>
      unwrap(api.GET('/api/image-generation/model/status', { params: { query: { provider: PAINTER } } })),
    refetchInterval: (query) => (isUnderWay || isModelBusy(query.state.data) ? LOOKED_AT_EVERY_MS : false),
    gcTime: 0,
    retry: false,
  });
  // A button that is pressed goes away while its work runs, so the keyboard's place moves to the heading first.
  const pressed = (run: () => void) => () => { heading.current?.focus({ preventScroll: true }); run(); };
  return (
    <section id={id} className="rpg-opening-picture" aria-label="Picture of this scene"
      onKeyDown={(event) => { if (event.key === 'Escape') { event.stopPropagation(); onClose(); } }}>
      <header>
        <h2 ref={heading} tabIndex={-1}>{picture.asset ? 'This scene is painted' : 'Paint this scene'}</h2>
        <button type="button" className="rpg-opening-link" aria-label="Close" onClick={onClose}>×</button>
      </header>
      <p>
        {picture.asset
          ? 'The painting shows wherever this place, hour and season return, in the story too.'
          : 'Omnix paints this place, in its hour and season, after the drawing you see. The drawing stays until the picture is ready.'}
      </p>
      <div className="rpg-opening-picture-now" role="status">
        <PictureNow picture={picture} model={model.data} isAsking={model.isFetching && !model.data} modelFailed={model.isError}
          onLookAgain={pressed(() => void model.refetch())} onPaint={pressed(picture.paint)} />
      </div>
      {picture.problem ? <p className="rpg-opening-problem" role="alert">{picture.problem}</p> : null}
      {picture.asset ? (
        <button type="button" className="rpg-opening-link" disabled={picture.isBusy} onClick={pressed(picture.remove)}>Remove picture</button>
      ) : null}
    </section>
  );
}

interface PictureNowProps {
  picture: ScenePictureState;
  model: ImageModelStatus | undefined;
  isAsking: boolean;
  modelFailed: boolean;
  onLookAgain: () => void;
  onPaint: () => void;
}

const isModelBusy = (model: ImageModelStatus | undefined) => model?.state === 'loading' || model?.state === 'downloading';

function PictureNow({ picture, model, isAsking, modelFailed, onLookAgain, onPaint }: PictureNowProps) {
  const navigate = useNavigate();
  const isLoading = model?.state === 'loading';
  if (picture.isBusy) return <p>One moment…</p>;
  if (picture.state === 'painting') return <p>{isLoading ? 'Loading the image model…' : 'Painting. This takes a minute or two; you can go on meanwhile.'}</p>;
  if (picture.state === 'queued') return <p>Waiting for its turn to be painted. It is given up if you enter the world before it begins.</p>;
  const failed = picture.state === 'failed' ? <p className="rpg-opening-problem">{picture.reason}</p> : null;
  if (isAsking) return <>{failed}<p>Looking at the image model…</p></>;
  if (model && model.enabled === false) {
    return <>{failed}<p>Image generation is off. To turn it on, start Omnix with <code>OMNIX_IMAGE_ENABLED=1</code>.</p></>;
  }
  if (modelFailed || !model || model.state === 'unavailable') {
    return <>{failed}<p>The image service isn&apos;t running.</p><RaisedButton onClick={onLookAgain}>Look again</RaisedButton></>;
  }
  if (model.state === 'downloading') return <>{failed}<p>{`The image model is being downloaded${downloadedPart(model)}.`}</p></>;
  if (model.downloaded === false || model.local_model?.complete === false) {
    return (
      <>
        {failed}
        <p>The image model, FLUX.2 klein, isn&apos;t downloaded yet.</p>
        <RaisedButton onClick={() => void navigate({ to: '/image-generation' })}>Go to Image Generation</RaisedButton>
      </>
    );
  }
  if (isLoading) return <>{failed}<p>The image model is being loaded…</p></>;
  const other = model.models?.find((entry) => entry.loaded && entry.provider !== PAINTER);
  const again = picture.state === 'failed' ? 'Try again' : picture.asset ? 'Paint again' : '';
  return (
    <>
      {failed}
      {model.loaded ? null : (
        <p>
          This loads the image model, which needs about 14 GB of free video memory, and frees it again afterwards.
          {other ? ` ${other.model ?? 'The image model loaded now'} is freed for it.` : ''}
        </p>
      )}
      <RaisedButton onClick={onPaint}>{again || (model.loaded ? 'Paint this scene' : 'Load and paint')}</RaisedButton>
    </>
  );
}

function downloadedPart(model: ImageModelStatus): string {
  const percent = model.download_progress?.percent;
  return typeof percent === 'number' ? `: ${Math.round(percent)}%` : '';
}
