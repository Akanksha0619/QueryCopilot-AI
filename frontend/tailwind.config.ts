import type { Config } from "tailwindcss";

const token = (name: string) => `hsl(var(--${name}) / <alpha-value>)`;
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: { extend: { colors: {
    background: token("background"), foreground: token("foreground"), card: token("card"),
    muted: token("muted"), "muted-foreground": token("muted-foreground"), border: token("border"),
    primary: token("primary"), "primary-foreground": token("primary-foreground"),
    success: token("success"), danger: token("danger"), warning: token("warning"),
    "surface-raised": token("surface-raised"), "surface-soft": token("surface-soft"),
  } } },
};
export default config;
