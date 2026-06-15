import { Marked } from 'marked';
import hljs from 'highlight.js';

const marked = new Marked({
  renderer: {
    code({ text, lang }: { text: string; lang?: string }) {
      const language = lang && hljs.getLanguage(lang) ? lang : 'plaintext';
      const highlighted = hljs.highlight(text, { language }).value;
      return `<div class="code-block-wrapper relative group my-3">
        <div class="code-block-header flex items-center justify-between px-4 py-2 bg-gray-800 text-gray-300 text-xs rounded-t-lg">
          <span>${language}</span>
          <button class="copy-code-btn opacity-0 group-hover:opacity-100 transition-opacity hover:text-white" data-code="${encodeURIComponent(text)}">Copy</button>
        </div>
        <pre class="!mt-0 !rounded-t-none"><code class="hljs language-${language}">${highlighted}</code></pre>
      </div>`;
    },
    codespan({ text }: { text: string }) {
      return `<code class="bg-gray-100 dark:bg-gray-800 px-1.5 py-0.5 rounded text-sm font-mono">${text}</code>`;
    },
  },
});

export function renderMarkdown(content: string): string {
  return marked.parse(content) as string;
}
