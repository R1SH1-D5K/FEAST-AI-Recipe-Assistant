import type { Preferences, Recipe, RecipeCard } from "./types"

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "")

export interface ChatRequest {
  message: string
  history: { role: "user" | "assistant"; content: string }[]
  preferences: Preferences
  open_recipe_id: string | null
  shown_recipe_ids: string[]
}

export interface ChatHandlers {
  text: (piece: string) => void
  recipes: (cards: RecipeCard[]) => void
  recipe: (recipe: Recipe) => void
  preferences: (preferences: Preferences) => void
  status: (status: { tool: string }) => void
}

/** Send one message and hand each server-sent event to its handler. Throws on failure. */
export async function streamChat(body: ChatRequest, on: ChatHandlers, signal: AbortSignal) {
  const response = await fetch(`${API}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  })
  if (response.status === 429) throw new Error("That was a lot of messages. Please wait a minute and try again.")
  if (!response.ok || !response.body) throw new Error("FEAST couldn't answer that. Please try again.")

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ""
  while (true) {
    const { done, value } = await reader.read()
    if (done) throw new Error("The connection dropped before the answer finished.")
    buffer += value
    const blocks = buffer.split("\n\n")
    buffer = blocks.pop() ?? ""
    for (const block of blocks) {
      const match = block.match(/^event: (\w+)\ndata: ([\s\S]*)$/)
      if (!match) continue
      const [, event, raw] = match
      const data = JSON.parse(raw)
      if (event === "done") return
      if (event === "error") throw new Error(data.message)
      if (event in on) on[event as keyof ChatHandlers](data as never)
    }
  }
}

export async function getRecipe(id: string): Promise<Recipe> {
  const response = await fetch(`${API}/api/recipes/${encodeURIComponent(id)}`)
  if (!response.ok) throw new Error("Couldn't load that recipe. Please try again.")
  return response.json()
}
