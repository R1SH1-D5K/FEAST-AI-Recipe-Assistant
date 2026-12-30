import { Clock, Flame, Users } from "lucide-react"
import { RecipeImage } from "@/components/recipe-image"
import type { RecipeCard } from "@/lib/types"

export function RecipePreviewCard({ card, onClick, disabled }: { card: RecipeCard; onClick: () => void; disabled: boolean }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className="group text-left overflow-hidden rounded-2xl border border-white/10 bg-[#12151a] hover:border-primary/50 focus-visible:border-primary transition-colors shadow-md shadow-black/20"
    >
      <div className="aspect-[16/10] overflow-hidden">
        <RecipeImage src={card.image_url} alt="" />
      </div>
      <div className="p-4 space-y-2">
        <h3 className="font-heading font-semibold text-sm leading-tight line-clamp-2 group-hover:text-primary transition-colors">
          {card.title}
        </h3>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="text-primary">{card.cuisine}</span>
          {card.total_minutes != null && (
            <span className="flex items-center gap-1"><Clock className="w-3.5 h-3.5" />{card.total_minutes} min</span>
          )}
          {card.servings != null && (
            <span className="flex items-center gap-1"><Users className="w-3.5 h-3.5" />{card.servings}</span>
          )}
          {card.calories != null && (
            <span className="flex items-center gap-1"><Flame className="w-3.5 h-3.5" />{Math.round(card.calories)} kcal</span>
          )}
        </div>
      </div>
    </button>
  )
}
