import type { Ingredient } from "./types"

const FRACTIONS: [number, string][] = [[0.25, "¼"], [0.33, "⅓"], [0.5, "½"], [0.67, "⅔"], [0.75, "¾"]]

function pretty(value: number, unit: string | null): string {
  if (unit === "g" || unit === "ml") {
    const step = value >= 100 ? 5 : value >= 10 ? 1 : 0.5
    return String(Math.round(value / step) * step)
  }
  if (unit === "kg" || unit === "l") return String(Math.round(value * 100) / 100)
  const whole = Math.floor(value + 0.1)
  const rest = value - whole
  const [, sign] = FRACTIONS.find(([f]) => Math.abs(rest - f) < 0.09) ?? [0, ""]
  if (!whole) return sign || String(Math.max(0.25, Math.round(value * 4) / 4)).replace("0.25", "¼")
  return `${whole}${sign}`
}

/**
 * Amount text for a serving size. Seasonings are "damped": doubling a dish
 * needs less than double the salt. Fixed amounts (frying oil) don't change.
 */
export function amount(item: Ingredient, factor: number): string {
  if (item.unit === "toTaste") return "to taste"
  if (item.quantity == null) return item.scaling ? "" : (item.note ?? "") // TheMealDB: free text
  const scale = item.scaling === "fixed" ? 1 : item.scaling === "damped" ? factor ** 0.75 : factor
  const value = pretty(item.quantity * scale, item.unit)
  if (!item.unit || item.unit === "piece") return value
  if (["g", "ml", "kg", "l", "tbsp", "tsp"].includes(item.unit)) return `${value} ${item.unit}`
  return `${value} ${item.unit}${item.quantity * scale > 1 ? "s" : ""}`.replace("pinchs", "pinches")
}
