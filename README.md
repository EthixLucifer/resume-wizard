# Resume Wizard

Resume Wizard fills a reusable resume template with a selected profile and project evidence. A FastAPI service serves the prebuilt Next.js interface, the LangGraph workflow and both downloads on one origin. This release is intended for a single private workspace.

## Start on this Mac

Open **Start Resume Wizard.command**, then visit [Resume Wizard](http://127.0.0.1:8765). If the service is already running, just open the link. The launcher uses the prepared Python environment and the private LibreOffice copy in the adjacent work directory when available. Press Control-C in the server terminal to stop it.

1. Choose **Switch profile → Create profile**. Give each person a distinct label and password. Enter the person's contact details, skills, education, qualifications and additional sections. Use **Project Hub** to add your shared professional and personal projects once. The sample profile is open for testing and uses fictional example projects. Personal profiles exclude those examples.
2. Choose **New resume** and check the selected profile. Paste a job description or upload a text PDF, DOCX or UTF-8 TXT file. The size limit is 5 MB and the text limit is 30,000 characters. Scanned PDFs require OCR first.
3. Check the extracted requirements and any location or seniority constraints. Add only skills you can substantiate. Your answers steer the draft. Outstanding gaps stay in the separate report.
4. Keep, remove or swap projects. **Replace removed** preserves the projects you kept. **Re-pick all** excludes the previous choices. **Reset pool** makes them eligible again. A project added manually is specific to the run unless you save it to the library.
5. Click a summary, skills row, bullet or personal project name to edit it. Apply or leave the field to save and render the new proof. Select a bullet for move, add and remove controls. Check copilot changes individually. Verify names, dates, qualifications, metrics and implied claims before sharing. Models can make mistakes.
6. Use **Auto-fit to 1 page** if necessary. If the content still exceeds the page, shorten it in the editor. Both downloads are blocked until the PDF has one page. Reopen saved runs from **My resumes**. Changes to the original profile apply to future sessions.

## Two people, one shared Project Hub

- **My profile** holds each person's individual information. Under **My work experience**, use **Edit my role** to override the company, role or dates on any professional project. Blank values inherit the shared defaults. Existing resumes retain their previous values.
- **Project Hub** is shared across this workspace. Project names, descriptions, impacts, technology stacks, repository links and default work details are shared. A change or deletion affects future selections for everyone. Click **Refresh** to see someone else's latest edits. GitHub imports also go into this hub. A project added manually during selection stays in that resume unless you check **Save to shared Project Hub**.
- **My resumes**, recent resumes, review checkpoints, drafts, downloads and usage totals follow the active profile. Earlier sessions are matched to the original profile in their stored checkpoint. Earlier sample runs stay with the sample profile. Deleting a profile makes its history inaccessible, without deleting shared projects. This action does not purge historical checkpoints.
- **Switch profile** opens another profile in the current tab. Labels are visible to everyone with workspace access. Password protection is enabled by default in the creation form. An open profile can be selected by anyone in the workspace. A protected profile requires its own password. Sign out before handing over a device. Profile sessions expire after 12 hours or when the server restarts. There is no email recovery service.
- **Sharing across devices** requires one common backend or a common Supabase database. Two independent SQLite installations have separate project stores. This Mac starts on loopback only. For a private second device, the server owner can set `APP_PASSWORD` in the server environment and provide a private HTTPS reverse proxy to the same local service. Another option for a friend with an existing authorized SSH account on the host is to run `ssh -N -L 8765:127.0.0.1:8765 USER@HOST` on their device and open `http://127.0.0.1:8765` while the tunnel is running. Share access only with trusted people. Keep Gemini and database keys on the server.
- **Existing Supabase installations** should reapply `supabase/schema.sql` before running this release. It adds password and employment fields to the profile and a profile reference to each session. The SQL is repeatable. Local SQLite needs no manual migration.

## Template behavior

The supplied Overleaf PDF was processed once. The sanitized template in `backend/templates/overleaf.pdf` retains its original page geometry, vector background and dividers. Old text, annotations, links and metadata were removed. The native Word companion in `backend/templates/overleaf.docx` was prepared from the sample's dimensions and typography. It has reusable paragraph slots for contact details, headings, roles, stack lines, bullets and skill groups. There is no Markdown resume generation or dependency on Overleaf at runtime.

Each run clones and fills these slots using the chosen profile, approved project records and structured draft. The source files remain untouched. Names, company and role metadata, dates, education, certifications, links and base skills come from the selected records. The original order is retained with a summary and certifications when populated. Dividers move with the sections. Text length and different installed fonts can change line breaks compared with the original sample.

LibreOffice converts the populated Word file in a temporary isolated user profile. The converted content fills a copy of the supplied PDF layout. The preview shows a rendering of the resulting PDF with clickable edit regions. The first pass reduces spacing and margins within the limits in `backend/template_config.json`. Up to two optional compaction requests follow. pypdf checks the result. If LibreOffice is absent, the application labels the substitute PDF proof. Only the PDF page count is verified in that case. Native Word can repaginate across machines. Use the PDF for fixed pagination.

## Usage and cost

Click **Usage** for the current resume's calls. **My resumes** shows totals per session. The server emits structured `resume_usage` events with call and cumulative totals, plus totals on saves, fitting and exports. This includes model retries with usage metadata and copilot suggestions even if dismissed. Ordinary manual edits and downloads require no model tokens. Prompts, API keys and resume text are omitted from these log events.

The default model is Gemini 3.1 Flash-Lite. The [standard text rates](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite) used here are USD per million tokens. Input includes cached tokens. Output includes [reported thinking tokens](https://ai.google.dev/api/generate-content). The estimate is

    ((input - cached) × 0.25 + cached × 0.025 + output × 1.50) / 1,000,000

A synthetic run with one copilot request returned 6,167 input and 1,995 output tokens, with no cached tokens. Its estimated cost was $0.00453425. The copilot call alone accounted for $0.000749. Actual usage varies by job and edits. Free-tier allowances, discounts, timeouts with no response, storage fees and taxes may change your bill. A failed connection cannot supply token data. Check your provider's dashboard to reconcile charges.

## Portable setup

Python 3.12 and LibreOffice Writer are recommended. The static interface is bundled in the release archive. From the extracted project directory run

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
chmod 600 .env
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Set `GEMINI_API_KEY` in the server's .env before starting for AI features. The prepared Mac launcher reads a private file outside the package unless a project .env exists. Replace the exposed chat key in [Google AI Studio](https://aistudio.google.com/api-keys) and restart the server after updating the configuration. Never use a NEXT_PUBLIC variable for secrets. Local mode uses exact-term extraction, overlap ranking and source text without making model calls. It cannot perform free-form rewrites. Set SOFFICE to an absolute executable path if detection fails. To use an OpenAI-compatible provider, set CHAT_URL to the full chat completions URL, CHAT_KEY, MODEL and all three rates.

For a source checkout or UI changes, use Node 24 and run

```sh
cd frontend
npm ci
npm run build
npm run check
cd ..
```

Restart the API after building. To build the container, set up a private .env, leave SOFFICE blank for the bundled LibreOffice, and use

```sh
docker build -t resume-wizard .
docker run --rm -p 127.0.0.1:8765:8000 --env-file .env -v wizard-data:/data resume-wizard
```

## Storage and access

By default SQLite stores the library, usage and LangGraph checkpoints in .data, or DATA_DIR if configured. The prepared launcher keeps them under work/resumes alongside the project. Back up that directory to retain history. For Supabase, run `supabase/schema.sql` in the SQL editor, optionally followed by `supabase/seed.sql`. Set SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and DATABASE_URL together. Use a direct or session-mode PostgreSQL connection with TLS and permission to initialize the private wizard_graph schema. The application uses supabase-py for data and PostgresSaver for the interrupt checkpoints. The local SQLite history is separate. Optional GitHub import reads up to 100 recent public repositories per username. Set GITHUB_TOKEN server-side for authenticated API access.

Run one service instance and keep it on loopback. For any private network deployment set a strong APP_PASSWORD and use a TLS reverse proxy with the original Host header. The Basic authentication username is wizard. The workspace password and profile passwords serve separate purposes. Everyone with workspace access, including users of the open sample profile, can manage the shared Project Hub. Profile passwords restrict personal records through the app. The backend administrator controls the underlying database and backups. Model-enabled sessions send role text, notes, skills, relevant project evidence and editable draft text to the configured provider. Identity and education fields are excluded from model payloads. Avoid sensitive information in free-text fields.

## Verification

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Tests use an isolated database and synthetic inputs. They check three file formats, approval flow, exclusion and reset behavior, manual projects, profile isolation, per-person role overrides, shared project updates, legacy session ownership, Word and PDF links, locked skills, overflow, cost arithmetic and malformed-response retries. With LibreOffice installed the tests exercise real conversion. To verify a configured provider, use the sample profile and sample job, inspect Usage after each step, then compare the exported proof and resume totals against the server logs.
