import { ApiError, askDocument, errorHintForCode, listDocuments, uploadDocument } from "./api.js?v=2";
import { renderMarkdown } from "./markdown.js?v=2";
import { mountQuizWidget } from "./quiz.js?v=6";
import {
  clearActiveDocumentId,
  clearChatHistory,
  loadActiveDocumentId,
  loadChatHistory,
  removeDeletedDocumentHistories,
  saveActiveDocumentId,
  saveChatHistory,
} from "./chatStorage.js?v=2";

const state = {
  documents: [],
  activeDocumentId: null,
  conversations: new Map(),
  pendingDocumentIds: new Set(),
  loadingDocuments: false,
};

const elements = {
  documentList: document.querySelector("#document-list"),
  documentCount: document.querySelector("#document-count"),
  listError: document.querySelector("#list-error"),
  uploadForm: document.querySelector("#upload-form"),
  uploadButton: document.querySelector("#upload-button"),
  uploadError: document.querySelector("#upload-error"),
  titleInput: document.querySelector("#document-title"),
  fileInput: document.querySelector("#document-file"),
  selectedFile: document.querySelector("#selected-file"),
  activeDocumentLabel: document.querySelector("#active-document-label"),
  chatTab: document.querySelector("#chat-tab"),
  quizTab: document.querySelector("#quiz-tab"),
  generateQuizButton: document.querySelector("#generate-quiz-btn"),
  chatView: document.querySelector("#chat-messages"),
  quizContainer: document.querySelector("#quiz-container"),
  composerWrap: document.querySelector(".composer-wrap"),
  emptyState: document.querySelector("#empty-state"),
  activeState: document.querySelector("#active-state"),
  conversationTitle: document.querySelector("#conversation-title"),
  clearChatButton: document.querySelector("#clear-chat"),
  messageList: document.querySelector("#message-list"),
  questionForm: document.querySelector("#question-form"),
  questionInput: document.querySelector("#question-input"),
  sendButton: document.querySelector("#send-button"),
  browseDocuments: document.querySelector("#browse-documents"),
};

function escapeText(value) {
  return String(value ?? "");
}

function createMessage(role, content, code, truncated = false) {
  const message = {
    id: globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    role,
    content,
    createdAt: new Date().toISOString(),
  };
  if (code) message.code = code;
  if (truncated) message.truncated = true;
  return message;
}

function getConversation(documentId) {
  return state.conversations.get(String(documentId)) || [];
}

function appendMessage(documentId, message) {
  const key = String(documentId);
  const messages = getConversation(documentId);
  messages.push(message);
  state.conversations.set(key, messages);
  saveChatHistory(documentId, messages);
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date);
}

function renderDocuments() {
  elements.documentCount.textContent = String(state.documents.length);
  elements.documentList.replaceChildren();

  if (!state.documents.length) {
    const empty = document.createElement("div");
    empty.className = "library-empty";
    empty.innerHTML = '<span class="library-empty-mark">↗</span><span>Your library is<br>waiting for its first<br>document.</span>';
    elements.documentList.append(empty);
    return;
  }

  state.documents.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `document-item${String(item.id) === String(state.activeDocumentId) ? " is-active" : ""}`;
    button.setAttribute("aria-current", String(item.id) === String(state.activeDocumentId) ? "page" : "false");

    const icon = document.createElement("span");
    icon.className = "document-icon";
    icon.innerHTML = '<svg viewBox="0 0 20 22" fill="none" aria-hidden="true"><path d="M4 2h8l4 4v14H4z"/><path d="M12 2v5h4M7 11h6M7 15h6"/></svg>';

    const details = document.createElement("span");
    details.className = "document-details";
    const title = document.createElement("span");
    title.className = "document-title";
    title.textContent = escapeText(item.title);
    const date = document.createElement("span");
    date.className = "document-date";
    date.textContent = formatDate(item.uploaded_at) || "Uploaded";
    details.append(title, date);

    const arrow = document.createElement("span");
    arrow.className = "document-arrow";
    arrow.textContent = "↗";
    button.append(icon, details, arrow);
    button.addEventListener("click", () => selectDocument(item.id));
    elements.documentList.append(button);
  });
}

function renderMessages() {
  const messages = state.conversations.get(String(state.activeDocumentId)) || [];
  elements.messageList.replaceChildren();

  if (!messages.length) {
    const welcome = document.createElement("div");
    welcome.className = "welcome-prompt";
    welcome.innerHTML = '<span class="welcome-icon">✳</span><div><strong>Start with a question</strong><p>Ask for a summary, a key detail, or anything you want to understand.</p></div>';
    elements.messageList.append(welcome);
  }

  messages.forEach((message) => {
    if (message.role === "user") {
      const row = document.createElement("div");
      row.className = "message-row user-row";
      const bubble = document.createElement("div");
      bubble.className = "question-bubble";
      bubble.textContent = message.content;
      row.append(bubble);
      elements.messageList.append(row);
      return;
    }

    if (message.role === "assistant") {
      const row = document.createElement("div");
      row.className = "answer-row";
      const avatar = document.createElement("span");
      avatar.className = "answer-avatar";
      avatar.textContent = "✳";
      const content = document.createElement("div");
      content.className = "answer-content";
      const label = document.createElement("div");
      label.className = "answer-label";
      label.textContent = "POCKETLM";
      const text = document.createElement("div");
      text.className = "answer-text";
      text.innerHTML = renderMarkdown(message.content);
      content.append(label, text);
      if (message.truncated) {
        const notice = document.createElement("p");
        notice.className = "truncation-notice";
        notice.textContent = "This response reached the model's output limit and may be incomplete.";
        content.append(notice);
      }
      row.append(avatar, content);
      elements.messageList.append(row);
      return;
    }

    const error = document.createElement("div");
    error.className = "answer-row";
    const avatar = document.createElement("span");
    avatar.className = "answer-avatar error-avatar";
    avatar.textContent = "!";
    const banner = document.createElement("div");
    banner.className = "error-banner";
    const heading = document.createElement("strong");
    heading.textContent = "Couldn’t get an answer";
    const text = document.createElement("p");
    text.textContent = message.content;
    const code = document.createElement("code");
    code.textContent = message.code || "";
    code.hidden = !message.code;
    banner.append(heading, text, code);
    const hintText = errorHintForCode(message.code);
    if (hintText) {
      const hint = document.createElement("p");
      hint.className = "error-hint";
      hint.textContent = hintText;
      banner.append(hint);
    }
    error.append(avatar, banner);
    elements.messageList.append(error);
  });

  if (state.pendingDocumentIds.has(String(state.activeDocumentId))) {
    const row = document.createElement("div");
    row.className = "answer-row loading-row";
    row.innerHTML = '<span class="answer-avatar">✳</span><div class="loading-answer"><span class="answer-label">POCKETLM IS THINKING</span><span class="loading-dots"><i></i><i></i><i></i></span><span class="loading-copy">Reading your document and putting together an answer…</span></div>';
    elements.messageList.append(row);
  }

  elements.messageList.scrollTop = elements.messageList.scrollHeight;
}

function renderActiveDocument() {
  const selected = state.documents.find((item) => String(item.id) === String(state.activeDocumentId));
  const hasSelection = Boolean(selected);
  elements.emptyState.hidden = hasSelection;
  elements.activeState.hidden = !hasSelection;
  elements.questionInput.disabled = !hasSelection || state.pendingDocumentIds.has(String(state.activeDocumentId));
  elements.sendButton.disabled = elements.questionInput.disabled || !elements.questionInput.value.trim();
  elements.activeDocumentLabel.textContent = selected ? selected.title : "Select a document";
  if (selected) {
    elements.conversationTitle.textContent = selected.title;
    const messages = getConversation(selected.id);
    elements.clearChatButton.hidden = messages.length === 0;
    elements.clearChatButton.disabled = state.pendingDocumentIds.has(String(selected.id));
    renderMessages();
  } else {
    elements.clearChatButton.hidden = true;
  }
  renderDocuments();
}

function setWorkspaceView(view) {
  const isQuizView = view === "quiz";
  elements.chatView.hidden = isQuizView;
  elements.quizContainer.hidden = !isQuizView;
  elements.composerWrap.hidden = isQuizView;
  elements.chatTab.setAttribute("aria-pressed", String(!isQuizView));
  elements.quizTab.setAttribute("aria-pressed", String(isQuizView));
}

function selectDocument(documentId) {
  elements.quizContainer.replaceChildren();
  elements.quizTab.disabled = true;
  setWorkspaceView("chat");
  state.activeDocumentId = documentId;
  const persisted = loadChatHistory(documentId);
  const inMemory = getConversation(documentId);
  const messagesById = new Map([...persisted, ...inMemory].map((message) => [message.id, message]));
  const messages = [...messagesById.values()].sort((left, right) => left.createdAt.localeCompare(right.createdAt));
  state.conversations.set(String(documentId), messages);
  saveActiveDocumentId(documentId);
  renderActiveDocument();
  if (!elements.questionInput.disabled) elements.questionInput.focus();
}

function showApiError(target, error) {
  const apiError = error instanceof ApiError
    ? error
    : new ApiError("Something unexpected went wrong.", "unknown_error");
  target.replaceChildren();
  const message = document.createElement("span");
  message.textContent = apiError.message;
  const code = document.createElement("code");
  code.textContent = apiError.code;
  target.append(message, code);
  target.hidden = false;
}

async function loadDocuments() {
  state.loadingDocuments = true;
  elements.listError.hidden = true;
  elements.documentList.innerHTML = '<div class="list-loading"><span class="mini-spinner"></span>Loading your documents…</div>';
  try {
    const documents = await listDocuments();
    if (!Array.isArray(documents)) throw new ApiError("The document list response was not a list.", "invalid_response");
    state.documents = documents;
    removeDeletedDocumentHistories(documents);
    const currentIds = new Set(documents.map((item) => String(item.id)));
    for (const documentId of state.conversations.keys()) {
      if (!currentIds.has(documentId)) state.conversations.delete(documentId);
    }

    const rememberedDocumentId = loadActiveDocumentId();
    if (currentIds.has(String(rememberedDocumentId))) {
      selectDocument(rememberedDocumentId);
      return;
    }
    state.activeDocumentId = null;
    clearActiveDocumentId();
    renderActiveDocument();
  } catch (error) {
    showApiError(elements.listError, error);
    state.documents = [];
    renderDocuments();
  } finally {
    state.loadingDocuments = false;
  }
}

elements.fileInput.addEventListener("change", () => {
  const file = elements.fileInput.files?.[0];
  elements.selectedFile.textContent = file ? file.name : "TXT, PDF, or DOCX · up to your server limit";
});

elements.uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  elements.uploadError.hidden = true;
  const title = elements.titleInput.value.trim();
  const file = elements.fileInput.files?.[0];
  if (!title || !file) return;

  const extension = file.name.split(".").pop()?.toLowerCase();
  if (!["txt", "pdf", "docx"].includes(extension)) {
    showApiError(elements.uploadError, new ApiError("Choose a TXT, PDF, or DOCX file.", "unsupported_file_type"));
    return;
  }

  elements.uploadButton.disabled = true;
  elements.uploadButton.classList.add("is-loading");
  try {
    const uploaded = await uploadDocument(title, file);
    state.documents = [uploaded, ...state.documents.filter((item) => String(item.id) !== String(uploaded.id))];
    state.conversations.set(String(uploaded.id), []);
    elements.uploadForm.reset();
    elements.selectedFile.textContent = "TXT, PDF, or DOCX · up to your server limit";
    selectDocument(uploaded.id);
    elements.questionInput.focus();
  } catch (error) {
    showApiError(elements.uploadError, error);
  } finally {
    elements.uploadButton.disabled = false;
    elements.uploadButton.classList.remove("is-loading");
  }
});

elements.questionInput.addEventListener("input", () => {
  elements.sendButton.disabled = !elements.questionInput.value.trim() || elements.questionInput.disabled;
  elements.questionInput.style.height = "auto";
  elements.questionInput.style.height = `${Math.min(elements.questionInput.scrollHeight, 160)}px`;
});

elements.questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    elements.questionForm.requestSubmit();
  }
});

elements.questionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = elements.questionInput.value.trim();
  const documentId = state.activeDocumentId;
  if (!question || documentId === null || documentId === undefined || state.pendingDocumentIds.has(String(documentId))) return;

  const key = String(documentId);
  appendMessage(documentId, createMessage("user", question));
  state.pendingDocumentIds.add(key);
  elements.questionInput.value = "";
  elements.questionInput.style.height = "auto";
  renderActiveDocument();

  try {
    const result = await askDocument(documentId, question);
    appendMessage(documentId, createMessage("assistant", result.answer, undefined, result.truncated));
  } catch (error) {
    const apiError = error instanceof ApiError
      ? error
      : new ApiError("Something unexpected went wrong.", "unknown_error");
    appendMessage(documentId, createMessage("error", apiError.message, apiError.code));
  } finally {
    state.pendingDocumentIds.delete(key);
    if (String(state.activeDocumentId) === key) renderActiveDocument();
  }
});

elements.clearChatButton.addEventListener("click", () => {
  const documentId = state.activeDocumentId;
  if (documentId === null || documentId === undefined || state.pendingDocumentIds.has(String(documentId))) return;
  state.conversations.set(String(documentId), []);
  clearChatHistory(documentId);
  renderActiveDocument();
});

elements.chatTab.addEventListener("click", () => setWorkspaceView("chat"));
elements.quizTab.addEventListener("click", () => setWorkspaceView("quiz"));
elements.quizContainer.addEventListener("pocketlm:close-quiz", () => setWorkspaceView("chat"));

elements.generateQuizButton.addEventListener("click", async () => {
  const selectedDocumentId = state.activeDocumentId;
  elements.quizTab.disabled = false;
  setWorkspaceView("quiz");
  if (selectedDocumentId === null || selectedDocumentId === undefined || selectedDocumentId === "") {
    elements.quizContainer.textContent = "Select a document first.";
    return;
  }

  elements.generateQuizButton.disabled = true;
  try {
    await mountQuizWidget(elements.quizContainer, selectedDocumentId);
  } finally {
    elements.generateQuizButton.disabled = false;
  }
});

elements.browseDocuments.addEventListener("click", () => {
  document.querySelector(".sidebar").scrollIntoView({ behavior: "smooth", block: "start" });
});

loadDocuments();
