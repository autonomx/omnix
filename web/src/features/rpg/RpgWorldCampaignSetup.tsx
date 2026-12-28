import { useEffect, useMemo, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { rpgSessionClient } from './api/rpgSessionClient';
import {
  rpgWorldLibraryClient,
  type RpgWorldRevision,
  type RpgWorldGenerationRun,
} from './api/rpgWorldLibraryClient';
import {
  BACKSTORY_MAX_CHARS,
  DEFAULT_PRONOUNS,
  STARTING_ITEM_PICKS,
  genderOptions,
  genderPronouns,
} from './rpgCreateCampaignState';
import { RpgBackstoryField, RpgHeroPathField, RpgStartingItemsPicker, chosenPath, startingItemChoicesFor } from './RpgStartingChoices';
import { RpgWorldOpeningPicker, openingCards } from './RpgWorldOpeningPicker';
import './RpgWorldCampaignSetup.css';
import { asNumber, asRecord, asText, humanizeIdTail } from './rpgValues';
import { publishRefusal, setupRefusal, worldNextStep, type WorldRefusal } from './rpgWorldNextStep';
import { latestScenarioRevision, matchingRelease } from './rpgWorldAuthoringData';

interface RpgWorldCampaignSetupProps {
  onBack: () => void;
  onEditWorld: () => void;
  onReviewGeneration?: () => void;
  onSessionLaunched: (sessionId: string) => void;
  worldId: string;
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

/** How far the world's latest World Forge run has got, as the progress panel shows it. */
function worldForgeProgress(
  generationRun: { status?: unknown; progress?: unknown; plan?: unknown } | undefined,
  importedWorld: boolean,
): { generationPercent: number; generationSummary: string; reviewRequired: boolean } {
  const progress = asRecord(generationRun?.progress);
  const targets = stringList(progress.target_topic_ids ?? asRecord(generationRun?.plan).topic_ids);
  const completed = stringList(progress.accepted_topic_ids);
  const review = stringList(progress.flagged_topic_ids);
  const failedOrBlocked = stringList(progress.failed_topic_ids).length + stringList(progress.blocked_topic_ids).length;
  const active = stringList(progress.active_topic_ids);
  const explicitPercent = asNumber(progress.percent, -1);
  const generationPercent = asText(generationRun?.status) === 'ready' ? 100 : Math.max(0, Math.min(100, explicitPercent >= 0
    ? explicitPercent
    : targets.length ? Math.round((completed.length / targets.length) * 100) : 0));
  const reviewRequired = asText(generationRun?.status) === 'review' && !importedWorld;
  const message = reviewRequired
    ? `${review.length} topic${review.length === 1 ? '' : 's'} need review before this world can be published.`
    : asText(progress.message)
    || (active.length ? `Generating ${active.join(', ')}` : 'Waiting for the next World Forge task');
  const counts = targets.length
    ? `${completed.length} accepted, ${review.length} awaiting review, ${failedOrBlocked} failed or blocked. `
    : '';
  return { generationPercent, generationSummary: `${counts}${message}`, reviewRequired };
}

function protagonistOptionLabel(option: Record<string, unknown>, index: number): string {
  return asText(option.name)
    || asText(option.title)
    || asText(option.label)
    || `Protagonist option ${index + 1}`;
}

/** How far World Forge has got with a world that has no opening to play yet. */
function GenerationProgress({ percent, reviewRequired, status, summary }: { percent: number; reviewRequired: boolean; status: string; summary: string }) {
  return (
    <section className="rpg-campaign-generation-progress" aria-label="World Forge progress">
      <div><strong>{reviewRequired ? 'World Forge generation complete' : `World Forge: ${percent}%`}</strong><span>{status}</span></div>
      <progress value={percent} max="100">{percent}%</progress>
      <p>{summary}</p>
    </section>
  );
}

/** What the setup last said: how something went, or why it was refused, and never both. */
function useSetupMessages() {
  const [{ feedback, refusal }, setSaid] = useState<{ feedback: string; refusal: WorldRefusal | null }>({ feedback: '', refusal: null });
  return {
    feedback,
    refusal,
    setFeedback: (text: string) => setSaid({ feedback: text, refusal: null }),
    refuse: (cause: unknown, refused: string) => setSaid({ feedback: '', refusal: setupRefusal(cause, refused) }),
  };
}

const PROBLEMS_SHOWN = 5;

/** What the setup couldn't do and why, with the way to the world it is about. */
function SetupRefusal({ onEditWorld, refusal }: { onEditWorld: () => void; refusal: WorldRefusal }) {
  const more = refusal.problems.length - PROBLEMS_SHOWN;
  return (
    <div className="rpg-campaign-setup-refusal" role="alert">
      <strong>{refusal.text}</strong>
      <ul>
        {refusal.problems.slice(0, PROBLEMS_SHOWN).map((row) => <li key={row.text}>{row.text}</li>)}
        {more > 0 ? <li>And {more} more.</li> : null}
      </ul>
      <button className="rpg-secondary-button" type="button" onClick={onEditWorld}>Open this world to fix it</button>
    </div>
  );
}

/** What the launch will start with, one row for each choice. */
function LaunchReview({ rows }: { rows: Array<[string, string | undefined]> }) {
  return (
    <section className="rpg-campaign-launch-review" aria-label="Campaign launch review">
      <h4>Launch review</h4>
      <dl>{rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    </section>
  );
}

/** A draft with nothing left to decide is published from here; its openings are prepared once its run is ready. */
function usePublishDraft(
  worldId: string, run: RpgWorldGenerationRun | undefined, reviewRequired: boolean, onFeedback: (text: string) => void,
) {
  const queryClient = useQueryClient();
  const publishable = reviewRequired && Boolean(run)
    && worldNextStep({ loaded: true, imported: false, run }).action?.id === 'publish';
  const publish = useMutation({
    mutationFn: () => rpgWorldLibraryClient.publishGeneration(asText(run?.run_id)),
    onMutate: () => onFeedback(''),
    onSuccess: async () => {
      onFeedback('Your world is published. Its openings are being prepared.');
      await Promise.all([['world-library'], ['world-authoring-manifest', worldId], ['world-authoring-workspace'], ['world-extras', worldId]]
        .map((key) => queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', ...key] })));
    },
    onError: (cause) => {
      const refusal = publishRefusal(cause);
      onFeedback([refusal.text, ...refusal.problems.map((problem) => problem.text)].join(' '));
    },
  });
  return { publishable, publish };
}

export function RpgWorldCampaignSetup({
  onBack,
  onEditWorld,
  onReviewGeneration = onEditWorld,
  onSessionLaunched,
  worldId,
}: RpgWorldCampaignSetupProps) {
  const queryClient = useQueryClient();
  const [scenarioId, setScenarioId] = useState('');
  const [protagonistOption, setProtagonistOption] = useState('custom');
  const [playerName, setPlayerName] = useState('Alyndra');
  const [pronouns, setPronouns] = useState(DEFAULT_PRONOUNS);
  const [background, setBackground] = useState('World Traveler');
  const [backstory, setBackstory] = useState('');
  const [startingItems, setStartingItems] = useState<string[]>([]);
  const [build, setBuild] = useState('balanced_adventurer');
  const [pathId, setPathId] = useState('');
  const [difficulty, setDifficulty] = useState('normal');
  const [worldActivity, setWorldActivity] = useState('living_world');
  const [economyPressure, setEconomyPressure] = useState('normal');
  const [combatLethality, setCombatLethality] = useState('normal');
  const [companionsEnabled, setCompanionsEnabled] = useState(true);
  const [permadeath, setPermadeath] = useState(false);
  const [features, setFeatures] = useState({
    autosave: true,
    validator: true,
    background_soft_audit: true,
    llm_narration: true,
    image_generation: true,
    tts: false,
    stt: false,
  });
  const { feedback, refusal, refuse, setFeedback } = useSetupMessages();
  const autoPreparedRunId = useRef('');

  const libraryQuery = useQuery({
    queryKey: ['feature', 'rpg', 'world-library', 'campaign-setup'],
    queryFn: () => rpgWorldLibraryClient.list(),
  });
  const detailQuery = useQuery({
    queryKey: ['feature', 'rpg', 'world-library', 'campaign-setup', worldId],
    queryFn: () => rpgWorldLibraryClient.detail(worldId),
    enabled: Boolean(worldId),
    refetchInterval: (query) => ['planned', 'running'].includes(
      asText(query.state.data?.generation_runs?.[0]?.status),
    ) ? 2_000 : false,
  });
  const world = detailQuery.data?.world
    ?? libraryQuery.data?.worlds.find((candidate) => candidate.id === worldId);
  const campaigns = useMemo(
    () => (libraryQuery.data?.campaigns ?? []).filter((campaign) => (
      campaign.world_id === worldId && campaign.status !== 'archived'
    )),
    [libraryQuery.data?.campaigns, worldId],
  );
  const scenarios = useMemo(
    () => (detailQuery.data?.scenarios ?? []).filter((scenario) => (
      scenario.status === 'published'
      && Boolean(detailQuery.data?.scenario_revisions[scenario.id]?.length)
    )),
    [detailQuery.data],
  );
  const availableOpeningCount = useMemo(() => (
    detailQuery.data?.topics
      .filter((topic) => topic.topic_id === 'opening_scenarios')
      .flatMap((topic) => Array.isArray(topic.content.entities) ? topic.content.entities : [])
      .length ?? 0
  ), [detailQuery.data]);
  const generationInProgress = ['planned', 'running'].includes(
    asText(detailQuery.data?.generation_runs?.[0]?.status),
  );
  const generationRun = detailQuery.data?.generation_runs?.[0];
  const importedWorld = world?.source_mode === 'imported';
  const { generationPercent, generationSummary, reviewRequired } = worldForgeProgress(generationRun, importedWorld);

  useEffect(() => {
    if (!scenarios.some((scenario) => scenario.id === scenarioId)) {
      setScenarioId(scenarios[0]?.id ?? '');
    }
  }, [scenarioId, scenarios]);

  const selectedScenario = scenarios.find((scenario) => scenario.id === scenarioId);
  const selectedRevision = latestScenarioRevision(detailQuery.data?.scenario_revisions[scenarioId] ?? []);
  const selectedRelease = matchingRelease(detailQuery.data?.releases ?? [], selectedRevision);
  const startingItemChoices = startingItemChoicesFor(detailQuery.data?.revisions, selectedRevision?.world_revision);
  const heroPath = chosenPath(detailQuery.data?.hero_paths, pathId);
  const certification = asRecord(asRecord(selectedRelease?.document).certification);
  const launchReady = Boolean(selectedScenario && selectedRevision && selectedRelease && certification.launch_ready);
  const protagonistOptions = (asRecord(selectedRevision?.document).protagonist_options ?? []) as unknown[];
  const selectedOptionIndex = protagonistOption === 'custom' ? -1 : Number(protagonistOption);
  const selectedOption = selectedOptionIndex >= 0
    ? asRecord(protagonistOptions[selectedOptionIndex])
    : {};

  const applyProtagonistOption = (value: string) => {
    setProtagonistOption(value);
    if (value === 'custom') return;
    const option = asRecord(protagonistOptions[Number(value)]);
    const player = asRecord(option.player ?? option.protagonist ?? option);
    setPlayerName(asText(player.name, playerName));
    setPronouns(genderPronouns(asText(player.pronouns, pronouns)));
    setBackground(asText(player.background, asText(option.background, background)));
    setBuild(asText(player.build, build));
    setPathId(asText(player.path, pathId));
  };

  const continueCampaign = useMutation({
    mutationFn: (campaignId: string) => rpgSessionClient.continueRpgSession(campaignId),
    onSuccess: (result) => {
      if (!result.ok || !result.session_id) {
        throw new Error(result.error ?? 'Campaign could not be continued.');
      }
      onSessionLaunched(result.session_id);
    },
    onError: (cause) => refuse(cause, 'This campaign could not be continued.'),
  });

  const prepareOpenings = useMutation({
    mutationFn: () => rpgWorldLibraryClient.prepareOpeningScenariosForLaunch(worldId),
    onMutate: () => setFeedback(''),
    onSuccess: async (result) => {
      setFeedback(result.status === 'generating'
        ? 'World Forge is preparing this imported world for launch. This page will update when it is ready.'
        : result.status === 'review_required'
          ? 'World Forge has finished generation and needs review before the world can be published.'
        : `Prepared ${result.prepared.length} opening scenario${result.prepared.length === 1 ? '' : 's'} for launch.`);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'world-library', 'campaign-setup'] }),
        queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'world-library', 'campaign-setup', worldId] }),
      ]);
    },
    onError: (cause) => refuse(cause, 'The openings of this world could not be prepared.'),
  });

  useEffect(() => {
    const run = detailQuery.data?.generation_runs?.[0];
    const runId = asText(run?.run_id);
    if (
      !runId
      || (asText(run?.status) !== 'ready' && !importedWorld)
      || !availableOpeningCount
      || scenarios.length
      || prepareOpenings.isPending
      || autoPreparedRunId.current === runId
    ) return;
    autoPreparedRunId.current = runId;
    prepareOpenings.mutate();
  }, [availableOpeningCount, detailQuery.data?.generation_runs, importedWorld, prepareOpenings, scenarios.length]);

  const { publishable, publish } = usePublishDraft(worldId, generationRun, reviewRequired, setFeedback);

  const launch = useMutation({
    mutationFn: async () => {
      if (!world || !selectedScenario || !selectedRevision || !selectedRelease) {
        throw new Error('Select a published opening with a compatible world release.');
      }
      if (!certification.launch_ready) {
        throw new Error('The selected world release is not certified as launch ready.');
      }
      return rpgWorldLibraryClient.launchScenario(
        selectedScenario.id,
        selectedRevision.revision,
        {
          world_id: world.id,
          world_revision: selectedRevision.world_revision,
          world_release: selectedRelease.release,
          player: {
            ...selectedOption,
            name: playerName.trim() || 'Alyndra',
            pronouns: genderPronouns(pronouns),
            background: background.trim() || 'World Traveler',
            backstory: backstory.trim().slice(0, BACKSTORY_MAX_CHARS),
            build,
          },
          gameplay: {
            campaign_template: asText(world.metadata.campaign_template, world.genre),
            genre: world.genre,
            tone: world.tone,
            difficulty,
            world_activity: worldActivity,
            economy_pressure: economyPressure,
            combat_lethality: combatLethality,
            companions_enabled: companionsEnabled,
            permadeath,
            ...(heroPath ? { path: heroPath.id, primary_capability: heroPath.capability } : {}),
            starting_items: startingItems.filter((id) => startingItemChoices.some((item) => item.id === id)),
          },
          features,
        },
      );
    },
    onSuccess: (result) => {
      if (!result.ok || !result.session_id) {
        throw new Error(result.error ?? 'Campaign launch did not return a session.');
      }
      setFeedback(`Campaign launched: ${result.session_id}`);
      onSessionLaunched(result.session_id);
    },
  });

  const toggleFeature = (name: keyof typeof features, checked: boolean) => {
    setFeatures((current) => ({ ...current, [name]: checked }));
  };

  return (
    <section className="rpg-authoring-campaign-setup" aria-label="World campaign setup">
      <header className="rpg-authoring-heading">
        <div>
          <p className="eyebrow">Campaign setup</p>
          <h2>{world?.title ?? 'World'}</h2>
          <p>Continue an existing campaign or configure a new protagonist and runtime.</p>
        </div>
        <button className="rpg-secondary-button" type="button" onClick={onBack}>Back to Worlds</button>
      </header>
      {feedback ? <p className="rpg-authoring-feedback" aria-live="polite">{feedback}</p> : null}
      {refusal ? <SetupRefusal onEditWorld={onEditWorld} refusal={refusal} /> : null}
      {detailQuery.isPending || libraryQuery.isPending ? <p>Loading campaign options…</p> : null}
      {detailQuery.isError || libraryQuery.isError ? <p className="rpg-world-catalog-error">Unable to load campaign setup.</p> : null}

      <div className="rpg-campaign-setup-layout">
        <aside className="rpg-campaign-continue-panel">
          <h3>Continue Campaign</h3>
          {campaigns.map((campaign) => (
            <article key={campaign.campaign_id}>
              <div><strong>{campaign.title}</strong><p>{campaign.status} · world r{campaign.world_revision}</p></div>
              <button type="button" disabled={continueCampaign.isPending} onClick={() => continueCampaign.mutate(campaign.campaign_id)}>Continue</button>
            </article>
          ))}
          {!campaigns.length ? <p>No campaigns have started in this world.</p> : null}
        </aside>

        <main className="rpg-campaign-new-panel">
          <div className="rpg-campaign-setup-section-heading">
            <div><p className="eyebrow">New campaign</p><h3>Opening and protagonist</h3></div>
            <span>{launchReady ? 'Launch ready' : 'Setup incomplete'}</span>
          </div>
          {!scenarios.length ? (
            <div className="rpg-authoring-empty">
              <h3>No published opening</h3>
              {generationRun ? (
                <GenerationProgress percent={generationPercent} reviewRequired={reviewRequired} status={asText(generationRun.status, 'pending')} summary={publishable ? 'Every topic is done.' : generationSummary} />
              ) : null}
              <p>{publishable ? 'This world is still a draft. Publish it to play it; you can still change it later.' : availableOpeningCount ? `${availableOpeningCount} authored opening scenario${availableOpeningCount === 1 ? ' is' : 's are'} available and ready to prepare for launch.` : 'Publish a launch-ready scenario before starting a campaign.'}</p>
              {publishable && !publish.isError ? <button type="button" disabled={publish.isPending} onClick={() => publish.mutate()}>{publish.isPending ? 'Publishing…' : 'Publish and continue'}</button> : reviewRequired ? <button type="button" onClick={onReviewGeneration}>Review World Forge Results</button> : availableOpeningCount ? <button type="button" disabled={prepareOpenings.isPending || generationInProgress} onClick={() => prepareOpenings.mutate()}>{prepareOpenings.isPending || generationInProgress ? 'Preparing world…' : `Prepare ${availableOpeningCount} Opening Scenario${availableOpeningCount === 1 ? '' : 's'}`}</button> : <button type="button" onClick={onEditWorld}>Review World Setup</button>}
            </div>
          ) : (
            <form onSubmit={(event) => { event.preventDefault(); launch.mutate(); }}>
              <RpgWorldOpeningPicker cards={openingCards(scenarios, (id) => latestScenarioRevision(detailQuery.data?.scenario_revisions[id] ?? []), detailQuery.data?.topics ?? [])} value={scenarioId} onChange={setScenarioId} />
              <div className="rpg-campaign-form-grid">
                <label><span>Character template</span><select value={protagonistOption} onChange={(event) => applyProtagonistOption(event.currentTarget.value)}><option value="custom">Custom protagonist</option>{protagonistOptions.map((option, index) => <option key={`${protagonistOptionLabel(asRecord(option), index)}:${index}`} value={String(index)}>{protagonistOptionLabel(asRecord(option), index)}</option>)}</select></label>
                <label><span>Name</span><input required value={playerName} onChange={(event) => setPlayerName(event.currentTarget.value)} /></label>
                <label><span>Gender</span><select value={pronouns} onChange={(event) => setPronouns(event.currentTarget.value)}>{genderOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
                <label><span>Background</span><input value={background} onChange={(event) => setBackground(event.currentTarget.value)} /></label>
                <label><span>Build</span><select value={build} onChange={(event) => setBuild(event.currentTarget.value)}><option value="balanced_adventurer">Balanced Adventurer</option><option value="warrior">Warrior</option><option value="ranger">Ranger</option><option value="silver_tongue">Silver Tongue</option></select></label>
                <RpgHeroPathField paths={detailQuery.data?.hero_paths} value={pathId} onChange={setPathId} />
                <RpgBackstoryField className="rpg-campaign-field-wide" value={backstory} onChange={setBackstory} />
              </div>
              {startingItemChoices.length ? (
                <>
                  <h4>Starting items</h4>
                  <p>Choose up to {STARTING_ITEM_PICKS} things from this world to add to your pack.</p>
                  <RpgStartingItemsPicker choices={startingItemChoices} picked={startingItems} onChange={setStartingItems} />
                </>
              ) : null}

              <h4>Gameplay</h4>
              <div className="rpg-campaign-form-grid">
                <label><span>Difficulty</span><select value={difficulty} onChange={(event) => setDifficulty(event.currentTarget.value)}><option value="story">Story</option><option value="normal">Normal</option><option value="harsh">Harsh</option></select></label>
                <label><span>World activity</span><select value={worldActivity} onChange={(event) => setWorldActivity(event.currentTarget.value)}><option value="quiet">Quiet</option><option value="standard">Standard</option><option value="living_world">Living World</option></select></label>
                <label><span>Economy pressure</span><select value={economyPressure} onChange={(event) => setEconomyPressure(event.currentTarget.value)}><option value="relaxed">Relaxed</option><option value="normal">Normal</option><option value="strict">Strict</option></select></label>
                <label><span>Combat lethality</span><select value={combatLethality} onChange={(event) => setCombatLethality(event.currentTarget.value)}><option value="safe">Safe</option><option value="normal">Normal</option><option value="deadly">Deadly</option></select></label>
              </div>
              <div className="rpg-campaign-toggle-row">
                <label><input type="checkbox" checked={companionsEnabled} onChange={(event) => setCompanionsEnabled(event.currentTarget.checked)} /><span>Companions enabled</span></label>
                <label><input type="checkbox" checked={permadeath} onChange={(event) => setPermadeath(event.currentTarget.checked)} /><span>Permadeath</span></label>
              </div>
              <h4>Runtime features</h4>
              <div className="rpg-campaign-feature-grid">
                {(Object.keys(features) as Array<keyof typeof features>).map((feature) => (
                  <label key={feature}><input type="checkbox" checked={features[feature]} onChange={(event) => toggleFeature(feature, event.currentTarget.checked)} /><span>{humanizeIdTail(feature)}</span></label>
                ))}
              </div>

              <LaunchReview rows={[
                ['World', world?.title],
                ['Opening', selectedScenario?.title],
                ['Release', selectedRelease ? `r${selectedRevision?.world_revision} / ${selectedRelease.release}` : 'Unavailable'],
                ['Protagonist', `${playerName} · ${humanizeIdTail(build)}${heroPath ? ` · ${heroPath.name}` : ''}`],
                ['Gameplay', `${humanizeIdTail(difficulty)} · ${humanizeIdTail(worldActivity)}`],
                ['How it plays', howItPlays(detailQuery.data?.revisions ?? [], selectedRevision?.world_revision)],
                ['Certification', launchReady ? 'Launch ready' : asText((certification.missing_requirements as unknown[] | undefined)?.join(', '), 'Not ready')],
              ]} />
              <LaunchButton error={launch.error} pending={launch.isPending} ready={launchReady} />
            </form>
          )}
        </main>
      </div>
    </section>
  );
}

/** The launch button, with why a launch was refused beside it (the setup's feedback line may be out of view). */
/** Launch readiness of how the world plays (RQ-4.1): the sections its author wrote, and those taken from its lore. */
function howItPlays(revisions: RpgWorldRevision[], worldRevision: number | undefined): string {
  const readiness = revisions.find((row) => row.revision === worldRevision)?.play_sections;
  if (!readiness) return 'Unknown';
  const written = Object.entries(readiness).filter(([, source]) => source === 'authored').map(([section]) => section);
  if (!written.length) return 'From the world’s lore';
  const derived = Object.keys(readiness).filter((section) => !written.includes(section));
  return `Written: ${written.join(', ')}${derived.length ? ` · from lore: ${derived.join(', ')}` : ''}`;
}

function LaunchButton({ error, pending, ready }: { error: unknown; pending: boolean; ready: boolean }) {
  return (
    <>
      <button type="submit" disabled={!ready || pending}>{pending ? 'Launching…' : 'Launch Campaign'}</button>
      {error ? <p className="rpg-authoring-feedback" role="alert">{launchErrorText(error)}</p> : null}
    </>
  );
}

/** Why a launch was refused, in words. */
function launchErrorText(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  if (message.includes('world_revision_authorship_untrusted')) {
    return 'This world was made in another Omnix. Review and adopt it first: in Worlds, choose Review & adopt on its card.';
  }
  const refusal = setupRefusal(error, 'The campaign could not be launched.');
  return [refusal.text, ...refusal.problems.map((problem) => problem.text)].join(' ');
}
