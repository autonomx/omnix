import { Button, FocusTrap } from '@mantine/core';
import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { guideBlocks, guideWords, type GuideBlock } from './guideText';
import guide from './player-guide.md?raw';
import '../RpgSessionLauncher.css';
import './RpgGuideDialog.css';

const [TITLE, ...BLOCKS] = guideBlocks(guide);

function Words({ text }: { text: string }) {
  return guideWords(text).map((run, index) => (run.isBold ? <strong key={index}>{run.text}</strong> : run.text));
}

function Block({ block: { kind, texts } }: { block: GuideBlock }) {
  if (kind === 'list') return <ul>{texts.map((text) => <li key={text}><Words text={text} /></li>)}</ul>;
  if (kind === 'heading') return <h4>{texts[0]}</h4>;
  return <p><Words text={texts[0]} /></p>;
}

/** How to play: the player's guide, kept in the app so it opens without a network (after-hollowmere-plan.md, 9). */
export function RpgGuideDialog({ onClose }: { onClose: () => void }) {
  const [opener] = useState(() => document.activeElement);
  useEffect(() => () => {
    if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
  }, [opener]);
  // On the page itself: an ancestor's filter or transform would hold a fixed dialog inside it.
  return createPortal(
    <FocusTrap>
      <div aria-label="How to play" aria-modal="true" className="rpg-launcher-modal" role="dialog" onKeyDown={(event) => {
        if (event.key !== 'Escape') return;
        event.stopPropagation();
        onClose();
      }}>
        <button aria-label="Close how to play" className="rpg-launcher-backdrop" onClick={onClose} tabIndex={-1} type="button" />
        <section className="rpg-launcher-dialog rpg-guide">
          <div className="rpg-launcher-panel-heading rpg-guide-heading">
            <h3 data-autofocus tabIndex={-1}>{TITLE.texts[0]}</h3>
            <Button onClick={onClose} type="button" variant="subtle">Close</Button>
          </div>
          <div className="rpg-guide-text">
            {BLOCKS.map((block) => <Block block={block} key={`${block.kind}:${block.texts[0]}`} />)}
          </div>
        </section>
      </div>
    </FocusTrap>,
    document.body,
  );
}
