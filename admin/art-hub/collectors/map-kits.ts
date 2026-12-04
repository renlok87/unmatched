import type { WalkEntry } from '../fs-utils';
import { buildMapKits, walkMapKits } from '../map-kits';
import type { OverviewHelpers } from '../overview';
import type { MapKitsOverview } from '../types';
import { trackSource, type Ctx } from './context';

export { walkMapKits };

export function collectMapKits(ctx: Ctx, overviewHelpers: OverviewHelpers, mapKitFiles: WalkEntry[]): MapKitsOverview {
  const mapKits = buildMapKits(overviewHelpers, { files: mapKitFiles });
  for (const mk of mapKits.maps) {
    trackSource(ctx, mk.files.map.path, mk.files.map.exists ? undefined : 'нет файла');
    trackSource(ctx, mk.files.props.path, mk.files.props.exists ? undefined : 'нет файла');
    if (mk.files.status.exists) trackSource(ctx, mk.files.status.path);
    if (mk.files.audit?.exists) trackSource(ctx, mk.files.audit.path);
    if (mk.files.sourcing?.exists) trackSource(ctx, mk.files.sourcing.path);
  }
  return mapKits;
}
