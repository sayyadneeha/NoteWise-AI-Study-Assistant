const menuToggle = document.querySelector("[data-menu-toggle]");
const sidebar = document.querySelector("#sidebar");
const scrim = document.querySelector("[data-close-menu]");

function closeMenu() {
  if (!sidebar || !menuToggle || !scrim) return;
  sidebar.classList.remove("open");
  scrim.classList.remove("visible");
  menuToggle.setAttribute("aria-expanded", "false");
}

if (menuToggle && sidebar && scrim) {
  menuToggle.addEventListener("click", () => {
    const isOpen = sidebar.classList.toggle("open");
    scrim.classList.toggle("visible", isOpen);
    menuToggle.setAttribute("aria-expanded", String(isOpen));
  });
  scrim.addEventListener("click", closeMenu);
  sidebar.querySelectorAll("a").forEach((link) => link.addEventListener("click", closeMenu));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeMenu();
  });
}

const fileInput = document.querySelector("[data-file-input]");
const filePreview = document.querySelector("[data-file-preview]");
const dropZone = document.querySelector("[data-drop-zone]");
const uploadButton = document.querySelector("[data-upload-submit]");
const uploadStatus = document.querySelector("[data-upload-status]");
const extractedResult = document.querySelector("[data-extracted-result]");
const extractedText = document.querySelector("[data-extracted-text]");
const documentMeta = document.querySelector("[data-document-meta]");
const toast = document.querySelector("[data-toast]");
let toastTimer;
const maxPdfBytes = 25 * 1024 * 1024;

function showToast(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("visible"), 3500);
}

function formatFileSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function clearFileSelection() {
  if (!fileInput || !filePreview) return;
  fileInput.value = "";
  filePreview.replaceChildren();
  filePreview.hidden = true;
  if (uploadButton) uploadButton.hidden = true;
}

function setUploadStatus(message, state) {
  if (!uploadStatus) return;
  uploadStatus.textContent = message;
  uploadStatus.classList.toggle("error", state === "error");
  uploadStatus.classList.toggle("warning", state === "warning");
  uploadStatus.hidden = false;
}

function previewFile(file) {
  if (!filePreview || !uploadButton) return;
  filePreview.replaceChildren();
  filePreview.hidden = true;
  uploadButton.hidden = true;
  if (uploadStatus) uploadStatus.hidden = true;
  if (extractedResult) extractedResult.hidden = true;
  if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
    showToast("Please choose a PDF file.");
    if (fileInput) fileInput.value = "";
    return;
  }
  if (file.size > maxPdfBytes) {
    showToast("This preview accepts PDFs up to 25 MB.");
    if (fileInput) fileInput.value = "";
    return;
  }

  const badge = document.createElement("span");
  badge.className = "preview-pdf";
  badge.textContent = "PDF";
  const details = document.createElement("div");
  details.className = "preview-copy";
  const name = document.createElement("strong");
  name.textContent = file.name;
  const size = document.createElement("span");
  size.textContent = `${formatFileSize(file.size)} · selected locally`;
  details.append(name, size);
  const remove = document.createElement("button");
  remove.className = "preview-remove";
  remove.type = "button";
  remove.textContent = "Remove";
  remove.setAttribute("aria-label", `Remove ${file.name}`);
  remove.addEventListener("click", clearFileSelection);
  filePreview.replaceChildren(badge, details, remove);
  filePreview.hidden = false;
  uploadButton.hidden = false;
}

if (fileInput) {
  fileInput.addEventListener("change", () => previewFile(fileInput.files[0]));
}

if (dropZone && fileInput) {
  ["dragenter", "dragover"].forEach((eventName) => {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((eventName) => {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.remove("drag-over");
    });
  });
  dropZone.addEventListener("drop", (event) => {
    const file = event.dataTransfer.files[0];
    if (!file) return;
    try {
      const transfer = new DataTransfer();
      transfer.items.add(file);
      fileInput.files = transfer.files;
    } catch {
      showToast("This browser cannot preview dropped files. Use the Choose PDF button instead.");
      return;
    }
    previewFile(file);
  });
}

if (uploadButton && fileInput && uploadStatus && extractedResult && extractedText && documentMeta) {
  uploadButton.addEventListener("click", async () => {
    const file = fileInput.files[0];
    if (!file) {
      setUploadStatus("Choose a PDF before uploading.", "error");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    uploadButton.disabled = true;
    uploadButton.textContent = "Uploading and extracting...";
    setUploadStatus("Uploading your PDF and extracting selectable text...", "loading");

    try {
      const response = await fetch("/api/documents", {
        method: "POST",
        body: formData,
      });
      let result;
      try {
        result = await response.json();
      } catch {
        throw new Error("The server returned an unreadable response. Please try again.");
      }
      if (!response.ok) {
        throw new Error(result.error || "The PDF could not be uploaded.");
      }

      extractedText.textContent = result.text || "No selectable text was extracted.";
      documentMeta.textContent = `${result.filename} · ${result.page_count} page(s) · Document ID ${result.document_id}`;
      extractedResult.hidden = false;
      if (result.warning) {
        setUploadStatus(result.warning, "warning");
      } else {
        setUploadStatus("PDF uploaded and text extracted successfully.", "success");
      }
      clearFileSelection();
    } catch (error) {
      setUploadStatus(error.message || "The PDF could not be uploaded. Please try again.", "error");
    } finally {
      uploadButton.disabled = false;
      uploadButton.innerHTML = 'Upload and extract text <span aria-hidden="true">→</span>';
    }
  });
}

const copyTextButton = document.querySelector("[data-copy-text]");
if (copyTextButton && extractedText && uploadStatus) {
  copyTextButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(extractedText.textContent);
      setUploadStatus("Extracted text copied to the clipboard.", "success");
    } catch {
      setUploadStatus("The browser could not copy the text. Select it and copy it manually.", "error");
    }
  });
}

const chatForm = document.querySelector("[data-chat-form]");
const chatInput = document.querySelector("[data-chat-input]");
const chatNotice = document.querySelector("[data-chat-notice]");
const chatMessages = document.querySelector("[data-chat-messages]");
const chatWelcome = document.querySelector("[data-chat-welcome]");
const chatClearButton = document.querySelector("[data-chat-clear]");
const CHAT_HISTORY_KEY = "notewise-chat-history-v1";
const CHAT_HISTORY_LIMIT = 40;
let chatHistory = [];

function appendChatMessage(role, text, sources = []) {
  if (!chatMessages) return;
  const message = document.createElement("article");
  message.className = `chat-message ${role === "student" ? "user-message" : "assistant-message"}`;
  const author = document.createElement("span");
  author.className = "message-author";
  author.textContent = role === "student" ? "You" : "NoteWise · from your notes";
  const content = document.createElement("p");
  content.textContent = text;
  message.append(author, content);

  if (sources.length) {
    const sourceList = document.createElement("div");
    sourceList.className = "message-sources";
    sources.forEach((source) => {
      const citation = document.createElement("span");
      citation.className = "message-source";
      citation.textContent = `[${source.source_id}] ${source.filename} · p. ${source.page_number}`;
      sourceList.append(citation);
    });
    message.append(sourceList);
  }
  chatMessages.append(message);
  return message;
}

function isValidChatHistory(history) {
  return Array.isArray(history) && history.length <= CHAT_HISTORY_LIMIT && history.every((item) => (
    item
    && (item.role === "user" || item.role === "assistant")
    && typeof item.content === "string"
    && Array.isArray(item.sources)
    && item.sources.every((source) => (
      source
      && typeof source.source_id === "string"
      && typeof source.filename === "string"
      && Number.isInteger(source.page_number)
      && source.page_number > 0
    ))
  ));
}

function updateChatControls() {
  if (chatClearButton) chatClearButton.disabled = chatHistory.length === 0;
}

function restoreChatHistory() {
  try {
    const savedHistory = sessionStorage.getItem(CHAT_HISTORY_KEY);
    if (!savedHistory) return;
    const parsedHistory = JSON.parse(savedHistory);
    if (!isValidChatHistory(parsedHistory)) {
      throw new Error("The saved conversation has an invalid format.");
    }
    chatHistory = parsedHistory;
    chatHistory.forEach((item) => {
      appendChatMessage(
        item.role === "user" ? "student" : "assistant",
        item.content,
        item.sources,
      );
    });
    if (chatHistory.length && chatWelcome) chatWelcome.hidden = true;
  } catch (error) {
    chatNotice.textContent = `Chat history could not be restored: ${error.message}`;
    chatNotice.hidden = false;
  }
  updateChatControls();
}

function persistChatHistory() {
  updateChatControls();
  try {
    sessionStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(chatHistory));
  } catch (error) {
    chatNotice.textContent = `Chat history could not be saved in this browser session: ${error.message}`;
    chatNotice.hidden = false;
  }
}

document.querySelectorAll("[data-suggestion]").forEach((suggestion) => {
  suggestion.addEventListener("click", () => {
    if (!chatInput) return;
    chatInput.value = suggestion.dataset.suggestion;
    chatInput.focus();
  });
});

if (chatMessages && chatNotice) restoreChatHistory();

if (chatClearButton && chatMessages) {
  chatClearButton.addEventListener("click", () => {
    chatHistory = [];
    chatMessages.replaceChildren();
    if (chatWelcome) chatWelcome.hidden = false;
    updateChatControls();
    try {
      sessionStorage.removeItem(CHAT_HISTORY_KEY);
      if (chatNotice) chatNotice.hidden = true;
    } catch (error) {
      chatNotice.textContent = `Chat history could not be cleared from this browser session: ${error.message}`;
      chatNotice.hidden = false;
    }
  });
}

if (chatForm && chatInput && chatNotice && chatMessages) {
  chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = chatInput.value.trim();
    if (!question) {
      chatNotice.textContent = "Enter a question about your notes.";
      chatNotice.hidden = false;
      return;
    }

    const sendButton = chatForm.querySelector(".send-button");
    if (sendButton) sendButton.disabled = true;
    if (chatWelcome) chatWelcome.hidden = true;
    chatNotice.textContent = "Searching your uploaded notes for relevant passages...";
    chatNotice.hidden = false;
    const pendingMessage = appendChatMessage("student", question);
    const history = chatHistory.slice(-6).map(({ role, content }) => ({
      role,
      content: content.slice(0, 1000),
    }));

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, history }),
      });
      let result;
      try {
        result = await response.json();
      } catch {
        throw new Error("The server returned an unreadable response. Please try again.");
      }
      if (!response.ok) {
        throw new Error(result.error || "Your question could not be answered.");
      }
      if (
        typeof result.answer !== "string"
        || !Array.isArray(result.sources)
        || !result.sources.every((source) => (
          source
          && typeof source.source_id === "string"
          && typeof source.filename === "string"
          && Number.isInteger(source.page_number)
          && source.page_number > 0
        ))
      ) {
        throw new Error("The server returned an invalid answer. Please try again.");
      }
      appendChatMessage("assistant", result.answer, result.sources);
      chatHistory.push(
        { role: "user", content: question, sources: [] },
        {
          role: "assistant",
          content: result.answer,
          sources: result.sources.map(({ source_id, filename, page_number }) => ({
            source_id,
            filename,
            page_number,
          })),
        },
      );
      if (chatHistory.length > CHAT_HISTORY_LIMIT) {
        chatHistory = chatHistory.slice(-CHAT_HISTORY_LIMIT);
      }
      chatInput.value = "";
      chatNotice.hidden = true;
      persistChatHistory();
    } catch (error) {
      if (pendingMessage && pendingMessage.isConnected) pendingMessage.remove();
      if (chatWelcome) chatWelcome.hidden = chatHistory.length > 0;
      chatNotice.textContent = error.message || "Your question could not be answered. Please try again.";
      chatNotice.hidden = false;
    } finally {
      if (sendButton) sendButton.disabled = false;
      chatInput.focus();
    }
  });
}

const summaryForm = document.querySelector("[data-summary-form]");
const summaryDocumentSelect = document.querySelector("[data-summary-document]");
const summaryChapterSelect = document.querySelector("[data-summary-chapter]");
const summarySubmit = document.querySelector("[data-summary-submit]");
const summaryStatus = document.querySelector("[data-summary-status]");
const summaryUploadLink = document.querySelector("[data-summary-upload]");
const summaryResult = document.querySelector("[data-summary-result]");
const summaryTitle = document.querySelector("[data-summary-title]");
const summaryMeta = document.querySelector("[data-summary-meta]");
const summaryShort = document.querySelector("[data-summary-short]");
const summaryDetailed = document.querySelector("[data-summary-detailed]");
const summaryPoints = document.querySelector("[data-summary-points]");
const summaryDefinitions = document.querySelector("[data-summary-definitions]");
const summaryWarning = document.querySelector("[data-summary-warning]");

function setSummaryStatus(message, state = "") {
  if (!summaryStatus) return;
  summaryStatus.textContent = message;
  summaryStatus.classList.toggle("error", state === "error");
  summaryStatus.classList.toggle("warning", state === "warning");
}

function resetSummaryResult() {
  if (summaryResult) summaryResult.hidden = true;
  if (summaryUploadLink) summaryUploadLink.hidden = true;
}

async function readSummaryResponse(response) {
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) {
    throw new Error(result.error || "The summary could not be generated.");
  }
  return result;
}

if (
  summaryForm &&
  summaryDocumentSelect &&
  summaryChapterSelect &&
  summarySubmit &&
  summaryStatus &&
  summaryResult &&
  summaryTitle &&
  summaryMeta &&
  summaryShort &&
  summaryDetailed &&
  summaryPoints &&
  summaryDefinitions &&
  summaryWarning
) {
  let hasDocuments = false;
  let hasChapters = false;
  let chapterRequestId = 0;

  function updateSummarySubmit() {
    summarySubmit.disabled = !(
      hasDocuments &&
      hasChapters &&
      summaryDocumentSelect.value &&
      summaryChapterSelect.value
    );
  }

  async function loadSummaryChapters(documentId) {
    const requestId = ++chapterRequestId;
    hasChapters = false;
    summaryChapterSelect.replaceChildren(new Option("Loading chapters...", ""));
    summaryChapterSelect.disabled = true;
    updateSummarySubmit();
    resetSummaryResult();
    setSummaryStatus("Reading the selected PDF to find chapters...");

    try {
      const response = await fetch(
        `/api/summaries/chapters?document_id=${encodeURIComponent(documentId)}`
      );
      const result = await readSummaryResponse(response);
      if (requestId !== chapterRequestId) return;
      summaryChapterSelect.replaceChildren(
        new Option("Choose a chapter or the entire document", "")
      );
      result.chapters.forEach((chapter) => {
        const pageLabel = chapter.page_start === chapter.page_end
          ? `page ${chapter.page_start}`
          : `pages ${chapter.page_start}–${chapter.page_end}`;
        summaryChapterSelect.add(
          new Option(`${chapter.title} · ${pageLabel}`, chapter.chapter_id)
        );
      });
      hasChapters = result.chapters.length > 0;
      summaryChapterSelect.disabled = !hasChapters;
      setSummaryStatus(
        hasChapters
          ? "Choose a chapter or summarize the entire document."
          : "No selectable text was found in this PDF."
      );
    } catch (error) {
      if (requestId !== chapterRequestId) return;
      summaryChapterSelect.replaceChildren(new Option("Chapters could not be loaded", ""));
      setSummaryStatus(error.message || "The selected PDF could not be read.", "error");
    }
    updateSummarySubmit();
  }

  summaryDocumentSelect.addEventListener("change", () => {
    if (!summaryDocumentSelect.value) {
      chapterRequestId += 1;
      hasChapters = false;
      summaryChapterSelect.replaceChildren(new Option("Select a PDF first", ""));
      summaryChapterSelect.disabled = true;
      resetSummaryResult();
      setSummaryStatus("Choose one of your uploaded PDFs.");
      updateSummarySubmit();
      return;
    }
    loadSummaryChapters(summaryDocumentSelect.value);
  });

  summaryChapterSelect.addEventListener("change", updateSummarySubmit);

  summaryForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const documentId = summaryDocumentSelect.value;
    const chapterId = summaryChapterSelect.value;
    if (!documentId || !chapterId) {
      setSummaryStatus("Choose a PDF and chapter before generating a summary.", "error");
      return;
    }

    resetSummaryResult();
    summaryDocumentSelect.disabled = true;
    summaryChapterSelect.disabled = true;
    summarySubmit.disabled = true;
    summarySubmit.textContent = "Creating your study guide...";
    setSummaryStatus("Extracting the selected notes and generating your study guide...");

    try {
      const response = await fetch("/api/summaries", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_id: documentId, chapter_id: chapterId }),
      });
      const result = await readSummaryResponse(response);
      summaryTitle.textContent = result.chapter_title;
      summaryMeta.textContent =
        `${result.filename} · pages ${result.page_start}–${result.page_end}`;
      summaryShort.textContent = result.short_summary;
      summaryDetailed.textContent = result.detailed_notes;

      summaryPoints.replaceChildren();
      if (result.important_points.length) {
        result.important_points.forEach((point) => {
          const item = document.createElement("li");
          item.textContent = point;
          summaryPoints.append(item);
        });
      } else {
        const item = document.createElement("li");
        item.textContent = "No separate key points were stated in this selection.";
        summaryPoints.append(item);
      }

      summaryDefinitions.replaceChildren();
      if (result.key_definitions.length) {
        result.key_definitions.forEach((definition) => {
          const card = document.createElement("article");
          card.className = "summary-definition";
          const term = document.createElement("strong");
          term.textContent = definition.term;
          const meaning = document.createElement("p");
          meaning.textContent = definition.definition;
          card.append(term, meaning);
          summaryDefinitions.append(card);
        });
      } else {
        const empty = document.createElement("p");
        empty.textContent = "No definitions were clearly stated in this selection.";
        summaryDefinitions.append(empty);
      }

      summaryWarning.textContent = result.warning || "";
      summaryWarning.hidden = !result.warning;
      summaryResult.hidden = false;
      setSummaryStatus(
        result.generation_mode === "local"
          ? result.generation_notice || "This guide uses extracted PDF text."
          : "Your study guide is ready.",
        result.generation_mode === "local" ? "warning" : ""
      );
    } catch (error) {
      setSummaryStatus(error.message || "The summary could not be generated.", "error");
    } finally {
      summaryDocumentSelect.disabled = !hasDocuments;
      summaryChapterSelect.disabled = !hasChapters;
      summarySubmit.textContent = "Generate summary →";
      updateSummarySubmit();
    }
  });

  async function loadSummaryDocuments() {
    try {
      const response = await fetch("/api/summaries/documents");
      const result = await readSummaryResponse(response);
      if (!Array.isArray(result.documents)) {
        throw new Error("The server returned an invalid document list.");
      }
      summaryDocumentSelect.replaceChildren(
        new Option("Choose an uploaded PDF", ""),
        ...result.documents.map(
          (document) => new Option(document.filename, document.document_id)
        )
      );
      hasDocuments = result.documents.length > 0;
      summaryDocumentSelect.disabled = !hasDocuments;
      if (hasDocuments) {
        summaryChapterSelect.replaceChildren(new Option("Select a PDF first", ""));
        setSummaryStatus("Choose one of your uploaded PDFs to see its chapters.");
      } else {
        summaryChapterSelect.replaceChildren(new Option("No PDF selected", ""));
        summaryChapterSelect.disabled = true;
        if (summaryUploadLink) summaryUploadLink.hidden = false;
        setSummaryStatus("You haven't uploaded a PDF yet. Add one to create a summary.");
      }
    } catch (error) {
      summaryDocumentSelect.replaceChildren(new Option("PDFs could not be loaded", ""));
      setSummaryStatus(error.message || "Your uploaded PDFs could not be loaded.", "error");
    }
    updateSummarySubmit();
  }

  loadSummaryDocuments();
}

const quizConfigForm = document.querySelector("[data-quiz-config]");
const quizDocumentSelect = document.querySelector("[data-quiz-document]");
const quizChapterSelect = document.querySelector("[data-quiz-chapter]");
const quizGenerateButton = document.querySelector("[data-quiz-generate]");
const quizStatus = document.querySelector("[data-quiz-status]");
const quizUploadLink = document.querySelector("[data-quiz-upload]");
const quizRun = document.querySelector("[data-quiz-run]");
const quizCountBadge = document.querySelector("[data-quiz-count]");
const quizGenerationNote = document.querySelector("[data-quiz-generation-note]");
const quizTitle = document.querySelector("[data-quiz-title]");
const quizMeta = document.querySelector("[data-quiz-meta]");
const quizAnswerForm = document.querySelector("[data-quiz-answer-form]");
const quizQuestions = document.querySelector("[data-quiz-questions]");
const quizCheckButton = document.querySelector("[data-quiz-check]");
const quizResults = document.querySelector("[data-quiz-results]");
const quizScore = document.querySelector("[data-quiz-score]");
const quizFeedback = document.querySelector("[data-quiz-feedback]");
const quizReview = document.querySelector("[data-quiz-review]");
const quizAgainButton = document.querySelector("[data-quiz-again]");

function setQuizStatus(message, state = "") {
  if (!quizStatus) return;
  quizStatus.textContent = message;
  quizStatus.classList.toggle("error", state === "error");
  quizStatus.classList.toggle("warning", state === "warning");
}

async function readQuizResponse(response) {
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) {
    throw new Error(result.error || "The quiz could not be generated.");
  }
  return result;
}

if (
  quizConfigForm &&
  quizDocumentSelect &&
  quizChapterSelect &&
  quizGenerateButton &&
  quizStatus &&
  quizRun &&
  quizCountBadge &&
  quizTitle &&
  quizMeta &&
  quizAnswerForm &&
  quizQuestions &&
  quizCheckButton &&
  quizResults &&
  quizScore &&
  quizFeedback &&
  quizReview
) {
  let hasDocuments = false;
  let hasChapters = false;
  let chapterRequestId = 0;
  let activeQuiz = null;

  function updateQuizGenerateButton() {
    quizGenerateButton.disabled = !(
      hasDocuments &&
      hasChapters &&
      quizDocumentSelect.value &&
      quizChapterSelect.value
    );
  }

  function updateQuizCheckButton() {
    if (!activeQuiz) {
      quizCheckButton.disabled = true;
      return;
    }
    const formData = new FormData(quizAnswerForm);
    quizCheckButton.disabled = activeQuiz.questions.some(
      (_, index) => !formData.has(`question-${index}`)
    );
  }

  async function loadQuizChapters(documentId) {
    const requestId = ++chapterRequestId;
    hasChapters = false;
    quizChapterSelect.replaceChildren(new Option("Loading chapters...", ""));
    quizChapterSelect.disabled = true;
    updateQuizGenerateButton();
    quizRun.hidden = true;
    activeQuiz = null;
    setQuizStatus("Reading the selected PDF to find chapters...");

    try {
      const response = await fetch(
        `/api/summaries/chapters?document_id=${encodeURIComponent(documentId)}`
      );
      const result = await readQuizResponse(response);
      if (requestId !== chapterRequestId) return;
      quizChapterSelect.replaceChildren(
        new Option("Choose a chapter or the entire document", "")
      );
      result.chapters.forEach((chapter) => {
        const pageLabel = chapter.page_start === chapter.page_end
          ? `page ${chapter.page_start}`
          : `pages ${chapter.page_start}–${chapter.page_end}`;
        quizChapterSelect.add(
          new Option(`${chapter.title} · ${pageLabel}`, chapter.chapter_id)
        );
      });
      hasChapters = result.chapters.length > 0;
      quizChapterSelect.disabled = !hasChapters;
      setQuizStatus(
        hasChapters
          ? "Choose a chapter or the entire document for your quiz."
          : "No selectable text was found in this PDF."
      );
    } catch (error) {
      if (requestId !== chapterRequestId) return;
      quizChapterSelect.replaceChildren(new Option("Chapters could not be loaded", ""));
      setQuizStatus(error.message || "The selected PDF could not be read.", "error");
    }
    updateQuizGenerateButton();
  }

  quizDocumentSelect.addEventListener("change", () => {
    if (!quizDocumentSelect.value) {
      chapterRequestId += 1;
      hasChapters = false;
      quizChapterSelect.replaceChildren(new Option("Select a PDF first", ""));
      quizChapterSelect.disabled = true;
      quizRun.hidden = true;
      activeQuiz = null;
      setQuizStatus("Choose one of your uploaded PDFs.");
      updateQuizGenerateButton();
      return;
    }
    loadQuizChapters(quizDocumentSelect.value);
  });

  quizChapterSelect.addEventListener("change", () => {
    quizRun.hidden = true;
    activeQuiz = null;
    setQuizStatus("Generate a quiz from the selected material.");
    updateQuizGenerateButton();
  });

  quizConfigForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const documentId = quizDocumentSelect.value;
    const chapterId = quizChapterSelect.value;
    if (!documentId || !chapterId) {
      setQuizStatus("Choose a PDF and chapter before generating a quiz.", "error");
      return;
    }

    quizRun.hidden = true;
    quizGenerateButton.disabled = true;
    quizDocumentSelect.disabled = true;
    quizChapterSelect.disabled = true;
    quizGenerateButton.textContent = "Creating your quiz...";
    setQuizStatus("Generating questions from the selected notes...");

    try {
      const response = await fetch("/api/quizzes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_id: documentId, chapter_id: chapterId }),
      });
      const result = await readQuizResponse(response);
      if (
        typeof result.quiz_id !== "string"
        || !Array.isArray(result.questions)
        || result.questions.length < 1
        || result.questions.length > 5
        || result.questions.some((question) => (
          !question
          || typeof question.question !== "string"
          || !Array.isArray(question.options)
          || question.options.length !== 4
          || typeof question.explanation !== "string"
          || Object.hasOwn(question, "correct_option")
        ))
      ) {
        throw new Error("The server returned an invalid quiz. Please try again.");
      }
      activeQuiz = result;
      quizTitle.textContent = result.chapter_title;
      quizCountBadge.textContent =
        `${result.questions.length} ${result.questions.length === 1 ? "question" : "questions"}`;
      if (quizGenerationNote) {
        quizGenerationNote.textContent =
          result.generation_mode === "local" ? result.generation_notice || "" : "";
        quizGenerationNote.hidden = result.generation_mode !== "local";
      }
      quizMeta.textContent =
        `${result.filename} · pages ${result.page_start}–${result.page_end}`;
      quizQuestions.replaceChildren();
      result.questions.forEach((question, questionIndex) => {
        const fieldset = document.createElement("fieldset");
        fieldset.className = "quiz-question";
        const legend = document.createElement("legend");
        legend.textContent = `${questionIndex + 1}. ${question.question}`;
        const options = document.createElement("div");
        options.className = "quiz-option-list";

        question.options.forEach((option, optionIndex) => {
          const label = document.createElement("label");
          label.className = "quiz-option";
          const input = document.createElement("input");
          input.type = "radio";
          input.name = `question-${questionIndex}`;
          input.value = String(optionIndex);
          input.required = true;
          input.addEventListener("change", updateQuizCheckButton);
          const letter = document.createElement("span");
          letter.className = "quiz-option-letter";
          letter.textContent = `${String.fromCharCode(65 + optionIndex)}.`;
          const text = document.createElement("span");
          text.textContent = option;
          label.append(input, letter, text);
          options.append(label);
        });

        fieldset.append(legend, options);
        quizQuestions.append(fieldset);
      });
      quizAnswerForm.reset();
      quizResults.hidden = true;
      quizCheckButton.hidden = false;
      quizRun.hidden = false;
      updateQuizCheckButton();
      setQuizStatus(
        result.generation_mode === "local"
          ? `Local mode created ${result.questions.length} question${result.questions.length === 1 ? "" : "s"} from your notes.`
          : "Choose one answer for each question, then check your score.",
        result.generation_mode === "local" ? "warning" : ""
      );
    } catch (error) {
      activeQuiz = null;
      setQuizStatus(error.message || "The quiz could not be generated.", "error");
    } finally {
      quizDocumentSelect.disabled = !hasDocuments;
      quizChapterSelect.disabled = !hasChapters;
      quizGenerateButton.textContent = "Generate quiz →";
      updateQuizGenerateButton();
    }
  });

  quizAnswerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!activeQuiz) return;
    const formData = new FormData(quizAnswerForm);
    const rawSelectedOptions = activeQuiz.questions.map((_, index) =>
      formData.get(`question-${index}`)
    );
    if (rawSelectedOptions.some((option) => option === null)) {
      setQuizStatus("Answer every question before checking your score.", "warning");
      return;
    }
    const selectedOptions = rawSelectedOptions.map(Number);

    quizCheckButton.disabled = true;
    quizCheckButton.textContent = "Saving your result...";
    setQuizStatus("Checking your answers and saving your result...");
    try {
      const response = await fetch("/api/quizzes/attempts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          quiz_id: activeQuiz.quiz_id,
          selected_options: selectedOptions,
        }),
      });
      const result = await readQuizResponse(response);
      if (
        !Array.isArray(result.correct_options)
        || result.correct_options.length !== activeQuiz.questions.length
        || result.correct_options.some(
          (option) => !Number.isInteger(option) || option < 0 || option > 3
        )
        || !Number.isInteger(result.correct_count)
        || result.correct_count < 0
        || result.correct_count > activeQuiz.questions.length
        || result.question_count !== activeQuiz.questions.length
        || typeof result.score_percent !== "number"
        || result.score_percent < 0
        || result.score_percent > 100
      ) {
        throw new Error("The server returned an invalid quiz result.");
      }

      const correctCount = result.correct_count;
      const correctOptions = result.correct_options;
      quizScore.textContent =
        `${correctCount} / ${result.question_count} (${result.score_percent}%)`;
      quizFeedback.textContent = correctCount === activeQuiz.questions.length
        ? "Excellent—you answered every question correctly."
        : `You answered ${correctCount} of ${activeQuiz.questions.length} correctly. Review the explanations below.`;
      quizReview.replaceChildren();

      activeQuiz.questions.forEach((question, index) => {
        const isCorrect = selectedOptions[index] === correctOptions[index];
        const review = document.createElement("article");
        review.className = `quiz-review-item${isCorrect ? " correct" : ""}`;
        const heading = document.createElement("strong");
        heading.textContent = `${index + 1}. ${question.question}`;
        const answer = document.createElement("p");
        answer.className = "quiz-review-answer";
        answer.textContent = isCorrect
          ? `Your answer: ${question.options[selectedOptions[index]]} — Correct`
          : `Your answer: ${question.options[selectedOptions[index]]} · Correct answer: ${question.options[correctOptions[index]]}`;
        const explanation = document.createElement("p");
        explanation.textContent = `Explanation: ${question.explanation}`;
        review.append(heading, answer, explanation);
        quizReview.append(review);
      });

      quizAnswerForm.querySelectorAll("input[type=radio]").forEach((input) => {
        input.disabled = true;
      });
      quizCheckButton.hidden = true;
      quizResults.hidden = false;
      setQuizStatus("Quiz complete. Your result has been saved to your performance history.");
    } catch (error) {
      setQuizStatus(error.message || "Your result could not be saved. Please try again.", "error");
    } finally {
      quizCheckButton.textContent = "Check my answers";
      if (quizResults.hidden) updateQuizCheckButton();
    }
  });

  if (quizAgainButton) {
    quizAgainButton.addEventListener("click", () => {
      quizConfigForm.requestSubmit();
    });
  }

  async function loadQuizDocuments() {
    try {
      const response = await fetch("/api/summaries/documents");
      const result = await readQuizResponse(response);
      if (!Array.isArray(result.documents)) {
        throw new Error("The server returned an invalid document list.");
      }
      quizDocumentSelect.replaceChildren(
        new Option("Choose an uploaded PDF", ""),
        ...result.documents.map(
          (document) => new Option(document.filename, document.document_id)
        )
      );
      hasDocuments = result.documents.length > 0;
      quizDocumentSelect.disabled = !hasDocuments;
      if (hasDocuments) {
        quizChapterSelect.replaceChildren(new Option("Select a PDF first", ""));
        setQuizStatus("Choose one of your uploaded PDFs to see its chapters.");
      } else {
        quizChapterSelect.replaceChildren(new Option("No PDF selected", ""));
        quizChapterSelect.disabled = true;
        if (quizUploadLink) quizUploadLink.hidden = false;
        setQuizStatus("You haven't uploaded a PDF yet. Add one to build a quiz.");
      }
    } catch (error) {
      quizDocumentSelect.replaceChildren(new Option("PDFs could not be loaded", ""));
      setQuizStatus(error.message || "Your uploaded PDFs could not be loaded.", "error");
    }
    updateQuizGenerateButton();
  }

  loadQuizDocuments();
}

const flashcardConfigForm = document.querySelector("[data-flashcard-config]");
const flashcardDocumentSelect = document.querySelector("[data-flashcard-document]");
const flashcardChapterSelect = document.querySelector("[data-flashcard-chapter]");
const flashcardGenerateButton = document.querySelector("[data-flashcard-generate]");
const flashcardStatus = document.querySelector("[data-flashcard-status]");
const flashcardUploadLink = document.querySelector("[data-flashcard-upload]");
const flashcardSession = document.querySelector("[data-flashcard-session]");
const flashcardGenerationNote = document.querySelector("[data-flashcard-generation-note]");
const flashcardTitle = document.querySelector("[data-flashcard-title]");
const flashcardMeta = document.querySelector("[data-flashcard-meta]");
const flashcardToggle = document.querySelector("[data-flashcard-toggle]");
const flashcardFront = document.querySelector("[data-flashcard-front]");
const flashcardBack = document.querySelector("[data-flashcard-back]");
const flashcardFrontText = document.querySelector("[data-flashcard-front-text]");
const flashcardBackText = document.querySelector("[data-flashcard-back-text]");
const flashcardPrevious = document.querySelector("[data-flashcard-previous]");
const flashcardNext = document.querySelector("[data-flashcard-next]");
const flashcardPosition = document.querySelector("[data-flashcard-position]");
const flashcardProgress = document.querySelector("[data-flashcard-progress]");
const flashcardProgressFill = document.querySelector("[data-flashcard-progress-fill]");
const flashcardNavigation = document.querySelector("[data-flashcard-navigation]");
const flashcardRestart = document.querySelector("[data-flashcard-restart]");

function setFlashcardStatus(message, state = "") {
  if (!flashcardStatus) return;
  flashcardStatus.textContent = message;
  flashcardStatus.classList.toggle("error", state === "error");
  flashcardStatus.classList.toggle("warning", state === "warning");
}

async function readFlashcardResponse(response) {
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) {
    throw new Error(result.error || "Flashcards could not be generated.");
  }
  return result;
}

if (
  flashcardConfigForm &&
  flashcardDocumentSelect &&
  flashcardChapterSelect &&
  flashcardGenerateButton &&
  flashcardStatus &&
  flashcardSession &&
  flashcardTitle &&
  flashcardMeta &&
  flashcardToggle &&
  flashcardFront &&
  flashcardBack &&
  flashcardFrontText &&
  flashcardBackText &&
  flashcardPrevious &&
  flashcardNext &&
  flashcardPosition &&
  flashcardProgress &&
  flashcardProgressFill &&
  flashcardNavigation
) {
  let hasDocuments = false;
  let hasChapters = false;
  let chapterRequestId = 0;
  let activeFlashcards = null;
  let currentFlashcardIndex = 0;

  function updateGenerateButton() {
    flashcardGenerateButton.disabled = !(
      hasDocuments &&
      hasChapters &&
      flashcardDocumentSelect.value &&
      flashcardChapterSelect.value
    );
  }

  function flipFlashcard(isFlipped) {
    flashcardToggle.classList.toggle("is-flipped", isFlipped);
    flashcardToggle.setAttribute("aria-pressed", String(isFlipped));
    flashcardToggle.setAttribute(
      "aria-label",
      isFlipped ? "Show question or term" : "Show answer"
    );
    flashcardFront.setAttribute("aria-hidden", String(isFlipped));
    flashcardBack.setAttribute("aria-hidden", String(!isFlipped));
  }

  function showFlashcard(index) {
    if (!activeFlashcards || index < 0 || index >= activeFlashcards.cards.length) return;
    currentFlashcardIndex = index;
    const card = activeFlashcards.cards[index];
    flashcardFrontText.textContent = card.front;
    flashcardBackText.textContent = card.back;
    flipFlashcard(false);
    flashcardPosition.textContent =
      `Card ${index + 1} of ${activeFlashcards.cards.length}`;
    flashcardPrevious.disabled = index === 0;
    flashcardNext.disabled = index === activeFlashcards.cards.length - 1;
    flashcardProgress.setAttribute("aria-valuemax", String(activeFlashcards.cards.length));
    flashcardProgress.setAttribute("aria-valuenow", String(index + 1));
    flashcardProgressFill.style.width =
      `${((index + 1) / activeFlashcards.cards.length) * 100}%`;
    flashcardNavigation.querySelectorAll("button").forEach((button, buttonIndex) => {
      button.setAttribute("aria-current", String(buttonIndex === index));
    });
  }

  function renderFlashcardNavigation() {
    flashcardNavigation.replaceChildren();
    activeFlashcards.cards.forEach((_, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = String(index + 1);
      button.setAttribute("aria-label", `Go to flashcard ${index + 1}`);
      button.setAttribute("aria-current", String(index === currentFlashcardIndex));
      button.addEventListener("click", () => showFlashcard(index));
      flashcardNavigation.append(button);
    });
  }

  async function loadFlashcardChapters(documentId) {
    const requestId = ++chapterRequestId;
    hasChapters = false;
    flashcardChapterSelect.replaceChildren(new Option("Loading chapters...", ""));
    flashcardChapterSelect.disabled = true;
    updateGenerateButton();
    flashcardSession.hidden = true;
    activeFlashcards = null;
    setFlashcardStatus("Reading the selected PDF to find chapters...");

    try {
      const response = await fetch(
        `/api/summaries/chapters?document_id=${encodeURIComponent(documentId)}`
      );
      const result = await readFlashcardResponse(response);
      if (requestId !== chapterRequestId) return;
      flashcardChapterSelect.replaceChildren(
        new Option("Choose a chapter or the entire document", "")
      );
      result.chapters.forEach((chapter) => {
        const pageLabel = chapter.page_start === chapter.page_end
          ? `page ${chapter.page_start}`
          : `pages ${chapter.page_start}–${chapter.page_end}`;
        flashcardChapterSelect.add(
          new Option(`${chapter.title} · ${pageLabel}`, chapter.chapter_id)
        );
      });
      hasChapters = result.chapters.length > 0;
      flashcardChapterSelect.disabled = !hasChapters;
      setFlashcardStatus(
        hasChapters
          ? "Choose a chapter or the entire document for your flashcards."
          : "No selectable text was found in this PDF."
      );
    } catch (error) {
      if (requestId !== chapterRequestId) return;
      flashcardChapterSelect.replaceChildren(
        new Option("Chapters could not be loaded", "")
      );
      setFlashcardStatus(error.message || "The selected PDF could not be read.", "error");
    }
    updateGenerateButton();
  }

  flashcardDocumentSelect.addEventListener("change", () => {
    if (!flashcardDocumentSelect.value) {
      chapterRequestId += 1;
      hasChapters = false;
      flashcardChapterSelect.replaceChildren(new Option("Select a PDF first", ""));
      flashcardChapterSelect.disabled = true;
      flashcardSession.hidden = true;
      activeFlashcards = null;
      setFlashcardStatus("Choose one of your uploaded PDFs.");
      updateGenerateButton();
      return;
    }
    loadFlashcardChapters(flashcardDocumentSelect.value);
  });

  flashcardChapterSelect.addEventListener("change", () => {
    flashcardSession.hidden = true;
    activeFlashcards = null;
    setFlashcardStatus("Create flashcards from the selected material.");
    updateGenerateButton();
  });

  flashcardConfigForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const documentId = flashcardDocumentSelect.value;
    const chapterId = flashcardChapterSelect.value;
    if (!documentId || !chapterId) {
      setFlashcardStatus("Choose a PDF and chapter before creating flashcards.", "error");
      return;
    }

    flashcardSession.hidden = true;
    flashcardGenerateButton.disabled = true;
    flashcardDocumentSelect.disabled = true;
    flashcardChapterSelect.disabled = true;
    flashcardGenerateButton.textContent = "Creating flashcards...";
    setFlashcardStatus("Generating cards from the selected notes...");

    try {
      const response = await fetch("/api/flashcards", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_id: documentId, chapter_id: chapterId }),
      });
      const result = await readFlashcardResponse(response);
      if (
        !Array.isArray(result.cards) ||
        result.cards.length < 1 ||
        result.cards.length > 10 ||
        result.cards.some(
          (card) =>
            typeof card.front !== "string" ||
            typeof card.back !== "string" ||
            !card.front.trim() ||
            !card.back.trim()
        )
      ) {
        throw new Error("The server returned invalid flashcards. Please try again.");
      }

      activeFlashcards = result;
      currentFlashcardIndex = 0;
      flashcardTitle.textContent = result.chapter_title;
      if (flashcardGenerationNote) {
        flashcardGenerationNote.textContent =
          result.generation_mode === "local" ? result.generation_notice || "" : "";
        flashcardGenerationNote.hidden = result.generation_mode !== "local";
      }
      flashcardMeta.textContent =
        `${result.filename} · pages ${result.page_start}–${result.page_end}`;
      renderFlashcardNavigation();
      showFlashcard(0);
      flashcardSession.hidden = false;
      setFlashcardStatus(
        result.generation_mode === "local"
          ? `Local mode created ${result.cards.length} card${result.cards.length === 1 ? "" : "s"} from your notes.`
          : "Your flashcards are ready. Select a card to flip it.",
        result.generation_mode === "local" ? "warning" : ""
      );
    } catch (error) {
      activeFlashcards = null;
      setFlashcardStatus(error.message || "Flashcards could not be generated.", "error");
    } finally {
      flashcardDocumentSelect.disabled = !hasDocuments;
      flashcardChapterSelect.disabled = !hasChapters;
      flashcardGenerateButton.textContent = "Create flashcards →";
      updateGenerateButton();
    }
  });

  flashcardToggle.addEventListener("click", () => {
    if (!activeFlashcards) return;
    flipFlashcard(!flashcardToggle.classList.contains("is-flipped"));
  });

  flashcardPrevious.addEventListener("click", () => {
    showFlashcard(currentFlashcardIndex - 1);
  });
  flashcardNext.addEventListener("click", () => {
    showFlashcard(currentFlashcardIndex + 1);
  });
  flashcardToggle.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft" && currentFlashcardIndex > 0) {
      showFlashcard(currentFlashcardIndex - 1);
    } else if (
      event.key === "ArrowRight" &&
      activeFlashcards &&
      currentFlashcardIndex < activeFlashcards.cards.length - 1
    ) {
      showFlashcard(currentFlashcardIndex + 1);
    }
  });

  if (flashcardRestart) {
    flashcardRestart.addEventListener("click", () => {
      flashcardConfigForm.requestSubmit();
    });
  }

  async function loadFlashcardDocuments() {
    try {
      const response = await fetch("/api/summaries/documents");
      const result = await readFlashcardResponse(response);
      if (!Array.isArray(result.documents)) {
        throw new Error("The server returned an invalid document list.");
      }
      flashcardDocumentSelect.replaceChildren(
        new Option("Choose an uploaded PDF", ""),
        ...result.documents.map(
          (document) => new Option(document.filename, document.document_id)
        )
      );
      hasDocuments = result.documents.length > 0;
      flashcardDocumentSelect.disabled = !hasDocuments;
      if (hasDocuments) {
        flashcardChapterSelect.replaceChildren(new Option("Select a PDF first", ""));
        setFlashcardStatus("Choose one of your uploaded PDFs to see its chapters.");
      } else {
        flashcardChapterSelect.replaceChildren(new Option("No PDF selected", ""));
        flashcardChapterSelect.disabled = true;
        if (flashcardUploadLink) flashcardUploadLink.hidden = false;
        setFlashcardStatus("You haven't uploaded a PDF yet. Add one to create flashcards.");
      }
    } catch (error) {
      flashcardDocumentSelect.replaceChildren(
        new Option("PDFs could not be loaded", "")
      );
      setFlashcardStatus(error.message || "Your uploaded PDFs could not be loaded.", "error");
    }
    updateGenerateButton();
  }

  loadFlashcardDocuments();
}

const performanceStatus = document.querySelector("[data-performance-status]");
const performanceTotal = document.querySelector("[data-performance-total]");
const performanceAverage = document.querySelector("[data-performance-average]");
const performanceQuestions = document.querySelector("[data-performance-questions]");
const performanceEmpty = document.querySelector("[data-performance-empty]");
const performanceContent = document.querySelector("[data-performance-content]");
const performanceChart = document.querySelector("[data-performance-chart]");
const performanceChapters = document.querySelector("[data-performance-chapters]");
const performanceHistory = document.querySelector("[data-performance-history]");

function setPerformanceStatus(message, state = "") {
  if (!performanceStatus) return;
  performanceStatus.textContent = message;
  performanceStatus.classList.toggle("error", state === "error");
}

async function readPerformanceResponse(response) {
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) {
    throw new Error(result.error || "Quiz performance could not be loaded.");
  }
  return result;
}

function formatPerformanceDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function renderPerformanceChart(attempts) {
  performanceChart.replaceChildren();
  performanceChart.setAttribute("role", "list");
  attempts.forEach((attempt) => {
    const group = document.createElement("div");
    group.className = "performance-chart-item";
    group.setAttribute("role", "listitem");
    group.setAttribute(
      "aria-label",
      `${attempt.score_percent}% on ${formatPerformanceDate(attempt.created_at)}`
    );
    const value = document.createElement("span");
    value.className = "performance-chart-value";
    value.textContent = `${attempt.score_percent}%`;
    const track = document.createElement("div");
    track.className = "performance-bar-track";
    const bar = document.createElement("span");
    bar.className = "performance-bar";
    bar.style.height = `${attempt.score_percent}%`;
    track.append(bar);
    const date = document.createElement("span");
    date.className = "performance-chart-date";
    date.textContent = formatPerformanceDate(attempt.created_at);
    group.append(value, track, date);
    performanceChart.append(group);
  });
}

function renderChapterPerformance(chapters) {
  performanceChapters.replaceChildren();
  chapters.forEach((chapter) => {
    const item = document.createElement("article");
    item.className = "performance-chapter";
    const heading = document.createElement("div");
    heading.className = "performance-chapter-heading";
    const title = document.createElement("strong");
    title.textContent = `${chapter.filename} · ${chapter.chapter_title}`;
    const average = document.createElement("span");
    average.textContent = `${chapter.average_score}%`;
    heading.append(title, average);
    const progress = document.createElement("div");
    progress.className = "performance-chapter-track";
    progress.setAttribute("role", "progressbar");
    progress.setAttribute("aria-label", `Average score for ${chapter.chapter_title}`);
    progress.setAttribute("aria-valuemin", "0");
    progress.setAttribute("aria-valuemax", "100");
    progress.setAttribute("aria-valuenow", String(chapter.average_score));
    const fill = document.createElement("span");
    fill.style.width = `${chapter.average_score}%`;
    progress.append(fill);
    const count = document.createElement("p");
    count.textContent = `${chapter.quiz_count} ${chapter.quiz_count === 1 ? "quiz" : "quizzes"} completed`;
    item.append(heading, progress, count);
    performanceChapters.append(item);
  });
}

function renderQuizHistory(attempts) {
  performanceHistory.replaceChildren();
  attempts.forEach((attempt) => {
    const item = document.createElement("article");
    item.className = "performance-history-item";
    const details = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = attempt.chapter_title;
    const meta = document.createElement("p");
    meta.textContent =
      `${attempt.filename} · ${formatPerformanceDate(attempt.created_at)}`;
    details.append(title, meta);
    const score = document.createElement("div");
    score.className = "performance-history-score";
    const percentage = document.createElement("strong");
    percentage.textContent = `${attempt.score_percent}%`;
    const correct = document.createElement("span");
    correct.textContent =
      `${attempt.correct_answers} / ${attempt.question_count} correct`;
    score.append(percentage, correct);
    item.append(details, score);
    performanceHistory.append(item);
  });
}

if (
  performanceStatus
  && performanceTotal
  && performanceAverage
  && performanceQuestions
  && performanceEmpty
  && performanceContent
  && performanceChart
  && performanceChapters
  && performanceHistory
) {
  async function loadQuizPerformance() {
    try {
      const response = await fetch("/api/performance");
      const result = await readPerformanceResponse(response);
      if (
        !Number.isInteger(result.total_quizzes)
        || result.total_quizzes < 0
        || !Number.isInteger(result.total_questions)
        || result.total_questions < 0
        || (
          result.average_score !== null
          && (
            typeof result.average_score !== "number"
            || !Number.isFinite(result.average_score)
            || result.average_score < 0
            || result.average_score > 100
          )
        )
        || !Array.isArray(result.chapters)
        || !Array.isArray(result.chart)
        || !Array.isArray(result.history)
      ) {
        throw new Error("The server returned invalid performance data.");
      }

      performanceTotal.textContent = String(result.total_quizzes);
      performanceAverage.textContent =
        result.average_score === null ? "—" : `${result.average_score}%`;
      performanceQuestions.textContent = String(result.total_questions);
      if (result.total_quizzes === 0) {
        performanceEmpty.hidden = false;
        performanceContent.hidden = true;
        setPerformanceStatus("Complete a quiz to start tracking your progress.");
        return;
      }

      if (
        result.chart.some((attempt) => (
          !attempt
          || typeof attempt.score_percent !== "number"
          || !Number.isFinite(attempt.score_percent)
          || attempt.score_percent < 0
          || attempt.score_percent > 100
        ))
        || result.chapters.some((chapter) => (
          !chapter
          || typeof chapter.filename !== "string"
          || typeof chapter.chapter_title !== "string"
          || !Number.isInteger(chapter.quiz_count)
          || chapter.quiz_count < 1
          || typeof chapter.average_score !== "number"
          || !Number.isFinite(chapter.average_score)
          || chapter.average_score < 0
          || chapter.average_score > 100
        ))
        || result.history.some((attempt) => (
          !attempt
          || typeof attempt.chapter_title !== "string"
          || typeof attempt.filename !== "string"
          || !Number.isInteger(attempt.question_count)
          || attempt.question_count < 1
          || !Number.isInteger(attempt.correct_answers)
          || attempt.correct_answers < 0
          || attempt.correct_answers > attempt.question_count
          || typeof attempt.score_percent !== "number"
          || !Number.isFinite(attempt.score_percent)
          || attempt.score_percent < 0
          || attempt.score_percent > 100
        ))
      ) {
        throw new Error("The server returned invalid quiz scores.");
      }
      performanceEmpty.hidden = true;
      performanceContent.hidden = false;
      renderPerformanceChart(result.chart);
      renderChapterPerformance(result.chapters);
      renderQuizHistory(result.history);
      setPerformanceStatus("Your saved quiz performance is up to date.");
    } catch (error) {
      setPerformanceStatus(
        error.message || "Quiz performance could not be loaded.",
        "error"
      );
    }
  }

  loadQuizPerformance();
}
