"use client"

import { useEffect, useRef, useState } from "react"
import { ArrowUp, Square } from "lucide-react"
import { Button } from "@/components/ui/button"

interface ChatInputProps {
  onSend: (message: string) => void
  onStop: () => void
  isLoading: boolean
}

export function ChatInput({ onSend, onStop, isLoading }: ChatInputProps) {
  const [input, setInput] = useState("")
  const box = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (!box.current) return
    box.current.style.height = "auto"
    box.current.style.height = `${Math.min(box.current.scrollHeight, 150)}px`
  }, [input])

  const submit = () => {
    if (!input.trim() || isLoading) return
    onSend(input.trim())
    setInput("")
  }

  return (
    <div className="flex items-end gap-3 bg-[#12151a] border border-white/20 rounded-2xl p-3 transition-all focus-within:border-primary/60 focus-within:shadow-[0_0_0_3px_rgba(255,138,61,0.15)] shadow-lg shadow-black/20">
      <textarea
        ref={box}
        value={input}
        maxLength={1000}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            submit()
          }
        }}
        aria-label="Message FEAST"
        placeholder="What would you like to cook?"
        className="flex-1 self-center resize-none bg-transparent focus:outline-none placeholder:text-muted-foreground min-h-6 max-h-[150px] text-base sm:text-sm pl-2"
        rows={1}
      />
      <Button
        onClick={isLoading ? onStop : submit}
        disabled={!isLoading && !input.trim()}
        size="icon"
        className="rounded-xl shrink-0 h-9 w-9 disabled:opacity-40"
        aria-label={isLoading ? "Stop" : "Send message"}
      >
        {isLoading ? <Square className="w-3.5 h-3.5 fill-current" /> : <ArrowUp className="w-4 h-4" />}
      </Button>
    </div>
  )
}
