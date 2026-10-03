/** Koşu sonunda kiracıyı emekliye ayırır (kapasite yeri boşalır). Setup yarıda kalsa da çalışır. */
import { existsSync } from "node:fs"
import { test as teardown } from "@playwright/test"

import { loadRun, retireTenant } from "./support.ts"

teardown("koşunun kiracısını askıya al", () => {
  if (!existsSync("e2e/.auth/run.json")) return
  retireTenant(loadRun().slug)
})
