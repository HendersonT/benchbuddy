import { EditorContent, ReactRenderer, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Link from '@tiptap/extension-link';
import Placeholder from '@tiptap/extension-placeholder';
import { Markdown } from 'tiptap-markdown';
import { useEffect, useRef } from 'react';
import { wikiApi } from '../../api/client';
import { WikiLink, type WikiLinkSuggestionItem } from './WikiLinkExtension';
import {
  WikiSuggestionPopup,
  type WikiSuggestionPopupRef,
} from './WikiSuggestionPopup';
import './rich-markdown-editor.css';

export interface RichMarkdownEditorProps {
  value: string;
  onChange: (markdown: string) => void;
  placeholder?: string;
  minHeight?: number;
  autoFocus?: boolean;
  disabled?: boolean;
}

interface FloatingHostState {
  el: HTMLDivElement;
  renderer: ReactRenderer<WikiSuggestionPopupRef> | null;
}

function placePopup(host: HTMLDivElement, rect: DOMRect | null) {
  if (!rect) {
    host.style.display = 'none';
    return;
  }
  host.style.display = 'block';
  host.style.position = 'absolute';
  host.style.zIndex = '50';
  // Position below the trigger; will be repositioned if it would overflow.
  const { scrollX, scrollY, innerHeight } = window;
  const top = rect.bottom + scrollY + 4;
  const left = rect.left + scrollX;
  host.style.top = `${top}px`;
  host.style.left = `${left}px`;
  // Flip above if it would overflow the viewport.
  const popupHeight = host.offsetHeight;
  if (rect.bottom + popupHeight > innerHeight) {
    host.style.top = `${rect.top + scrollY - popupHeight - 4}px`;
  }
}

export function RichMarkdownEditor({
  value,
  onChange,
  placeholder,
  minHeight = 220,
  autoFocus,
  disabled,
}: RichMarkdownEditorProps) {
  const floatingRef = useRef<FloatingHostState | null>(null);

  // One-time host element for the suggestion popup.
  if (!floatingRef.current && typeof document !== 'undefined') {
    const el = document.createElement('div');
    el.style.display = 'none';
    document.body.appendChild(el);
    floatingRef.current = { el, renderer: null };
  }

  useEffect(() => {
    return () => {
      const host = floatingRef.current;
      if (!host) return;
      host.renderer?.destroy();
      host.el.remove();
      floatingRef.current = null;
    };
  }, []);

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [1, 2, 3] },
      }),
      Link.configure({
        openOnClick: false,
        autolink: true,
        HTMLAttributes: { rel: 'noreferrer noopener', target: '_blank' },
      }),
      Placeholder.configure({
        placeholder: placeholder ?? 'Write…  type [[ to link to a lab entity',
      }),
      Markdown.configure({
        html: false,
        tightLists: true,
        bulletListMarker: '-',
        linkify: true,
        breaks: true,
        transformPastedText: true,
      }),
      WikiLink.configure({
        suggestion: {
          items: async ({ query }) => {
            const trimmed = (query ?? '').trim();
            if (!trimmed) return [];
            try {
              const resp = await wikiApi.suggest(trimmed, 8);
              return resp.data.data;
            } catch {
              return [];
            }
          },
          render: () => {
            let popupRef: { current: WikiSuggestionPopupRef | null } = {
              current: null,
            };
            return {
              onStart: (props) => {
                const host = floatingRef.current;
                if (!host) return;
                host.renderer?.destroy();
                host.renderer = new ReactRenderer(WikiSuggestionPopup, {
                  props: {
                    items: props.items as WikiLinkSuggestionItem[],
                    command: (item: WikiLinkSuggestionItem) =>
                      props.command(item),
                    query: props.query,
                  },
                  editor: props.editor,
                });
                popupRef = host.renderer.ref as any;
                host.el.innerHTML = '';
                if (host.renderer.element)
                  host.el.appendChild(host.renderer.element);
                placePopup(host.el, props.clientRect?.() ?? null);
              },
              onUpdate: (props) => {
                const host = floatingRef.current;
                if (!host?.renderer) return;
                host.renderer.updateProps({
                  items: props.items as WikiLinkSuggestionItem[],
                  command: (item: WikiLinkSuggestionItem) =>
                    props.command(item),
                  query: props.query,
                });
                placePopup(host.el, props.clientRect?.() ?? null);
              },
              onKeyDown: (props) =>
                popupRef.current?.onKeyDown(props.event) ?? false,
              onExit: () => {
                const host = floatingRef.current;
                if (!host) return;
                host.el.style.display = 'none';
                host.renderer?.destroy();
                host.renderer = null;
              },
            };
          },
        },
      }),
    ],
    content: value || '',
    autofocus: autoFocus ?? false,
    editable: !disabled,
    onUpdate({ editor }) {
      const md =
        (editor.storage as any).markdown?.getMarkdown?.() ?? editor.getText();
      onChange(md);
    },
  });

  // Sync external value changes (e.g., loading an entry from the server).
  useEffect(() => {
    if (!editor) return;
    const current =
      (editor.storage as any).markdown?.getMarkdown?.() ?? editor.getText();
    if (value !== current) {
      editor.commands.setContent(value || '', { emitUpdate: false });
    }
  }, [value, editor]);

  if (!editor) return null;

  return (
    <div className="rich-md-editor border border-gray-300 rounded-md overflow-hidden bg-white">
      <Toolbar editor={editor} />
      <EditorContent
        editor={editor}
        className="rich-md-editor-content prose prose-sm max-w-none px-3 py-2"
        style={{ minHeight }}
      />
    </div>
  );
}

function Toolbar({ editor }: { editor: NonNullable<ReturnType<typeof useEditor>> }) {
  const btn = (
    label: React.ReactNode,
    onClick: () => void,
    isActive: boolean,
    title: string,
  ) => (
    <button
      type="button"
      title={title}
      onMouseDown={(e) => e.preventDefault()}
      onClick={onClick}
      className={`px-2 py-1 text-sm rounded hover:bg-gray-100 ${
        isActive ? 'bg-gray-200 text-gray-900' : 'text-gray-700'
      }`}
    >
      {label}
    </button>
  );
  return (
    <div className="flex flex-wrap items-center gap-1 px-2 py-1 border-b border-gray-200 bg-gray-50 text-sm">
      {btn(<b>B</b>, () => editor.chain().focus().toggleBold().run(), editor.isActive('bold'), 'Bold (⌘B)')}
      {btn(<i>I</i>, () => editor.chain().focus().toggleItalic().run(), editor.isActive('italic'), 'Italic (⌘I)')}
      {btn(<s>S</s>, () => editor.chain().focus().toggleStrike().run(), editor.isActive('strike'), 'Strikethrough')}
      <span className="mx-1 text-gray-300">|</span>
      {btn('H1', () => editor.chain().focus().toggleHeading({ level: 1 }).run(), editor.isActive('heading', { level: 1 }), 'Heading 1')}
      {btn('H2', () => editor.chain().focus().toggleHeading({ level: 2 }).run(), editor.isActive('heading', { level: 2 }), 'Heading 2')}
      {btn('H3', () => editor.chain().focus().toggleHeading({ level: 3 }).run(), editor.isActive('heading', { level: 3 }), 'Heading 3')}
      <span className="mx-1 text-gray-300">|</span>
      {btn('• List', () => editor.chain().focus().toggleBulletList().run(), editor.isActive('bulletList'), 'Bullet list')}
      {btn('1. List', () => editor.chain().focus().toggleOrderedList().run(), editor.isActive('orderedList'), 'Numbered list')}
      {btn('☑ Task', () => editor.chain().focus().toggleTaskList?.()?.run?.() ?? null, editor.isActive('taskList'), 'Task list')}
      <span className="mx-1 text-gray-300">|</span>
      {btn('“ Quote', () => editor.chain().focus().toggleBlockquote().run(), editor.isActive('blockquote'), 'Blockquote')}
      {btn('</>', () => editor.chain().focus().toggleCode().run(), editor.isActive('code'), 'Inline code')}
      {btn('``` Code', () => editor.chain().focus().toggleCodeBlock().run(), editor.isActive('codeBlock'), 'Code block')}
      <span className="mx-1 text-gray-300">|</span>
      {btn(
        '[[Link]]',
        () => editor.chain().focus().insertContent('[[').run(),
        false,
        'Wiki link to another lab entity',
      )}
      {btn(
        '↺',
        () => editor.chain().focus().undo().run(),
        false,
        'Undo (⌘Z)',
      )}
      {btn(
        '↻',
        () => editor.chain().focus().redo().run(),
        false,
        'Redo (⌘⇧Z)',
      )}
    </div>
  );
}
