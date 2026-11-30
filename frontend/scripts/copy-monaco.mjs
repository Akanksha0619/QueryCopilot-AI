// Serve Monaco from this app instead of the default third-party CDN.
import { cpSync, existsSync } from "node:fs";
const source = "node_modules/monaco-editor/min/vs";
if (existsSync(source)) cpSync(source, "public/monaco/vs", { recursive: true });
