/** The next step of making a world: where it stands between its description and play, and the one thing to do now. */

import type { RpgWorldExtra } from './api/rpgWorldExtrasClient';
import { asNumber, asRecord, asText, asTexts, humanize } from './rpgValues';

export const WORLD_STAGES = ['Describe', 'Generate', 'Review', 'Publish', 'Add extras', 'Play'] as const;
export type WorldStage = typeof WORLD_STAGES[number];

export type WorldActionId =
  | 'approve' | 'open-generation' | 'generate' | 'write-rest' | 'continue' | 'retry' | 'update-stale' | 'review' | 'publish' | 'extras' | 'play';

export interface WorldAction {
  id: WorldActionId;
  label: string;
}

export interface WorldNextStep {
  stage: WorldStage;
  title: string;
  detail: string;
  /** The gold button; none while there is only waiting to do. */
  action?: WorldAction;
  /** A plain button beside it. */
  other?: WorldAction;
  busy?: boolean;
  /** 0 to 100 while topics are being written. */
  percent?: number;
}

/** What a run says of itself, from its small progress record. */
export interface RunProgress {
  total: number;
  done: number;
  accepted: number;
  /** Written topics somebody has to decide on. */
  toReview: string[];
  /** Topics that weren't written: they failed, or waited on one that did. */
  toRetry: string[];
  stale: string[];
  kept: string[];
  complete: boolean;
}

export interface NextStepFacts {
  /** False until the world's first answer: nothing is said about it before. */
  loaded: boolean;
  /** Undefined until it is known. */
  published?: boolean;
  archived?: boolean;
  /** A bundle or a catalog world: it came written, and its openings are prepared when it is played. */
  imported: boolean;
  /** Made in another Omnix and not adopted yet: nothing of it can be changed or played before that. */
  toAdopt?: boolean;
  run?: { status?: unknown; progress?: unknown };
  profileStatus?: string;
  /** The style is on this page: it can be approved here, and was looked at. */
  profileShown?: boolean;
  profileUnsaved?: boolean;
  /** Topics nobody has written yet, outside a finished run's scope. */
  unwritten?: { required: number; optional: number };
  /** Unread extras are undefined: the step waits for them. */
  extras?: RpgWorldExtra[];
  extrasRunning?: boolean;
  /** The extras couldn't be read. The world can be played without them. */
  extrasUnknown?: boolean;
}

const topics = (count: number) => `${count} topic${count === 1 ? '' : 's'}`;
const PLAY: WorldAction = { id: 'play', label: 'Play' };

export function runProgress(run: { status?: unknown; progress?: unknown } | undefined): RunProgress {
  const progress = asRecord(run?.progress);
  const targets = asTexts(progress.target_topic_ids);
  const total = asNumber(progress.total_topics, targets.length);
  const toReview = [...new Set([...asTexts(progress.flagged_topic_ids), ...asTexts(progress.pending_decision_topic_ids)])];
  const toRetry = [...new Set([...asTexts(progress.failed_topic_ids), ...asTexts(progress.blocked_topic_ids)])];
  const done = asNumber(progress.completed_topics, 0);
  return {
    total,
    done,
    // A run older than the review record counts only what it finished.
    accepted: asNumber(progress.accepted_topics, Math.max(0, done - toReview.length - toRetry.length)),
    toReview,
    toRetry,
    stale: asTexts(progress.stale_topic_ids),
    kept: asTexts(progress.kept_previous_topic_ids),
    complete: progress.generation_complete === true || asText(run?.status) === 'review',
  };
}

function styleStep(facts: NextStepFacts): WorldNextStep {
  const status = facts.profileStatus;
  if (!status) return { stage: 'Describe', title: 'Loading…', detail: 'Reading the world’s style.', busy: true };
  if (status === 'approved') {
    return {
      stage: 'Generate', title: 'The style is approved.',
      detail: 'Next, Omnix writes the world: its regions, people, history and quests.',
      action: { id: 'generate', label: 'Generate world' },
    };
  }
  if (status === 'review_required' && !facts.profileShown) {
    return {
      stage: 'Describe', title: 'The world’s style is ready to look at.',
      detail: 'It lists what will be written about this world. Approve it to go on.',
      action: { id: 'open-generation', label: 'Look at the world’s style' },
    };
  }
  if (status === 'review_required' && facts.profileUnsaved) {
    return { stage: 'Describe', title: 'You have unsaved changes to the style.', detail: 'Save or undo them below, then approve the style.' };
  }
  if (status === 'review_required') {
    return {
      stage: 'Describe', title: 'The world’s style is ready to look at.',
      detail: 'It lists what will be written about this world. You can change it first.',
      action: { id: 'approve', label: 'Approve the world’s style' },
    };
  }
  if (status === 'generating') {
    return { stage: 'Describe', title: 'Working out the world’s style…', detail: 'This page updates when it is ready.', busy: true };
  }
  return {
    stage: 'Describe', title: 'The world’s style could not be made yet.', detail: 'Open it to see why and try again.',
    action: { id: 'open-generation', label: 'Open the world’s style' },
  };
}

function runStep(run: NonNullable<NextStepFacts['run']>, unwritten = { required: 0, optional: 0 }): WorldNextStep {
  const status = asText(run.status);
  const progress = runProgress(run);
  const { total, done, toReview, toRetry, stale, kept } = progress;
  if (status === 'planned' || status === 'running') {
    return {
      stage: 'Generate', title: 'Writing your world…', busy: true,
      detail: total ? `${done} of ${topics(total)} done. You can leave this page; the work goes on.` : 'Starting.',
      percent: total ? Math.round(done / total * 100) : 0,
    };
  }
  if (status === 'failed') {
    return {
      stage: 'Generate', title: 'Writing stopped before the world was finished.',
      detail: `${total ? `${done} of ${topics(total)} are done and stay as they are. ` : ''}Continue to write the rest.`,
      action: { id: 'continue', label: 'Continue writing' },
    };
  }
  if (toRetry.length) {
    return {
      stage: 'Generate', title: `${topics(toRetry.length)} could not be written.`,
      detail: `${progress.accepted} of ${topics(total)} are done and stay as they are.`,
      action: { id: 'retry', label: `Try ${topics(toRetry.length)} again` },
      other: toReview.length ? { id: 'review', label: `Review ${topics(toReview.length)}` } : undefined,
    };
  }
  if (toReview.length) {
    return {
      stage: 'Review', title: `${topics(toReview.length)} need${toReview.length === 1 ? 's' : ''} your decision.`,
      detail: 'Omnix found something to check in what it wrote. Accept each one, or have it written again.',
      action: { id: 'review', label: `Review ${topics(toReview.length)}` },
    };
  }
  if (stale.length) {
    return {
      stage: 'Generate', title: `${topics(stale.length)} no longer match${stale.length === 1 ? 'es' : ''} the rest of the world.`,
      detail: 'Something they build on was changed after they were written.',
      action: { id: 'update-stale', label: `Update ${topics(stale.length)}` },
    };
  }
  if (kept.length) {
    return {
      stage: 'Review', title: `You kept the earlier version of ${topics(kept.length)}.`,
      detail: 'A version of the world with kept topics cannot be published. Have them written again, or use the new version.',
      action: { id: 'review', label: `Review ${topics(kept.length)}` },
    };
  }
  const left = unwritten.required + unwritten.optional;
  const writeRest: WorldAction = { id: 'write-rest', label: `Generate the ${topics(left)} left` };
  if (unwritten.required) {
    return {
      stage: 'Generate', title: `${topics(left)} ${left === 1 ? 'has' : 'have'} not been written yet.`,
      detail: `${total ? `${topics(total)} ${total === 1 ? 'is' : 'are'} done. ` : ''}The world can be published once the rest is written.`,
      action: writeRest,
    };
  }
  return {
    stage: 'Publish', title: 'Your world is ready to publish.',
    detail: `${total ? `${total > 1 ? `All ${topics(total)} are` : 'Its topic is'} done. ` : ''}Publishing makes it playable; you can still change it later.`,
    action: { id: 'publish', label: 'Publish world' },
    other: left ? writeRest : undefined,
  };
}

const names = (items: RpgWorldExtra[]) => new Intl.ListFormat('en-GB', { type: 'conjunction' })
  .format(items.map((item) => item.label.toLowerCase()));

function extrasStep(facts: NextStepFacts): WorldNextStep {
  const { extras } = facts;
  if (facts.extrasUnknown) return { stage: 'Play', title: 'Your world is published.', detail: 'It is ready to play.', action: PLAY };
  if (!extras) return { stage: 'Add extras', title: 'Your world is published.', detail: 'Checking its extras…', action: PLAY };
  const making = extras.filter((item) => item.status === 'making' || item.status === 'queued');
  if (facts.extrasRunning || making.length) {
    const now = extras.find((item) => item.status === 'making');
    const left = making.length;
    return {
      stage: 'Add extras', title: now ? `Making the ${now.label.toLowerCase()}…` : 'Making the extras…', busy: true,
      detail: `${left ? `${left} of ${extras.length} left. ` : ''}You can leave this page or play already; what is made later joins new campaigns.`,
      other: { id: 'play', label: 'Play now' },
    };
  }
  const missing = extras.filter((item) => item.status === 'missing');
  const failed = extras.filter((item) => item.status === 'failed');
  const waiting = extras.filter((item) => item.status === 'waiting');
  if (missing.length) {
    return {
      stage: 'Add extras', title: 'Your world is published.',
      detail: `Omnix can now make its ${names([...missing, ...failed])}. This takes a while and needs nothing from you.`,
      action: { id: 'extras', label: 'Add extras' }, other: { id: 'play', label: 'Skip and play' },
    };
  }
  if (failed.length) {
    const model = failed.some((item) => item.reason === 'model_unavailable');
    return {
      stage: 'Play', title: 'Your world is ready to play.',
      detail: `It has no ${names(failed)} yet: ${model ? 'the AI model could not be reached' : 'the drafts did not pass their checks'}. You can play without.`,
      action: PLAY, other: { id: 'extras', label: 'Try the extras again' },
    };
  }
  return {
    stage: 'Play', title: 'Your world is ready to play.',
    detail: waiting.length ? `A draft of its ${names(waiting)} waits for you to use or discard.` : 'It is published and its extras are made.',
    action: PLAY,
  };
}

export function worldNextStep(facts: NextStepFacts): WorldNextStep {
  if (!facts.loaded) return { stage: 'Describe', title: 'Loading…', detail: 'Reading where this world stands.', busy: true };
  if (facts.archived) return { stage: 'Play', title: 'This world is archived.', detail: 'Restore it in the world library to change or play it.' };
  if (facts.toAdopt) {
    return {
      stage: 'Play', title: 'This world was made in another Omnix.', detail: 'Look it over and adopt it, then you can change and play it.',
      action: { id: 'play', label: 'Review & adopt' },
    };
  }
  const status = asText(facts.run?.status);
  const progress = asRecord(facts.run?.progress);
  // The run that only works out a world's style writes no topics: it isn't the world's generation.
  const writes = Boolean(facts.run) && (asTexts(progress.target_topic_ids).length > 0 || asNumber(progress.total_topics) > 1);
  if (facts.run && writes && status !== 'ready') return runStep(facts.run, facts.unwritten);
  if (facts.published === undefined) return { stage: 'Describe', title: 'Loading…', detail: 'Reading where this world stands.', busy: true };
  if (facts.published) return extrasStep(facts);
  if (facts.imported) {
    return { stage: 'Play', title: 'This world came ready made.', detail: 'Its openings are prepared the first time you play.', action: PLAY };
  }
  return styleStep(facts);
}

/** One thing the finished world was refused for, and where to put it right. */
export interface WorldProblem {
  text: string;
  sectionId?: string;
  entityId?: string;
}

export interface WorldRefusal {
  text: string;
  problems: WorldProblem[];
}

/** The faults a finished world is most often refused for, said plainly; any other keeps its code's own words. */
const FAULTS: Record<string, (entry: string, name: string) => string> = {
  unresolved_objective_named_claim: (entry, name) => `${entry} mentions “${name}”, but nothing in this world has exactly that name.`,
  ambiguous_objective_named_claim: (entry, name) => `${entry} mentions “${name}”, but more than one thing in this world has that name.`,
};

const ENTITY = /\bent:([a-z_]+):([a-z0-9_-]+)/i;

function problem(row: string): WorldProblem {
  const found = ENTITY.exec(row);
  const parts = row.split(':').filter((part) => part && part !== '<missing>' && part !== 'publication');
  if (!found) return { text: humanize(row).replace(/:/g, ' · ') };
  const at = parts.indexOf('ent');
  const code = parts.slice(0, at).join(' ');
  const entry = `${humanize(found[1])} ${found[2]}`;
  const rest = parts.slice(at + 3);
  const fault = rest.length > 1 ? FAULTS[code] : undefined;
  return {
    text: fault
      // Between the entry and the name stands the kind of sentence the check read it in, not a part of the entry.
      ? fault(entry, rest.slice(1).join(':'))
      : [`${humanize(code)}: ${entry}`, ...rest.map((part) => humanize(part))].join(' · '),
    sectionId: found[1],
    entityId: found[0],
  };
}

function report(message: string): Record<string, unknown> {
  try {
    return asRecord(JSON.parse(message.slice(message.indexOf('{'))));
  } catch {
    return {};
  }
}

/** Why a world couldn't be published, in words: the server's answer is a code and, after it, what was found. */
export function publishRefusal(cause: unknown): WorldRefusal {
  const message = (cause instanceof Error ? cause.message : String(cause ?? '')).replace(/^Omnix API request failed with status \d+:?\s*/, '');
  if (message.includes('world_generation_requires_review')) {
    const found = report(message);
    const count = (...keys: string[]) => new Set(keys.flatMap((key) => asTexts(found[key]))).size;
    const undecided = count('flagged_topic_ids', 'pending_decision_topic_ids', 'kept_previous_topic_ids');
    const unwritten = count('missing_topic_ids', 'missing_authoring_topic_ids', 'failed_topic_ids', 'blocked_topic_ids');
    const changed = new Set([
      ...asTexts(found.hash_mismatch_topic_ids),
      ...(Array.isArray(found.dependency_hash_mismatches) ? found.dependency_hash_mismatches : []).map((row) => asText(asRecord(row).topic_id)),
    ]).size;
    const problems = [
      undecided ? `${topics(undecided)} still ${undecided === 1 ? 'needs' : 'need'} a decision.` : '',
      unwritten ? `${topics(unwritten)} ${unwritten === 1 ? 'has' : 'have'} not been written.` : '',
      changed ? `${topics(changed)} were changed after the topics that build on them; use Regenerate Stale under Advanced.` : '',
    ].filter(Boolean).map((text) => ({ text }));
    return { text: 'The world cannot be published yet.', problems };
  }
  if (message.includes('world_generation_certification_failed')) {
    const found = report(message);
    const reports = asRecord(found.failed_reports);
    const rows = [
      ...asTexts(found.missing_requirements).map((name) => ({ text: `Missing: ${humanize(name)}` })),
      ...Object.entries(reports).flatMap(([name, value]) => {
        const issues = asRecord(value).issues;
        const listed = Array.isArray(issues) ? issues.map(asRecord) : [];
        return listed.length ? listed.map((issue) => {
          const at = ENTITY.exec(asText(issue.entity_id));
          return {
            text: [humanize(asText(issue.code, name)), asText(issue.message)].filter(Boolean).join(': '),
            ...(at ? { sectionId: at[1], entityId: at[0] } : {}),
          };
        }) : [{ text: humanize(name) }];
      }),
    ];
    return { text: 'Omnix checked the finished world and found something to fix first.', problems: rows };
  }
  const failed = /^([a-z_]+(?:_failed|_integrity_failed)):(.+)$/s.exec(message);
  if (failed) {
    const rows = failed[2].split(';').filter(Boolean).map(problem);
    return { text: `Omnix checked the finished world and found ${rows.length === 1 ? 'something' : `${rows.length} things`} to fix first.`, problems: rows };
  }
  return { text: message || 'The world could not be published.', problems: [] };
}
