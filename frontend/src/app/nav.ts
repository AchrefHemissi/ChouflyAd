// Moving between the app's screens. The URLs are written exactly as the old app wrote them
// (#settings, #actors/new, #<ad>/<n>, "#" for home), not React Router's "#/settings"; the router reads both.

/** Opens a screen: go("settings"), go(`${id}/2`), go("") for the list of ads. */
export function go(to: string) {
  location.hash = to;
}

/** The href of a link to a screen: <a href={href("actors")}>. */
export const href = (to: string) => "#" + to;
