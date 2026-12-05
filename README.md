# NoteWise-AI-Study-Assistant

## AI Study Assistant – Learn From Your Notes

A web app project for helping students study from their notes. It is built with
Flask, HTML, CSS and JavaScript, with local PDF extraction and text-based
retrieval. Summaries, quizzes, flashcards and chat work without an external AI
service.

> The project includes automated tests for PDF handling, local note processing,
> quiz scoring and Supabase storage behavior. The tests use temporary PDFs and
> controlled local doubles; live Supabase access is not verified by the suite.

## Project layout

```text
AI Study Assistant/
├── app.py
├── backend/
│   ├── __init__.py
│   ├── app.py
│   ├── chapter_service.py
│   ├── document_store.py
│   ├── flashcard_routes.py
│   ├── flashcard_service.py
│   ├── flashcard_services.py
│   ├── local_study_fallback.py
│   ├── pdf_service.py
│   ├── quiz_performance_service.py
│   ├── quiz_routes.py
│   ├── quiz_service.py
│   ├── quiz_services.py
│   ├── rag_routes.py
│   ├── rag_services.py
│   ├── student_session.py
│   ├── summary_routes.py
│   ├── summary_service.py
│   ├── summary_services.py
│   └── upload_routes.py
├── database/
│   ├── __init__.py
│   ├── quiz_attempt_store.py
│   ├── schema.sql
│   └── supabase_client.py
├── generated/
│   └── .gitkeep
├── rag/
│   ├── __init__.py
│   ├── answering.py
│   ├── chunking.py
│   ├── document_retriever.py
│   ├── embeddings.py
│   ├── exceptions.py
│   ├── gemini_client.py
│   ├── local_qa.py
│   ├── qa_chain.py
│   ├── retrieval_types.py
│   └── vector_store.py
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── main.js
├── templates/
│   ├── base.html
│   ├── chat.html
│   ├── dashboard.html
│   ├── flashcards.html
│   ├── index.html
│   ├── performance.html
│   ├── quiz.html
│   ├── summary.html
│   └── upload.html
├── tests/
│   ├── test_app.py
│   ├── test_pdf_upload.py
│   ├── test_flashcards.py
│   ├── test_performance.py
│   ├── test_quiz.py
│   ├── test_rag.py
│   └── test_summary.py
├── .vscode/
│   └── settings.json
├── uploads/
│   └── .gitkeep
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## What each file and folder is for

- `backend/` — Python code for the Flask web application.
- `app.py` — Root-level launcher that starts the Flask app defined in
  `backend/app.py`; it does not duplicate routes or services.
- `backend/__init__.py` — Marks `backend` as a Python package.
- `backend/app.py` — Creates the Flask app, configures sessions, and serves the
  eight frontend pages.
- `backend/pdf_service.py` — Validates PDF uploads, extracts text with PyMuPDF,
  and identifies pages that may need OCR.
- `backend/chapter_service.py` — Detects explicit chapter headings in extracted
  PDF text and keeps their page ranges.
- `backend/document_store.py` — Saves, lists and reads PDFs under the
  student-session folder using server-generated document IDs.
- `backend/upload_routes.py` — Provides the PDF upload API and JSON responses.
- `backend/student_session.py` — Identifies the current anonymous student session.
- `backend/flashcard_routes.py` — Validates chapter-based flashcard requests.
- `backend/flashcard_service.py` — Extracts selected chapter text and validates
  generated front/back cards.
- `backend/flashcard_services.py` — Creates and reuses the local flashcard
  service.
- `backend/local_study_fallback.py` — Builds transparent, extractive summaries,
  quiz questions and flashcards from PDF text.
- `backend/rag_routes.py` — Validates chatbot questions and returns grounded answers.
- `backend/rag_services.py` — Creates and reuses the configured RAG services.
- `backend/quiz_routes.py` — Validates requests to generate a chapter-based quiz.
- `backend/quiz_performance_service.py` — Aggregates quiz history into totals,
  averages, chapter results and chart data.
- `backend/quiz_service.py` — Extracts selected chapter text and validates
  four-option questions and answer explanations.
- `backend/quiz_services.py` — Creates and reuses the local quiz service.
- `backend/summary_routes.py` — Lists a student's PDFs, returns chapter choices
  and validates summary requests.
- `backend/summary_service.py` — Extracts the selected document/chapter and
  validates the structured study summary.
- `backend/summary_services.py` — Creates and reuses the local summary
  service.
- `tests/test_app.py` — Checks that frontend pages, static assets and API routes
  are connected to the Flask application.
- `tests/test_pdf_upload.py` — Exercises extraction, OCR warnings, validation,
  file storage and student-session separation.
- `tests/test_flashcards.py` — Checks chapter-only generation, front/back
  validation, OCR errors and student isolation.
- `tests/test_rag.py` — Checks local retrieval, citation validation and chat
  routes.
- `tests/test_quiz.py` — Checks chapter-only generation, four-option question
  validation, server-side scoring, save failures and student isolation.
- `tests/test_performance.py` — Checks performance aggregation, session
  isolation, missing Supabase setup and database query behavior.
- `tests/test_summary.py` — Checks chapter selection, student isolation,
  OCR-required errors and local summary output.
- `.vscode/settings.json` — Selects the Python virtual-environment manager for
  VS Code; it contains no project credentials.
- `templates/` — HTML pages Flask displays in the browser.
- `templates/base.html` — Shared sidebar, top bar and page layout.
- `templates/index.html` — Home / welcome page.
- `templates/dashboard.html` — Student dashboard and empty learning overview.
- `templates/upload.html` — PDF upload form and extracted-text display.
- `templates/summary.html` — PDF/chapter selectors and generated study summary.
- `templates/quiz.html` — PDF/chapter selectors, answer choices, score and review.
- `templates/flashcards.html` — PDF/chapter selectors, animated card and navigation.
- `templates/chat.html` — Notes-grounded chat interface with source references.
- `templates/performance.html` — Quiz totals, average score, chart, chapter
  averages and recent results.
- `static/css/` — Styles that control the site's appearance.
- `static/css/style.css` — Shared responsive styles, colors and components.
- `static/js/` — JavaScript files for browser interactions.
- `static/js/main.js` — Mobile navigation, PDF upload/extraction, text copying,
  chatbot requests with source references, chapter summaries, quiz scoring and
  flashcard navigation.
- `uploads/` — Holds uploaded files at `uploads/<student-id>/<document-id>.pdf`.
  The student ID is a random ID in the signed browser session. Files are
  excluded from Git.
- `uploads/.gitkeep` — Keeps the otherwise-empty uploads folder in Git.
- `rag/` — Retrieval-Augmented Generation (RAG) components.
- `rag/__init__.py` — Marks `rag` as a Python package.
- `rag/answering.py` — Shared response types and the notes-not-found message.
- `rag/chunking.py` — Splits extracted PDF pages into overlapping text chunks
  and preserves document and page numbers.
- `rag/embeddings.py` — Turns chunks and questions into normalized
  Sentence Transformers vectors for the legacy vector-search implementation.
- `rag/vector_store.py` — Saves and searches vectors using FAISS.
- `rag/document_retriever.py` — Indexes only the current student's PDFs and
  finds the closest chunks with page references.
- `rag/gemini_client.py` — Legacy external text-generation adapter retained
  for compatibility; the current application does not call it.
- `rag/local_qa.py` — Searches PDF chunks locally using word overlap and
  returns matching note sentences with page references.
- `rag/qa_chain.py` — Connects retrieval to extractive answers and validates
  source references.
- `rag/retrieval_types.py` — Shared type for page-aware retrieval results.
- `rag/exceptions.py` — Defines clear, reportable RAG service errors.
- `database/` — Supabase connection and database-related code.
- `database/__init__.py` — Marks `database` as a Python package.
- `database/supabase_client.py` — Creates a server-side Supabase client using
  the private service-role key from `.env`.
- `database/quiz_attempt_store.py` — Saves quiz attempts and loads the current
  student's history from Supabase.
- `database/schema.sql` — Creates the quiz-attempt table, validation rules,
  index and row-level security setting.
- `generated/` — Place for generated outputs such as temporary study materials.
  Generated files are excluded from Git.
- `generated/.gitkeep` — Keeps the otherwise-empty generated folder in Git.
- `.env.example` — Names the credentials the app will need. Copy it to `.env`
  and fill in your own values; do not share or commit `.env`.
- `.gitignore` — Prevents credentials, local Python files, uploads, and generated
  files from being added to Git.
- `requirements.txt` — Lists the Python packages the project will use.
- `README.md` — This guide to the project and its files.

## System architecture

The browser renders Flask templates and uses `static/js/main.js` to call the
JSON API. Flask routes validate input and pass work to local services:

```text
Browser (HTML, CSS, JavaScript)
  └── Flask pages and JSON routes
      ├── PDF upload ── PyMuPDF extraction ── local student/document folders
      ├── Summary, MCQ, flashcards ── selected PDF chapter ── local extractive processing
      ├── Chat ── page-aware chunks ── local keyword retrieval ── quoted note passages
      └── Quiz attempts ── server-side scoring ── Supabase quiz_attempts table
```

The main API connections are `POST /api/documents`,
`GET /api/summaries/documents`, `GET /api/summaries/chapters`,
`POST /api/summaries`, `POST /api/quizzes`, `POST /api/quizzes/attempts`,
`POST /api/flashcards`, `POST /api/chat`, and `GET /api/performance`.

Uploaded PDFs are stored on the Flask server's local filesystem. Supabase stores
quiz attempts only. The study features do not require an external AI service.
Supabase credentials stay on the Flask server; the browser never receives the
service-role key. Student separation currently uses a random ID in Flask's
signed session cookie, not a user account. Configure a stable
`FLASK_SECRET_KEY` and do not treat this anonymous-session model as production
authentication.

## Run the app in the VS Code terminal

1. Open **Terminal → New Terminal** in VS Code.
2. Create and activate a virtual environment in PowerShell:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use the VS Code terminal's Command Prompt
   profile and run `.venv\Scripts\activate.bat`.

3. Install the project dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and edit the copy:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `FLASK_SECRET_KEY` to a random secret. To save quiz results, also
   configure Supabase:

   - In the Supabase dashboard, open **SQL Editor**, run `database/schema.sql`,
     and copy the project URL to `SUPABASE_URL`.
   - Add the server-side **service_role** key to
     `SUPABASE_SERVICE_ROLE_KEY`. Keep this secret out of browser JavaScript
     and never use it as a frontend key.
   You can generate one with:

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Keep `.env` private; it is ignored by Git.

5. Start Flask and open the local address:

   ```powershell
   python app.py
   ```

   The existing module entry point also works from the project root:
   `python -m backend.app`. Visit `http://127.0.0.1:5000/upload` and select a
   PDF.

## Feature documentation

### PDF upload and extraction

The browser sends the chosen file as `multipart/form-data` to
`POST /api/documents`. Flask checks that a file was selected, the name ends in
`.pdf`, the PDF signature is present, and the file is at most 25 MB. PyMuPDF
opens the PDF and reads selectable text from each page. The backend then saves
the original PDF under:

```text
uploads/<anonymous-student-id>/<document-id>.pdf
```

Both IDs are generated by the server; a browser cannot choose another
student's folder or path. The response includes the document ID, page count,
extracted text, and any warning. The upload page displays the text as plain
text, not HTML.

If a page contains an image but no selectable text, it is identified as needing
OCR. The PDF is still saved, but this feature does not perform OCR. Empty or
blank pages are reported clearly; password-protected, damaged, oversized and
non-PDF files are rejected with an error message.

This starter has no student login. A signed, random browser session is used as
the student workspace, so it is suitable for local development—not a
multi-user production deployment. Set a strong `FLASK_SECRET_KEY`; add real
authentication before exposing student documents to multiple users. These
uploads are stored on the local filesystem, not in Supabase. Quiz results are
stored in Supabase against the anonymous student ID in the signed browser
session; real accounts and authentication are still future work.

All study content is processed locally by the Flask application. The app does
not send uploaded PDF text or chat questions to an external AI service.

### How RAG answers questions

1. **Upload notes.** The app extracts text page by page and stores the PDF in
   the current student's folder.
2. **Make chunks.** The retriever splits each uploaded page into overlapping
   pieces. Each piece keeps its document ID, filename and page number.
3. **Search locally.** Python text processing ranks the chunks by matching
   meaningful words in the question against the PDF text. No embedding model
   download is needed.
4. **Show source text.** The chat displays matching sentences exactly as they
   appear in the notes, with filename and page references. It does not invent
   an explanation or pretend a language model generated the answer.
5. **Handle missing information.** If the notes contain no matching text, the
   app says: “I couldn't find that information in your uploaded notes.”

The chat endpoint is `POST /api/chat` with JSON such as
`{"question":"What does photosynthesis do?","history":[{"role":"user","content":"What is photosynthesis?"}]}`.
The `history` field is optional and accepts up to 12 recent user/assistant
messages. The browser keeps the visible conversation in `sessionStorage` for
the current tab session and sends only the latest six messages with each
question. Use **Clear chat** to remove it. The endpoint searches only PDFs in
the current signed student session; prior chat text helps with context but
cannot replace evidence from retrieved notes.

### Generate a chapter summary

The **Notes summary** page lists PDFs saved in the current student session.
After a PDF is selected, the app extracts its text and looks for lines such as
`Chapter 1: Introduction` to offer chapter choices with page ranges. **Entire
document** is always available; if no explicit chapter headings are found,
that is the only choice. Scanned pages need OCR before they can be summarized.

The summary endpoint accepts `POST /api/summaries` with
`{"document_id":"<uploaded-id>","chapter_id":"chapter-1"}` (use `"all"` for the
whole PDF). The backend re-reads only that student's selected PDF and locally
extracts statements, important points and clearly phrased definitions. The
result is labeled as extractive: it uses the notes' wording and does not
generate a paraphrase. Selections above 100,000 characters are rejected with a
message to choose a chapter instead of silently truncating the source.

### Generate and score an MCQ quiz

The **MCQ quiz** page uses the same student-owned PDF and chapter selectors as
the summary page. It sends `document_id` and `chapter_id` to `POST /api/quizzes`.
The backend builds up to five questions from the selected text. Answer choices
are statements copied from the notes; the question asks which statement is
about a selected topic. Students choose one answer per question;
the browser sends their choices to `POST /api/quizzes/attempts`. Flask scores
them against keyed HMAC digests of the correct options stored in the signed
session and saves the result to Supabase before returning the score and
explanation review. Correct options are not sent to the browser until after
submission. Local quiz generation requires at least four distinct statements
so it can build four source-based answer choices. It returns fewer questions
when the selected text supports fewer distinct topics.

If a document has no detectable chapter heading, students can still make a quiz
from the entire document. Scanned PDFs require OCR. Selections above 100,000
characters are rejected with a prompt to choose a chapter instead.

### Track quiz performance

After a student submits a quiz, the backend saves the attempt ID, anonymous
student ID, PDF and chapter labels, question count, correct count, percentage,
and completion time in Supabase. `GET /api/performance` reads only the current
student's records and returns total attempts, average score, chapter-wise
averages, a score chart series and the latest 20 results. The **Quiz
performance** page displays these as responsive cards, a chart, chapter
progress bars and recent attempt history.

The database client uses `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`; the key
stays on the Flask server. Run `database/schema.sql` in the Supabase SQL Editor
before starting the app. Row-level security is enabled on `quiz_attempts`.
Without credentials or the table, quiz results are not reported as saved and
the API returns a clear error.

### Generate and review flashcards

The **Flashcards** page shares the uploaded-PDF and chapter selectors. It sends
`document_id` and `chapter_id` to `POST /api/flashcards`; the backend extracts
only that selection and builds up to ten cards locally. Each card has a question or
important term on the front and a short, clear answer on the back. The response
is checked for the expected number of unique, non-empty front/back pairs before
display. Students flip cards, move with Previous/Next, or jump to a card using
the numbered navigation. Questions and answers must come only from the selected
notes. Cards use the exact wording of one readable source statement, and the
actual number depends on the selected text. OCR and large-selection handling
match the quiz feature.

## Demonstrate with a sample PDF

Generate a small text-based PDF from the activated VS Code terminal:

```powershell
python -c "import pymupdf; doc = pymupdf.open(); page = doc.new_page(); page.insert_text((72, 72), 'Chapter 1: Cells\nThe cell membrane controls what enters and leaves the cell.\nThe nucleus stores genetic information and directs cell activities.\nCytoplasm is the fluid where chemical reactions take place.\nMitochondria release energy from food.\nRibosomes build proteins.'); page = doc.new_page(); page.insert_text((72, 72), 'Chapter 2: Photosynthesis\nPhotosynthesis is how plants make glucose from water and carbon dioxide using light.\nChlorophyll is a green pigment in chloroplasts that absorbs light energy.\nOxygen is released as a by-product.\nGlucose stores chemical energy for the plant.\nPhotosynthesis mainly occurs in leaves.'); doc.save('sample-notes.pdf'); doc.close()"
```

Start the app, open the upload page, choose `sample-notes.pdf`, and click
**Upload and extract text**. The extracted sentence and a document ID should
appear below the form. Open **Notes summary**, choose the PDF and its detected
chapter, then generate a study guide. It should show a short summary, detailed
notes, important points and key definitions. Open **AI study chat** and ask
what photosynthesis does; the answer should quote relevant notes and include
the PDF filename and page number.

Open **MCQ quiz**, choose the PDF and chapter, generate the five questions,
select one answer for each, and check the score to see explanations.
With Supabase configured, open **Quiz performance** to see the saved attempt,
average score, chapter results and score chart.
Open **Flashcards**, choose the PDF and **Entire document** to provide enough
material for ten distinct cards. Try flipping cards with the card itself,
Previous/Next, or the numbered navigation.

All four study features run locally without an external AI service. To test
chat's no-answer behavior, ask something that the uploaded PDF doesn't explain;
the app should say it couldn't find that information instead of guessing.

## Automated testing

Run the complete test suite from the project root:

```powershell
python -m unittest discover -s tests -v
```

The tests cover page rendering, static assets and registered API routes; upload
validation and extraction (including empty, scanned, invalid and oversized
PDFs); local retrieval, citations, no-answer behavior and chat history;
chapter-only summary, quiz and flashcard generation; invalid inputs and
malformed generated data; server-side quiz scoring; performance aggregation
and Supabase pagination; and simulated Supabase failures.

The suite uses temporary PDFs and a fake Supabase client. It runs without
sending study materials to external services. It does not verify whether your
Supabase project is reachable or whether `database/schema.sql` has been run
there. Configure Supabase only if you want quiz attempts saved remotely.

Optional local checks:

```powershell
python -m pip check
node --check static\js\main.js
```

## Future enhancements

- Add real student authentication and account-based document ownership.
- Move PDF uploads and durable vector indexes to managed object storage.
- Add OCR processing for scanned PDFs instead of only explaining the requirement.
- Persist chat history, summaries and flashcard sets across devices.
- Populate the main dashboard with the student's live library and activity data.
- Add production deployment configuration, rate limiting, monitoring and backups.
- Add an optional integration-test profile for a dedicated Supabase test
  project.

## GitHub and demo checklist

- Keep `.env` and real student PDFs out of Git; `.gitignore` excludes local
  credentials, uploads, generated files and Python environments.
- Commit `.env.example`, source code, tests, documentation and
  `database/schema.sql`; replace example values only in your private `.env`.
- Generate `sample-notes.pdf` locally using the demo command above rather than
  committing personal course material.
- For a demo with persistent quiz results, run the schema in Supabase first.
  Without Supabase configuration, quiz scores cannot be stored remotely; the
  local study features still work.
