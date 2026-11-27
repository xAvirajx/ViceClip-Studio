---
name: react-bits
description: Register the @react-bits shadcn registry and install TypeScript + Tailwind animated UI components from reactbits.dev into any React, Vite, or Next.js project.
---

# React Bits Global Component Installer (`@react-bits`)

Use this skill whenever building or upgrading UI in a **React + TypeScript + Tailwind CSS** project (Vite, Next.js, Remix, etc.) that benefits from high-craft animated text, backgrounds, micro-interactions, or interactive UI components from [React Bits](https://reactbits.dev) (`https://github.com/DavidHDev/react-bits`).

Local full-source reference clone: `%USERPROFILE%\AI_Toolkit\repos\react-bits`
Global MCP server: `shadcn` (`npx shadcn@latest mcp`)

---

## Step 1: Ensure `components.json` Exists & Register `@react-bits`

Check the frontend project root for `components.json`:
1. If `components.json` does **not** exist yet and the project uses Tailwind CSS + shadcn conventions, initialize it (`npx shadcn@latest init -y`) or create `components.json` following the project's Tailwind/path aliases.
2. Add or merge the `@react-bits` registry entry into `"registries"` in `components.json`:

```json
{
  "registries": {
    "@react-bits": "https://reactbits.dev/r/{name}.json"
  }
}
```

Preserve all existing keys in `components.json` (`$schema`, `style`, `rsc`, `tsx`, `tailwind`, `aliases`, other `registries`, etc.).

---

## Step 2: Discover & Install TypeScript + Tailwind (`TS-TW`) Components

Prefer the **TS-TW** variants so components match TypeScript + Tailwind cleanly without extra CSS dialect drift.

### Via `shadcn` CLI:
```bash
npx shadcn@latest add @react-bits/<ComponentName>-TS-TW
```

Examples:
```bash
npx shadcn@latest add @react-bits/BlurText-TS-TW
npx shadcn@latest add @react-bits/SplitText-TS-TW
npx shadcn@latest add @react-bits/Magnet-TS-TW
npx shadcn@latest add @react-bits/Aurora-TS-TW
npx shadcn@latest add @react-bits/SpotlightCard-TS-TW
```

### Via `shadcn` MCP (when active):
Use `shadcn` MCP registry search/view/install tools against `@react-bits` to browse exact component slugs (`*-TS-TW`) before installing.

### Local Source Lookup:
You can inspect all available React Bits component implementations, props, and dependencies locally inside:
`%USERPROFILE%\AI_Toolkit\repos\react-bits\src\ts-tailwind\`

---

## Step 3: Post-Install Verification
After adding any `@react-bits/*` component:
1. Verify required peer packages (e.g., `gsap`, `motion`, `framer-motion`, `ogl`, `three`, `lucide-react`) were installed in `package.json`.
2. Run the project's typecheck and build (`npm run build` / `tsc --noEmit`) to confirm zero errors.
