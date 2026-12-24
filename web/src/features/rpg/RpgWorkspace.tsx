// What the play screen's components build on loads before them; RpgWorkspace.css (below) after their own styles.
// The Omnix table theme holds the rules the app's stylesheets kept for RPG classes: first, as they were (6.3).
import './themes/omnix.css';
import { LORE_READS_KEY, RpgLoreLinksProvider } from './rpgLoreLinks';
import { RpgPicturesProvider } from './figures/pictures';
import './RpgWorkspaceBase.css';
// The genre table themes: their tokens, the bridge from the app's tokens, and the rules that wear them (6).
import './themes/bridge.css';
import './themes/fantasy.css';
import './themes/medieval.css';
import './themes/cyberpunk.css';
import './themes/space.css';
import './themes/modern.css';
import './themes/horror.css';
import './themes/table.css';

import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { ApiError, ApiTimeoutError, omnixApiClient } from '../../api/client';
import { rpgSessionClient, type RpgLoadoutActionRequest, type RpgNewGameRequest } from './api/rpgSessionClient';
import { rpgTalkClient } from './api/rpgTalkClient';
import type { OmnixModuleDefinition } from '../../app/modules';
import { WorkspacePanel } from '../../design/primitives';
import { RpgTableThemeNotice } from './RpgTableThemeNotice';
import { useRpgUnansweredTurn } from './useRpgUnansweredTurn';
import { useRpgPlayScreen } from './useRpgPlayScreen';
import { useRpgTableTheme } from './useRpgTableTheme';
import { FeatureSubmitFeedback, FeatureValidationMessage } from '../../shared/FeatureSubmitFeedback';
import { RpgActionComposer } from './RpgActionComposer';
import { RpgCampaignMenu } from './RpgCampaignMenu';
import { useRpgHermesAssist } from './useRpgHermesAssist';
import { useRpgResumeAfterAway } from './useRpgResumeAfterAway';
import { useRpgPromptInspector } from './useRpgPromptInspector';
import { RpgCombatSurface } from './RpgCombatSurface';
import { RpgCreateCampaignWizard } from './RpgCreateCampaignWizard';
import { RpgDeveloperTools } from './RpgDeveloperTools';
import { RpgLiveDataStatus } from './RpgLiveDataStatus';
import { buildRpgLiveDataCards } from './rpgLiveDataCards';
import { rpgLocalMap } from './rpgLocalMap';
import { RpgPlayerRail } from './RpgPlayerRail';
import { RpgPlayPanelContent } from './RpgPlayPanelContent';
import { RpgPlayPanels } from './RpgPlayPanels';
import { RpgColumnSeparator } from './RpgColumnSeparator';
import { useRpgAutoplay } from './useRpgAutoplay';
import { HERO_WIDTH, PANEL_WIDTH } from './useRpgColumnWidths';
import '../../design/motion.css';
import { RpgStoryScene } from './RpgStoryScene';
import { aimedOnTheGrid } from './rpgGridAiming';
import { RpgTacticalGrid } from './RpgTacticalGrid';
import { RpgWorkspaceHeader } from './RpgWorkspaceHeader';
import { RpgWorldRail } from './RpgWorldRail';
import { buildRpgFight } from './rpgCombatState';
import { createRpgWorkspaceState } from './rpgUiState';
import './RpgWorkspace.css';
import { RPG_TURN_QUEUE_TIMEOUT_MS, RPG_TURN_RECOVERY_WINDOW_MS, buildSubmittedTurnStoryMessages, isRpgTurnJobType, readStoredDeveloperTools, rpgTurnJobRequest, readStoredRpgSessionId, timestampMs, writeStoredDeveloperTools, writeStoredRpgSessionId } from './rpgWorkspaceSupport';
import { showRpgTurnCharacter, useRpgFailureInLog } from './rpgTurnUiStore';
import type { PendingRpgTurnSubmission, RpgFormValues } from './rpgWorkspaceSupport';
import type { RpgJob, RpgRollOfferPreview } from './rpgUiTypes';
import { isJobActive, jobKeys } from '../../api/jobs';
import { useJob } from '../../shared/useJob';
import { useRpgAddressee } from './useRpgAddressee';
import { speakTalk } from './rpgVoices';

const RPG_WORKSPACE_QUERY_KEYS = [
  ['feature', 'rpg', 'replay-inventory'],
  // The campaign itself, whose own read alone sends the world's look.
  ['feature', 'rpg', 'session'],
  // The loadout's skills, abilities and effects change with story turns too.
  ['feature', 'rpg', 'ability-tree-session'],
  // What the hero can make, learn and be taught changes with every turn (professions.md, 10.3).
  ['feature', 'rpg', 'trades'],
  // Who stands where on the local map, and whether a fight is on, change with story turns too.
  ['feature', 'rpg', 'tactical-grid'],
  ['feature', 'rpg', 'hermes-suggestions'],
  LORE_READS_KEY,
  // The conversations around the hero (ambient-talk.md, 5) change with every turn.
  ['feature', 'rpg', 'around-you'],
  ['feature', 'rpg', 'hermes-route-decision'],
  ['feature', 'rpg', 'hermes-turn-readout'],
  ['feature', 'rpg', 'hermes-execution-ledger'],
  ['feature', 'rpg', 'hermes-sequence-state'],
  jobKeys.all,
  ['platform', 'assets'],
  ['platform', 'reports'],
];

type RpgTurnMutate = (values: RpgFormValues, options?: { onError?: (error: unknown) => void }) => void;

/** Roll (dice.md, Q-124): the roll the game showed is played as its card. A roll shown for an earlier moment is
 * refused; the line is asked again, so the player rolls against the numbers as they now stand. */
function rollWith(turn: { mutate: RpgTurnMutate; isPending: boolean }, sessionId: string | null | undefined, waiting: boolean) {
  if (!sessionId || turn.isPending || waiting) return undefined;  // a turn on its way: Roll waits
  return (offer: RpgRollOfferPreview) => rollOffered(turn.mutate, sessionId, offer);
}

function rollOffered(mutate: RpgTurnMutate, sessionId: string, offer: RpgRollOfferPreview): void {
  mutate({ sessionId, command: offer.command, card: offer.card }, {
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409 && error.body.includes('stale_card') && offer.command) {
        mutate({ sessionId, command: offer.command });
      }
    },
  });
}

/** The story with the submitted turn's lines its log does not hold yet. */
function withSubmittedTurn<Line extends { interactionId?: string; text: string }>(story: Line[], submitted: Line[]): Line[] {
  const missing = submitted.filter((line) => !story.some((message) => (
    (line.interactionId && line.interactionId === message.interactionId) || line.text === message.text
  )));
  return missing.length ? [...story, ...missing].slice(-40) : story;
}

/** The job of a turn whose queue request never answered: the same line of the same campaign, made about then. */
function recoveredTurnJob(jobs: RpgJob[], pending: PendingRpgTurnSubmission | null): RpgJob | undefined {
  if (!pending) return undefined;
  const [recoveryStart, recoveryEnd] = [pending.submittedAt - 5_000, pending.submittedAt + RPG_TURN_RECOVERY_WINDOW_MS];
  return jobs
    .filter((job) => {
      const sessionId = typeof job.input_ref?.session_id === 'string' ? job.input_ref.session_id : '';
      const command = typeof job.input_payload?.command === 'string' ? job.input_payload.command.trim() : '';
      const createdAt = timestampMs(job.created_at);
      return isRpgTurnJobType(job.type)
        && sessionId === pending.sessionId
        && command === pending.command
        && (!createdAt || (createdAt >= recoveryStart && createdAt <= recoveryEnd));
    })
    .sort((left, right) => timestampMs(right.created_at) - timestampMs(left.created_at))[0];
}

export function RpgWorkspace({ module }: { module: OmnixModuleDefinition }) {
  const queryClient = useQueryClient();
  const [isPlayerRailCollapsed, setIsPlayerRailCollapsed] = useState(false);
  const [isLiveDataExpanded, setIsLiveDataExpanded] = useState(false);
  const {
    characterTab, gameMasterTab, journalTab, openPanel, choosePanel, closeSheet, focusPanelOnOpen, gridStyle, isNarrow,
    layout, loreReturn, openLore, widths, workstationRef,
  } = useRpgPlayScreen();
  const [campaignMenuHost, setCampaignMenuHost] = useState<HTMLElement | null>(null);
  // Hermes sequence tools and job ids are for developers; players see the story (RQ-7.1).
  const [developerTools, setDeveloperTools] = useState(readStoredDeveloperTools);
  const toggleDeveloperTools = () => {
    setDeveloperTools((value) => {
      writeStoredDeveloperTools(!value);
      return !value;
    });
  };
  const inventoryQuery = useQuery({
    queryKey: ['feature', 'rpg', 'replay-inventory'],
    queryFn: () => rpgSessionClient.listRpgSessionSummaries(),
  });
  const jobsQuery = useQuery({
    queryKey: jobKeys.all,
    queryFn: () => omnixApiClient.listJobs(),
    refetchInterval: 3000,
  });
  const assetsQuery = useQuery({
    queryKey: ['platform', 'assets'],
    queryFn: () => omnixApiClient.listAssets(),
  });
  const reportsQuery = useQuery({
    queryKey: ['platform', 'reports'],
    queryFn: () => omnixApiClient.listReports(),
  });
  const trustedUnindexedSessionIdsRef = useRef<Set<string>>(new Set());
  const {
    register, handleSubmit, reset, setFocus, setValue, getValues, watch,
    formState: { errors },
  } = useForm<RpgFormValues>({
    defaultValues: { sessionId: readStoredRpgSessionId(), command: '' },
  });
  const selectedSessionId = watch('sessionId');
  const summaryState = createRpgWorkspaceState({
    inventory: inventoryQuery.data,
    jobs: jobsQuery.data,
    assets: assetsQuery.data,
    reports: reportsQuery.data,
    selectedSessionId,
  });
  const requestedSessionId = selectedSessionId?.trim() ?? '';
  const selectedSessionIsIndexed = Boolean(
    requestedSessionId && summaryState.sessionSummaries.some((session) => session.source === 'live' && session.id === requestedSessionId),
  );
  const fallbackLiveSessionId = summaryState.sessionSummaries.find((session) => session.source === 'live')?.id ?? null;
  const selectedSummarySessionId = requestedSessionId || fallbackLiveSessionId;
  useEffect(() => {
    if (!requestedSessionId && fallbackLiveSessionId) {
      setValue('sessionId', fallbackLiveSessionId, { shouldValidate: true });
    }
  }, [fallbackLiveSessionId, requestedSessionId, setValue]);
  const selectedSessionQuery = useQuery({
    queryKey: ['feature', 'rpg', 'session', selectedSummarySessionId],
    queryFn: () => rpgSessionClient.getRpgSession(selectedSummarySessionId ?? ''),
    enabled: Boolean(selectedSummarySessionId),
  });
  useEffect(() => {
    if (!requestedSessionId || !inventoryQuery.data || selectedSessionIsIndexed || !selectedSessionQuery.isError) {
      return;
    }
    if (trustedUnindexedSessionIdsRef.current.has(requestedSessionId)) {
      return;
    }

    setValue('sessionId', fallbackLiveSessionId ?? '', { shouldValidate: true });
  }, [
    fallbackLiveSessionId,
    inventoryQuery.data,
    requestedSessionId,
    selectedSessionIsIndexed,
    selectedSessionQuery.isError,
    setValue,
  ]);
  const {
    heroSummary,
    heroStats,
    survival,
    here,
    partyMembers,
    activeQuests,
    storyCards,
    brokerCards,
    undertakingCards, lifeStoryCards, following,
    quickActions,
    storyMessages,
    recentEvents,
    journalEntries,
    narrativeLogEntries,
    journalDetail,
    worldChanges,
    bestiary,
    inventoryItems,
    hotbarAbilities,
    worldStateRows, politics, family, placeState, settlementWorks,
    npcRelationships,
    sessionSummaries,
    selectedSessionSummary,
    checkpointSummary,
    rpgJobs,
    rpgAssets,
    rpgReports,
    jobCards,
  } = createRpgWorkspaceState({
    inventory: inventoryQuery.data,
    jobs: jobsQuery.data,
    assets: assetsQuery.data,
    reports: reportsQuery.data,
    selectedSessionId,
    selectedSession: selectedSessionQuery.data?.session,
  });
  const fight = buildRpgFight(selectedSessionQuery.data?.session, heroSummary.name);
  const selectedLiveSessionId = selectedSessionSummary.source === 'live' ? selectedSessionSummary.id : null;
  const tableTheme = useRpgTableTheme(Boolean(selectedLiveSessionId), selectedSessionQuery.data?.table);
  const showsPrompts = useRpgPromptInspector(Boolean(selectedLiveSessionId));
  const talk = useRpgAddressee(here, selectedLiveSessionId ?? '', () => setFocus('command'), storyMessages.at(-1)?.interactionId);
  const selectedLiveSessionIsIndexed = Boolean(
    selectedLiveSessionId && sessionSummaries.some((session) => session.source === 'live' && session.id === selectedLiveSessionId),
  );
  useEffect(() => {
    if (selectedLiveSessionId && selectedLiveSessionIsIndexed) {
      writeStoredRpgSessionId(selectedLiveSessionId);
      return;
    }

    if (inventoryQuery.data && !fallbackLiveSessionId) {
      writeStoredRpgSessionId(null);
    }
  }, [fallbackLiveSessionId, inventoryQuery.data, selectedLiveSessionId, selectedLiveSessionIsIndexed]);
  const refreshedTurnJobRef = useRef<string | null>(null);
  const pendingTurnSubmissionRef = useRef<PendingRpgTurnSubmission | null>(null);
  const latestCompletedTurnJob = rpgJobs
    .filter((job) => {
      const sessionId = typeof job.input_ref?.session_id === 'string' ? job.input_ref.session_id : null;
      return isRpgTurnJobType(job.type) && job.status === 'completed' && sessionId === selectedLiveSessionId;
    })
    .sort((left, right) => right.updated_at.localeCompare(left.updated_at))[0];
  const latestCompletedTurnJobId = latestCompletedTurnJob?.id;
  const refetchSelectedSession = selectedSessionQuery.refetch;
  const refetchInventory = inventoryQuery.refetch;
  useEffect(() => {
    if (!latestCompletedTurnJobId || refreshedTurnJobRef.current === latestCompletedTurnJobId) return;
    refreshedTurnJobRef.current = latestCompletedTurnJobId;
    void Promise.all([
      refetchSelectedSession(),
      refetchInventory(),
      queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'hermes-suggestions', selectedLiveSessionId] }),
      queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'hermes-route-decision', 'rpg'] }),
      queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'hermes-turn-readout', selectedLiveSessionId] }),
    ]);
  }, [latestCompletedTurnJobId, queryClient, refetchInventory, refetchSelectedSession, selectedLiveSessionId]);
  const activeAutoplayJob = rpgJobs.find((job) => job.type === 'rpg.autoplay' && isJobActive(job.status));
  const liveDataStatusCards = buildRpgLiveDataCards({
    inventory: inventoryQuery, sessionCount: inventoryQuery.data?.sessions?.length ?? 0,
    jobs: jobsQuery, jobCount: rpgJobs.length,
    assets: assetsQuery, assetCount: rpgAssets.length,
    reports: reportsQuery, reportCount: rpgReports.length,
  });
  const invalidateRpgWorkspaceQueries = async () => {
    await Promise.all(RPG_WORKSPACE_QUERY_KEYS.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
  };
  const {
    activeHermesSequenceJob,
    hermesSequenceJobMutation,
    responseOptions,
  } = useRpgHermesAssist({
    selectedLiveSessionId, selectedSessionSummary, quickActions, latestCompletedTurnJobId, rpgJobs,
    sceneSuggestions: selectedSessionQuery.data?.suggestions,
    onJobChanged: invalidateRpgWorkspaceQueries,
  });
  // After a turn run outside the composer's job (an undo, a return to a save point, coming back after time away).
  const refreshAfterTurn = () => {
    if (createJobMutation.isError) createJobMutation.reset(); // an earlier turn's failure is no longer the news
    void invalidateRpgWorkspaceQueries();
  };
  useRpgResumeAfterAway(
    selectedLiveSessionId ?? '',
    sessionSummaries.find((session) => session.id === selectedLiveSessionId)?.lastPlayedMs,
    refreshAfterTurn,
  );
  const createJobMutation = useMutation({
    mutationFn: (values: RpgFormValues) => {
      const sessionId = values.sessionId || selectedLiveSessionId;
      return rpgSessionClient.submitTurnJob(rpgTurnJobRequest(sessionId, values), {
        timeoutMs: RPG_TURN_QUEUE_TIMEOUT_MS,
        timeoutMessage: 'The RPG turn queue request is taking longer than expected. The workspace will keep checking the RPG job queue for this turn.',
      });
    },
    onMutate: (values) => {
      pendingTurnSubmissionRef.current = {
        command: values.command.trim(),
        sessionId: values.sessionId || selectedLiveSessionId || '',
        submittedAt: Date.now(),
      };
    },
    onSuccess: (_job, values) => {
      const sessionId = values.sessionId || selectedLiveSessionId || '';
      if (sessionId) writeStoredRpgSessionId(sessionId);
      reset({ sessionId, command: '' });
      refreshAfterTurn(); // the hero, the place and the pack as the turn left them
    },
    onError: refreshAfterTurn, // the turn may have been taken with its answer lost
  });
  useRpgUnansweredTurn(selectedLiveSessionId ?? '', storyMessages, refetchSelectedSession, (words) => {
    refreshAfterTurn();
    if (getValues('command').trim() === words) setValue('command', ''); // taken: not to be sent again
  });
  const activeSubmittedTurnJobId = createJobMutation.data?.id ?? null;
  // Polled until the turn's job settles; a finished turn is not fetched again.
  const submittedTurnJobQuery = useJob(activeSubmittedTurnJobId, { intervalMs: 1500 });
  const submittedTurnJobFromQuery = submittedTurnJobQuery.data;
  useEffect(() => {
    if (
      !submittedTurnJobFromQuery || !isRpgTurnJobType(submittedTurnJobFromQuery.type)
      || submittedTurnJobFromQuery.status !== 'completed'
      || refreshedTurnJobRef.current === submittedTurnJobFromQuery.id
    ) {
      return;
    }
    refreshedTurnJobRef.current = submittedTurnJobFromQuery.id;
    void Promise.all([
      refetchSelectedSession(),
      refetchInventory(),
      jobsQuery.refetch(),
      queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'hermes-suggestions', selectedLiveSessionId] }),
      queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'hermes-route-decision', 'rpg'] }),
      queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'hermes-turn-readout', selectedLiveSessionId] }),
    ]);
  }, [jobsQuery, queryClient, refetchInventory, refetchSelectedSession, selectedLiveSessionId, submittedTurnJobFromQuery]);
  const loadoutActionMutation = useMutation({
    mutationFn: ({ sessionId, request }: { sessionId: string; request: RpgLoadoutActionRequest }) => rpgSessionClient.applyRpgLoadoutAction(sessionId, request),
    onSuccess: (done, { sessionId }) => { showRpgTurnCharacter(sessionId, done.your_character ?? null); refreshAfterTurn(); }, // a turn
  });
  const createCampaignMutation = useMutation({
    mutationFn: (request: RpgNewGameRequest) => rpgSessionClient.createRpgNewGame(request),
    onSuccess: (result) => {
      if (result.ok && result.session_id) {
        trustedUnindexedSessionIdsRef.current.add(result.session_id);
        if (result.session) {
          queryClient.setQueryData(['feature', 'rpg', 'session', result.session_id], result);
        }
        writeStoredRpgSessionId(result.session_id);
        setValue('sessionId', result.session_id, { shouldDirty: true, shouldValidate: true });
      }
      void invalidateRpgWorkspaceQueries();
    },
  });
  const autoplay = useRpgAutoplay({ activeJob: activeAutoplayJob, onChanged: invalidateRpgWorkspaceQueries, sessionId: selectedLiveSessionId });
  const recoveredSubmittedTurnJob = recoveredTurnJob(rpgJobs, pendingTurnSubmissionRef.current);
  const queuedTurnJob = createJobMutation.data;
  const submittedTurnJob = queuedTurnJob
    ? submittedTurnJobFromQuery ?? rpgJobs.find((job) => job.id === queuedTurnJob.id) ?? queuedTurnJob
    : recoveredSubmittedTurnJob;
  const submittedTurnFailed = submittedTurnJob
    ? ['failed', 'canceled', 'stale'].includes(submittedTurnJob.status)
    : false;
  const submittedTurnFailureMessage = submittedTurnFailed
    ? `RPG turn ${submittedTurnJob?.status}: ${submittedTurnJob?.error?.message ?? 'The turn did not produce a response.'}`
    : '';
  const recoveredAfterQueueTimeout = Boolean(!createJobMutation.data && createJobMutation.isError && recoveredSubmittedTurnJob);
  const isReconcilingTimedOutTurn = Boolean(createJobMutation.error instanceof ApiTimeoutError && !submittedTurnJob);
  const failureInLog = useRpgFailureInLog(selectedSessionId);
  const submitStatus = createJobMutation.isPending
    ? 'queueing'
    : submittedTurnFailed
      ? 'error'
      : submittedTurnJob
        ? submittedTurnJob.status
        : isReconcilingTimedOutTurn
          ? 'reconciling'
        : createJobMutation.isError
          ? 'error'
          : createJobMutation.data?.status ?? 'ready';
  const isRefreshingRpgQueries = inventoryQuery.isFetching || jobsQuery.isFetching || assetsQuery.isFetching || reportsQuery.isFetching;
  // A command chosen from a panel or the rail waits in the composer for the player to send.
  const selectCommand = (command: string) => {
    setValue('command', command, { shouldDirty: true, shouldValidate: true });
    closeSheet();
    if (!isNarrow) requestAnimationFrame(() => setFocus('command'));
  };
  const applyLoadoutAction = (request: RpgLoadoutActionRequest) => {
    if (!selectedLiveSessionId) {
      selectCommand('Select or create a live RPG session before using inventory or abilities.');
      return;
    }
    loadoutActionMutation.mutate({ sessionId: selectedLiveSessionId, request });
  };
  const visibleStoryMessages = withSubmittedTurn(storyMessages, buildSubmittedTurnStoryMessages(
    submittedTurnJob, heroSummary.name, heroSummary.avatar, selectedLiveSessionId,
  ));
  const pickPerson = (id: string) => { closeSheet(); talk.pick(id); }; // their line is typed in the story
  const localMap = rpgLocalMap(selectedSessionQuery.data?.session, selectedSessionSummary.id);
  const worldRail = (
    <RpgWorldRail
      developerTools={developerTools}
      autoplayRunning={Boolean(activeAutoplayJob)}
      autoplayStatusLabel={autoplay.statusLabel}
      className="rpg-rail-expanded"
      checkpointSummary={checkpointSummary}
      here={here}
      isAutoplayPending={autoplay.isPending}
      isRefreshingJobs={isRefreshingRpgQueries}
      jobCards={jobCards}
      onRefreshJobs={() => void invalidateRpgWorkspaceQueries()}
      onPickPerson={pickPerson}
      onCardAction={selectedLiveSessionId && !createJobMutation.isPending
        ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card })
        : undefined}
      onSelectCommand={selectCommand}
      onToggleAutoplay={autoplay.toggle}
      rpgAssets={rpgAssets}
      rpgJobCount={rpgJobs.length}
      selectedSessionSummary={selectedSessionSummary}
      worldStateRows={worldStateRows}
    />
  );
  const loadoutProps = {
    hotbarAbilities,
    inventoryItems,
    isApplyingLoadoutAction: loadoutActionMutation.isPending,
    onApplyLoadoutAction: applyLoadoutAction,
    onSelectCommand: selectCommand,
    partyMembers,
    onCardAction: selectedLiveSessionId && !createJobMutation.isPending
      ? (command: string, card: Record<string, unknown>) => {
        closeSheet();
        createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card });
      }
      : undefined,
    // A typed turn from the pack (selling): the story is where its outcome shows.
    onSubmitCommand: (command: string) => {
      closeSheet();
      createJobMutation.mutate({ sessionId: selectedSessionId, command });
    },
    selectedSessionId: selectedLiveSessionId,
  };

  return (
    <RpgLoreLinksProvider onOpen={openLore} sessionId={selectedLiveSessionId ?? ''}><RpgPicturesProvider sessionId={selectedLiveSessionId ?? ''}>
    <WorkspacePanel labelledBy="module-title" className="rpg-workstation" panelRef={workstationRef} style={tableTheme.style}
      data={{ 'data-layout': layout, ...tableTheme.attributes }}>
      <h2 id="module-title" className="workspace-module-heading">{module.label}</h2>
      <header className="rpg-unified-header" aria-label="Campaign menu header">
        <div className="rpg-campaign-menu-host" ref={setCampaignMenuHost} />
        <RpgWorkspaceHeader
          isLiveDataExpanded={isLiveDataExpanded}
          isPlayerRailCollapsed={isPlayerRailCollapsed}
          module={module}
          developerTools={developerTools}
          onOpenGameMaster={selectedLiveSessionId ? () => choosePanel('game-master') : undefined}
          onOpenPrompts={showsPrompts ? () => choosePanel('prompts') : undefined}
          onOpenSettings={selectedLiveSessionId ? () => choosePanel('settings') : undefined}
          onOpenTableTheme={selectedLiveSessionId ? () => choosePanel('settings') : undefined}
          onOpenVoices={() => choosePanel('voices')}
          onToggleDeveloperTools={toggleDeveloperTools}
          onToggleLiveData={() => setIsLiveDataExpanded((value) => !value)}
          onTogglePlayerRail={() => setIsPlayerRailCollapsed((value) => !value)}
          selectedSessionSummary={selectedSessionSummary}
          submitStatus={submitStatus}
        />
      </header>

      <RpgTableThemeNotice label={tableTheme.theme.label} when={tableTheme.notice} />

      <RpgLiveDataStatus
        cards={liveDataStatusCards}
        expanded={isLiveDataExpanded}
        hideWhenCollapsed
        onExpandedChange={setIsLiveDataExpanded}
        showToggle={false}
      />

      <div className="rpg-dashboard-grid" data-hero={isPlayerRailCollapsed ? 'hidden' : 'shown'} data-panel={openPanel ? 'open' : 'folded'}
        style={gridStyle}>
        {isPlayerRailCollapsed ? null : (
          <RpgPlayerRail
            activeQuests={activeQuests}
            className="rpg-rail-expanded"
            heroStats={heroStats}
            heroSummary={heroSummary}
            onOpenLevelChoice={() => choosePanel('character', { character: 'abilities' })}
            onOpenQuests={() => choosePanel('journal', { journal: 'quests' })}
            onApplyLoadoutAction={selectedLiveSessionId ? applyLoadoutAction : undefined}
            onCardAction={selectedLiveSessionId && !createJobMutation.isPending
              ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card })
              : undefined}
            onSelectCommand={selectCommand}
            partyMembers={partyMembers}
            sessionId={selectedLiveSessionId ?? undefined}
            scene={{
              place: selectedSessionSummary.location, moment: visibleStoryMessages.at(-1)?.interactionId ?? '',
              joining: Boolean(talk.chatter),
              busy: Boolean(fight) || createJobMutation.isPending || isReconcilingTimedOutTurn || loadoutActionMutation.isPending
                || Boolean(submittedTurnJob && isJobActive(submittedTurnJob.status)),
            }}
            onJoinTalk={(thread, addressee) => talk.join?.(addressee, thread.id)}
            onJoinChatter={talk.joinChatter}
            onPlayTalk={(thread) => void speakTalk(selectedLiveSessionId ?? '', thread)}
            onListenTalk={async (target) => {
              if (!selectedLiveSessionId || createJobMutation.isPending) return 'Wait for the turn to end.';
              const refused = await rpgTalkClient.listen(selectedLiveSessionId, target)
                .catch(() => 'You could not listen just now.');
              refreshAfterTurn();
              return refused;
            }}
            survival={survival}
          />
        )}
        {!isNarrow && !isPlayerRailCollapsed ? (
          <RpgColumnSeparator
            className="rpg-separator-hero" controls="rpg-hero-column"
            grows="right" label="Resize the hero column" max={HERO_WIDTH.max} min={HERO_WIDTH.min} value={widths.hero}
            onChange={widths.setHero} onReset={() => widths.setHero(null)}
          />
        ) : null}

        {/* A section, not <main>: the app shell's canvas is the page's main region (RQ-7.6, axe). */}
        <section className="rpg-center-stage" aria-label="Story scene and actions" id="rpg-story-column">
          <RpgStoryScene
            developerTools={developerTools}
            heroSummary={heroSummary}
            onRoll={rollWith(createJobMutation, selectedLiveSessionId, isReconcilingTimedOutTurn)}
            placeState={placeState}
            settlementWorks={settlementWorks}
            recentEvents={recentEvents}
            selectedSessionSummary={selectedSessionSummary}
            stage={fight ? (
              <>
                <RpgCombatSurface fight={fight} />
                {localMap.mapInstanceId ? (
                  <RpgTacticalGrid heroName={localMap.heroName} mapInstanceId={localMap.mapInstanceId} playerActorId={localMap.playerActorId} sessionId={selectedLiveSessionId ?? ''}
                    onCommand={selectedLiveSessionId && !createJobMutation.isPending && !isReconcilingTimedOutTurn
                      ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card }) : undefined} />
                ) : null}
              </>
            ) : null}
            storyLoaded={!selectedSessionQuery.isPending}
            storyMessages={visibleStoryMessages}
            timeLabel={worldStateRows.find((row) => row.label === 'Day / Time')?.value}
          >
            <RpgCampaignMenu
              campaignMenuHost={campaignMenuHost}
              isPending={createJobMutation.isPending || isReconcilingTimedOutTurn}
              liveSessionId={selectedLiveSessionId ?? ''}
              onTurnApplied={refreshAfterTurn}
              renderNewCampaign={(closeLauncher) => (
                <RpgCreateCampaignWizard
                  onCreateCampaign={(request) => createCampaignMutation.mutateAsync(request)}
                  onEnterWorld={closeLauncher}
                />
              )}
              selectedSessionId={selectedSessionId}
              sessionRegistration={register('sessionId')}
              sessionSummaries={sessionSummaries}
            />
            <RpgActionComposer
              commandRegistration={register('command', { required: true })}
              hasCommandError={Boolean(errors.command)}
              isPending={createJobMutation.isPending || isReconcilingTimedOutTurn}
              liveSessionId={selectedLiveSessionId ?? ''}
              onAskGameMaster={() => choosePanel('game-master', { gameMaster: 'ask' })}
              onQuickAction={(action) => {
                if (aimedOnTheGrid(action.card)) return;  // it wants a place: the grid in the story asks for it
                if (!action.card || !selectedLiveSessionId) selectCommand(action.command);
                else createJobMutation.mutate({ sessionId: selectedLiveSessionId, command: action.command, card: action.card });
              }}
              onSubmit={handleSubmit((values) => {
                createJobMutation.mutate({ ...values, addressee: talk.addressee, joining: talk.joining, chatter: talk.chatter }, {
                  onError: (error) => {  // the conversation ended, or the hero moved: the strip shows it as it stands
                    if (error instanceof ApiError && error.status === 409 && error.body.includes('rpg_talk_not_joinable')) {
                      void queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'around-you'] });
                    }
                  },
                });
                talk.spendJoining?.();  // the line that joins is sent once; then it is ordinary talk
              })}
              onTurnApplied={refreshAfterTurn}
              quickActions={responseOptions}
              talk={talk}
              selectedSessionId={selectedSessionId}
              sessionRegistration={register('sessionId')}
            />
            <FeatureValidationMessage show={Boolean(errors.command)} message="Type what you want to do first." />
            <FeatureValidationMessage show={submittedTurnFailed} message={submittedTurnFailureMessage} />
            <FeatureSubmitFeedback
              error={recoveredAfterQueueTimeout || isReconcilingTimedOutTurn ? null : createJobMutation.error}
              errorPrefix="Your turn"
              isError={createJobMutation.isError && !recoveredAfterQueueTimeout && !isReconcilingTimedOutTurn && !failureInLog}
              isPending={isReconcilingTimedOutTurn}
              jobId={submittedTurnFailed || !developerTools ? undefined : submittedTurnJob?.id}
              pendingMessage="Still checking on your turn…" successPrefix="Turn job"
            />
          </RpgStoryScene>

          {developerTools ? (
            <RpgDeveloperTools
              activeJob={activeHermesSequenceJob}
              executionResult={null}
              isPending={hermesSequenceJobMutation.isPending}
              onJobAction={(action) => hermesSequenceJobMutation.mutate(action)}
            />
          ) : null}
        </section>

        {!isNarrow && openPanel ? (
          <RpgColumnSeparator
            className="rpg-separator-panel" controls="rpg-play-panel"
            grows="left" label="Resize the panel" max={PANEL_WIDTH.max} min={PANEL_WIDTH.min} value={widths.panel}
            onChange={widths.setPanel} onReset={() => widths.setPanel(null)}
          />
        ) : null}

      <RpgPlayPanels
        focusOnOpen={focusPanelOnOpen}
        icons={tableTheme.theme.kit?.icons}
        layout={layout}
        open={openPanel}
        onChange={(panel) => choosePanel(panel)}
      >
        <RpgPlayPanelContent
          characterTab={characterTab} gameMasterTab={gameMasterTab} heroSummary={heroSummary}
          journal={{
            bestiary, journalDetail, journalEntries, logEntries: narrativeLogEntries, quests: activeQuests, recentEvents,
            worldChanges,
            stories: storyCards, onStoryChanged: refreshAfterTurn, brokers: brokerCards, undertakings: undertakingCards,
            lifeStories: lifeStoryCards,
            sessionId: selectedLiveSessionId || undefined,
            // A log action is a turn like any other: the card names the quest and what to do with it.
            onQuestAction: selectedLiveSessionId && !createJobMutation.isPending
              ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card })
              : undefined,
          }}
          journalTab={journalTab}
          loadout={loadoutProps}
          loadoutFeedback={{ error: loadoutActionMutation.error, isError: loadoutActionMutation.isError, isPending: loadoutActionMutation.isPending }}
          onCardAction={selectedLiveSessionId && !createJobMutation.isPending
            ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card })
            : undefined}
          onSelectCommand={selectCommand}
          onTurnApplied={refreshAfterTurn}
          panel={openPanel} tableThemeFollows={tableTheme.worldTheme}
          survival={survival}
          world={{ family, loreReturn, npcRelationships, partyMembers, politics, talk: { ...talk, pick: pickPerson }, worldStateRows,
            follow: { following, sessionId: selectedLiveSessionId || undefined, onChanged: refreshAfterTurn } }}
          worldHere={worldRail}
        />
      </RpgPlayPanels>
      </div>
    </WorkspacePanel>
    </RpgPicturesProvider></RpgLoreLinksProvider>
  );
}
