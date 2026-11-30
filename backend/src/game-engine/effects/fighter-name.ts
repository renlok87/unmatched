/**
 * Матчинг имени бойца против имени из текста карты/способности.
 *  - «Harpy 2» (клон сайдкика) матчит «Harpy»;
 *  - «Harpies» (имя сайдкика в каталоге) матчит «Harpy» (единственное число
 *    из текста карты) — нормализация множественного числа: ies→y, s/es→;
 *  - регистронезависимо.
 */
export function fighterNameMatches(fighterName: string, effectName: string): boolean {
  const stem = (s: string): string => {
    const base = s.replace(/\s+\d+$/, '').trim().toLowerCase().replace(/^the /, '');
    if (/ies$/.test(base)) return base.replace(/ies$/, 'y');
    if (/es$/.test(base)) return base.replace(/es$/, '');
    if (/s$/.test(base)) return base.replace(/s$/, '');
    return base;
  };
  const f = fighterName.trim().toLowerCase();
  const alias = effectName.trim().toLowerCase();
  const aliases: Record<string, string> = {
    holmes: 'sherlock holmes', ali: 'muhammad ali', houdini: 'harry houdini',
    annie: 'annie christmas', 'jill trent': 'dr. jill trent', tesla: 'nikola tesla', 'sea dog': 'seadog',
    leshen: 'ancient leshen', 'the leshen': 'ancient leshen',
  };
  const e = aliases[alias] ?? alias;
  const fBase = fighterName.replace(/\s+\d+$/, '').trim().toLowerCase();
  return fBase === e || f === e || stem(fighterName) === stem(alias) || stem(fighterName) === stem(e);
}
