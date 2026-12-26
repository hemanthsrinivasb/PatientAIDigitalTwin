# What is left to implement

Status on 25 December 2026. The platform itself (patient, provider and admin portals, API, database) is
built. This file covers the redesign in progress and the items still open from before.

The redesign has two goals:

1. Show the patient as a real, animated person that matches their age and gender, instead of the line figure.
2. Make the screens inside the application modern, animated and responsive, with light and dark mode.
   The landing page keeps its current design.

## Where the redesign stands

| Part | State |
|---|---|
| 18 human models (6 age groups; female, male, neutral) | Built and checked by eye |
| Movement: breathing, blinking, looking at the pointer, waving, turning, zoom to a finding | Wave, zoom to a finding, dragging and skin tones checked in a browser |
| Showing the person in the application | **Done.** Twin page and patient home; line figure is the fallback without WebGL (checked) |
| Light and dark colours | Done, every main screen looked at in both themes |
| Switch between light and dark | **Done.** Top bar switch and Settings (light / dark / same as device) |
| New navigation, animations and phone layout | **Done** |
| Tests after the redesign | Lint, type check, production build and all 34 browser tests passed then; the newest results are under "Seven new features" |

## Done in the redesign (25 December 2026)

- `Human` replaces `Figure` on the twin page (`features/twin.tsx`) and patient home (`features/provider.tsx`), with the
  patient's age and gender. Patients viewing themselves get the skin tone choice (`own`), kept in that browser only.
- 18 portraits in `frontend/public/avatars/portraits/`. `Avatar` (`components/avatar.tsx`): portrait for patients,
  initials for staff, used in the patient list, the patient record header, the twin card and the top bar.
- Every finding was checked on all 18 models: each sits on the right body part. The throat point sits just under the chin.
- The line figure crashed the light pages (a canvas cannot read CSS colour variables). Fixed in `components/figure.tsx`.
- `lib/theme.tsx`: follows the system by default, remembers a choice, applied in `<head>` before the page paints,
  and the new theme spreads out as a circle from the button pressed (View Transitions; instant where unsupported
  or with reduced motion). Landing page unchanged in light mode and readable in dark.
- Floating sidebar that shrinks to icons (remembered); bottom bar with four main pages and More on a phone.
- Pages rise in; slow moving colour background; cards glow under the pointer and come in one after another; buttons,
  tabs and switches spring on press; large greeting and counting numbers on home pages; timeline line draws itself
  and events appear while scrolling; livelier Copilot bubbles and a "thinking" indicator with stage and dots;
  shimmer while loading, a tick that draws itself in success messages, friendlier empty states.
- Reduced motion: everything above stops or becomes instant (CSS rule, `MotionConfig`, still 3D picture, no count-up).
- Admin tables turn into one card per row below 640 px. Small buttons and icon buttons are at least 44 px on touch screens.
- New browser tests `e2e/redesign.spec.ts` (theme, avatars by age and gender, 3D person and findings, navigation,
  admin cards) and every screen is now also checked at 768 px.
- The temporary `src/app/studio/` page and `e2e-studio.mjs` are removed. To make portraits again after a model rebuild,
  the camera settings for the face are in git history (`e2e-studio.mjs`, mode `face`).
- Browser tests need the app started with `scripts\start.ps1 -ForTests`, which turns the API rate limits off.
  Otherwise the many sign-ins and page loads meet the refresh limit (120 a minute per address, HTTP 429).

## Second pass: less generic (25 December 2026)

- (The shader background from this pass was replaced on 26 December, see "The living atlas" below.)
- Removed what read as generated: the gradient greeting text, pointer glow and soft shadow on every card, cards that
  rose in one after another, and the floating colour blobs. Panels are flat with a 1 px edge and less rounding.
- Load time of the twin page, measured on this computer against the production build: the 3D person is ready
  about 1.4 s after opening on a first visit and 1.0 s on a later one. It downloads about 1.4 MB for one person
  (model and textures) and 3.7 MB for the whole page. Over a slow connection this will be several seconds; the line
  figure shows while it loads.

## Seven new features (25 December 2026)

| Feature | Where |
|---|---|
| Tap where it hurts: mark places on the person or from a list, with severity. The marks count towards the suggested specialty, and the doctor sees them in the briefing. A chest mark set to severe gives the emergency advice | `features/body.tsx`, `lib/avatar/body.ts`, `app/agents/symptoms.py` |
| The twin over time: a year slider with play. The person has the age of that year; results, diagnoses and medicines are the ones known then. Undated records are shown under Now only | `features/twin.tsx` |
| What changed since the last visit: on the twin page (list, and points on the body) and in the briefing | `features/changes.tsx`, `GET /patients/{id}/changes` |
| Medicine orders: prescribed medicines only, followed from placed to delivered. Pay on delivery, or a demo UPI code that holds plain text and cannot take money. The new pharmacist role runs the desk and never sees the health record | `features/pharmacy.tsx`, `app/api/v1/pharmacy.py` |
| Nearby doctors by specialty on OpenStreetMap, with directions in Google Maps | `features/nearby.tsx`, `app/integrations/places.py` |
| Guide, bottom right: opens pages and sections and explains the platform. Fixed rules in the browser, no language model, nothing is sent | `components/guide.tsx`, `lib/guide.ts` |
| Motion that answers an action: ripple on the body, pulsing changes, order progress, map pins, section jumps, chat | `globals.css` and the files above |

- Doctors no longer register themselves. The administrator adds them under Users and then verifies the licence.
- Database: migration `0003` adds three tables and the pharmacist role. The development database was backed up to
  `backups/`, the backup was restored once as a test, and no row count changed. Other installations: run `scripts\setup.ps1`
  again, or `alembic upgrade head` in `backend`.
- An existing database has no pharmacist yet. Add one under Users, Add staff account. New demo data includes `pharmacist@demo.local`.
- Found and fixed on the way: a document uploaded while the list was still loading for the first time did not appear until a
  reload (any save could be affected; `renew` in `lib/session.tsx`); finding markers could sit in the corner with reduced motion.
- To build without touching a running site, set `NEXT_DIST` to another folder name.

Checked: API 68 passed; pipeline and console 411 passed, 4 failed (they need a language model key); lint, types and production
build; one real map search; the new screens by eye, each in at least one of light, dark, desktop and phone; tapping, the
year player and section jumps with motion on. Browser tests: 54 of 55 passed in the last full run.

- [ ] That one failure was a React start-up error (#418) on the sign-in page. It passed when repeated, and 80 more page loads
      did not show it again. The cause is not known. React draws the page again when it happens.
- [ ] Location from a real device is not tested, only a refused location and a typed place.
- [ ] Map results are thinner than Google's, because volunteers enter them. The free OpenStreetMap servers are for light use;
      for many users, set `OVERPASS_URL` and `NOMINATIM_URL` to your own or a paid service, and change the map picture host too.
- [ ] Real payments, medicine prices and stock are not connected. The pharmacist types the total.

## The living atlas: full redesign (26 December 2026)

One idea carries the look: Meridian surveys a body the way a map surveys the globe. Contour rings and meridian lines are
drawn on the real 3D person, with a scan line passing over them. Everything around it stays quiet.
Nothing changed in the backend, `lib/api.ts`, `lib/session.tsx`, `lib/types.ts`, routes or permissions.

| Part | Where |
|---|---|
| Contour lines and scan on the existing 3D person. Survey, natural, or following the pointer | `lib/avatar/scan.ts`, `lib/avatar/stage.ts`, `components/human.tsx` (`scan`, `focus`, `bare`) |
| Landing: the body fills the first screen, the year slider moves its findings, and one report line travels to the arm while you scroll | `app/page.tsx` |
| Sign in and register beside the scanned body | `components/auth-frame.tsx` |
| Colours, Mona Sans headings, panels, plain ruled sections, buttons, tabs | `app/globals.css`, `components/ui.tsx` |
| Sidebar, phone bar, faint meridian lines behind the pages (replaces the tissue shader) | `components/shell.tsx`, `components/field.tsx` |
| Home for each role, the twin (Natural / Scan switch), and calmer rows on the other screens | `features/*.tsx` |

- Dark panels carry `data-theme="dark"`, so they stay dark in the light theme and their colours still have the right contrast.
- Mint means confirmed or live, pink means look here. Do not use either as decoration.
- New package `@fontsource-variable/mona-sans`, served from this site. `@fontsource-variable/schibsted-grotesk` was removed.

Checked: types, lint and production build. Every page of all nine roles and the signed-out pages at 1440, 1024, 768, 390 and
340 px for sideways scrolling and script errors. Main screens by eye, in a mix of light and dark, desktop, tablet and phone sizes,
motion on and reduced, and without 3D. Landing page first load 262 kB (258 kB before). Browser tests: 54 of 55 in each of three
full runs; no test was changed. One failure was a timeout that passed on repeat, two were the React #418 error below.

- Fixed on the way: with reduced motion and no 3D, findings on the line figure did not move when the year changed (`components/figure.tsx`).
- [ ] React error #418 on the sign-in page, when typing starts while the page is still starting. The version before this redesign
      has it too (2 of 77 loads with test tracing on). It was not seen in 76 loads without tracing. React draws the page again;
      once, in the old version, the typed email was lost. Cause not found.
- [ ] Not every screen was looked at in every width and theme by eye, and the consultation screen was not looked at.

## Left to do: redesign

- [ ] Try the person on a real phone: touch dragging and speed. Only a desktop browser was used.
- [ ] Look at the less used screens (referrals, follow-ups, consultation, records upload, registration) in dark mode
      by eye. They pass the automatic checks, but only the main screens were looked at.

## Still open from before

### Needs something from you

| Item | What is needed |
|---|---|
| AI-written answers | A working language model key in `.env`. The current one is rejected (HTTP 403) |
| Speech-to-text | An address, key and model (`STT_*`) in `backend\.env` |
| Email notifications | A mail server (`SMTP_*`) in `backend\.env` |

After each is set up, it still has to be tested for the first time.

### Not tested yet

- [ ] The Docker files. Docker is not installed on this computer.
- [ ] Microphone recording, and two-step verification in the browser (it is tested through the API).
- [ ] A complete `setup.ps1` run on a clean computer, `test.ps1` as a script, and Windows 10.
- [x] A full run of the test suite (25 December): API 53 passed; pipeline and console 407 passed, 4 failed. The 4 are
      the `test_real_llm_*` tests in `tests/test_sprint2.py`, which need a working language model key (the current one gets HTTP 403).

### Before real patient data

- [ ] HTTPS and `APP_ENV=production`.
- [ ] Encryption of the disk or database. Only uploaded files and two-step verification secrets are encrypted now.
- [ ] A licence check of the doctors imported from the console app, who were marked as verified automatically.
- [ ] A privacy and legal review. HIPAA and GDPR compliance has not been assessed.

### Decisions for you

- [ ] Whether to remove the old console interface (`main.py`, `menus\`). It still works and the website does not need
      it, but `tests\test_menu_flows.py` and `evaluation\console_demo.py` use it.
- [ ] When to commit. None of the web platform or the redesign has been committed yet.

## Good to know

- **Rebuilding the models:** run `frontend/tools/build_avatars.py`; its first lines say what to download. This is needed
  only to change how the people look. The downloads are in a temporary folder and may be gone after a restart.
  A rebuild that clears `public/avatars` also removes the portraits.
- **Licence:** the models, clothes, hair and skins come from MakeHuman and are public domain (CC0).
- **New packages:** `three` (3D graphics) and `leaflet` (map), already in `frontend/package.json`.

## Copilot without a language model (25 December 2026)

With no key, or a key the server refuses, the copilot lists matching records: keyword search (BM25) and meaning
search (vectors) combined by rank fusion, re-ordered by the re-ranker when it is available, then the database
records for the question's topic. Meaning search used to add its 20 nearest records however unrelated; now a
record found only by meaning is listed when its cosine distance is at most 0.72 or the re-ranker scores it at
least -9 (`LISTING_MAX_DISTANCE`, `LISTING_MIN_RERANK`, `LISTING_LIMIT` in `utils/config.py`). Keyword matches
always count. Each listed record says how it was found. Tests: `tests/test_record_listing.py`.
