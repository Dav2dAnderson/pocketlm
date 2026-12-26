const htmlEscapes = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  "\"": "&quot;",
  "'": "&#39;",
};

const inlinePattern = /(`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|_[^_]+_)/g;

function renderInline(text) {
  return text.replace(inlinePattern, (token) => {
    if (token.startsWith("`")) {
      return `<code>${token.slice(1, -1)}</code>`;
    }
    if (token.startsWith("**") || token.startsWith("__")) {
      return `<strong>${token.slice(2, -2)}</strong>`;
    }
    return `<em>${token.slice(1, -1)}</em>`;
  });
}

function isBlockStart(line) {
  return /^ {0,3}(?:#{1,6}\s+|```|(?:[-+*]|\d+[.)])\s+)/.test(line);
}

function renderBlocks(text) {
  const lines = text.split("\n");
  const blocks = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    if (/^ {0,3}```/.test(line)) {
      index += 1;
      const codeLines = [];
      while (index < lines.length && !/^ {0,3}```/.test(lines[index])) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;
      blocks.push(`<pre><code>${codeLines.join("\n")}</code></pre>`);
      continue;
    }

    const heading = line.match(/^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (heading) {
      const level = heading[1].length;
      blocks.push(`<h${level}>${renderInline(heading[2])}</h${level}>`);
      index += 1;
      continue;
    }

    const firstListItem = line.match(/^ {0,3}([-+*]|\d+[.)])\s+(.+)$/);
    if (firstListItem) {
      const ordered = /^\d/.test(firstListItem[1]);
      const items = [];
      while (index < lines.length) {
        const listItem = lines[index].match(/^ {0,3}([-+*]|\d+[.)])\s+(.+)$/);
        if (!listItem || /^\d/.test(listItem[1]) !== ordered) break;
        items.push(`<li>${renderInline(listItem[2])}</li>`);
        index += 1;
      }
      const tagName = ordered ? "ol" : "ul";
      blocks.push(`<${tagName}>${items.join("")}</${tagName}>`);
      continue;
    }

    const paragraphLines = [];
    while (index < lines.length && lines[index].trim() && !isBlockStart(lines[index])) {
      paragraphLines.push(lines[index]);
      index += 1;
    }
    if (!paragraphLines.length) {
      paragraphLines.push(lines[index]);
      index += 1;
    }
    const paragraph = paragraphLines.map((paragraphLine, lineIndex) => {
      const hardBreak = / {2,}$/.test(paragraphLine);
      const renderedLine = renderInline(paragraphLine.trimEnd());
      if (lineIndex < paragraphLines.length - 1) {
        return `${renderedLine}${hardBreak ? "<br>" : " "}`;
      }
      return renderedLine;
    });
    blocks.push(`<p>${paragraph.join("")}</p>`);
  }

  return blocks.join("");
}

export function renderMarkdown(text) {
  const escaped = String(text ?? "")
    .replace(/[&<>"']/g, (character) => htmlEscapes[character])
    .replace(/\r\n?/g, "\n");
  return renderBlocks(escaped);
}
