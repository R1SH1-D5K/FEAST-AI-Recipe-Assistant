"use client"

import { useState } from "react"
import { AlertTriangle, Check, Clock, ExternalLink, Minus, Play, Plus, Users } from "lucide-react"
import { RecipeImage } from "@/components/recipe-image"
import { amount } from "@/lib/scale"
import type { Preferences, Recipe } from "@/lib/types"
import { cn, label } from "@/lib/utils"

const TABS = ["ingredients", "steps", "nutrition"] as const
const NOT_ALLERGENS = ["meat", "pork", "beef", "alcohol", "animal", "animal_product"]

export function FullRecipeCard({ recipe, preferences }: { recipe: Recipe; preferences: Preferences }) {
  const [tab, setTab] = useState<(typeof TABS)[number]>("ingredients")
  const [checked, setChecked] = useState<Set<number>>(new Set())
  const [servings, setServings] = useState(recipe.servings ?? 0)
  const factor = recipe.servings ? servings / recipe.servings : 1

  const allergens = (tags: string[]) => tags.filter((t) => !NOT_ALLERGENS.includes(t)).map(label).join(", ")
  const conflicts = [
    ...preferences.allergies.filter((a) => recipe.contains.includes(a)).map((a) => `contains ${label(a)}`),
    ...preferences.allergies.filter((a) => recipe.may_contain.includes(a)).map((a) => `may contain ${label(a)}`),
    ...preferences.diets.filter((d) => !recipe.diets.includes(d)).map((d) => `isn't ${d}`),
  ]

  const toggle = (index: number) =>
    setChecked((old) => {
      const next = new Set(old)
      if (!next.delete(index)) next.add(index)
      return next
    })

  return (
    <article className="w-full max-w-[560px] overflow-hidden rounded-2xl border border-white/10 bg-[#12151a] shadow-xl shadow-black/30">
      <div className="relative aspect-[16/9]">
        <RecipeImage src={recipe.image_url} alt={recipe.title} />
        <div className="absolute inset-0 bg-gradient-to-t from-[#12151a] via-[#12151a]/50 to-transparent" />
        <div className="absolute inset-x-0 bottom-0 p-5">
          <p className="text-xs font-medium text-primary mb-1">{recipe.cuisine}</p>
          <h3 className="text-2xl font-heading font-bold leading-tight text-balance">{recipe.title}</h3>
        </div>
      </div>

      {conflicts.length > 0 && (
        <p role="alert" className="flex gap-2 bg-red-500/15 text-red-200 text-sm px-5 py-3">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" /> Not for you: this recipe {conflicts.join(", ")}.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3 text-sm bg-white/5 empty:hidden">
        {recipe.total_minutes != null && (
          <span className="flex items-center gap-2"><Clock className="w-4 h-4 text-primary" />{recipe.total_minutes} min</span>
        )}
        {recipe.servings != null && (
          <span className="flex items-center gap-1">
            <Users className="w-4 h-4 text-primary mr-1" />
            <button onClick={() => setServings(Math.max(1, servings - 1))} disabled={servings <= 1} aria-label="Fewer servings"
              className="p-1 rounded-md hover:bg-white/10 disabled:opacity-30"><Minus className="w-3.5 h-3.5" /></button>
            <span className="tabular-nums" aria-live="polite">{servings} {servings === 1 ? "serving" : "servings"}</span>
            <button onClick={() => setServings(Math.min(24, servings + 1))} disabled={servings >= 24} aria-label="More servings"
              className="p-1 rounded-md hover:bg-white/10 disabled:opacity-30"><Plus className="w-3.5 h-3.5" /></button>
          </span>
        )}
        {recipe.difficulty && <span className="capitalize text-muted-foreground">{recipe.difficulty}</span>}
      </div>

      <div role="tablist" className="flex gap-1 px-4 pt-3 border-b border-white/5">
        {TABS.filter((t) => t !== "nutrition" || recipe.nutrition).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
            className={cn("px-4 py-2.5 text-sm font-medium capitalize border-b-2 transition-colors",
              tab === t ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
            {t}
          </button>
        ))}
      </div>

      <div className="p-4">
        {tab === "ingredients" && (
          <ul>
            {recipe.ingredients.map((item, index) => {
              const done = checked.has(index)
              const measure = amount(item, factor)
              return (
                <li key={index}>
                  <button onClick={() => toggle(index)} aria-pressed={done}
                    className={cn("w-full flex items-start gap-3 px-2 py-2 rounded-lg text-left text-sm hover:bg-white/5", done && "opacity-50 line-through")}>
                    <span className={cn("mt-0.5 w-4 h-4 rounded border flex items-center justify-center shrink-0", done ? "bg-primary border-primary" : "border-white/25")}>
                      {done && <Check className="w-3 h-3 text-primary-foreground" />}
                    </span>
                    <span>
                      {measure && <span className="font-medium">{measure} </span>}
                      {item.name}
                      {item.note && item.scaling && <span className="text-muted-foreground"> · {item.note}</span>}
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        )}
        {tab === "steps" && (
          <ol className="space-y-4 px-2 py-1">
            {recipe.steps.map((step, index) => (
              <li key={index} className="flex gap-4">
                <span className="text-primary font-heading font-bold text-lg leading-6 w-5 shrink-0 text-right">{index + 1}</span>
                <p className="text-sm leading-relaxed">{step}</p>
              </li>
            ))}
            {factor !== 1 && <li className="text-xs text-muted-foreground">Amounts mentioned in the steps are for {recipe.servings} servings.</li>}
          </ol>
        )}
        {tab === "nutrition" && recipe.nutrition && (
          <>
            <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {([["Calories", recipe.nutrition.calories, "kcal"], ["Protein", recipe.nutrition.protein, "g"],
                ["Carbs", recipe.nutrition.carbs, "g"], ["Fat", recipe.nutrition.fat, "g"]] as const).map(([name, value, unit]) => (
                <div key={name} className="p-3 rounded-xl bg-white/5 text-center">
                  <dd className="text-xl font-heading font-bold">{Math.round(value)}<span className="text-xs font-sans font-normal"> {unit}</span></dd>
                  <dt className="text-xs text-muted-foreground">{name}</dt>
                </div>
              ))}
            </dl>
            <p className="text-xs text-muted-foreground mt-3">Per serving, estimated from the ingredients.</p>
          </>
        )}
      </div>

      <footer className="px-5 py-4 border-t border-white/5 text-xs text-muted-foreground space-y-2">
        {allergens(recipe.contains) && <p><span className="text-foreground">Contains:</span> {allergens(recipe.contains)}</p>}
        {allergens(recipe.may_contain) && <p><span className="text-foreground">May contain:</span> {allergens(recipe.may_contain)}</p>}
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {recipe.source_url && (
            <a href={recipe.source_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 underline hover:text-foreground">
              Recipe: {recipe.source} <ExternalLink className="w-3 h-3" />
            </a>
          )}
          {recipe.video_url && (
            <a href={recipe.video_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 underline hover:text-foreground">
              Watch video <Play className="w-3 h-3" />
            </a>
          )}
          {recipe.image_credit && <span>Photo: {recipe.image_credit}</span>}
        </div>
      </footer>
    </article>
  )
}
