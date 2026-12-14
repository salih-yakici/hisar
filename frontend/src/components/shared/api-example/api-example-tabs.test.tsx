import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useState } from "react"
import { describe, expect, it } from "vitest"

import { ApiExampleTabs } from "./api-example-tabs"

const SIMPLE = { curl: "curl basit", python: "python basit", typescript: "ts basit" }
const pre = (label: string) => document.querySelector(`pre[aria-label="${label}"]`)
const ADVANCED = { curl: "curl gelişmiş", python: "python gelişmiş", typescript: "ts gelişmiş" }

function Host() {
  const [on, setOn] = useState(false)
  return <ApiExampleTabs examples={on ? ADVANCED : SIMPLE} advanced={{ checked: on, onChange: setOn }} />
}

describe("ApiExampleTabs", () => {
  it("üç sekme; kod blokları Terminal · Python · TypeScript etiketli", async () => {
    render(<ApiExampleTabs examples={SIMPLE} />)
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["curl", "Python", "TypeScript"])
    expect(pre("Terminal")).toHaveTextContent("curl basit")
    await userEvent.click(screen.getByRole("tab", { name: "Python" }))
    expect(pre("Python")).toHaveTextContent("python basit")
    await userEvent.click(screen.getByRole("tab", { name: "TypeScript" }))
    expect(pre("TypeScript")).toHaveTextContent("ts basit")
    expect(screen.queryByRole("switch")).not.toBeInTheDocument()
  })

  it("gelişmiş anahtarı örneği parametreli hâle geçirir", async () => {
    render(<Host />)
    expect(pre("Terminal")).toHaveTextContent("curl basit")
    await userEvent.click(screen.getByRole("switch", { name: "Gelişmiş parametrelerle" }))
    expect(pre("Terminal")).toHaveTextContent("curl gelişmiş")
  })
})
