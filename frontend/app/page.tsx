"use client"

import { useEffect, useRef, useState } from "react"
import { ChatInput } from "@/components/chat-input"
import { ChatMessage } from "@/components/chat-message"
import { Header } from "@/components/header"
import { PreferencesBar } from "@/components/preferences-bar"
import { WelcomeScreen } from "@/components/welcome-screen"
import { getRecipe, streamChat } from "@/lib/api"
import { NO_PREFERENCES, type Message, type Preferences, type RecipeCard } from "@/lib/types"

const SAVED = "feast.preferences"
const newId = () => Math.random().toString(36).slice(2)

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([])
  const [preferences, setPreferences] = useState<Preferences>(NO_PREFERENCES)
  const [status, setStatus] = useState("")
  const [busy, setBusy] = useState(false)
  const request = useRef<AbortController | null>(null)
  const scroller = useRef<HTMLElement>(null)
  const follow = useRef(true)

  // Restrictions survive a reload, so nobody has to repeat an allergy.
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(SAVED) ?? "null")
      if (saved) setPreferences({ ...NO_PREFERENCES, ...saved })
    } catch {}
  }, [])

  const savePreferences = (next: Preferences) => {
    setPreferences(next)
    try {
      localStorage.setItem(SAVED, JSON.stringify(next))
    } catch {}
  }

  useEffect(() => {
    const el = scroller.current
    if (el && follow.current) el.scrollTo({ top: messages.length ? el.scrollHeight : 0 })
  }, [messages, status])

  const start = () => {
    request.current?.abort()
    request.current = new AbortController()
    follow.current = true
    setBusy(true)
    return request.current
  }

  const finish = (controller: AbortController) => {
    if (request.current !== controller) return
    setBusy(false)
    setStatus("")
  }

  const update = (id: string, change: (m: Message) => Partial<Message>) =>
    setMessages((all) => all.map((m) => (m.id === id ? { ...m, ...change(m) } : m)))

  const send = async (text: string, past: Message[] = messages) => {
    const controller = start()
    const reply: Message = { id: newId(), role: "assistant", content: "" }
    setStatus("Thinking")
    setMessages([...past, { id: newId(), role: "user", content: text }, reply])
    try {
      await streamChat(
        {
          message: text,
          history: past.filter((m) => m.content && !m.retry).slice(-12)
            .map(({ role, content }) => ({ role, content: content.slice(0, 6000) })),
          preferences,
          open_recipe_id: past.findLast((m) => m.recipe)?.recipe?.id ?? null,
          shown_recipe_ids: past.flatMap((m) => m.cards?.map((c) => c.id) ?? []).slice(-60),
        },
        {
          text: (piece) => {
            setStatus("")
            update(reply.id, (m) => ({ content: m.content ? m.content + piece : piece.trimStart() }))
          },
          recipes: (cards) => update(reply.id, () => ({ cards })),
          recipe: (recipe) => update(reply.id, () => ({ recipe })),
          preferences: savePreferences,
          status: ({ tool }) => setStatus(tool === "search_recipes" ? "Searching recipes" : "Working on it"),
        },
        controller.signal,
      )
    } catch (error) {
      if (!controller.signal.aborted) {
        update(reply.id, () => ({ content: error instanceof Error && error.name !== "TypeError"
          ? error.message : "I can't reach the FEAST server. Please try again shortly.", retry: text }))
      }
    } finally {
      finish(controller)
    }
  }

  const retry = (id: string, text: string) => {
    const index = messages.findIndex((m) => m.id === id)
    send(text, messages.slice(0, Math.max(0, index - 1)))
  }

  // Opening a card needs no AI call: it is instant and shows the exact recipe.
  const openCard = async (card: RecipeCard) => {
    const controller = start()
    try {
      const recipe = await getRecipe(card.id)
      if (controller.signal.aborted) return
      follow.current = false
      const question = newId()
      setMessages((all) => [
        ...all,
        { id: question, role: "user", content: `Show me ${card.title}` },
        { id: newId(), role: "assistant", content: `Here's **${card.title}**. Ask me about any step, swap or timing.`, recipe },
      ])
      requestAnimationFrame(() => document.getElementById(question)?.scrollIntoView({ block: "start" }))
    } catch {
      setMessages((all) => [...all, { id: newId(), role: "assistant", content: "Couldn't load that recipe. Please tap it again." }])
    } finally {
      finish(controller)
    }
  }

  const stop = () => {
    request.current?.abort()
    setBusy(false)
    setStatus("")
    setMessages((all) => all.filter((m) => m.role === "user" || m.content || m.cards || m.recipe))
  }

  const newChat = () => {
    stop()
    follow.current = true
    setMessages([])
  }

  return (
    <div className="h-dvh flex flex-col">
      {messages.length > 0 && <Header onNewChat={newChat} />}
      <main
        ref={scroller}
        onScroll={(e) => {
          const el = e.currentTarget
          follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
        }}
        className="flex-1 overflow-y-auto"
      >
        <div className="max-w-3xl mx-auto min-h-full flex flex-col">
          {messages.length === 0 ? (
            <WelcomeScreen onPick={(text) => send(text)} />
          ) : (
            <div className="px-4 py-6 space-y-6" aria-live="polite" aria-busy={busy}>
              {messages.map((m) => (
                <div key={m.id} id={m.id} className="scroll-mt-4">
                  <ChatMessage message={m} preferences={preferences} busy={busy}
                    onSelect={openCard} onRetry={(text) => retry(m.id, text)} />
                </div>
              ))}
              {status && <p className="sm:pl-11 text-sm text-muted-foreground animate-pulse">{status}…</p>}
            </div>
          )}
        </div>
      </main>
      <div className="shrink-0 px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] border-t border-white/5">
        <div className="max-w-3xl mx-auto space-y-2.5">
          <PreferencesBar value={preferences} onChange={savePreferences} />
          <ChatInput onSend={(text) => send(text)} onStop={stop} isLoading={busy} />
          <p className="text-[11px] text-center text-muted-foreground">
            FEAST uses AI and can make mistakes. Check labels for allergies. Don&apos;t share private details; free AI providers may keep chats.
          </p>
        </div>
      </div>
    </div>
  )
}
