/** Small shared helpers. */
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

/** Merge Tailwind class names, with later classes winning conflicts. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/** Format a proportion as a percentage for display. */
export function percent(value: number, digits = 0): string {
  return `${(value * 100).toFixed(digits)}%`;
}

/** Format an ISO timestamp as a short date in the given locale. */
export function shortDate(iso: string, locale: string): string {
  return new Intl.DateTimeFormat(locale === 'ta' ? 'ta-IN' : 'en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(new Date(iso));
}
