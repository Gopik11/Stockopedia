/**
 * Copy text to the clipboard, returning whether it really worked.
 *
 * The async Clipboard API only exists on secure pages (HTTPS or localhost);
 * on plain HTTP it's undefined, and a silent no-op would leave whatever was
 * copied before on the clipboard. Fall back to the older execCommand("copy")
 * on a temporary text area, and report failure so the caller can ask the
 * user to copy by hand.
 */
export async function copyText(text: string): Promise<boolean> {
  if (window.isSecureContext && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // fall through to the legacy path
    }
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  try {
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    document.body.removeChild(area);
  }
}
