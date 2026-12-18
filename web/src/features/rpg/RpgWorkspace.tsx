// What the play screen's components build on loads before them; RpgWorkspace.css (below) after their own styles.
import { RpgLoreLinksProvider } from './rpgLoreLinks';
import { RpgPicturesProvider } from './figures/pictures';
import './RpgWorkspaceBase.css';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { ApiError, ApiTimeoutError, omnixApiClient } from '../../api/client';
import { rpgSessionClient, type RpgLoadoutActionRequest, type RpgNewGameRequest } from './api/rpgSessionClient';
import type { OmnixModuleDefinition } from '../../app/modules';
import { WorkspacePanel } from '../../design/primitives';
import { FeatureSubmitFeedback, FeatureValidationMessage } from '../../shared/FeatureSubmitFeedback';
import { RpgActionComposer } from './RpgActionComposer';
import { RpgCampaignMenu } from './RpgCampaignMenu';
import { useRpgHermesAssist } from './useRpgHermesAssist';
import { useRpgResumeAfterAway } from './useRpgResumeAfterAway';
import { useRpgPlayPanel } from './useRpgPlayPanel';
import { RpgCombatSurface } from './RpgCombatSurface';
import { RpgCreateCampaignWizard } from './RpgCreateCampaignWizard';
import { RpgDeveloperTools } from './RpgDeveloperTools';
import { RpgLiveDataStatus } from './RpgLiveDataStatus';
import { buildRpgLiveDataCards } from './rpgLiveDataCards';
import { rpgLocalMap } from './rpgLocalMap';
import { RpgPlayerRail } from './RpgPlayerRail';
import { RpgPlayPanelContent } from './RpgPlayPanelContent';
import { RpgPlayPanels, type RpgPlayPanelId } from './RpgPlayPanels';
import { RpgColumnSeparator } from './RpgColumnSeparator';
import { useRpgLayout } from './useRpgLayout';
import { HERO_WIDTH, PANEL_WIDTH, useRpgColumnWidths } from './useRpgColumnWidths';
import { useMotionScope } from '../../design/motion/useMotionScope';
import '../../design/motion.css';
import { RpgStoryScene } from './RpgStoryScene';
import { RpgTacticalGrid } from './RpgTacticalGrid';
import { RpgWorkspaceHeader } from './RpgWorkspaceHeader';
import { RpgWorldRail } from './RpgWorldRail';
import { buildRpgFight } from './rpgCombatState';
import { createRpgWorkspaceState } from './rpgUiState';
import './RpgWorkspace.css';
import { RPG_TURN_QUEUE_TIMEOUT_MS, RPG_TURN_RECOVERY_WINDOW_MS, buildSubmittedTurnStoryMessages, isRpgTurnJobType, readStoredDeveloperTools, rpgTurnJobRequest, readStoredRpgSessionId, timestampMs, writeStoredDeveloperTools, writeStoredRpgSessionId } from './rpgWorkspaceSupport';
import type { PendingRpgTurnSubmission, RpgFormValues } from './rpgWorkspaceSupport';
import type { RpgRollOfferPreview } from './rpgUiTypes';
import { isJobActive, jobKeys } from '../../api/jobs';
import { useJob } from '../../shared/useJob';
import { useRpgAddressee } from './useRpgAddressee';
import { speakTalk } from './rpgVoices';

const RPG_WORKSPACE_QUERY_KEYS = [
  ['feature', 'rpg', 'replay-inventory'],
  // The loadout's skills, abilities and effects change with story turns too.
  ['feature', 'rpg', 'ability-tree-session'],
  // Who stands where on the local map, and whether a fight is on, change with story turns too.
  ['feature', 'rpg', 'tactical-grid'],
  ['feature', 'rpg', 'hermes-suggestions'],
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

export function RpgWorkspace({ module }: { module: OmnixModuleDefinition }) {
  const queryClient = useQueryClient();
  const [isPlayerRailCollapsed, setIsPlayerRailCollapsed] = useState(false);
  const [isLiveDataExpanded, setIsLiveDataExpanded] = useState(false);
  const { characterTab, gameMasterTab, journalTab, openPanel, openPanelAt, setOpenPanel } = useRpgPlayPanel();
  // The play screen's own width chooses the layout (play-screen-look.md, 5.1): docked beside the story, or a sheet.
  const workstationRef = useRef<HTMLElement | null>(null);
  const layout = useRpgLayout(workstationRef);
  const isNarrow = layout === 'sheet';
  useMotionScope(workstationRef);
  const widths = useRpgColumnWidths();
  // Docked, the panel column starts on the World view, as the right column did; folding it gives the story the room.
  const [panelFolded, setPanelFolded] = useState(false);
  const [panelOpenedQuietly, setPanelOpenedQuietly] = useState(false);
  useEffect(() => {
    if (layout !== 'docked' || openPanel || panelFolded) return;
    setPanelOpenedQuietly(true);
    openPanelAt('world');
  }, [layout, openPanel, panelFolded]); // eslint-disable-line react-hooks/exhaustive-deps
  const choosePanel = (panel: RpgPlayPanelId | null, tabs?: Parameters<typeof openPanelAt>[1]) => {
    setPanelOpenedQuietly(false);
    setPanelFolded(panel === null);
    openPanelAt(panel, tabs);
  };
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
    register,
    handleSubmit,
    reset,
    setFocus,
    setValue,
    watch,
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
    worldStateRows, politics, family,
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
  const talk = useRpgAddressee(here, selectedLiveSessionId ?? '', () => setFocus('command'));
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
    onJobChanged: invalidateRpgWorkspaceQueries,
  });
  // After a turn run outside the composer's job (an undo, a return to a save point, coming back after time away).
  const refreshAfterTurn = () => {
    void queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'session', selectedLiveSessionId] });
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
      if (sessionId) {
        writeStoredRpgSessionId(sessionId);
      }
      reset({ sessionId, command: '' });
      refreshAfterTurn(); // the hero, the place and the pack as the turn left them
    },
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
    onSuccess: refreshAfterTurn, // a pack action is a turn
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
  const autoplayMutation = useMutation({
    mutationFn: () => {
      if (activeAutoplayJob) {
        return omnixApiClient.cancelJob(activeAutoplayJob.id, 'Stopped from the RPG workspace autoplay control.');
      }

      return omnixApiClient.createJob({
        module: 'rpg',
        type: 'rpg.autoplay',
        resource_class: 'gpu:llm',
        priority: 0,
        input_ref: selectedLiveSessionId ? { session_id: selectedLiveSessionId } : null,
        input_payload: {
          determinism_policy: 'replay_preserving',
          source: 'rpg-workspace',
          turn_budget: 10,
        },
        stages: [
          { id: 'load-session', label: 'Load RPG session', resource_class: 'cpu', status: 'queued' },
          { id: 'plan-turns', label: 'Plan deterministic turns', resource_class: 'gpu:llm', status: 'queued' },
          { id: 'run-turns', label: 'Run autoplay turns', resource_class: 'cpu', status: 'queued' },
          { id: 'write-report', label: 'Write autoplay report', resource_class: 'cpu', status: 'queued' },
        ],
      });
    },
    onSuccess: async () => {
      await invalidateRpgWorkspaceQueries();
    },
  });
  const recoveredSubmittedTurnJob = (() => {
    const pending = pendingTurnSubmissionRef.current;
    if (!pending) return undefined;
    const recoveryStart = pending.submittedAt - 5_000;
    const recoveryEnd = pending.submittedAt + RPG_TURN_RECOVERY_WINDOW_MS;
    return rpgJobs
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
  })();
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
  const autoplayStatusLabel = autoplayMutation.isPending
    ? 'Updating autoplay…'
    : autoplayMutation.isError
      ? 'Autoplay control failed.'
      : activeAutoplayJob
        ? `${activeAutoplayJob.status} • ${activeAutoplayJob.id}`
        : 'Off';
  const isRefreshingRpgQueries = inventoryQuery.isFetching || jobsQuery.isFetching || assetsQuery.isFetching || reportsQuery.isFetching;
  // A command chosen from a panel or the rail waits in the composer for the player to send.
  const selectCommand = (command: string) => {
    setValue('command', command, { shouldDirty: true, shouldValidate: true });
    if (isNarrow) setOpenPanel(null);  // a sheet over the story steps aside; a docked panel stays beside it
    if (!isNarrow) requestAnimationFrame(() => setFocus('command'));
  };
  const applyLoadoutAction = (request: RpgLoadoutActionRequest) => {
    if (!selectedLiveSessionId) {
      selectCommand('Select or create a live RPG session before using inventory or abilities.');
      return;
    }
    loadoutActionMutation.mutate({ sessionId: selectedLiveSessionId, request });
  };
  const submittedTurnStoryMessages = buildSubmittedTurnStoryMessages(
    submittedTurnJob,
    heroSummary.name,
    heroSummary.avatar,
    selectedLiveSessionId,
  );
  const missingSubmittedTurnMessages = submittedTurnStoryMessages.filter(
    (submitted) => !storyMessages.some((message) => (
      (submitted.interactionId && submitted.interactionId === message.interactionId)
      || submitted.text === message.text
    )),
  );
  const visibleStoryMessages = missingSubmittedTurnMessages.length
    ? [...storyMessages, ...missingSubmittedTurnMessages].slice(-40)
    : storyMessages;
  const localMap = rpgLocalMap(selectedSessionQuery.data?.session, selectedSessionSummary.id);
  const worldRail = (
    <RpgWorldRail
      developerTools={developerTools}
      autoplayRunning={Boolean(activeAutoplayJob)}
      autoplayStatusLabel={autoplayStatusLabel}
      className="rpg-rail-expanded"
      checkpointSummary={checkpointSummary}
      here={here}
      isAutoplayPending={autoplayMutation.isPending}
      isRefreshingJobs={isRefreshingRpgQueries}
      jobCards={jobCards}
      onRefreshJobs={() => void invalidateRpgWorkspaceQueries()}
      onPickPerson={talk.pick}
      onCardAction={selectedLiveSessionId && !createJobMutation.isPending
        ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card })
        : undefined}
      onSelectCommand={selectCommand}
      onToggleAutoplay={() => autoplayMutation.mutate()}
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
    // A typed turn from the pack (selling): the story is where its outcome shows.
    onSubmitCommand: (command: string) => {
      if (isNarrow) setOpenPanel(null);
      createJobMutation.mutate({ sessionId: selectedSessionId, command });
    },
    selectedSessionId: selectedLiveSessionId,
  };

  return (
    <RpgLoreLinksProvider sessionId={selectedLiveSessionId ?? ''}><RpgPicturesProvider sessionId={selectedLiveSessionId ?? ''}>
    <WorkspacePanel labelledBy="module-title" className="rpg-workstation" panelRef={workstationRef} data={{ 'data-layout': layout }}>
      <h2 id="module-title" className="workspace-module-heading">{module.label}</h2>
      <header className="rpg-unified-header" aria-label="Campaign menu header">
        <div className="rpg-campaign-menu-host" ref={setCampaignMenuHost} />
        <RpgWorkspaceHeader
          isLiveDataExpanded={isLiveDataExpanded}
          isPlayerRailCollapsed={isPlayerRailCollapsed}
          module={module}
          developerTools={developerTools}
          onOpenGameMaster={selectedLiveSessionId ? () => choosePanel('game-master') : undefined}
          onOpenSettings={selectedLiveSessionId ? () => choosePanel('settings') : undefined}
          onOpenVoices={() => choosePanel('voices')}
          onToggleDeveloperTools={toggleDeveloperTools}
          onToggleLiveData={() => setIsLiveDataExpanded((value) => !value)}
          onTogglePlayerRail={() => setIsPlayerRailCollapsed((value) => !value)}
          selectedSessionSummary={selectedSessionSummary}
          submitStatus={submitStatus}
        />
      </header>

      <RpgLiveDataStatus
        cards={liveDataStatusCards}
        expanded={isLiveDataExpanded}
        hideWhenCollapsed
        onExpandedChange={setIsLiveDataExpanded}
        showToggle={false}
      />

      <div className="rpg-dashboard-grid" data-hero={isPlayerRailCollapsed ? 'hidden' : 'shown'} data-panel={openPanel ? 'open' : 'folded'}
        style={{
          ...(widths.hero ? { '--rpg-hero-w': `${widths.hero}rem` } : {}),
          ...(widths.panel ? { '--rpg-panel-w': `${widths.panel}rem` } : {}),
        } as CSSProperties}>
        {isPlayerRailCollapsed ? null : (
          <RpgPlayerRail
            activeQuests={activeQuests}
            className="rpg-rail-expanded"
            heroStats={heroStats}
            heroSummary={heroSummary}
            onOpenLevelChoice={() => choosePanel('character', { character: 'abilities' })}
            onOpenQuests={() => choosePanel('journal', { journal: 'quests' })}
            onApplyLoadoutAction={selectedLiveSessionId ? applyLoadoutAction : undefined}
            onSelectCommand={selectCommand}
            partyMembers={partyMembers}
            sessionId={selectedLiveSessionId ?? undefined}
            onJoinTalk={(thread, addressee) => talk.join?.(addressee, thread.id)}
            onPlayTalk={(thread) => void speakTalk(selectedLiveSessionId ?? '', thread)}
            survival={survival}
          />
        )}
        {!isNarrow && !isPlayerRailCollapsed ? (
          <RpgColumnSeparator
            className="rpg-separator-hero" controls="rpg-hero-column" grows="right" label="Resize the hero column"
            max={HERO_WIDTH.max} min={HERO_WIDTH.min} value={widths.hero}
            onChange={widths.setHero} onReset={() => widths.setHero(null)}
          />
        ) : null}

        {/* A section, not <main>: the app shell's canvas is the page's main region (RQ-7.6, axe). */}
        <section className="rpg-center-stage" aria-label="Story scene and actions" id="rpg-story-column">
          <RpgStoryScene
            developerTools={developerTools}
            heroSummary={heroSummary}
            onRoll={rollWith(createJobMutation, selectedLiveSessionId, isReconcilingTimedOutTurn)}
            recentEvents={recentEvents}
            selectedSessionSummary={selectedSessionSummary}
            stage={fight ? (
              <>
                <RpgCombatSurface fight={fight} />
                {localMap.mapInstanceId ? (
                  <RpgTacticalGrid heroName={localMap.heroName} mapInstanceId={localMap.mapInstanceId} playerActorId={localMap.playerActorId} sessionId={selectedLiveSessionId ?? ''} />
                ) : null}
              </>
            ) : null}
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
              onQuickAction={(action) => (action.card && selectedLiveSessionId
                ? createJobMutation.mutate({ sessionId: selectedLiveSessionId, command: action.command, card: action.card })
                : selectCommand(action.command))}
              onSubmit={handleSubmit((values) => {
                createJobMutation.mutate({ ...values, addressee: talk.addressee, joining: talk.joining }, {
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
              isError={createJobMutation.isError && !recoveredAfterQueueTimeout && !isReconcilingTimedOutTurn}
              isPending={createJobMutation.isPending || isReconcilingTimedOutTurn}
              jobId={submittedTurnFailed || !developerTools ? undefined : submittedTurnJob?.id}
              pendingMessage={isReconcilingTimedOutTurn ? 'Still checking on your turn…' : 'Sending your turn…'}
              successPrefix="Turn job"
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
            className="rpg-separator-panel" controls="rpg-play-panel" grows="left" label="Resize the panel"
            max={PANEL_WIDTH.max} min={PANEL_WIDTH.min} value={widths.panel}
            onChange={widths.setPanel} onReset={() => widths.setPanel(null)}
          />
        ) : null}

      <RpgPlayPanels
        focusOnOpen={!panelOpenedQuietly}
        layout={layout}
        open={openPanel}
        onChange={(panel) => choosePanel(panel)}
      >
        <RpgPlayPanelContent
          characterTab={characterTab} gameMasterTab={gameMasterTab}
          heroSummary={heroSummary}
          journal={{
            bestiary, journalDetail, journalEntries, logEntries: narrativeLogEntries, quests: activeQuests, recentEvents,
            worldChanges,
            stories: storyCards, onStoryChanged: refreshAfterTurn, brokers: brokerCards,
            sessionId: selectedLiveSessionId || undefined,
            // A log action is a turn like any other: the card names the quest and what to do with it.
            onQuestAction: selectedLiveSessionId && !createJobMutation.isPending
              ? (command, card) => createJobMutation.mutate({ sessionId: selectedLiveSessionId, command, card })
              : undefined,
          }}
          journalTab={journalTab}
          loadout={loadoutProps}
          loadoutFeedback={{ error: loadoutActionMutation.error, isError: loadoutActionMutation.isError, isPending: loadoutActionMutation.isPending }}
          onSelectCommand={selectCommand}
          onTurnApplied={refreshAfterTurn}
          panel={openPanel}
          survival={survival}
          world={{ family, npcRelationships, partyMembers, politics, worldStateRows }}
          worldHere={worldRail}
        />
      </RpgPlayPanels>
      </div>
    </WorkspacePanel>
    </RpgPicturesProvider></RpgLoreLinksProvider>
  );
}
