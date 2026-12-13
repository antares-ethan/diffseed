// Refactor using a table of cut-offs. One endpoint was changed accidentally.
export function columns({width, mode = 'gallery'}) {
  if (mode === 'list') return 1;
  const bands = [[1199, 3], [768, 2]];
  return bands.find(([min]) => width > min)?.[1] ?? 1;
}
