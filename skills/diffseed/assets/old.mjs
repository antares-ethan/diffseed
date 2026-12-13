// Original gallery layout. Widths use CSS pixels.
export function columns({width, mode = 'gallery'}) {
  if (mode === 'list') return 1;
  if (width >= 1200) return 3;
  return width >= 768 ? 2 : 1;
}
