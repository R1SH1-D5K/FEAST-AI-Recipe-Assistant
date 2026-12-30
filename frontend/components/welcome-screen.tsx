import Image from "next/image"
import { Clock, Refrigerator, Salad, Sparkles } from "lucide-react"

const SUGGESTIONS = [
  { icon: Refrigerator, title: "Use what I have", text: "I have chicken, rice and broccoli. What can I make?" },
  { icon: Clock, title: "Quick dinner", text: "Something filling I can cook in under 30 minutes" },
  { icon: Salad, title: "Lighter", text: "A vegetarian main under 500 calories" },
  { icon: Sparkles, title: "Surprise me", text: "Surprise me with a dish I've probably never tried" },
]

export function WelcomeScreen({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="flex-1 flex flex-col items-center justify-center px-4 py-8">
      <Image src="/logo.webp" alt="Feast" width={347} height={400} priority className="w-auto h-40 sm:h-52" />
      <h1 className="text-3xl sm:text-4xl font-lobster mt-4 mb-2 text-center">What are you craving?</h1>
      <p className="text-muted-foreground text-center text-sm max-w-md mb-8">
        Tell me what&apos;s in your fridge or what you feel like. Mention any allergies and I&apos;ll keep them out of every suggestion.
      </p>
      <div className="grid grid-cols-1 min-[420px]:grid-cols-2 gap-3 w-full max-w-xl">
        {SUGGESTIONS.map(({ icon: Icon, title, text }) => (
          <button key={title} onClick={() => onPick(text)}
            className="rounded-xl border border-white/10 bg-card/50 p-4 text-left hover:border-primary/50 transition-colors">
            <span className="flex items-center gap-2 mb-1.5 text-sm font-medium text-primary"><Icon className="w-4 h-4" />{title}</span>
            <span className="text-sm text-foreground/80">{text}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
