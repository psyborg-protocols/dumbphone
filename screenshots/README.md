# Golden frames — how each one is made

**The recipes live in [`firmware/tests/golden/scenes.txt`](../firmware/tests/golden/scenes.txt)**,
one line per frame (`name  panel|window  harness flags`). From `firmware/`:

```sh
just golden-check            # render every scene, compare with the PNGs here
just golden-check chat menu  # just those scenes
just golden-update           # re-render, rewrite only the frames that changed
just check                   # unit tests + golden-check (what CI runs)
```

What makes them reproducible on any machine:

- **The clock is frozen** at 20:36 in shot mode.
- **The chat data is pinned** to `firmware/fixtures/chats.sample.json` (invented names, including
  a Hebrew + emoji row) through `DUMBPHONE_CHAT_DATA`. A private `host/data/chats.json` never
  reaches a golden frame; run the simulator normally to see your own chats.
- **Panel frames compare exactly.** They are LVGL's software render, bit-identical across
  machines. **Window frames allow ±1 per channel**: they scale the panel into the bezel through
  SDL, and SDL versions round that scale differently.

A failing frame leaves its render and a diff mask in `firmware/build-host/golden-diff/`. Every
rewritten PNG is a visible change: look at it before committing.

Panel frames (320×480 device pixels):

| Frame | State |
|---|---|
| `home` | the real HOME screen (wallpaper + widgets; UNREAD counts the sample chats) |
| `chat` / `family` / `unread` / `favorites` / `archived` | Messaging, category strip cycled 0..4 |
| `chat-hebrew` | `--key down 8` selects the Hebrew row (RTL + emoji) |
| `key-down` / `tap-row3` / `swipe-scroll` / `swipe-chat` | selection by key, tap, drag, sideways swipe |
| `lock-from-chat` | END ×2 from the chat list |
| `menu` / `menu-calls` / `menu-settings` / `menu-grid` / `menu-grid-maps` / `swipe-menu` | main menu, both styles |
| `callhist-from-menu` | CALLS category, CENTER |
| `settings` / `settings-grid` / `speeddials` / `heldpress` / `callhist` / `contacts` / `lock` / `stub` | each page as built |
| `speeddials-cycled` / `heldpress-cycled` | one CENTER press on the first row |
| `speeddial-mom` / `call-key` | T9 1 and CALL from HOME |
| `heldpress-action` | SHOULDER-L held 700 ms on HOME (seeded to New Message) |
| `options-home` / `options-menu` / `options-callhist` / `options-exec` / `options-grid` | the SHOULDER-L sidebar, open and executed |
| `browser-viewport` | a live capture of the web viewport: not reproducible, not checked |

Composed frames (bezel + panel, `--scale 1`): `window-chat`, `window-menu`, `window-chat-digit-5`
(the 5 key held). These are the only check on the **host display backend**
(`host/src/hal_sdl_display.c`: region compose/present, scaling, held keys) and on `bezel.c`.

**Adding a frame:** add a line to `scenes.txt`, run `just golden-update <name>`, look at the PNG,
and commit it with `git add -f`. The home-directory repo ignores `*.png` globally, so a plain
`git add` silently skips it.
