import { defineConfig } from "@playwright/test";
// Run against the Compose stack with LLM_PROVIDER=mock: docker compose up --build, then npm run e2e
export default defineConfig({ testDir: "./e2e", use: { baseURL: "http://localhost:3000", permissions: ["clipboard-read", "clipboard-write"] } });
