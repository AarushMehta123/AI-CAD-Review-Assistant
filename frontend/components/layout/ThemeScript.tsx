/**
 * Applies the stored theme before first paint.
 *
 * Runs as a blocking inline script so the page never flashes the wrong theme.
 * The blueprint sheet ("dark") is the default look; "light" is the drafting
 * paper variant, used only when the visitor picks it.
 */
const SCRIPT = `
(function () {
  try {
    var stored = localStorage.getItem('aieda-theme');
    var theme = stored === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', theme);
  } catch (e) {
    document.documentElement.setAttribute('data-theme', 'dark');
  }
})();
`;

export function ThemeScript() {
  return <script dangerouslySetInnerHTML={{ __html: SCRIPT }} />;
}
