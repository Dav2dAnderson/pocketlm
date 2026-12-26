const CHAT_KEY_PREFIX = "pocketlm_chat_";
const ACTIVE_DOCUMENT_KEY = "pocketlm_active_document";

function getStorage() {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch (error) {
    console.warn("PocketLM could not access local chat storage.", error);
    return null;
  }
}

function isMessage(value) {
  return value
    && typeof value === "object"
    && typeof value.id === "string"
    && ["user", "assistant", "error"].includes(value.role)
    && typeof value.content === "string"
    && typeof value.createdAt === "string"
    && (value.code === undefined || typeof value.code === "string");
}

export function loadChatHistory(documentId) {
  const storage = getStorage();
  if (!storage) return [];

  const key = `${CHAT_KEY_PREFIX}${documentId}`;
  let stored;
  try {
    stored = storage.getItem(key);
  } catch (error) {
    console.warn(`PocketLM could not load chat history for document ${documentId}.`, error);
    return [];
  }
  if (stored === null) return [];

  let parsed;
  try {
    parsed = JSON.parse(stored);
  } catch (error) {
    console.warn(`PocketLM ignored corrupted chat history for document ${documentId}.`, error);
    try {
      storage.removeItem(key);
    } catch (removeError) {
      console.warn(`PocketLM could not remove corrupted chat history for document ${documentId}.`, removeError);
    }
    return [];
  }

  if (!Array.isArray(parsed) || !parsed.every(isMessage)) {
    console.warn(`PocketLM ignored invalid chat history for document ${documentId}.`);
    try {
      storage.removeItem(key);
    } catch (error) {
      console.warn(`PocketLM could not remove invalid chat history for document ${documentId}.`, error);
    }
    return [];
  }
  return parsed;
}

export function saveChatHistory(documentId, messages) {
  const storage = getStorage();
  if (!storage) return;

  try {
    storage.setItem(`${CHAT_KEY_PREFIX}${documentId}`, JSON.stringify(messages));
  } catch (error) {
    console.warn(`PocketLM could not save chat history for document ${documentId}.`, error);
  }
}

export function clearChatHistory(documentId) {
  const storage = getStorage();
  if (!storage) return;

  try {
    storage.removeItem(`${CHAT_KEY_PREFIX}${documentId}`);
  } catch (error) {
    console.warn(`PocketLM could not clear chat history for document ${documentId}.`, error);
  }
}

export function removeDeletedDocumentHistories(documents) {
  const storage = getStorage();
  if (!storage) return;

  const currentIds = new Set(documents.map((item) => String(item.id)));
  try {
    for (let index = storage.length - 1; index >= 0; index -= 1) {
      const key = storage.key(index);
      if (!key?.startsWith(CHAT_KEY_PREFIX)) continue;
      const documentId = key.slice(CHAT_KEY_PREFIX.length);
      if (!currentIds.has(documentId)) storage.removeItem(key);
    }
  } catch (error) {
    console.warn("PocketLM could not remove histories for deleted documents.", error);
  }
}

export function loadActiveDocumentId() {
  const storage = getStorage();
  if (!storage) return null;

  try {
    return storage.getItem(ACTIVE_DOCUMENT_KEY);
  } catch (error) {
    console.warn("PocketLM could not restore the selected document.", error);
    return null;
  }
}

export function saveActiveDocumentId(documentId) {
  const storage = getStorage();
  if (!storage) return;

  try {
    storage.setItem(ACTIVE_DOCUMENT_KEY, String(documentId));
  } catch (error) {
    console.warn("PocketLM could not save the selected document.", error);
  }
}

export function clearActiveDocumentId() {
  const storage = getStorage();
  if (!storage) return;

  try {
    storage.removeItem(ACTIVE_DOCUMENT_KEY);
  } catch (error) {
    console.warn("PocketLM could not clear the selected document.", error);
  }
}
