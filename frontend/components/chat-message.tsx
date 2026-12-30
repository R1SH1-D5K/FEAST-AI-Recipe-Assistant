import Image from "next/image"
import ReactMarkdown from "react-markdown"
import { RotateCcw } from "lucide-react"
import { FullRecipeCard } from "@/components/full-recipe-card"
import { RecipePreviewCard } from "@/components/recipe-preview-card"
import type { Message, Preferences, RecipeCard } from "@/lib/types"

interface ChatMessageProps {
  message: Message
  preferences: Preferences
  busy: boolean
  onSelect: (card: RecipeCard) => void
  onRetry: (text: string) => void
}

export function ChatMessage({ message, preferences, busy, onSelect, onRetry }: ChatMessageProps) {
  if (message.role === "user") {
    return (
      <div className="ml-auto max-w-[85%] w-fit rounded-2xl rounded-br-md bg-primary text-primary-foreground px-4 py-3 text-sm whitespace-pre-wrap break-words">
        {message.content}
      </div>
    )
  }
  return (
    <div className="flex gap-3">
      <Image src="/hat.webp" alt="" width={32} height={22} className="hidden sm:block mt-1 self-start shrink-0" />
      <div className="min-w-0 flex-1 space-y-4">
        {message.content && (
          <div className="prose-chat text-sm leading-relaxed break-words">
            <ReactMarkdown disallowedElements={["img"]}>{message.content}</ReactMarkdown>
          </div>
        )}
        {message.retry && (
          <button onClick={() => onRetry(message.retry!)} disabled={busy}
            className="flex items-center gap-2 text-sm text-primary hover:underline disabled:opacity-50">
            <RotateCcw className="w-3.5 h-3.5" /> Try again
          </button>
        )}
        {message.cards && message.cards.length > 0 && (
          <div className="grid grid-cols-1 min-[420px]:grid-cols-2 gap-3">
            {message.cards.map((card) => (
              <RecipePreviewCard key={card.id} card={card} disabled={busy} onClick={() => onSelect(card)} />
            ))}
          </div>
        )}
        {message.recipe && <FullRecipeCard key={message.recipe.id} recipe={message.recipe} preferences={preferences} />}
      </div>
    </div>
  )
}
