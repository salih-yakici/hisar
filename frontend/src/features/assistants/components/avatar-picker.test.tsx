import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { AvatarPicker, checkAvatarFile } from "./avatar-picker"

describe("avatar seçici", () => {
  it("hazır avatar tıklama ve ok tuşuyla seçilir", async () => {
    const onPreset = vi.fn()
    render(
      <AvatarPicker
        value="preset:bot-lacivert"
        seed="x"
        name="İK"
        onPreset={onPreset}
        onUpload={() => {}}
        onReset={() => {}}
      />
    )
    const radios = screen.getAllByRole("radio")
    expect(radios).toHaveLength(40)
    expect(radios[0]).toHaveAttribute("aria-checked", "true")
    await userEvent.click(radios[5])
    expect(onPreset).toHaveBeenLastCalledWith("bot-mesaj-turkuaz")
    radios[0].focus()
    await userEvent.keyboard("{ArrowRight}")
    expect(onPreset).toHaveBeenLastCalledWith("bot-turkuaz")
  })

  it("dosya türü ve boyutu yüklemeden önce denetlenir", async () => {
    expect(await checkAvatarFile(new File(["<svg/>"], "a.svg", { type: "image/svg+xml" }))).toMatch(/PNG, JPEG/)
    const big = new File([new Uint8Array(1024 * 1024 + 1)], "a.png", { type: "image/png" })
    expect(await checkAvatarFile(big)).toMatch(/1 MB/)
  })
})
