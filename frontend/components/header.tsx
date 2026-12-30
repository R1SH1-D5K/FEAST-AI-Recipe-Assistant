import Image from "next/image"
import { SquarePen } from "lucide-react"

export function Header({ onNewChat }: { onNewChat: () => void }) {
  return (
    <header className="shrink-0 border-b border-white/5">
      <div className="max-w-3xl mx-auto flex items-center justify-between px-4 h-14">
        <button onClick={onNewChat} className="flex items-center gap-2.5" aria-label="FEAST home">
          <Image src="/hat.webp" alt="" width={40} height={28} priority />
          <span className="font-lobster text-2xl leading-none">Feast</span>
        </button>
        <button
          onClick={onNewChat}
          className="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors rounded-lg px-2 py-1.5"
        >
          <SquarePen className="w-4 h-4" /> New chat
        </button>
      </div>
    </header>
  )
}
