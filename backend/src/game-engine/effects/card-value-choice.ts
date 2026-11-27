import type { PendingEffect } from '../models';

export function numberCardOptions(): NonNullable<PendingEffect['options']> {
  // Includes zero and every printed attack or defense value in the released decks.
  return Array.from({ length: 11 }, (_, index) => ({ index, label: String(index) }));
}
