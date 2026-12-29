/** The guide's few marks: headings, paragraphs, lists and bold words. Anything else is shown as it is written. */
export interface GuideBlock {
  kind: 'title' | 'heading' | 'paragraph' | 'list';
  /** One text, or a list's rows. */
  texts: string[];
}

export function guideBlocks(markdown: string): GuideBlock[] {
  const blocks: GuideBlock[] = [];
  let open: GuideBlock | null = null;
  const start = (kind: GuideBlock['kind'], text: string) => {
    const block = { kind, texts: [text] };
    blocks.push(block);
    return block;
  };
  for (const line of markdown.split(/\r?\n/)) {
    const text = line.trim();
    if (!text) open = null;
    else if (text.startsWith('## ')) { start('heading', text.slice(3)); open = null; }
    else if (text.startsWith('# ')) { start('title', text.slice(2)); open = null; }
    else if (text.startsWith('- ')) {
      if (open?.kind === 'list') open.texts.push(text.slice(2));
      else open = start('list', text.slice(2));
    } else if (open) open.texts[open.texts.length - 1] += ` ${text}`;  // the line goes on
    else open = start('paragraph', text);
  }
  return blocks;
}

/** The words of a text, and whether each run of them is bold. */
export function guideWords(text: string): { text: string; isBold: boolean }[] {
  return text.split('**').flatMap((run, index) => (run ? [{ text: run, isBold: index % 2 === 1 }] : []));
}
