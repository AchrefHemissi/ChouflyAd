# What the browser receives to show the app

The server does **not** send the finished screens. For `/app`, it sends an almost empty HTML page and a JavaScript
**program**, and that program builds the screens inside the browser. This is called a **single-page application**
(SPA).

## Step by step, when you open `/app`

### 1. The HTML page (about 1.5 KB)
The whole `app.html` (built by Vite into `frontend/dist/`):

```html
<head>
  <title>chouflyAd</title>
  <link rel="stylesheet" href="/assets/app-Bb4o0zVj.css">       <!-- the styles -->
  <script type="module" src="/assets/app-DYJGmWWJ.js"></script>  <!-- the program -->
</head>
<body>
  <div id="root"></div>   <!-- empty: nothing to see yet -->
</body>
```

No sidebar, no button, no ad: just an empty box and links to other files.

### 2. The files it points to
| File | About | What it is |
|---|---|---|
| `react-….js` | 220 KB | the React library |
| `app-….js` | 215 KB | our code: every screen, the wizard, the studio (compiled from `frontend/src/`) |
| `i18n-….js` | 110 KB | all the texts in French, English and Arabic |
| `app-….css` | 75 KB | the look: colors, layout, fonts |

Their names contain a fingerprint of their content, so browsers keep them for a year and download them only once
per version (see [nginx.md](nginx.md)). They are also compressed (gzip) on the way.

### 3. The program asks for the data, as JSON
Our code starts and calls the API, for example `GET /api/projects`:

```json
[{"id": "20261206-231803-c74a8b", "name": "Untitled ad", "status": "draft", "photo": "uploads/product_320a31e0.png"}]
```

That's only data, no HTML.

### 4. React builds the screen in the browser
React takes the data and creates the HTML elements itself inside `<div id="root">`: the sidebar, the list of ads,
the buttons. That's when you see the app. Clicking around changes the `#hash` and React redraws the screen
(see [pages-and-routing.md](pages-and-routing.md)), with no new page from the server.

### 5. The media
Images and videos come last, from `/files/<ad>/…`, when a screen shows them.

```
browser                                  server
  │── GET /app ─────────────────────────►  empty HTML page
  │── GET /assets/app-….js, .css ───────►  the program + styles (kept a year)
  │   (the program starts)
  │── GET /api/projects ────────────────►  data (JSON)
  │   (React draws the screen)
  │── GET /files/<ad>/photo.png ────────►  images, videos
```

## Old app vs new app
- **The same model:** the old app also had an empty `app.html`, with `web/js/app.js` building the screens by
  writing HTML text into the page (`innerHTML`), and data from the same API.
- **What React changes:** *how* the screens are built (components instead of hand-written HTML strings), not *what*
  the browser receives.
- **The exception:** the public pages (`/`, `/terms`, `/privacy`) are real HTML with their content inside; a small
  script only switches the language.

## Words to know
| Word | Meaning |
|---|---|
| SPA (single-page application) | one page loaded once; JavaScript redraws the screens |
| Server-side rendering | the opposite: the server sends complete HTML for every screen |
| DOM | the elements on the page (buttons, texts…) as the browser holds them; JavaScript can add and change them |
| Bundle | the JavaScript files Vite builds from many source files |
| JSON | a plain text format for data, what the API answers with |
