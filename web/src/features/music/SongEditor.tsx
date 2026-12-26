import { Button, Text } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { errorText, musicClient, musicKeys, type EngineView, type MusicVersion, type Region } from './api/musicClient';
import { markedLines, partLimits, partSize, type Span } from './editing';
import { preciseClock, SAMPLE_RATE, samplesFrom } from './musicText';
import { RedoTool } from './RedoTool';
import { Sections } from './Sections';
import { SongLines } from './SongLines';
import { Timeline } from './Timeline';
import { TrimTool } from './TrimTool';

const ZOOMS = [1, 2, 4, 8];
type Tool = 'redo' | 'trim';
const TOOLS: Record<Tool, string> = { redo: 'Redo this part', trim: 'Trim and fade' };

function PlaceField({ name, value, onChange }: { name: string; value: number; onChange: (at: number) => void }) {
  const commit = (text: string) => { const at = samplesFrom(text); if (at !== null) onChange(at); };
  return <label>{name}<input key={value} defaultValue={preciseClock(value)} onBlur={(event) => { if (event.currentTarget.value !== preciseClock(value)) commit(event.currentTarget.value); }} onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); event.currentTarget.blur(); } }} /></label>;
}

/** What the engine can make of a part of this length, in words for the owner. */
function sizeNote(span: Span, engine: EngineView): string {
  const { shortest_part_seconds: shortest, longest_part_seconds: longest } = engine.info;
  const size = partSize(span, partLimits(engine));
  if (size === 'too short') return 'Select at least one second.';
  if (size === 'short') return `Shorter than ${shortest} seconds: the engine works on a wider stretch around it, and only this part is replaced.`;
  if (size === 'long') return `Longer than the ${longest} seconds the engine can remake in one go. Pick a shorter part, or make a cover of the whole song.`;
  return `The engine can remake ${shortest} to ${longest} seconds in one go.`;
}

/** One version, open for editing: listen, select a part, name its sections, and choose what to do with it. */
export function SongEditor({ version, engine }: { version: MusicVersion; engine: EngineView }) {
  const sound = useRef<HTMLAudioElement>(null);
  const stopAt = useRef<number | null>(null);
  const [position, setPosition] = useState(0);
  const [span, setSpan] = useState<Span | null>(null);
  const [marks, setMarks] = useState<Record<string, boolean>>({});
  const [picked, setPicked] = useState('');
  const [tool, setTool] = useState<Tool | ''>('');
  const [zoom, setZoom] = useState(1);
  const wave = useQuery({ queryKey: musicKeys.waveform(version.id), queryFn: () => musicClient.waveform(version.id), staleTime: Infinity });
  const length = version.length_samples;
  const marked = markedLines(version.lyrics, span, marks);

  const select = (next: Span) => {
    const start = Math.max(0, Math.min(length, next.start));
    const end = Math.max(0, Math.min(length, next.end));
    if (end <= start) return;
    setSpan({ start, end });
    // Lines with times follow the selection again; what was ticked by hand stays for those without.
    setMarks((current) => Object.fromEntries(version.lyrics.filter((line) => line.time_source === '' && line.id in current).map((line) => [line.id, current[line.id] ?? false])));
  };
  const seek = (at: number) => {
    stopAt.current = null;
    setPosition(at);
    if (sound.current) sound.current.currentTime = at / SAMPLE_RATE;
  };
  const playPart = () => {
    if (!span) return;
    seek(span.start);
    stopAt.current = span.end / SAMPLE_RATE;
    void sound.current?.play();
  };
  const tick = (audio: HTMLAudioElement) => {
    setPosition(Math.min(length, Math.round(audio.currentTime * SAMPLE_RATE)));
    if (stopAt.current !== null && audio.currentTime >= stopAt.current) { stopAt.current = null; audio.pause(); }
  };
  const pick = (region: Region) => { setPicked(region.id); select({ start: region.start_sample, end: region.end_sample }); };

  return (
    <section className="music-editor" aria-label={`Edit version ${version.number}`}>
      <h3>Edit version {version.number}</h3>
      <div className="music-actions">
        {version.audio_url ? <audio ref={sound} controls preload="metadata" src={version.audio_url} aria-label="Listen to the song" onTimeUpdate={(event) => tick(event.currentTarget)} onPause={() => { stopAt.current = null; }} /> : null}
        <span role="group" aria-label="Zoom" className="music-zoom">{ZOOMS.map((value) => <button key={value} type="button" aria-pressed={zoom === value} onClick={() => setZoom(value)}>{value}×</button>)}</span>
      </div>
      {wave.error ? <Text size="xs" role="alert">{errorText(wave.error)}</Text> : null}
      <Timeline length={length} wave={wave.data} regions={version.regions} region={picked} span={span} position={position} zoom={zoom} onSpan={(next) => { setPicked(''); select(next); }} onSeek={seek} onRegion={pick} />
      {span ? (
        <>
          <div className="music-actions music-part">
            <PlaceField name="From" value={span.start} onChange={(start) => select({ start, end: span.end })} />
            <PlaceField name="To" value={span.end} onChange={(end) => select({ start: span.start, end })} />
            <Button size="compact-sm" variant="light" onClick={playPart}>Play the part</Button>
            <Button size="compact-sm" variant="subtle" onClick={() => { setSpan(null); setPicked(''); setMarks({}); }}>Clear the selection</Button>
          </div>
          <Text size="xs" role="status">{((span.end - span.start) / SAMPLE_RATE).toFixed(1)} seconds selected. {sizeNote(span, engine)}</Text>
        </>
      ) : <Text size="xs" className="music-quiet">Drag over the waveform to select a part. Click to go to a place.</Text>}
      <Sections version={version} span={span} picked={version.regions.find((region) => region.id === picked)} onPick={setPicked} />
      <div className="music-actions" role="group" aria-label="Tools">
        {(Object.keys(TOOLS) as Tool[]).map((name) => <Button key={name} size="compact-md" variant={tool === name ? 'filled' : 'light'} aria-pressed={tool === name} disabled={name === 'redo' && !engine.info.operations.includes('redo')} onClick={() => setTool(tool === name ? '' : name)}>{TOOLS[name]}</Button>)}
      </div>
      {tool === 'redo' ? (span ? <RedoTool version={version} engine={engine} span={span} marked={marked} onSpan={select} /> : <Text size="sm">Select the part to redo first.</Text>) : null}
      {tool === 'trim' ? <TrimTool version={version} span={span} /> : null}
      <SongLines version={version} span={span} marked={marked} onMark={(id, belongs) => setMarks((current) => ({ ...current, [id]: belongs }))} />
    </section>
  );
}
