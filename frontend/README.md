# RAG Assistant — Frontend

The web interface for the [RAG backend](../backend/README.md): upload your documents and ask questions about
them. Built with **React 19**, **TypeScript** and **Vite**. The interface is in Bulgarian.

---

## Features

- **Accounts:** register, log in and log out. A new password needs at least 8 characters and at most 72 bytes
  (about 36 Cyrillic letters).
- **Documents:** upload one `.docx` or `.pdf` at a time (drag and drop or file picker), search your documents
  by name, and delete them after a confirmation.
- **Clear upload errors:** separate messages for duplicate names and for invalid or damaged files.
- **Chat:** answers appear as they are generated and are shown as Markdown.
- **Search scope:** search all your documents or only the ones you select.
- **Sources:** each answer can show the retrieved passages, with file name, section, chunk number and
  similarity score.
- **Stop and regenerate:** stop an answer while it is being generated, or ask for a new answer to the last
  question.
- **Saved history:** the conversation is stored on the server, so it is the same in every browser. You can
  clear it from the chat page.
- **Status:** the top bar shows whether the backend is reachable.

The **Statistics**, **History** and **Settings** pages are placeholders and don't do anything yet.

---

## Getting started

You need **Node.js** `^20.19.0` or `>=22.12.0` (the versions Vite requires) and npm.
The [backend](../backend/README.md#getting-started) should be running on `http://127.0.0.1:8000`.

From the `frontend/` folder:

```bash
npm install
```

```bash
npm run dev
```

Open the address Vite prints, usually <http://localhost:5173>.

### Connecting to the backend

By default the app sends requests to `/api`. The Vite server forwards them to `http://127.0.0.1:8000` and
removes the `/api` prefix (see `vite.config.ts`). It allows up to 3 minutes for a response.

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_URL` | `/api` | Base address of the backend, used instead of the proxy. |

The value is read when Vite starts or builds the app. If you host the built files somewhere else, either set
`VITE_API_URL` when building or configure your web server to forward `/api` to the backend.

---

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Starts the development server. |
| `npm run build` | Type-checks and builds the app into `dist/`. |
| `npm run preview` | Serves the built app locally. |
| `npm run lint` | Runs ESLint. |

---

## Project structure

```text
frontend/
├── public/                  # Favicon
├── src/
│   ├── main.tsx             # Entry point
│   ├── App.tsx              # Routes and the layout behind login
│   ├── index.css            # Styles
│   ├── api/
│   │   ├── client.ts        # Backend requests, including answer streaming
│   │   └── authToken.ts     # Saving and expiry of the login token
│   ├── context/
│   │   ├── AuthContext.tsx  # Login state
│   │   └── RagContext.tsx   # Documents, search scope and chat
│   ├── pages/               # Chat, Documents, Login, Register and the placeholders
│   ├── components/          # Sidebar, top bar, chat, upload and document components
│   └── types/               # Shared TypeScript types
├── index.html
└── vite.config.ts           # Development server and /api proxy
```

---

## How it works

- **Routes:** `/login` and `/register` are public. `/chat`, `/documents`, `/statistics`, `/history` and
  `/settings` need a login. Any other address leads to the chat.
- **Login token:** kept in `localStorage`, so it survives reloads and is shared between tabs. An expired
  token, or a `401` response to a request that sent it, logs you out.
- **Streaming:** `fetch` reads the NDJSON stream from `POST /query/stream`. Stop closes the connection, and
  the backend then stops generating.
- **Several tabs:** the chat reloads when a tab gets focus again. While another tab is generating an answer,
  it checks for updates every 3 seconds.
- **Search scope:** your selected documents are remembered in the browser. The chat always retrieves 3
  chunks per question.

The page loads its font from Google Fonts. Without an internet connection, the browser uses a fallback font.
