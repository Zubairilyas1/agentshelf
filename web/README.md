# AgentRank Lab website

React 19 + TypeScript + Vite + Tailwind 4 + Recharts. Owner: Abdullah. Rules: ../RULES.md §1, §7.

```bash
npm ci            # exact versions from package-lock.json (Node 24.x)
npm run dev       # http://localhost:5173 (proxies /api -> http://127.0.0.1:8000)
npm run gen:types # regenerate src/api/schema.d.ts from the running API
npm run build     # must pass before every PR
```
