import { useEffect, useState } from 'react';
import { api } from './api/gateway';
import type { components } from './api/generated';
import './RpgSettingsPanel.css';

type Settings = components['schemas']['RpgSettingsResponse'];
type Setting = Settings['groups'][number]['settings'][number];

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

/**
 * The Settings panel (docs/rpg/design/settings.md): how this campaign plays (needs, time, danger, prices, experience,
 * checks, the world's activity). The choices made here are applied together as one turn of the story, which takes no
 * time and is undone like any other; a hardcore campaign's settings only get harder.
 */
export function RpgSettingsPanel({ onApplied }: { onApplied?: () => void }) {
  const sessionId = selectedSessionId();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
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
      setStatus({ text: `Settings changed: ${said(settings, changed)}.`, tone: 'done' });
      onApplied?.();
    } catch {
      setStatus({ text: 'The settings could not be changed. Try again.', tone: 'error' });
    } finally {
      setPending(false);
    }
  };

  return (
    <section className="rpg-settings" aria-label="Settings">
      <p className="rpg-settings-intro">
        How this campaign plays. Changes apply from your next turn and appear in the story; Undo takes them back.
      </p>
      {settings.hardcore ? (
        <p className="rpg-settings-note">This is a hardcore campaign: its settings can only get harder.</p>
      ) : null}
      {settings.groups.map((group) => (
        <fieldset className="rpg-settings-group" key={group.id}>
          <legend>{group.label}</legend>
          {group.settings.map((setting) => {
            const value = draft[setting.key] ?? setting.value;
            const descriptionId = `rpg-setting-${setting.key}-about`;
            return (
              <div className="rpg-settings-row" key={setting.key} role="radiogroup" aria-label={setting.label}
                aria-describedby={descriptionId}>
                <div className="rpg-settings-what">
                  <strong>{setting.label}</strong>
                  <span id={descriptionId}>{setting.description}</span>
                </div>
                <div className="rpg-settings-options">
                  {setting.options.map((option, index) => {
                    const locked = settings.hardcore && easier(setting, index);
                    return (
                      <label className="rpg-settings-option" data-default={option.value === setting.default || undefined}
                        key={option.value} title={locked ? 'A hardcore campaign cannot make this easier.' : undefined}>
                        <input checked={value === option.value} disabled={pending || locked} name={`rpg-setting-${setting.key}`}
                          onChange={() => setDraft((current) => ({ ...current, [setting.key]: option.value }))}
                          type="radio" value={option.value} />
                        <span>{option.label}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </fieldset>
      ))}
      <div className="rpg-settings-actions">
        {status ? <p className={`rpg-settings-status rpg-settings-status-${status.tone}`} role="status">{status.text}</p> : null}
        <button disabled={!changes || pending} onClick={() => setDraft({})} type="button">Discard</button>
        <button className="rpg-settings-apply" disabled={!changes || pending} onClick={() => void apply()} type="button">
          {pending ? 'Applying…' : changes > 1 ? `Apply ${changes} changes` : 'Apply change'}
        </button>
      </div>
    </section>
  );
}
