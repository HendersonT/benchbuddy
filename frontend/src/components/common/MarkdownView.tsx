import { EditorContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Link from '@tiptap/extension-link';
import { Markdown } from 'tiptap-markdown';
import { useEffect, useMemo, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { wikiApi, type WikiSuggestion } from '../../api/client';
import { urlForEntity } from '../../utils/entityRoutes';
import { WikiLink } from './WikiLinkExtension';
import './rich-markdown-editor.css';

export interface MarkdownViewProps {
  value: string;
  className?: string;
  emptyText?: string;
  // Local cache of [[text]] -> resolution result for a single render pass.
}

// Simple in-memory cache so the same `[[name]]` doesn't get re-resolved on
// every render; a 60s TTL keeps it fresh enough for new entities.
const resolveCache = new Map<string, { hit: WikiSuggestion | null; at: number }>();
const CACHE_TTL_MS = 60_000;

async function resolveCached(text: string): Promise<WikiSuggestion | null> {
  const now = Date.now();
  const key = text.toLowerCase();
  const cached = resolveCache.get(key);
  if (cached && now - cached.at < CACHE_TTL_MS) return cached.hit;
  try {
    const resp = await wikiApi.resolve(text);
    const hit = resp.data.data ?? null;
    resolveCache.set(key, { hit, at: now });
    return hit;
  } catch {
    return null;
  }
}

export function MarkdownView({
  value,
  className,
  emptyText,
}: MarkdownViewProps) {
  const navigate = useNavigate();
  const containerRef = useRef<HTMLDivElement>(null);

  const extensions = useMemo(
    () => [
      StarterKit.configure({ heading: { levels: [1, 2, 3] } }),
      Link.configure({
        openOnClick: true,
        autolink: true,
        HTMLAttributes: { rel: 'noreferrer noopener', target: '_blank' },
      }),
      Markdown.configure({
        html: false,
        tightLists: true,
        linkify: true,
        breaks: true,
      }),
      WikiLink.configure({
        suggestion: { items: () => [] },
        onLinkClick: async (text) => {
          const hit = await resolveCached(text);
          if (hit) {
            const url = urlForEntity(hit.type, hit.id);
            if (url) navigate(url);
          }
        },
      }),
    ],
    [navigate],
  );

  const editor = useEditor({
    extensions,
    content: value || '',
    editable: false,
  });

  useEffect(() => {
    if (!editor) return;
    editor.commands.setContent(value || '', { emitUpdate: false });
  }, [value, editor]);

  // After render, mark resolved/unresolved [[X]] decorations by classname so
  // CSS can color them differently. We do this by scanning the rendered DOM.
  useEffect(() => {
    if (!containerRef.current) return;
    const links = containerRef.current.querySelectorAll<HTMLElement>(
      '[data-wiki-target]',
    );
    links.forEach(async (el) => {
      const text = el.getAttribute('data-wiki-target');
      if (!text) return;
      const hit = await resolveCached(text);
      el.classList.toggle('wiki-link--resolved', !!hit);
      el.classList.toggle('wiki-link--unresolved', !hit);
      el.setAttribute('title', hit ? `${hit.type}: ${hit.name}` : 'unresolved link');
    });
  }, [value, editor]);

  if (!value || !value.trim()) {
    return emptyText ? (
      <p className={`text-gray-400 italic ${className ?? ''}`}>{emptyText}</p>
    ) : null;
  }

  if (!editor) return null;

  return (
    <div ref={containerRef} className={`markdown-view ${className ?? ''}`}>
      <EditorContent
        editor={editor}
        className="prose prose-sm max-w-none"
      />
    </div>
  );
}
