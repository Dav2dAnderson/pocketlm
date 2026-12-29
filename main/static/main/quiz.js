const QUIZ_ENDPOINT = "/api/quiz/generate/";
const QUIZ_COUNT = 4;

function getCsrfToken() {
  const cookie = document.cookie
    .split(";")
    .map((value) => value.trim())
    .find((value) => value.startsWith("csrftoken="));
  return cookie ? decodeURIComponent(cookie.slice("csrftoken=".length)) : "";
}

function createTextElement(tagName, className, text) {
  const element = document.createElement(tagName);
  element.className = className;
  element.textContent = text;
  return element;
}

function createQuizHeader(container, progress = null) {
  const header = document.createElement("div");
  header.className = "quiz-header";
  header.append(createTextElement("h2", "quiz-title", "Document quiz"));
  if (progress) header.append(progress);

  const closeButton = createTextElement("button", "quiz-close-button", "×");
  closeButton.type = "button";
  closeButton.setAttribute("aria-label", "Close Quiz");
  closeButton.title = "Close Quiz";
  closeButton.addEventListener("click", () => {
    container.dispatchEvent(new CustomEvent("pocketlm:close-quiz", { bubbles: true }));
  });
  header.append(closeButton);
  return header;
}

function showMessage(container, className, message) {
  container.replaceChildren();
  const header = createQuizHeader(container);
  const messageElement = createTextElement("p", className, message);
  messageElement.setAttribute("role", className === "quiz-error" ? "alert" : "status");
  container.append(header, messageElement);
  container.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function normalizeQuestion(question) {
  if (!question || typeof question !== "object") return null;
  if (typeof question.question !== "string" || !question.question.trim()) return null;
  if (!Array.isArray(question.options) || question.options.length !== 4) return null;
  if (!question.options.every((option) => typeof option === "string" && option.trim())) return null;
  if (!Number.isInteger(question.answer_index)
    || question.answer_index < 0
    || question.answer_index >= question.options.length) return null;

  const citation = question.citation && typeof question.citation === "object"
    ? question.citation
    : null;

  return {
    question: question.question.trim(),
    options: question.options.map((option) => option.trim()),
    answerIndex: question.answer_index,
    explanation: typeof question.explanation === "string" ? question.explanation.trim() : "",
    citation: citation && typeof citation.quote === "string" && citation.quote.trim()
      ? {
        quote: citation.quote.trim(),
        chunkIndex: Number.isInteger(citation.chunk_index) && citation.chunk_index >= 0
          ? citation.chunk_index
          : null,
      }
      : null,
  };
}

function createCitation(question) {
  const citation = question.citation;
  const sourceText = citation
    ? citation.chunkIndex === null
      ? `Source: "${citation.quote}"`
      : `[chunk #${citation.chunkIndex} — "${citation.quote}"]`
    : "Source citation unavailable.";
  return createTextElement("p", "quiz-citation", sourceText);
}

function renderQuiz(container, questions) {
  container.replaceChildren();
  const wrongQuestions = [];
  const selectedAnswers = new Array(questions.length).fill(null);
  const optionGroups = [];
  let score = 0;
  let answered = 0;
  let selectedCount = 0;
  let submitted = false;
  let resultVisible = false;
  const progress = createTextElement("span", "quiz-progress", `Selected: 0/${questions.length}`);
  progress.setAttribute("aria-live", "polite");
  const header = createQuizHeader(container, progress);

  const cards = document.createElement("div");
  cards.className = "quiz-questions";

  questions.forEach((question, questionIndex) => {
    const card = document.createElement("article");
    card.className = "quiz-card";

    const heading = createTextElement("h3", "quiz-question-number", `Question ${questionIndex + 1}`);
    const prompt = createTextElement("p", "quiz-question", question.question);
    const options = document.createElement("div");
    options.className = "quiz-options";
    const optionButtons = [];

    question.options.forEach((option, optionIndex) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "quiz-option";
      button.setAttribute("aria-pressed", "false");
      const label = createTextElement("span", "quiz-option-label", `${String.fromCharCode(65 + optionIndex)}.`);
      const optionText = createTextElement("span", "quiz-option-text", option);
      button.append(label, optionText);
      button.addEventListener("click", () => {
        if (submitted) return;

        if (selectedAnswers[questionIndex] === null) selectedCount += 1;
        selectedAnswers[questionIndex] = optionIndex;
        optionButtons.forEach((optionButton, answerIndex) => {
          const isSelected = answerIndex === optionIndex;
          optionButton.classList.toggle("is-selected", isSelected);
          optionButton.setAttribute("aria-pressed", String(isSelected));
        });
        submitAnswersButton.disabled = selectedCount !== questions.length;
        progress.textContent = `Selected: ${selectedCount}/${questions.length}`;
      });
      optionButtons.push(button);
      options.append(button);
    });

    optionGroups.push(optionButtons);
    card.append(heading, prompt, options);
    cards.append(card);
  });

  const submitAnswersButton = createTextElement("button", "quiz-submit-button", "Submit answers");
  submitAnswersButton.type = "button";
  submitAnswersButton.disabled = true;
  submitAnswersButton.addEventListener("click", () => {
    if (submitted || selectedCount !== questions.length) return;

    submitted = true;
    answered = questions.length;
    questions.forEach((question, questionIndex) => {
      const selectedIndex = selectedAnswers[questionIndex];
      const optionButtons = optionGroups[questionIndex];
      const isCorrect = selectedIndex === question.answerIndex;
      if (isCorrect) {
        score += 1;
      } else {
        wrongQuestions.push(question);
      }

      optionButtons.forEach((optionButton, answerIndex) => {
        optionButton.disabled = true;
        optionButton.classList.remove("is-selected");
        optionButton.setAttribute("aria-pressed", "false");
        if (answerIndex === question.answerIndex) optionButton.classList.add("is-correct");
      });
      if (!isCorrect) optionButtons[selectedIndex].classList.add("is-wrong");

      const feedback = document.createElement("div");
      feedback.className = `quiz-feedback ${isCorrect ? "is-correct" : "is-wrong"}`;
      const outcome = isCorrect
        ? "Correct."
        : `Not quite. The correct answer is: ${question.options[question.answerIndex]}`;
      feedback.append(createTextElement("p", "quiz-outcome", outcome));
      if (question.explanation) {
        feedback.append(createTextElement("p", "quiz-explanation", `Explanation: ${question.explanation}`));
      }
      feedback.append(createCitation(question));
      cards.children[questionIndex].append(feedback);
    });

    submitAnswersButton.disabled = true;
    updateSummary();
  });

  const summary = document.createElement("div");
  summary.className = "quiz-summary";
  const result = createTextElement("span", "quiz-result", "");
  result.hidden = true;
  result.setAttribute("aria-live", "polite");

  const showResultButton = createTextElement("button", "quiz-result-button", "Show result");
  showResultButton.type = "button";
  showResultButton.disabled = true;
  showResultButton.addEventListener("click", () => {
    if (!submitted) return;
    resultVisible = true;
    result.hidden = false;
    updateSummary();
  });

  const retryButton = createTextElement(
    "button",
    "quiz-retry-button",
    `Retry ${wrongQuestions.length} wrong questions`,
  );
  retryButton.type = "button";
  retryButton.hidden = true;
  retryButton.addEventListener("click", () => renderQuiz(container, wrongQuestions));

  summary.append(result, showResultButton, retryButton);
  container.append(header, cards, submitAnswersButton, summary);
  container.scrollIntoView({ block: "nearest", behavior: "smooth" });

  function updateSummary() {
    progress.textContent = submitted
      ? `Answered: ${answered}/${questions.length}`
      : `Selected: ${selectedCount}/${questions.length}`;
    result.textContent = `Score: ${score}/${questions.length}. Answered: ${answered}/${questions.length}.`;
    showResultButton.disabled = !submitted;
    retryButton.textContent = `Retry ${wrongQuestions.length} wrong questions`;
    retryButton.hidden = !resultVisible || !submitted || wrongQuestions.length === 0;
  }
}

export async function mountQuizWidget(container, documentId) {
  if (documentId === null || documentId === undefined || documentId === "") {
    showMessage(container, "quiz-error", "Select a document first.");
    return;
  }

  showMessage(container, "quiz-loading", "Generating quiz...");

  let response;
  try {
    response = await fetch(QUIZ_ENDPOINT, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken(),
      },
      body: JSON.stringify({ document_id: documentId, count: QUIZ_COUNT }),
    });
  } catch {
    showMessage(container, "quiz-error", "Couldn't connect to PocketLM. Check that the app is running, then try again.");
    return;
  }

  if (response.status === 422) {
    showMessage(container, "quiz-error", "PocketLM couldn't generate source-grounded quiz questions. Try again.");
    return;
  }

  if (!response.ok) {
    showMessage(container, "quiz-error", `Quiz generation failed (HTTP ${response.status}). Please try again.`);
    return;
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  const questions = Array.isArray(payload?.questions)
    ? payload.questions.map(normalizeQuestion).filter(Boolean)
    : [];
  if (!questions.length) {
    showMessage(container, "quiz-empty", "No quiz questions were returned for this document. Try again.");
    return;
  }

  renderQuiz(container, questions);
}
