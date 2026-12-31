/**
 * The document root's attributes, watched in one place: the class carries Omnix's own settings (reduced motion), the
 * style the text scale. Calls `changed` after either listed attribute changes; returns the unsubscribe.
 */
export function onRootAttributeChange(attribute: 'class' | 'style', changed: () => void): () => void {
  if (typeof MutationObserver === 'undefined') return () => undefined;
  const observer = new MutationObserver(() => changed());
  observer.observe(document.documentElement, { attributes: true, attributeFilter: [attribute] });
  return () => observer.disconnect();
}
