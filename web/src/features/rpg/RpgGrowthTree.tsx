import { useMemo, useState } from 'react';
import type { RpgLoadoutActionRequest } from './api/rpgSessionClient';
import { RpgGrowthServices } from './RpgGrowthServices';
import {
  abilityCostLine,
  abilityLastingLines,
  abilityPerkLines,
  abilityPowerLines,
  freeHotbarSlot,
  layoutPath,
  needsLine,
  type GrowthAbility,
  type GrowthBranch,
  type GrowthNodeState,
  type GrowthPath,
  type GrowthSkill,
  type GrowthTree,
} from './rpgGrowthModel';
import './RpgGrowthTree.css';

/** What the detail pane shows: a skill's rank, or an ability. */
type Selection = { kind: 'rank'; skillId: string; rank: number } | { kind: 'ability'; abilityId: string };

interface DetailAction {
  label: string;
  primary?: boolean;
  run: () => void;
}

export interface RpgGrowthTreeProps {
  tree: GrowthTree | undefined;
  disabled: boolean;
  /** A campaign is open: buying is a loadout action (a turn); without one, the words go to the composer. */
  selectedSessionId?: string | null;
  onApplyLoadoutAction?: (request: RpgLoadoutActionRequest) => void;
  onSelectCommand: (command: string) => void;
}

const STATE_WORDS: Record<GrowthNodeState, string> = { owned: 'Owned', buy: 'Can buy', locked: 'Locked' };

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? '' : 's'}`;
}

function firstSelection(path: GrowthPath | undefined): Selection | undefined {
  if (!path) return undefined;
  for (const skill of path.skills) {
    const next = skill.ranks.find((rank) => rank.state === 'buy');
    if (next) return { kind: 'rank', skillId: skill.id, rank: next.rank };
  }
  const ability = path.abilities.find((row) => row.state === 'buy') ?? path.abilities[0];
  if (ability) return { kind: 'ability', abilityId: ability.id };
  const skill = path.skills[0];
  return skill ? { kind: 'rank', skillId: skill.id, rank: Math.min(5, skill.rank + 1) || 1 } : undefined;
}

/** One tree view (ability-trees.md, Q-45): each path's skills as chains of rank nodes, the abilities branching off
 * their ranks and off each other, every node owned, buyable or locked with what it needs; the points waiting and
 * each skill's practice; and, beside it, the selected node's effects, cost and Buy. */
export function RpgGrowthTree({ disabled, onApplyLoadoutAction, onSelectCommand, selectedSessionId, tree }: RpgGrowthTreeProps) {
  const chosen = tree?.paths.find((path) => path.chosen) ?? tree?.paths[0];
  const [pathId, setPathId] = useState<string | undefined>(chosen?.id);
  const path = tree?.paths.find((row) => row.id === pathId) ?? chosen;
  const [selection, setSelection] = useState<Selection | undefined>(() => firstSelection(chosen));
  const layout = useMemo(() => (path ? layoutPath(path) : undefined), [path]);

  if (!tree || !path || !layout) {
    return (
      <div className="rpg-growth rpg-growth-empty" role="status">
        <strong>No growth tree yet</strong>
        <span>Start or load a campaign to see the paths your hero can grow along.</span>
      </div>
    );
  }

  const act = (request: RpgLoadoutActionRequest, words: string) => {
    if (selectedSessionId && onApplyLoadoutAction) onApplyLoadoutAction(request);
    else onSelectCommand(words);
  };
  const grow = (choice: string, words: string) => act({ action: 'grow', choice }, words);
  const selectPath = (next: GrowthPath) => {
    setPathId(next.id);
    setSelection(firstSelection(next));
  };

  return (
    <div className="rpg-growth">
      <header className="rpg-growth-header">
        <div className="rpg-growth-title">
          <p className="eyebrow">{path.chosen ? 'Your path' : 'Another path'} · level {tree.level}</p>
          <h3>{path.name}</h3>
          {path.summary ? <span>{path.summary}</span> : null}
        </div>
        <p className={`rpg-growth-points${tree.points > 0 ? ' rpg-growth-points-waiting' : ''}`} role="status">
          <strong>{tree.points}</strong>{' '}
          <span>{tree.points === 1 ? 'point waiting' : 'points waiting'}</span>
        </p>
      </header>

      <div className="rpg-growth-paths" role="tablist" aria-label="Paths">
        {tree.paths.map((row) => (
          <button
            aria-selected={row.id === path.id}
            className={row.id === path.id ? 'active' : undefined}
            key={row.id}
            onClick={() => selectPath(row)}
            role="tab"
            type="button"
          >
            {row.name}
            {row.chosen ? <small>yours</small> : null}
          </button>
        ))}
      </div>

      <div className="rpg-growth-body">
        <div className="rpg-growth-tree" role="group" aria-label={`${path.name} tree`}>
          {layout.loose.length ? (
            <section className="rpg-growth-skill rpg-growth-loose" aria-label={`${path.name} abilities`}>
              <p className="rpg-growth-skill-name">Path abilities <small>anyone on the path</small></p>
              <BranchList branches={layout.loose} selection={selection} onSelect={setSelection} />
            </section>
          ) : null}
          {path.skills.map((skill) => (
            <SkillChain
              branches={layout.bySkill.get(skill.id) ?? []}
              key={skill.id}
              onSelect={setSelection}
              selection={selection}
              skill={skill}
            />
          ))}
          <ul className="rpg-growth-legend" aria-label="Legend">
            <li><span className="rpg-growth-swatch rpg-growth-owned" /> owned</li>
            <li><span className="rpg-growth-swatch rpg-growth-buy" /> can buy now</li>
            <li><span className="rpg-growth-swatch rpg-growth-locked" /> locked</li>
            <li><span className="rpg-growth-augment-mark" aria-hidden="true">✱</span> needs an augment</li>
          </ul>
        </div>

        <GrowthDetail
          disabled={disabled}
          onAct={act}
          onGrow={grow}
          onSelectCommand={onSelectCommand}
          path={path}
          selection={selection}
          tree={tree}
        />
      </div>

      <RpgGrowthServices disabled={disabled} onGrow={grow} tree={tree} />
    </div>
  );
}

/** "Rank 3 ready for a point. Practice 60 / 200 toward rank 4": what waits to be bought, and what is being earned. */
function practiceWords({ practice, rank }: GrowthSkill): string {
  const waiting = Array.from({ length: practice.waiting }, (_, index) => rank + index + 1);
  const ready = waiting.length > 1
    ? `Ranks ${waiting.slice(0, -1).join(', ')} and ${waiting[waiting.length - 1]} ready for points`
    : waiting.length ? `Rank ${waiting[0]} ready for a point` : '';
  const bar = practice.maxed ? '' : `Practice ${practice.earned} / ${practice.needed} toward rank ${practice.toward}`;
  return [ready, bar].filter(Boolean).join('. ') || 'Mastered';
}

function SkillChain({ branches, onSelect, selection, skill }: {
  branches: Array<{ rank: number; branch: GrowthBranch }>;
  onSelect: (selection: Selection) => void;
  selection: Selection | undefined;
  skill: GrowthSkill;
}) {
  const percent = skill.practice.maxed ? 100 : Math.min(100, Math.round((skill.practice.earned / skill.practice.needed) * 100));
  return (
    <section className="rpg-growth-skill" aria-label={`${skill.name}, rank ${skill.rank}`}>
      <div className="rpg-growth-skill-head">
        <p className="rpg-growth-skill-name">
          {skill.name} {skill.role ? <small>{skill.role}</small> : null}
        </p>
        <ol className="rpg-growth-chain" aria-label={`${skill.name} ranks`}>
          {skill.ranks.map((rank) => {
            const selected = selection?.kind === 'rank' && selection.skillId === skill.id && selection.rank === rank.rank;
            return (
              <li key={rank.rank}>
                <button
                  aria-label={`${skill.name} rank ${rank.rank}: ${STATE_WORDS[rank.state]}${rank.effects ? `, ${rank.effects}` : ''}`}
                  aria-pressed={selected}
                  className={`rpg-growth-rank rpg-growth-${rank.state}`}
                  onClick={() => onSelect({ kind: 'rank', skillId: skill.id, rank: rank.rank })}
                  type="button"
                >
                  {rank.rank}
                </button>
              </li>
            );
          })}
        </ol>
      </div>
      <div
        aria-label={`${skill.name} practice`}
        aria-valuemax={skill.practice.needed}
        aria-valuemin={0}
        aria-valuenow={skill.practice.maxed ? skill.practice.needed : skill.practice.earned}
        className={`rpg-growth-practice${skill.practice.waiting ? ' rpg-growth-practice-full' : ''}`}
        role="progressbar"
      >
        <span style={{ width: `${percent}%` }} />
      </div>
      <small className="rpg-growth-practice-words">{practiceWords(skill)}</small>
      {branches.length ? (
        <ul className="rpg-growth-branches">
          {branches.map(({ rank, branch }) => (
            <li className="rpg-growth-anchor" key={branch.ability.id}>
              <span className="rpg-growth-anchor-rank" aria-hidden="true">{rank}</span>
              <BranchList branches={[branch]} selection={selection} onSelect={onSelect} />
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function BranchList({ branches, onSelect, selection }: {
  branches: GrowthBranch[];
  onSelect: (selection: Selection) => void;
  selection: Selection | undefined;
}) {
  return (
    <ul className="rpg-growth-branch-list">
      {branches.map((branch) => (
        <li key={branch.ability.id}>
          <AbilityNode
            ability={branch.ability}
            onSelect={() => onSelect({ kind: 'ability', abilityId: branch.ability.id })}
            selected={selection?.kind === 'ability' && selection.abilityId === branch.ability.id}
          />
          {branch.children.length ? (
            <div className="rpg-growth-children">
              <BranchList branches={branch.children} selection={selection} onSelect={onSelect} />
            </div>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function AbilityNode({ ability, onSelect, selected }: { ability: GrowthAbility; onSelect: () => void; selected: boolean }) {
  const meta = ability.state === 'owned'
    ? ability.hotbarSlot ? `Owned · hotbar ${ability.hotbarSlot}` : ability.perk ? 'Owned · works by itself' : 'Owned'
    : ability.state === 'buy'
      ? `Can buy · ${plural(ability.points, 'point')}`
      : needsLine(ability.needs);
  return (
    <button
      aria-label={`${ability.name}: ${STATE_WORDS[ability.state]}`}
      aria-pressed={selected}
      className={`rpg-growth-ability rpg-growth-${ability.state}${ability.capstone ? ' rpg-growth-capstone' : ''}`}
      onClick={onSelect}
      type="button"
    >
      <span className="rpg-growth-ability-icon" aria-hidden="true">{ability.icon}</span>
      <span className="rpg-growth-ability-copy">
        <strong>
          {ability.name}
          {ability.augment ? <span className="rpg-growth-augment-mark" title={`Needs ${ability.augmentName ?? 'an augment'}`}> ✱</span> : null}
        </strong>
        <small>{meta}</small>
      </span>
    </button>
  );
}

function GrowthDetail({ disabled, onAct, onGrow, onSelectCommand, path, selection, tree }: {
  disabled: boolean;
  onAct: (request: RpgLoadoutActionRequest, words: string) => void;
  onGrow: (choice: string, words: string) => void;
  onSelectCommand: (command: string) => void;
  path: GrowthPath;
  selection: Selection | undefined;
  tree: GrowthTree;
}) {
  let eyebrow = 'Select a node';
  let title = 'Nothing selected';
  let state: GrowthNodeState | undefined;
  const lines: string[] = [];
  let needs: string[] = [];
  const actions: DetailAction[] = [];

  const skill = selection?.kind === 'rank' ? path.skills.find((row) => row.id === selection.skillId) : undefined;
  const rank = selection?.kind === 'rank' ? skill?.ranks.find((row) => row.rank === selection.rank) : undefined;
  const ability = selection?.kind === 'ability' ? path.abilities.find((row) => row.id === selection.abilityId) : undefined;
  if (skill && rank) {
    eyebrow = `${skill.name} · rank ${rank.rank} of 5`;
    title = rank.effects || `${skill.name} ${rank.rank}`;
    state = rank.state;
    if (skill.description) lines.push(skill.description);
    lines.push('A rank costs 1 point, once its practice is full: practice comes from using the skill.');
    needs = rank.needs.map((row) => row.words);
    if (rank.state === 'buy') {
      actions.push({ label: `Buy rank ${rank.rank} · 1 point`, primary: true, run: () => onGrow(`skill:${skill.id}`, `put a point in ${skill.name}`) });
    }
    if (skill.practice.canPractise) {
      actions.push({ label: 'Practise for an hour', run: () => onSelectCommand(`practise ${skill.name}`) });
    }
  } else if (ability) {
    eyebrow = `${ability.capstone ? 'Capstone' : `Tier ${ability.tier}`} ability · ${plural(ability.points, 'point')}`;
    title = `${ability.icon} ${ability.name}`;
    state = ability.state;
    if (ability.description) lines.push(ability.description);
    if (ability.perk) lines.push(...abilityPerkLines(ability));
    else lines.push(ability.kind === 'active' ? abilityCostLine(ability) : 'Always on.');
    if (ability.mends) lines.push(ability.mends);
    lines.push(...abilityPowerLines(ability), ...abilityLastingLines(ability));
    if (ability.augmentName) lines.push(`Works only with ${ability.augmentName} installed.`);
    needs = ability.needs.map((row) => row.words);
    if (ability.state === 'buy') {
      actions.push({ label: `Learn · ${plural(ability.points, 'point')}`, primary: true, run: () => onGrow(`ability:${ability.id}`, `learn ${ability.name}`) });
    }
    if (ability.state === 'owned' && ability.kind === 'active') {
      actions.push({
        label: ability.held ? 'Let go' : ability.ends ? `Use · ends ${ability.ends}` : 'Use',
        primary: true,
        run: () => onAct(
          { action: ability.held ? 'let_go' : 'use_ability', ability_id: ability.id, ability_name: ability.name },
          `${ability.held ? 'let go of' : 'use'} ${ability.name}`,
        ),
      });
      const slot = freeHotbarSlot(tree);
      if (!ability.hotbarSlot && slot) {
        actions.push({
          label: 'Put on hotbar',
          run: () => onAct({ action: 'assign_hotbar', ability_id: ability.id, hotbar_slot: slot }, `put ${ability.name} on the hotbar`),
        });
      }
    }
  }

  return (
    <aside className="rpg-growth-detail" aria-label="Selected node">
      <p className="eyebrow">{eyebrow}</p>
      <h4>{title}</h4>
      {state ? <span className={`rpg-growth-badge rpg-growth-${state}`}>{STATE_WORDS[state]}</span> : null}
      {lines.map((line) => <p key={line}>{line}</p>)}
      {needs.length && state === 'locked' ? (
        <div className="rpg-growth-needs">
          <strong>Needs</strong>
          <ul>{needs.map((need) => <li key={need}>{need}</li>)}</ul>
        </div>
      ) : null}
      {!selection ? <p>Select a rank or an ability to see what it does and what it needs.</p> : null}
      {actions.length ? (
        <div className="rpg-growth-actions">
          {actions.map((action) => (
            <button
              className={action.primary ? 'rpg-primary-button' : 'rpg-secondary-button'}
              disabled={disabled}
              key={action.label}
              onClick={action.run}
              type="button"
            >
              {action.label}
            </button>
          ))}
        </div>
      ) : null}
    </aside>
  );
}
