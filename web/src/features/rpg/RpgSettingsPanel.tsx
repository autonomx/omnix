import { useEffect, useState } from 'react';
import { api } from './api/gateway';
import type { components } from './api/generated';
import './RpgSettingsPanel.css';

type Settings = components['schemas']['RpgSettingsResponse'];
type Group = Settings['groups'][number];
type Setting = Group['settings'][number];
type Preset = Group['presets'][number];

const CUSTOM = 'custom';

function selectedSessionId(): string {
  try {
    return window.localStorage.getItem('omnix:rpg:selected-session-id')?.trim() ?? '';
  } catch {
    return '';
  }
}

/** Whether choosing ``index`` would make ``setting`` easier than its saved value (refused in a hardcore campaign). */
function easier(setting: Setting, index: number): boolean {
  const saved = setting.options.findIndex((option) => option.value === setting.value);
  return setting.harder !== 0 && (index - saved) * setting.harder < 0;
}

function said(settings: Settings, changed: Record<string, string>): string {
  const rows = settings.groups.flatMap((group) => group.settings).filter((setting) => setting.key in changed);
  return rows.map((setting) => {
    const option = setting.options.find((candidate) => candidate.value === changed[setting.key]);
    return `${setting.label} ${option?.label ?? changed[setting.key]}`;
  }).join(', ');
}

/** The preset choice whose every row ``values`` holds, or Custom. */
function held(preset: Preset, values: Record<string, string>): string {
  return preset.options.find((option) => (
    Object.entries(option.settings).every(([key, value]) => values[key] === value)
  ))?.value ?? CUSTOM;
}

interface Choice { value: string; label: string; locked?: string; isDefault?: boolean }

/** One row of the panel: what it is about, and its choices as radio buttons. */
function ChoiceRow({ id, label, description, hint, value, choices, pending, onChoose }: {
  id: string; label: string; description: string; hint?: string; value: string; choices: Choice[]; pending: boolean;
  onChoose: (value: string) => void;
}) {
  return (
    <div className="rpg-settings-row" role="radiogroup" aria-label={label} aria-describedby={`${id}-about`}>
      <div className="rpg-settings-what">
        <strong>{label}</strong>
        <span id={`${id}-about`}>{description}</span>
      </div>
      <div className="rpg-settings-options">
        {choices.map((choice) => (
          <label className="rpg-settings-option" data-default={choice.isDefault || undefined} key={choice.value}
            title={choice.locked || undefined}>
            <input checked={value === choice.value} disabled={pending || Boolean(choice.locked)} name={id}
              onChange={() => onChoose(choice.value)} type="radio" value={choice.value} />
            <span>{choice.label}</span>
          </label>
        ))}
        {hint ? <small className="rpg-settings-hint">{hint}</small> : null}
      </div>
    </div>
  );
}

/**
 * The Settings panel (docs/rpg/design/settings.md): how this campaign plays (needs, time, danger, prices, experience,
 * checks, the world's activity). A preset is one control over several settings, which its Custom opens; a tuning
 * setting waits under its group's Advanced. The choices made here are applied together as one turn of the story, which takes no
 * time and is undone like any other; a hardcore campaign's settings only get harder.
 */
export function RpgSettingsPanel({ onApplied }: { onApplied?: () => void }) {
  const sessionId = selectedSessionId();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [opened, setOpened] = useState<Record<string, boolean>>({}); // the presets whose Custom was chosen
  const [pending, setPending] = useState(false);
  const [status, setStatus] = useState<{ text: string; tone: 'done' | 'error' } | null>(null);

  const load = async () => {
    const { data, error } = await api.GET('/api/rpg/sessions/{session_id}/settings', {
      params: { path: { session_id: sessionId } },
    });
    if (error || !data) throw new Error('settings_unavailable');
    setSettings(data as Settings);
  };

  useEffect(() => {
    if (!sessionId) return;
    load().catch(() => setStatus({ text: 'The settings could not be loaded.', tone: 'error' }));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- loaded once per campaign
  }, [sessionId]);

  if (!sessionId) return <p className="rpg-settings-empty">Start a campaign to change how it plays.</p>;
  if (!settings) {
    return status
      ? <p className="rpg-settings-status rpg-settings-status-error" role="alert">{status.text}</p>
      : <p className="rpg-settings-empty">Loading the settings…</p>;
  }

  const changed = Object.fromEntries(Object.entries(draft).filter(([key, value]) => (
    settings.groups.some((group) => group.settings.some((setting) => setting.key === key && setting.value !== value))
  )));
  const changes = Object.keys(changed).length;
  const values = {
    ...Object.fromEntries(settings.groups.flatMap((group) => group.settings).map((setting) => [setting.key, setting.value])),
    ...draft,
  };

  const apply = async () => {
    setPending(true);
    setStatus(null);
    try {
      const { error } = await api.POST('/api/rpg/sessions/{session_id}/turn', {
        params: { path: { session_id: sessionId } },
        body: { command: `Settings: ${said(settings, changed)}.`, settings: changed },
      });
      if (error) {
        const detail = (error as { detail?: { detail?: unknown } }).detail?.detail;
        setStatus({ text: typeof detail === 'string' ? detail : 'The settings could not be changed.', tone: 'error' });
        return;
      }
      await load();
      setDraft({});
      setOpened({});
      setStatus({ text: `Settings changed: ${said(settings, changed)}.`, tone: 'done' });
      onApplied?.();
    } catch {
      setStatus({ text: 'The settings could not be changed. Try again.', tone: 'error' });
    } finally {
      setPending(false);
    }
  };

  const row = (setting: Setting) => (
    <ChoiceRow choices={setting.options.map((option, index) => ({
      value: option.value, label: option.label, isDefault: option.value === setting.default,
      locked: settings.hardcore && easier(setting, index) ? 'A hardcore campaign cannot make this easier.' : undefined,
    }))} description={setting.description} hint={setting.hint} id={`rpg-setting-${setting.key}`} key={setting.key}
      label={setting.label} onChoose={(value) => setDraft((current) => ({ ...current, [setting.key]: value }))}
      pending={pending} value={values[setting.key]} />
  );

  const presetRows = (group: Group, preset: Preset) => {
    const choice = held(preset, values);
    const custom = choice === CUSTOM || opened[preset.key];
    return (
      <div className="rpg-settings-preset" key={preset.key}>
        <ChoiceRow choices={[
          ...preset.options.map((option) => ({ value: option.value, label: option.label, locked: option.refused })),
          { value: CUSTOM, label: 'Custom' },
        ]} description={preset.description} id={`rpg-preset-${preset.key}`} label={preset.label}
          onChoose={(value) => {
            const chosen = preset.options.find((option) => option.value === value);
            setOpened((current) => ({ ...current, [preset.key]: !chosen }));
            if (chosen) setDraft((current) => ({ ...current, ...chosen.settings }));
          }} pending={pending} value={custom ? CUSTOM : choice} />
        {custom ? (
          <div className="rpg-settings-custom" role="group" aria-label={`${preset.label}: each setting`}>
            {group.settings.filter((setting) => preset.rows.includes(setting.key)).map(row)}
          </div>
        ) : null}
      </div>
    );
  };

  return (
    <section className="rpg-settings" aria-label="Settings">
      <p className="rpg-settings-intro">
        How this campaign plays. Changes apply from your next turn and appear in the story; Undo takes them back.
      </p>
      {settings.hardcore ? (
        <p className="rpg-settings-note">This is a hardcore campaign: its settings can only get harder.</p>
      ) : null}
      {settings.groups.map((group) => {
        const inPreset = new Set(group.presets.flatMap((preset) => preset.rows));
        const shown = group.settings.filter((setting) => (
          !inPreset.has(setting.key) && !(setting.while_on && values[setting.while_on] === 'off')
        ));
        const advanced = shown.filter((setting) => setting.advanced);
        return (
          <fieldset className="rpg-settings-group" key={group.id}>
            <legend>{group.label}</legend>
            {group.presets.map((preset) => presetRows(group, preset))}
            {shown.filter((setting) => !setting.advanced).map(row)}
            {advanced.length ? (
              <details className="rpg-settings-advanced">
                <summary>Advanced</summary>
                {advanced.map(row)}
              </details>
            ) : null}
          </fieldset>
        );
      })}
      <div className="rpg-settings-actions">
        {status ? <p className={`rpg-settings-status rpg-settings-status-${status.tone}`} role="status">{status.text}</p> : null}
        <button disabled={!changes || pending} onClick={() => { setDraft({}); setOpened({}); }} type="button">Discard</button>
        <button className="rpg-settings-apply" disabled={!changes || pending} onClick={() => void apply()} type="button">
          {pending ? 'Applying…' : changes > 1 ? `Apply ${changes} changes` : 'Apply change'}
        </button>
      </div>
    </section>
  );
}
