"use client"

import { useEffect, useRef, useState } from "react"
import { Plus, ShieldCheck, X } from "lucide-react"
import { ALLERGENS, DIETS, type Preferences } from "@/lib/types"
import { cn, label } from "@/lib/utils"

interface PreferencesBarProps {
  value: Preferences
  onChange: (next: Preferences) => void
}

type Key = keyof Preferences

export function PreferencesBar({ value, onChange }: PreferencesBarProps) {
  const [open, setOpen] = useState(false)
  const [custom, setCustom] = useState("")
  const root = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const close = (e: PointerEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !root.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener("pointerdown", close)
    document.addEventListener("keydown", close)
    return () => {
      document.removeEventListener("pointerdown", close)
      document.removeEventListener("keydown", close)
    }
  }, [open])

  const toggle = (key: Key, item: string) =>
    onChange({
      ...value,
      [key]: value[key].includes(item) ? value[key].filter((v) => v !== item) : [...value[key], item],
    })

  const chips: [Key, string, string][] = [
    ...value.allergies.map((a): [Key, string, string] => ["allergies", a, `No ${label(a)}`]),
    ...value.avoid.map((a): [Key, string, string] => ["avoid", a, `No ${a}`]),
    ...value.diets.map((d): [Key, string, string] => ["diets", d, label(d)]),
  ]

  const option = (key: Key, item: string) => (
    <button
      key={item}
      onClick={() => toggle(key, item)}
      aria-pressed={value[key].includes(item)}
      className={cn(
        "rounded-full border px-3 py-1.5 text-xs capitalize transition-colors",
        value[key].includes(item)
          ? "border-primary bg-primary/15 text-primary"
          : "border-white/10 text-muted-foreground hover:text-foreground hover:border-white/25",
      )}
    >
      {label(item)}
    </button>
  )

  return (
    <div ref={root} className="relative flex flex-wrap items-center gap-1.5 text-xs">
      {chips.map(([key, item, text]) => (
        <span key={key + item} className="flex items-center gap-1 rounded-full bg-primary/15 text-primary pl-2.5 pr-1 py-1">
          <ShieldCheck className="w-3 h-3" aria-hidden />
          {text}
          <button onClick={() => toggle(key, item)} aria-label={`Remove "${text}"`} className="p-0.5 rounded-full hover:bg-primary/20">
            <X className="w-3 h-3" />
          </button>
        </span>
      ))}
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex items-center gap-1 rounded-full border border-white/10 px-2.5 py-1 text-muted-foreground hover:text-foreground hover:border-white/25 transition-colors"
      >
        <Plus className="w-3 h-3" /> {chips.length ? "Edit" : "Allergies & diet"}
      </button>

      {open && (
        <div className="absolute bottom-full left-0 mb-2 w-full max-w-md rounded-2xl border border-white/10 bg-[#12151a] p-4 shadow-2xl shadow-black/60 space-y-4 z-10">
          <fieldset>
            <legend className="mb-2 text-muted-foreground">Allergies</legend>
            <div className="flex flex-wrap gap-1.5">{ALLERGENS.map((a) => option("allergies", a))}</div>
          </fieldset>
          <fieldset>
            <legend className="mb-2 text-muted-foreground">Diet</legend>
            <div className="flex flex-wrap gap-1.5">{DIETS.map((d) => option("diets", d))}</div>
          </fieldset>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              const item = custom.trim().toLowerCase()
              if (item && !value.avoid.includes(item)) toggle("avoid", item)
              setCustom("")
            }}
            className="flex gap-2"
          >
            <input
              value={custom}
              maxLength={40}
              onChange={(e) => setCustom(e.target.value)}
              aria-label="Another ingredient to avoid"
              placeholder="Avoid something else, e.g. mushrooms"
              className="flex-1 rounded-lg border border-white/10 bg-transparent px-3 py-2 text-base sm:text-xs focus:outline-none focus:border-primary/60"
            />
            <button className="rounded-lg bg-primary px-3 font-medium text-primary-foreground">Add</button>
          </form>
          <p className="text-muted-foreground leading-relaxed">
            Recipes are filtered by their ingredient lists. For allergies, always check product labels too.
          </p>
        </div>
      )}
    </div>
  )
}
