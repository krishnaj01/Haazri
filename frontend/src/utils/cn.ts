import { clsx, type ClassValue } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

// Teach tailwind-merge about our custom token scales so conflicting classes merge correctly.
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      text: ['2xs', 'display'],
      radius: ['control', 'card', 'panel', 'pill'],
      shadow: ['subtle', 'raised', 'floating', 'glow'],
    },
  },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
