import "@testing-library/jest-dom/vitest"
import { cleanup } from "@testing-library/react"
import { afterEach } from "vitest"

// Vitest globals kapalı: Testing Library otomatik temizlemez, her testten sonra DOM boşaltılır
afterEach(() => cleanup())
