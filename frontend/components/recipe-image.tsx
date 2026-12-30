"use client"

import { useState } from "react"
import { UtensilsCrossed } from "lucide-react"

/** Recipe photo with a quiet placeholder when it is missing or fails to load. */
export function RecipeImage({ src, alt }: { src: string | null; alt: string }) {
  const [failed, setFailed] = useState(false)
  if (!src || failed) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-primary/20 to-white/5">
        <UtensilsCrossed className="w-8 h-8 text-primary/50" aria-hidden />
      </div>
    )
  }
  // eslint-disable-next-line @next/next/no-img-element -- photos come from the recipe sources
  return <img src={src} alt={alt} loading="lazy" onError={() => setFailed(true)} className="w-full h-full object-cover" />
}
