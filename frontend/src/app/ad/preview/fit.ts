// The preview's width: the largest 9:16 video that fits in its box.
// Measured with clientWidth/clientHeight, in the page's own CSS pixels: getBoundingClientRect counts the
// page zoom (html zoom 1.1 and more on big screens), so the video set from it came out too big and ran
// over the timeline.
export function previewWidth(box: HTMLElement): number {
  return Math.max(160, Math.floor(Math.min(box.clientWidth, (box.clientHeight * 9) / 16)));
}
