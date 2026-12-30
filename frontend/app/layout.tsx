import type { Metadata, Viewport } from "next"
import { Lobster_Two, Outfit, Playfair_Display } from "next/font/google"
import "./globals.css"

const outfit = Outfit({ subsets: ["latin"], variable: "--font-outfit" })
const playfair = Playfair_Display({ subsets: ["latin"], variable: "--font-playfair" })
const lobster = Lobster_Two({ subsets: ["latin"], weight: "700", variable: "--font-lobster-two" })

export const metadata: Metadata = {
  title: "FEAST: AI recipe assistant",
  description: "Chat about what's in your fridge and get real recipes that respect your allergies.",
}

export const viewport: Viewport = { themeColor: "#050608" }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${outfit.variable} ${playfair.variable} ${lobster.variable} font-sans antialiased`}>{children}</body>
    </html>
  )
}
