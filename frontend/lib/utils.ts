import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/** "tree_nut" -> "tree nut" */
export const label = (tag: string) => tag.replace(/_/g, " ")
