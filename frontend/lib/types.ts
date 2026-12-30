export const ALLERGENS = [
  "gluten", "dairy", "egg", "peanut", "tree_nut", "soy",
  "fish", "shellfish", "sesame", "mustard", "celery",
] as const
export const DIETS = ["vegetarian", "vegan", "pescatarian", "gluten-free", "dairy-free"] as const

export interface Preferences {
  allergies: string[]
  avoid: string[]
  diets: string[]
}

export const NO_PREFERENCES: Preferences = { allergies: [], avoid: [], diets: [] }

export interface RecipeCard {
  id: string
  title: string
  summary: string
  cuisine: string
  category: string
  difficulty: string | null
  servings: number | null
  total_minutes: number | null
  calories: number | null
  image_url: string | null
  source: string
  diets: string[]
}

export interface Ingredient {
  name: string
  quantity: number | null
  unit: string | null
  note: string | null
  scaling: "linear" | "damped" | "fixed" | null
}

export interface Recipe extends RecipeCard {
  prep_minutes: number | null
  cook_minutes: number | null
  nutrition: { calories: number; protein: number; fat: number; carbs: number } | null
  ingredients: Ingredient[]
  steps: string[]
  image_credit: string | null
  source_url: string | null
  video_url: string | null
  contains: string[]
  may_contain: string[]
}

export interface Message {
  id: string
  role: "user" | "assistant"
  content: string
  cards?: RecipeCard[]
  recipe?: Recipe
  /** The user text to send again when the turn failed. */
  retry?: string
}
