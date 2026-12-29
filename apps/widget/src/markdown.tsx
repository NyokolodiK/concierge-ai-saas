import type { ComponentChildren } from "preact";

function renderInline(text: string): ComponentChildren[] {
  const nodes: ComponentChildren[] = [];
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(<strong key={match.index}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith("*") && token.endsWith("*")) {
      nodes.push(<em key={match.index}>{token.slice(1, -1)}</em>);
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(<code key={match.index}>{token.slice(1, -1)}</code>);
    }
    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

export function renderMarkdown(source: string): ComponentChildren {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const blocks: ComponentChildren[] = [];
  let listItems: { ordered: boolean; items: string[] } | null = null;
  let paragraphLines: string[] = [];

  const flushParagraph = (keyBase: number) => {
    if (!paragraphLines.length) return;
    const joined = paragraphLines.join(" ");
    blocks.push(<p key={`p-${keyBase}`}>{renderInline(joined)}</p>);
    paragraphLines = [];
  };

  const flushList = (keyBase: number) => {
    if (!listItems) return;
    const Tag = listItems.ordered ? "ol" : "ul";
    blocks.push(
      <Tag key={`l-${keyBase}`}>
        {listItems.items.map((item, idx) => (
          <li key={idx}>{renderInline(item)}</li>
        ))}
      </Tag>
    );
    listItems = null;
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushParagraph(idx);
      flushList(idx);
      return;
    }

    const headingMatch = line.match(/^#{1,3}\s+(.+)$/);
    if (headingMatch) {
      flushParagraph(idx);
      flushList(idx);
      blocks.push(<p key={`h-${idx}`}><strong>{renderInline(headingMatch[1])}</strong></p>);
      return;
    }

    const bulletMatch = line.match(/^[-*•]\s+(.+)$/);
    if (bulletMatch) {
      flushParagraph(idx);
      if (listItems && listItems.ordered) flushList(idx);
      if (!listItems) listItems = { ordered: false, items: [] };
      listItems.items.push(bulletMatch[1]);
      return;
    }

    const orderedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (orderedMatch) {
      flushParagraph(idx);
      if (listItems && !listItems.ordered) flushList(idx);
      if (!listItems) listItems = { ordered: true, items: [] };
      listItems.items.push(orderedMatch[1]);
      return;
    }

    flushList(idx);
    paragraphLines.push(line);
  });

  flushParagraph(lines.length);
  flushList(lines.length + 1);

  return <div class="wc-md">{blocks}</div>;
}
