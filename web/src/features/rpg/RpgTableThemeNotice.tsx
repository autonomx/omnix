import { dismissTableThemeNotice, setTableThemeChoice } from './rpgTableThemes';

/** Said once in a browser, under the header (play-screen-look.md, 6.4): either answer dismisses it for good. */
export function RpgTableThemeNotice({ label }: { label: string }) {
  return (
    <div className="rpg-table-theme-notice" role="status">
      <p>This world has its own look: {label}.</p>
      <button className="rpg-secondary-button" type="button" onClick={dismissTableThemeNotice}>Keep it</button>
      <button className="rpg-secondary-button" type="button"
        onClick={() => { setTableThemeChoice('omnix'); dismissTableThemeNotice(); }}>Use my app’s look</button>
    </div>
  );
}
